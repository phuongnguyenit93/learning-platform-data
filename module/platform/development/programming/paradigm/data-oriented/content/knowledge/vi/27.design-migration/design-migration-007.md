# Duy trì bộ chuyển đổi giữa mô hình cũ và mô hình mới

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **bộ chuyển đổi (converter/adapter)** là một hợp đồng sống trong giai đoạn chuyển đổi thiết kế, không phải đoạn mã sao chép field dùng một lần.
- Phân biệt **mô hình nghiệp vụ**, **mô hình lưu trữ**, **DTO/API**, **mô hình cũ**, **mô hình mới** và **biểu diễn tính toán**; xác định đúng ranh giới đặt bộ chuyển đổi.
- Thiết kế các phép **decode, normalize, validate, encode** có trách nhiệm rõ, đầu vào/đầu ra xác định và lỗi không bị che giấu.
- Nhận diện **chuyển đổi bảo toàn thông tin, chuyển đổi mất thông tin và chuyển đổi không thể thực hiện**; không tùy tiện làm tròn, thay null bằng 0 hoặc sinh ID giả.
- Xây một ví dụ **Java 17** chuyển đổi hai chiều dữ liệu tiến độ, xử lý giá trị thiếu, độ chính xác, thời gian và giới hạn biểu diễn.
- Xác định các bất biến cần giữ: **ID, quan hệ, thứ tự, quyền truy cập, version, snapshot, ownership, độ chính xác và ngữ nghĩa nghiệp vụ**.
- Tổ chức **dual-read, dual-write, backfill, shadow comparison, feature flag, rollback và decommission** theo một lộ trình có kiểm chứng.
- Duy trì converter bằng **compatibility matrix, golden fixtures, property-based tests, telemetry và tài liệu hóa quyết định**, kể cả khi mô hình tiếp tục tiến hóa.
- Vận dụng trong **DATA_ORIENTED_PROGRAMMING**: giữ domain core độc lập representation, chuyển AoS/entity sang SoA/chunk/batch khi cần và đo chi phí chuyển đổi trước khi tối ưu.

Bài thuộc chương **Chuyển đổi thiết kế** của module **DATA_ORIENTED_PROGRAMMING**. Module hướng tới hợp đồng dữ liệu rõ ràng, hạn chế trạng thái biến đổi chia sẻ, tách xử lý khỏi mô hình dữ liệu, đồng thời cân nhắc bộ nhớ, cache locality, ECS, batch và SIMD. Trong một hệ thống đang hoạt động, những ý tưởng ấy thường phải được áp dụng **dần dần**, vì dữ liệu lịch sử và các phiên bản ứng dụng không thể cùng thay đổi trong một khoảnh khắc.

## 1. Bối cảnh: thay mô hình nhưng vẫn phải phục vụ người dùng

Một nền tảng học tập ban đầu lưu tiến độ như sau:

~~~json
{
  "tenantId": "T-01",
  "studentId": "S-019",
  "courseId": "C-088",
  "progressPercent": "75",
  "updatedEpochMillis": 1765354500000,
  "note": null
}
~~~

Đây là **LegacyEnrollment V1**: giá trị tiến độ được lưu dưới dạng chuỗi phần trăm nguyên từ 0 đến 100, hoặc null nếu chưa có đánh giá. Ứng dụng mới muốn dùng biểu diễn có kiểu rõ hơn:

~~~text
CurrentEnrollment V2:
  id:
    tenantId: String
    studentId: String
    courseId: String
  progressBasisPoints: OptionalInt
  updatedAt: Instant
  note: String?        // null và chuỗi rỗng khác nhau
~~~

Trong V2, **10.000 basis points tương ứng 100%**; chẳng hạn 7.500 basis points là 75%, còn 7.545 là 75,45%. Mô hình mới có độ phân giải cao hơn, hỗ trợ tính toán kiểu số rõ ràng hơn và có thể được đưa vào các mảng nguyên theo batch.

Hệ thống không thể lập tức loại bỏ V1 vì:

- Một số bản ghi trên đĩa vẫn ở V1.
- Một phiên bản ứng dụng cũ còn đang chạy.
- API hoặc event consumer cũ đang kỳ vọng trường **progressPercent**.
- Job backfill dài chưa hoàn tất.
- Cần rollback nếu phiên bản mới gặp lỗi.

Vì vậy nhóm tạo converter:

~~~text
LegacyEnrollment V1
         |
         | decode / validate
         v
CurrentEnrollment V2
         |
         | core xử lý dữ liệu
         v
Kết quả mới
         |
         +----> V2 writer
         |
         +----> V1 encoder khi còn tương thích
~~~

Một converter chỉ thực sự **được duy trì** khi nó tiếp tục xử lý đúng dữ liệu cũ, dữ liệu mới, các trường hợp biên và những phiên bản đang tồn tại trong suốt thời gian chuyển đổi.

### 1.1. Hai mục tiêu không được đánh đổi tùy tiện

**Mục tiêu đúng đắn:** các consumer được hỗ trợ vẫn thấy dữ liệu đúng ngữ nghĩa. Không đổi tiến độ 0 thành “chưa có”, không trả dữ liệu sai tenant, không làm mất timestamp hoặc ghi sai quyền sở hữu.

**Mục tiêu cải tiến:** biểu diễn mới dễ suy luận và/hoặc phù hợp hơn với hot loop, SoA, ECS, xử lý theo lô hoặc schema tương lai.

Nếu converter nhanh hơn nhưng mất thông tin, không phải một migration thành công.

### 1.2. Đừng sửa dữ liệu gốc ngay khi đọc

Một cách triển khai an toàn thường là:

~~~text
Read legacy record (source version giữ nguyên)
      |
      v
Decode to typed, validated value
      |
      v
Run pure operation
      |
      v
Write result / publish new revision
~~~

Không ghi đè trực tiếp lên dữ liệu lịch sử chỉ vì một bước decode chạy thành công. Dữ liệu gốc còn có thể cần để đối soát, rollback hoặc tái xử lý bằng bộ converter đã sửa.

## 2. Phân biệt các lớp mô hình

Tên gọi “mô hình cũ/mới” thường che đi các ranh giới khác nhau:

| Lớp | Ví dụ | Điều nó phải bảo vệ |
|---|---|---|
| **Storage model** | Hàng SQL V1, document JSON V1, event Avro V1 | Schema vật lý, khóa, dữ liệu lịch sử |
| **Wire/API model** | JSON request/response cho client cũ | Hợp đồng giao tiếp đã công bố |
| **Domain model** | Enrollment, Progress, quy tắc hoàn thành | Ngữ nghĩa nghiệp vụ, bất biến |
| **Canonical processing model** | Typed CurrentEnrollment V2 | Kiểu/đơn vị/presence thống nhất |
| **Physical compute layout** | AoS, SoA, ECS chunk, Arrow buffer | Mapping row, locality, ownership |
| **Derived projection** | Dashboard summary, search index | Độ mới, cách rebuild và source of truth |

Một thay đổi có thể chạm **chỉ một lớp**. Ví dụ, chuyển từ List<Enrollment> sang primitive arrays trong một worker không nhất thiết yêu cầu đổi JSON API ngoài hệ thống.

### 2.1. Đặt converter tại ranh giới

~~~text
        Storage V1 ----- decoder V1 ----+
                                        |
        Storage V2 ----- decoder V2 ----+--> Canonical V2
                                        |       |
        API V1 ---------- adapter ------+       v
                                           Pure domain kernels
                                                 |
                                +----------------+---------------+
                                |                                |
                                v                                v
                           encoder V1                       encoder V2
                            khi cần                         theo hợp đồng
~~~

Core xử lý **không cần biết từng biến thể trên đĩa**. Các bộ adapter chịu trách nhiệm chuyển dữ liệu vào/ra một hợp đồng có kiểu rõ.

### 2.2. Adapter, converter, mapper và anti-corruption layer

- **Mapper** thường chỉ ánh xạ field từ cấu trúc này sang cấu trúc khác, nhưng vẫn có thể cần validation.
- **Converter** chuyển cả kiểu dữ liệu, đơn vị và ngữ nghĩa, như chuỗi phần trăm sang basis points.
- **Adapter** cung cấp giao diện mong đợi cho một client hoặc module, có thể dùng converter.
- **Anti-corruption layer** cô lập ngôn ngữ/mô hình của hệ thống cũ để logic mới không bị lan truyền những giả định cũ.

Đây là các vai trò thiết kế có thể chồng lấn, không phải bốn kiểu class bắt buộc khác nhau.

### 2.3. Không nối adapter theo chuỗi không kiểm soát

Tránh kiến trúc:

~~~text
V1 -> V2 -> V3 -> V4 -> V5 -> V6
~~~

nếu mỗi bước chuyển đổi có rounding/default khác nhau. Một bản ghi V1 sẽ đi qua nhiều lần biến đổi và khó giải thích lỗi.

Thường nên cân nhắc:

~~~text
V1 ----decoder V1---+
V2 ----decoder V2---+--> Canonical Current
V3 ----decoder V3---+
~~~

và các encoder riêng cho phiên bản còn được hỗ trợ.

**Đánh đổi:** mỗi phiên bản cũ cần một adapter và test. Không có lý do giữ vô hạn mọi phiên bản; phải có chính sách hỗ trợ và decommission.

## 3. Bộ chuyển đổi phải có hợp đồng tường minh

Một hợp đồng converter cần trả lời ít nhất:

1. Chuyển từ schema/phiên bản nào sang mô hình nào?
2. Trường nào bắt buộc, trường nào nullable và giá trị nào hợp lệ?
3. Các **đơn vị** là phần trăm, basis points, giây hay mili giây?
4. ID và ranh giới tenant được giữ như thế nào?
5. Có phép chuyển ngược không? Khi nào chuyển ngược không thể thực hiện?
6. Có làm tròn, cắt, chuẩn hóa chữ hoa/thường hoặc timestamp không?
7. Khi gặp dữ liệu lỗi, có **fail**, **quarantine** hay dùng default đã được nghiệp vụ phê duyệt?
8. Việc decode/encode có **side effect** hay phụ thuộc thời gian hiện tại không?
9. Vòng đời vùng nhớ và quyền sở hữu kết quả là gì?
10. Ai được phép sửa converter và những consumer nào sẽ bị ảnh hưởng?

### 3.1. Hàm rõ nghĩa hơn helper chung chung

~~~text
decodeLegacyEnrollment(v1) -> Result<CurrentEnrollment, ConversionError>
encodeLegacyEnrollment(current) -> Result<LegacyEnrollment, ConversionError>
decodeCurrentStorage(v2) -> Result<CurrentEnrollment, ConversionError>
~~~

Khái niệm **Result** ở đây minh họa kiểu trả thành công hoặc lỗi có cấu trúc, không bắt buộc một thư viện cụ thể. Trong Java có thể dùng exception có kiểu, sealed result hoặc một API khác miễn hợp đồng rõ.

### 3.2. Phép chuyển bảo toàn thông tin

Với một record V1 hợp lệ, nếu cùng ngữ nghĩa có thể mã hóa lại V1, ta mong:

\[
E_{V1}(D_{V1}(x))\equiv x
\]

trong đó:

- **D** là decoder từ V1 sang canonical.
- **E** là encoder từ canonical sang V1.
- **\(\equiv\)** là **tương đương theo hợp đồng**, không tự là bằng nhau từng byte.

Nếu decoder loại bỏ whitespace thừa, chuyển timestamp vào UTC hoặc chuẩn hóa tên trường, byte gốc có thể khác dù giá trị nghiệp vụ tương đương. Cần quy định rõ **byte-level round-trip** hay **semantic round-trip**.

### 3.3. Phép chuyển một chiều hoặc chỉ chuyển một tập con

V1 hỗ trợ phần trăm nguyên, V2 hỗ trợ basis points.

~~~text
V1 "75"    -> V2 7.500 bps    -> V1 "75"      hợp lệ
V2 7.545   -> V1 ?             không biểu diễn chính xác
~~~

Một encoder V2 → V1 phải:

- **Từ chối** nếu không thể biểu diễn đúng, hoặc
- Áp dụng một chính sách rounding rõ ràng và **được nghiệp vụ cho phép**, đồng thời gắn nhãn đây là chuyển đổi mất thông tin.

Không được lặng lẽ tính **7545 / 100 = 75** trong số nguyên rồi tuyên bố lossless.

### 3.4. Converter thuần khi có thể

Một converter thuần có dạng:

~~~text
same input + same versioned rules -> same output/error
~~~

Nó không tự truy cập network, gọi clock hiện tại hoặc ghi database. Điều này giúp:

- Test bằng fixture.
- Chạy backfill lại có kiểm soát.
- So sánh giữa hai phiên bản converter.
- Tách CPU/GC của conversion khỏi I/O.

Nếu cần tra cứu một bảng mapping bên ngoài, nên đưa bảng đó vào như **dependency có revision rõ**, thay vì helper ngầm lấy “giá trị hiện tại”.

## 4. Mô hình thiếu, null, default và sentinel

Đây là nơi nhiều migration làm sai dữ liệu dù chương trình không ném exception.

### 4.1. Những trạng thái khác nhau

Giả sử progressPercent V1 có thể ở một trong các trạng thái:

~~~text
missing field
field = null
field = ""
field = "0"
field = "75"
field = "abc"
~~~

Không mặc nhiên gộp tất cả thành một số **0**.

| Input | Có thể mang nghĩa | Hành động cần hợp đồng |
|---|---|---|
| Không có field | Schema cũ hoặc dữ liệu thiếu | Xác định version và migration rule |
| null | Chưa có đánh giá/không biết | Giữ presence/absence |
| Chuỗi rỗng | Blank, có thể là lỗi | Từ chối hoặc rule rõ |
| "0" | Biết tiến độ bằng 0% | Giữ 0 là giá trị hợp lệ |
| "75" | 75% | Chuyển thành 7.500 bps |
| "abc" | Không phải số hợp lệ | Báo lỗi có ngữ cảnh |

### 4.2. Default khác giá trị thực

Nếu một trường mới **status** chưa có ở V1, có thể:

- Gán **UNKNOWN** cho bản ghi cũ để thể hiện chưa biết.
- Suy ra giá trị từ các field cũ khi quy tắc có căn cứ.
- Backfill từ nguồn đáng tin cậy.
- Từ chối phép chuyển nếu status là bắt buộc và không thể suy ra.

Không tự gán **COMPLETED** hay **ACTIVE** chỉ vì hệ thống cần một enum không null.

### 4.3. Null trong SoA

Khi canonical được chuyển sang SoA:

~~~text
progressBasisPoints[] [0, 7500, 0, 10000, ...]
valid[]               [T, T,    F, T,     ...]
~~~

Chỉ số 0 có progress 0 thật, chỉ số 2 không có giá trị. Các mảng phải có cùng kích thước logic và cùng mapping row. Một **validity bitmap** giúp giữ thông tin thiếu mà không boxing từng phần tử.

### 4.4. Không dùng giá trị sentinel tùy tiện

Một thiết kế dùng **−1** cho “missing” có thể hoạt động nếu miền hợp lệ là 0–10000, nhưng phải được khai báo trên toàn pipeline. Nếu sau này miền hợp lệ mở rộng hoặc phép toán quên kiểm tra, sentinel có thể bị cộng vào tổng.

Typed optional hoặc validity bitmap thường tách ý nghĩa rõ hơn; chọn dựa trên hợp đồng và hiệu năng thực.

## 5. Đổi kiểu, đổi đơn vị và vấn đề độ chính xác

### 5.1. Phần trăm nguyên sang basis points

Với phần trăm nguyên p nằm trong [0,100]:

\[
bps=p\times100.
\]

Ví dụ:

~~~text
0%   ->     0 bps
75%  ->  7500 bps
100% -> 10000 bps
~~~

Nếu V2 có 7545 bps, phép chuyển ngược chính xác sang phần trăm nguyên không tồn tại.

### 5.2. Dùng số thực có thể đổi semantics

Biểu diễn **float/double** thuận tiện cho nhiều thuật toán, nhưng cộng, làm tròn và so sánh có giới hạn độ chính xác. Khi chuyển từ số nguyên fixed-scale sang float rồi quay lại, giá trị có thể không bảo toàn trong mọi trường hợp.

Đối với tiền hoặc đơn vị cố định, nên xác định scale và policy rõ; không tự dùng float cho mọi phép chuyển chỉ vì SIMD thích float.

### 5.3. Thời gian: instant, local time và timezone

Một timestamp **epoch milliseconds** biểu diễn số mili giây từ Unix epoch, không chứa timezone hiển thị. Java **Instant** là một mốc thời gian tuyệt đối.

Nếu hệ cũ lưu chuỗi **"2026-11-01 01:30:00"** theo giờ địa phương mà không có timezone/offset, ngày chuyển DST ở một số khu vực có thể làm thời điểm mơ hồ hoặc không tồn tại.

Không tự coi local time là UTC. Cần:

- Biết **ZoneId/offset** và quy tắc dữ liệu cũ.
- Xử lý gap/overlap DST theo policy được công bố.
- Ghi cách xử lý những bản ghi không thể giải mã duy nhất.

### 5.4. Độ chính xác thời gian có thể mất

V1 lưu mili giây, V2 dùng **Instant** có độ phân giải nano giây. Một thời điểm V2 có phần nano không chia hết cho 1.000.000 thì encode về epoch milliseconds sẽ mất phần nhỏ hơn một mili giây.

Nếu phải bảo toàn, encoder phải phát hiện và từ chối hoặc dùng một chính sách được phép. Đây là cùng một loại vấn đề như basis points.

### 5.5. ID và kiểu số

Một **studentId** dạng chuỗi có thể chứa số 0 đầu:

~~~text
"00042" != "42"
~~~

Nếu ID là opaque identifier, chuyển nó thành số nguyên rồi encode lại có thể thay định danh. Chỉ đổi kiểu khi hợp đồng ID thực sự cho phép.

Các miền khóa như **tenantId, studentId, courseId** phải được giữ riêng; không được chỉ dùng studentId trong converter nếu định danh không duy nhất toàn hệ thống.

## 6. Converter một chiều, hai chiều và điều kiện tương thích

### 6.1. Chỉ cần decode

Trong một migration chỉ đọc V1 và sau đó ghi V2, có thể chỉ cần:

~~~text
V1 -> Current
V2 -> Current
Current -> V2
~~~

Không nhất thiết phải viết **Current → V1** nếu không còn consumer V1 và kế hoạch rollback không yêu cầu viết lại V1.

### 6.2. Cần encode V1 khi còn writer/consumer cũ

Khi hệ thống phải trả response cho client cũ, converter V2 → V1 trở thành một phần hợp đồng khả dụng.

Tuy nhiên, điều này có thể làm V2 **bị giới hạn tính năng**. Ví dụ không được bật progress phân số nếu một client V1 bắt buộc nhận phần trăm nguyên mà không chấp nhận rounding.

### 6.3. Compatibility matrix

| Producer | Consumer | Tình trạng giả định | Điều kiện |
|---|---|---|---|
| V1 writer | V1 reader | Hỗ trợ | Hợp đồng cũ |
| V1 writer | V2 reader | Hỗ trợ qua decoder V1 | Field cũ hợp lệ |
| V2 writer | V2 reader | Hỗ trợ | Schema mới |
| V2 writer | V1 reader | Có điều kiện | Giá trị mới biểu diễn được bằng V1 |
| V3 writer | V1 reader | Chưa quyết định | Phải kiểm tra bản đồ trường/mức mất thông tin |

Ma trận này **chỉ là một ví dụ thiết kế**, không đại diện cho bất kỳ hệ thống đã triển khai nào. Trạng thái từng ô phải được xác minh trên phiên bản chạy thực.

### 6.4. Không nhầm API compatibility với storage compatibility

Một cột được thêm vào SQL có thể không làm vỡ reader cũ nếu reader chỉ chọn tên cột cần. Nhưng một client JSON cũ có thể từ chối field mới theo strict schema, hoặc một event consumer dựa vào số thứ tự field có thể giải mã khác.

Tương thích phải đánh giá trên **đường wire/storage/reader/writer cụ thể**, không chỉ trên class Java.

## 7. Quyền sở hữu và bất biến của dữ liệu sau chuyển đổi

### 7.1. Không trả object mới nhưng vẫn alias dữ liệu mutable

Giả sử LegacyEnrollment chứa **List<String> tags** có thể sửa:

~~~java
new CurrentEnrollment(..., legacy.tags());
~~~

Nếu converter chỉ copy tham chiếu, code mới có thể thấy danh sách bị writer cũ sửa bất ngờ. Đây không phải snapshot độc lập.

Các lựa chọn:

- **Copy** tập mutable vào cấu trúc immutable hoặc private-owned.
- Dùng read-only view nếu backing data được đảm bảo không thay đổi trong suốt lifetime.
- Chuyển quyền sở hữu rõ ràng nếu phía nguồn từ bỏ quyền sửa.

### 7.2. Shallow copy khác deep copy

Một **List.copyOf** tạo danh sách không sửa được qua API của nó, nhưng **không tự deep-copy những object mutable** bên trong.

Nếu element là mutable, cần xác định nó có còn bị thay đổi từ nơi khác không. Không gọi mọi cấu trúc “immutable” chỉ vì container không có phương thức add.

### 7.3. Snapshot và revision

Khi chuyển dữ liệu lớn sang layout mới:

~~~text
Legacy state revision R
         |
         v
Build Current projection R' trong buffer riêng
         |
         v
Validate row count, checksum, IDs, invariants
         |
         v
Publish revision R'
         |
         v
Readers sử dụng revision đã hoàn tất
~~~

Không công bố projection khi mới chuyển một nửa cột. Trong SoA, **ID[i], progress[i], timestamp[i] phải cùng một row**.

### 7.4. Concurrent readers và reclamation

Hoán đổi tham chiếu sang snapshot mới chỉ là một phần bài toán. Hệ thống vẫn cần bảo đảm:

- Reader cũ có thể hoàn tất trên revision cũ.
- Buffer cũ không bị tái sử dụng quá sớm.
- Visibility/publication đúng với mô hình bộ nhớ của ngôn ngữ.
- Không có data race giữa builder và reader.

Chiến lược có thể dùng immutable snapshot, epoch-based reclamation, reference counting hoặc cơ chế khóa/ownership phù hợp. Không phải mọi hệ thống cần tất cả; hãy chọn một giao thức và kiểm thử nó.

## 8. Ví dụ Java 17: converter có kiểm tra ngữ nghĩa hai chiều

Ta xây một bộ chuyển đổi nhỏ, dùng được độc lập trên Java 17, để minh họa **cách khai báo ranh giới và từ chối dữ liệu không biểu diễn được**.

Giả định hợp đồng của ví dụ:

- ID là chuỗi opaque không rỗng, không bỏ số 0 đầu.
- V1 lưu phần trăm nguyên theo **chuỗi chuẩn**: "0", "1", ... "100", hoặc **null** nếu thiếu.
- V1 lưu thời điểm bằng **epoch milliseconds** kiểu long.
- V2 lưu **basis points** 0–10000 trong OptionalInt, thời điểm bằng Instant.
- **note = null** khác **note = ""**, cả hai được bảo toàn.
- V2 có thể biểu diễn tiến độ chính xác hơn V1; encoder về V1 **chỉ nhận tập con biểu diễn được chính xác**.

### 8.1. Mã nguồn đầy đủ

Lưu trong tệp **EnrollmentConverters.java**:

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.OptionalInt;

public final class EnrollmentConverters {
    private EnrollmentConverters() {}

    // Storage / wire shape cũ. Null của progressPercent có nghĩa "chưa biết".
    public record LegacyEnrollment(
        String tenantId,
        String studentId,
        String courseId,
        String progressPercent,
        long updatedEpochMillis,
        String note
    ) {}

    public record EnrollmentKey(
        String tenantId,
        String studentId,
        String courseId
    ) {
        public EnrollmentKey {
            requireId(tenantId, "tenantId");
            requireId(studentId, "studentId");
            requireId(courseId, "courseId");
        }
    }

    // Canonical value mới: progress được đo bằng basis points.
    public record CurrentEnrollment(
        EnrollmentKey id,
        OptionalInt progressBasisPoints,
        Instant updatedAt,
        String note
    ) {
        public CurrentEnrollment {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(progressBasisPoints, "progressBasisPoints");
            Objects.requireNonNull(updatedAt, "updatedAt");

            if (progressBasisPoints.isPresent()) {
                int bps = progressBasisPoints.getAsInt();
                if (bps < 0 || bps > 10_000) {
                    throw new IllegalArgumentException(
                        "progressBasisPoints phải thuộc [0, 10000]"
                    );
                }
            }
        }
    }

    private static void requireId(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " rỗng");
        }
    }

    private static OptionalInt decodeLegacyPercent(String raw) {
        if (raw == null) {
            return OptionalInt.empty();
        }

        // Chấp nhận duy nhất định dạng thập phân chuẩn của V1.
        // Chuỗi "00", " 75", "+1" hoặc "" được xem là không hợp lệ.
        if (!raw.matches("0|[1-9][0-9]?|100")) {
            throw new IllegalArgumentException(
                "progressPercent V1 không đúng định dạng"
            );
        }

        int wholePercent = Integer.parseInt(raw);
        return OptionalInt.of(wholePercent * 100);
    }

    public static CurrentEnrollment fromLegacy(LegacyEnrollment source) {
        Objects.requireNonNull(source, "source");

        EnrollmentKey id = new EnrollmentKey(
            source.tenantId(),
            source.studentId(),
            source.courseId()
        );

        OptionalInt bps = decodeLegacyPercent(source.progressPercent());
        Instant time = Instant.ofEpochMilli(source.updatedEpochMillis());

        return new CurrentEnrollment(id, bps, time, source.note());
    }

    public static LegacyEnrollment toLegacy(CurrentEnrollment source) {
        Objects.requireNonNull(source, "source");

        // V1 chỉ lưu đến mili giây, từ chối mất phần nano.
        if (source.updatedAt().getNano() % 1_000_000 != 0) {
            throw new IllegalArgumentException(
                "Thời gian V2 không biểu diễn chính xác bằng millis V1"
            );
        }

        String rawPercent = null;
        if (source.progressBasisPoints().isPresent()) {
            int bps = source.progressBasisPoints().getAsInt();
            if (bps % 100 != 0) {
                throw new IllegalArgumentException(
                    "Basis points V2 không biểu diễn chính xác ở V1"
                );
            }
            rawPercent = Integer.toString(bps / 100);
        }

        final long millis;
        try {
            millis = source.updatedAt().toEpochMilli();
        } catch (ArithmeticException overflow) {
            throw new IllegalArgumentException(
                "Thời điểm V2 vượt miền epoch millis V1",
                overflow
            );
        }

        return new LegacyEnrollment(
            source.id().tenantId(),
            source.id().studentId(),
            source.id().courseId(),
            rawPercent,
            millis,
            source.note()
        );
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectConversionFailure(Runnable action) {
        try {
            action.run();
            throw new AssertionError("Đáng lẽ phải từ chối dữ liệu");
        } catch (IllegalArgumentException expected) {
            // Lỗi dữ liệu đã được phát hiện, không làm tròn âm thầm.
        }
    }

    public static void main(String[] args) {
        LegacyEnrollment original = new LegacyEnrollment(
            "T-01", "S-019", "C-088", "75",
            1_765_354_500_000L, null
        );

        CurrentEnrollment current = fromLegacy(original);
        check(
            current.progressBasisPoints().orElseThrow() == 7_500,
            "75% phải là 7500 basis points"
        );
        check(
            original.equals(toLegacy(current)),
            "V1 -> V2 -> V1 phải round-trip khi biểu diễn được"
        );

        LegacyEnrollment zero = new LegacyEnrollment(
            "T-01", "S-019", "C-099", "0",
            1_765_354_500_000L, ""
        );
        check(
            fromLegacy(zero).progressBasisPoints().orElseThrow() == 0,
            "0 thật không phải missing"
        );
        check(
            zero.equals(toLegacy(fromLegacy(zero))),
            "Phải giữ chuỗi rỗng khác null của note"
        );

        LegacyEnrollment missing = new LegacyEnrollment(
            "T-01", "S-020", "C-088", null,
            1_765_354_500_000L, null
        );
        check(
            fromLegacy(missing).progressBasisPoints().isEmpty(),
            "Null phải được giữ là không có dữ liệu"
        );
        check(
            missing.equals(toLegacy(fromLegacy(missing))),
            "Thiếu progress phải round-trip"
        );

        expectConversionFailure(() -> fromLegacy(
            new LegacyEnrollment(
                "T-01", "S-019", "C-088", "075",
                1_765_354_500_000L, null
            )
        ));

        CurrentEnrollment fractional = new CurrentEnrollment(
            current.id(), OptionalInt.of(7_545),
            current.updatedAt(), null
        );
        expectConversionFailure(() -> toLegacy(fractional));

        CurrentEnrollment preciseTime = new CurrentEnrollment(
            current.id(), OptionalInt.of(7_500),
            current.updatedAt().plusNanos(1), null
        );
        expectConversionFailure(() -> toLegacy(preciseTime));

        System.out.println("Conversion contracts verified");
    }
}
~~~

Với JDK 17, có thể thực hành bằng:

~~~text
javac EnrollmentConverters.java
java EnrollmentConverters
~~~

Kết quả logic mong đợi khi các kiểm tra đều đạt:

~~~text
Conversion contracts verified
~~~

Đây là **ví dụ về tính đúng đắn và ranh giới lỗi**, chưa phải benchmark hiệu năng. Không dùng một lần chạy **main** để kết luận converter đủ nhanh cho hàng triệu bản ghi.

### 8.2. Vì sao chọn OptionalInt?

**OptionalInt.empty()** biểu diễn trạng thái chưa có tiến độ; **OptionalInt.of(0)** biểu diễn tiến độ bằng 0. Sự phân biệt này phải được giữ khi:

- Decode dữ liệu V1.
- Tính aggregate.
- Encode V1 hoặc V2.
- Nạp vào SoA với validity bitmap.

Một API mới có thể dùng trường presence tường minh thay cho OptionalInt nếu hợp đồng serialization yêu cầu; quan trọng là **ngữ nghĩa**, không phải tên kiểu Java.

### 8.3. Vì sao từ chối "075"?

Mẫu regex khai báo **định dạng canonical của V1** để phép round-trip có thể tái tạo đúng chuỗi. Nếu dữ liệu lịch sử thực sự cho phép "075", chính sách đúng có thể là:

- Mở rộng parser theo dữ liệu đã được kiểm chứng.
- Chuẩn hóa thành "75" và xác định **semantic equality** thay vì byte equality.
- Lưu raw value trong envelope nếu cần audit từng byte.

Không tự thay quy tắc chỉ vì một test bất ngờ thất bại. Trước hết xác minh **hợp đồng lịch sử**.

### 8.4. Vì sao note vẫn nullable?

Ví dụ giữ nguyên giá trị null hoặc chuỗi rỗng cho **note** để tránh mất thông tin ở phép round-trip. Một canonical model khác có thể dùng:

~~~text
NotePresence =
  Absent | Present(String)
~~~

để diễn đạt rõ hơn. Với JSON, còn có thể cần phân biệt **field không xuất hiện**, **field xuất hiện với null** và **field có chuỗi rỗng**. Class Java đơn giản ở đây không lưu được trạng thái “field missing” riêng nếu decode layer đã gộp nó vào null; phiên bản production phải đánh giá ranh giới ấy.

### 8.5. Không trộn logic sửa chữa vào bộ converter cốt lõi

Ví dụ **không** tự sửa "075", "101" hoặc timestamp sai. Trong hệ thống thật, có thể có pipeline xử lý dữ liệu lỗi riêng:

~~~text
raw input
   |
   +--> Strict converter -> canonical value
   |
   +--> Data-quality rejection -> quarantine + reason
                                  |
                                  v
                              repair workflow
~~~

Quy tắc repair phải được phê duyệt, version hóa và audit. Nếu converter tự đoán âm thầm, replay cùng dữ liệu dưới phiên bản mới có thể tạo kết quả khác mà không ai biết nguyên nhân.

### 8.6. Chi phí tính toán và khả năng kiểm thử

Converter trên sử dụng regex và OptionalInt để minh họa hợp đồng. Trong một hot path hàng chục triệu row, regex có thể không phải parser tối ưu nhất.

Trình tự đúng:

1. Xác minh đầu vào bằng bộ test đủ trường hợp.
2. Profile chi phí parse/alloc của converter trên workload thật.
3. Nếu parser là hotspot có ý nghĩa, thay bằng parser số nguyên có validation tương đương.
4. Chạy lại cùng fixture/property tests.
5. Đo lại end-to-end và chỉ giữ thay đổi khi có lợi.

Không bỏ validation hoặc nới chính sách lỗi để đổi lấy vài nanosecond trên benchmark.

## 9. Lỗi chuyển đổi cần được phân loại

Một converter production nên phân biệt lỗi hơn là chỉ trả null hoặc bắt mọi exception rồi bỏ qua record.

| Loại lỗi | Ví dụ | Hành động thường đáng cân nhắc |
|---|---|---|
| **Schema/version mismatch** | Field V3 nhưng reader chỉ hiểu V1 | Fail có ngữ cảnh, chặn rollout hoặc dùng decoder phù hợp |
| **Missing required field** | Thiếu tenantId | Reject/quarantine; không tạo ID giả |
| **Invalid value** | Progress "abc" | Reject, báo loại lỗi và nguồn |
| **Out-of-range** | 150% hoặc bps > 10000 | Reject; không clamp âm thầm |
| **Lossy downgrade** | 75,45% về V1 nguyên | Từ chối hoặc policy rounding rõ |
| **Time ambiguity** | Local timestamp thiếu offset | Bắt buộc zone/rule, có thể quarantine |
| **Overflow** | Instant vượt epoch millis long | Reject, ghi mã lỗi |
| **Unknown enum** | V3 status mới mà V1 không có | Mapping UNKNOWN nếu hợp đồng cho phép, không tự gán ACTIVE |
| **Foreign-key mismatch** | courseId không thuộc tenant | Kiểm tra ở ranh giới có dữ liệu quan hệ |
| **Unexpected null** | Null trong field được yêu cầu | Reject hoặc default đã được phê duyệt |

### 9.1. Lỗi có cấu trúc

Một loại lỗi phù hợp có thể chứa:

~~~text
ConversionError:
  sourceSchemaVersion
  targetSchemaVersion
  fieldPath
  errorCode
  sourceRecordId
  retryability
  policyRevision
~~~

Nên ghi **ID đủ để đối soát** và tránh log payload thô chứa thông tin nhạy cảm. Không ghi nguyên email, token, note hay dữ liệu cá nhân nếu không cần.

### 9.2. Phân biệt lỗi có thể retry

**Dữ liệu V1 "abc"** không tự thành hợp lệ khi chạy lại cùng converter: retry vô hạn là vô ích.

**Lỗi tra cứu mapping hoặc timeout DB** có thể phục hồi khi thử lại. Nếu converter được thiết kế thuần, lỗi I/O thường nên ở adapter/enrichment layer riêng thay vì trộn vào decode.

### 9.3. Fail-fast, skip, quarantine và partial success

Không có một policy duy nhất phù hợp mọi job:

- **Fail-fast:** dừng khi gặp dữ liệu lỗi, phù hợp transaction/critical integrity.
- **Quarantine:** giữ bản ghi và mã lỗi để sửa trước khi replay.
- **Skip có kiểm toán:** chỉ khi nghiệp vụ chấp nhận số row bị bỏ và vẫn có cách đối soát.
- **Partial success:** chỉ khi output/transaction contract mô tả rõ phần đã commit.

Việc “bắt exception rồi continue” mà không đếm hoặc lưu sai lệch có thể khiến job báo hoàn tất nhưng thiếu dữ liệu.

### 9.4. Giới hạn số lỗi và chi phí lưu trữ

Một file có hàng triệu bản ghi lỗi không nên khiến job giữ toàn bộ các exception/payload trong RAM. Lưu errors theo chunk hoặc stream tới quarantine storage có giới hạn, đồng thời đặt **ngưỡng dừng** để tránh lan truyền dữ liệu lỗi hàng loạt.

## 10. Chọn đường chuyển đổi khi nhiều phiên bản cùng tồn tại

Một hệ thống có thể có:

~~~text
Current API V2
Legacy API V1
Storage rows V1/V2
Event stream V1/V2
Projection SoA R
~~~

Cần có **bản đồ luồng dữ liệu** để biết converter nào đang được dùng:

| Nguồn | Decoder | Canonical | Encoder/đích |
|---|---|---|---|
| SQL V1 | decodeStorageV1 | CurrentEnrollment | Analytical projection |
| SQL V2 | decodeStorageV2 | CurrentEnrollment | Current API V2 |
| API V1 request | decodeApiV1 | Domain command | Canonical storage writer |
| Internal event V1 | decodeEventV1 | CurrentEvent | Index updater |
| Domain result | Không cần decode | Current response | encodeApiV1 nếu client cũ |

**Không ép mọi đối tượng vào một class CurrentEnrollment nếu chúng mang ngữ nghĩa khác nhau.** Enrollment snapshot, command cập nhật tiến độ và event hoàn thành có thể cần các loại dữ liệu riêng.

### 10.1. Canonical model không nhất thiết là entity ORM

Canonical value có thể là record immutable hoặc các primitive fields đủ cho nghiệp vụ. Nó không bắt buộc tham gia dirty checking, lazy loading hoặc lifetime của một persistence context.

Điều này đặc biệt hữu ích khi công việc là xử lý batch hay đưa vào SoA/ECS.

### 10.2. Schema version phải đến từ hợp đồng

Không suy version chỉ từ việc một field null, một object có hai thuộc tính hoặc tên thư mục chứa chữ "v2" nếu các dấu hiệu ấy không được cam kết.

Nguồn version có thể là:

- Envelope field **schemaVersion**.
- Kafka/Event header hoặc format registry ID.
- Phiên bản API trong route/header theo hợp đồng.
- Metadata của table/partition.
- Một cơ chế migration history được quản lý.

Nếu dữ liệu lịch sử không có version, cần **quy tắc phân loại đáng tin cậy** và fixture kiểm chứng; không giả định một heuristic luôn đúng.

### 10.3. Đổi tên trường không tự là đổi nghĩa

Ví dụ:

~~~text
V1 completionRatio = 0.75
V2 progressPercent = 75
~~~

Có thể cùng nghĩa nhưng khác đơn vị. Ngược lại, hai field cùng tên **status** ở V1 và V2 có thể mang semantics khác.

Converter phải ánh xạ **ngữ nghĩa**, không chỉ map tên field.

### 10.4. Không thả logic V1 vào core

Một code smell:

~~~java
if (legacyVersion) {
    // xử lý progress kiểu String ngay trong mọi kernel
} else {
    // xử lý progress basis points
}
~~~

Nếu lặp trên mọi module, core phải biết toàn bộ lịch sử schema. Đưa sự khác biệt vào decoder/encoder giúp core chạy trên một hợp đồng ổn định, trong khi adapter có thể ngừng hoạt động khi hết consumer cũ.

### 10.5. Giữ quyền giải thích dữ liệu lịch sử

Một bản ghi từng được ghi với V1 nên được đọc bằng **quy tắc V1 tương ứng**, kể cả nếu code V3 hiện nay định nghĩa default khác.

Nếu policy cố ý thay đổi cách giải thích dữ liệu cũ, cần ghi **policy revision** và backfill/reprocessing có kiểm toán; không vô tình đổi lịch sử khi deploy class mới.

## 11. Chiến lược expand–migrate–contract

Một migration an toàn thường chia thành các pha để **các phiên bản cũ và mới có thể cùng hoạt động trong một khoảng thời gian**.

~~~text
EXPAND
  Reader mới hiểu V1 + V2
  Storage/API thêm đường V2 chưa phá V1
       |
       v
MIGRATE
  Backfill, shadow compare, canary
  Chuyển dần traffic và writer
       |
       v
CONTRACT
  Xác nhận không còn phụ thuộc V1
  Loại bỏ converter/field/đường ghi V1
~~~

Tên pha không thay thế kiểm thử cụ thể; đây là khung tổ chức thay đổi.

### 11.1. Expand: làm mới reader trước

Ví dụ reader V2 có thể hiểu:

~~~text
Storage V1 -> decodeV1 -> Current
Storage V2 -> decodeV2 -> Current
~~~

Deploy reader tương thích trước khi bắt đầu tạo nhiều bản ghi V2. Trong giai đoạn này vẫn có thể dùng V1 làm nguồn sự thật.

**Không bật writer mới khi vẫn còn reader cũ không thể hiểu dữ liệu mới**, trừ khi đã bảo đảm tách đường dữ liệu/dual-write phù hợp và compatibility matrix cho phép.

### 11.2. Migrate: chuyển dữ liệu và traffic theo kiểm soát

Các hoạt động thường có:

- Backfill dữ liệu lịch sử từ V1 sang V2.
- Chạy converter V1/V2 song song ở chế độ đọc so sánh.
- Bật read path mới cho một nhóm tenant/canary.
- Giám sát lỗi chuyển đổi, mismatch và latency.
- Chuyển writer theo từng cohort sau khi đã xác minh backward/forward compatibility.

Đây không nhất thiết là một bước giao dịch nguyên tử toàn bộ hệ thống. Khi nhiều service tham gia, trạng thái migration cần được theo dõi theo dịch vụ và phiên bản.

### 11.3. Contract: bỏ đường cũ khi đã có bằng chứng

Chỉ xóa adapter V1 hoặc cột V1 khi:

1. Không còn binary/app/client được hỗ trợ cần V1.
2. Không còn dữ liệu nguồn nào cần V1 decoder trong retention window.
3. Backfill/reconciliation đã đạt tiêu chí.
4. Runbook rollback đã cập nhật; hiểu rằng rollback về V1 sau điểm này có thể không còn khả thi.
5. Monitoring cho thấy các đường V1 không còn được gọi trong khoảng quan sát có ý nghĩa.
6. Hợp đồng API, event, storage và tài liệu vận hành đã được đổi tương ứng.

**“Không thấy traffic cũ hôm nay” chưa đủ** nếu có job hàng tháng hoặc consumer chỉ chạy khi xảy ra sự kiện hiếm.

## 12. Dual-read và shadow comparison

### 12.1. Dual-read không nhất thiết trả cả hai kết quả

Trong một giai đoạn, có thể chọn:

~~~text
Request
   |
   +--> Primary read V1 --> normalize --> response cho người dùng
   |
   +--> Shadow read V2  --> normalize --> compare + metrics
                                         (không phát side effect)
~~~

Đường shadow chỉ dùng để **so sánh**, không tự thay kết quả trả. Điều này làm giảm rủi ro khi vẫn đang kiểm chứng V2.

### 12.2. Định nghĩa tương đương theo nghiệp vụ

Không so raw JSON byte-by-byte khi:

- V1 dùng tên field khác V2.
- Thứ tự map/JSON không có ý nghĩa.
- Timestamp được chuẩn hóa từ offset thành Instant.
- V2 chứa metadata mở rộng.

Nên so **canonical values** theo:

~~~text
same tenantId
same studentId
same courseId
same progress meaning
same timestamp instant
same note/presence rule
same business revision
~~~

Nếu V2 có thêm precision mà V1 không biểu diễn được, không thể yêu cầu giá trị V1 và V2 luôn bằng nhau khi cả hai cùng chứa dữ liệu mới. Cần một **quan hệ tương đương có điều kiện** hoặc tách cohort “V1-representable”.

### 12.3. Tránh mismatch giả do đọc khác thời điểm

Nếu hai reads thực hiện ở hai thời điểm khác nhau, giữa chúng có một update tiến độ, mismatch có thể đúng với phiên bản mới chứ không phải lỗi converter.

Các cách giảm sai lệch:

- So dữ liệu cùng **source revision/event sequence**.
- Đọc từ một snapshot nhất quán nếu DB hỗ trợ.
- Mang version của record trong cả hai đường.
- Ghi rõ mismatch do **version skew** khác mismatch do **conversion**.

Không sửa converter dựa trên tỷ lệ mismatch nếu chưa phân loại khác thời điểm.

### 12.4. Không cho shadow path tạo side effect

Nếu một command cũ và command mới đều ghi thanh toán, gửi email hoặc cập nhật tiến độ khi shadow compare, hệ thống có thể thực hiện nghiệp vụ hai lần.

Chỉ chạy **pure conversion/read-only computation** trong shadow path. Với side effect, dùng sandbox/dry-run hoặc cơ chế đối soát riêng có kiểm soát.

### 12.5. Sampling shadow workload

Đọc kép 100% traffic có thể tăng tải database. Có thể chọn:

- Một tỷ lệ request thấp.
- Cohort cụ thể theo tenant.
- Các case biên hoặc dữ liệu lịch sử đại diện.
- Cửa sổ tải nhẹ, miễn không làm mất giá trị so sánh.

Ghi sample rate và dữ liệu chọn mẫu khi báo mismatch, tránh diễn giải sample lệch thành tỷ lệ lỗi toàn hệ.

## 13. Dual-write: sự phức tạp của hai đích ghi

**Dual-write** nghĩa là từ một sự kiện/command logic, hệ thống duy trì cả biểu diễn cũ và mới trong giai đoạn chuyển tiếp:

~~~text
Validated domain command
           |
           +----> V1 representation
           |
           +----> V2 representation
~~~

Điều nguy hiểm là **một đích ghi thành công, đích kia thất bại**.

### 13.1. Một transaction trong cùng database

Khi cả hai biểu diễn được ghi cùng database và cơ chế transaction hỗ trợ:

~~~text
BEGIN
  UPDATE/INSERT V1
  UPDATE/INSERT V2
  ghi revision/outbox nếu cần
COMMIT
~~~

Một transaction có thể giúp hai kết quả cùng commit hoặc rollback. Nhưng:

- Thêm write amplification và tranh chấp.
- Không đảm bảo đồng bộ với hệ thống ngoài database.
- Có thể khó duy trì khi V2 không biểu diễn được ở V1.
- Cần đảm bảo cùng business version và optimistic concurrency.

### 13.2. Hai database hoặc một queue ở giữa

Một ghi vào database và một ghi vào search/index/event broker thường **không thể coi là một local transaction**.

Một phương án:

~~~text
Domain command
      |
      v
Source-of-truth DB transaction
  +-- canonical state
  +-- durable outbox event
              |
              v
      Publisher / CDC
              |
              v
       Derived V1/V2 projections
~~~

Outbox giúp tránh một lớp lỗi “ghi DB xong nhưng chưa kịp phát event” nếu được triển khai đúng. Nhưng nó không tự giải quyết mọi trường hợp retry/duplicate và không tạo exactly-once end-to-end vô điều kiện.

### 13.3. Một nguồn sự thật

Xác định trong từng pha:

~~~text
Authoritative: V1 (giai đoạn đầu)
Derived:       V2

Authoritative: Canonical V2 (sau cutover)
Derived:       V1 compatibility projection nếu cần
~~~

Không cho hai phía độc lập cập nhật cùng một trường rồi “last write wins” khi nghiệp vụ yêu cầu thứ tự/version chặt chẽ, trừ khi conflict policy đã rõ và được kiểm tra.

### 13.4. Idempotency cho projection

Nếu cùng event đến hai lần:

~~~text
Event: enrollment S-01 đã tiến tới 75%
~~~

Hệ thống dẫn xuất nên dùng record version hoặc event ID để **upsert/idempotent apply**, không tự cộng thêm 75 điểm hai lần. Với event dạng delta, cần quy tắc áp dụng **đúng một lần về mặt ngữ nghĩa**, không chỉ gọi API hai lần.

### 13.5. Thứ tự ghi

Event V2 cập nhật progress revision 12 đến trước event revision 11. Nếu consumer ghi bừa theo thứ tự nhận, trạng thái có thể bị lùi.

Cần kiểm tra:

- Version tăng theo khóa nghiệp vụ.
- Consumer bỏ/hoãn event cũ hoặc xử lý có thứ tự.
- Partition routing giữ ordering khi cần.
- Replay/backfill không ghi đè snapshot mới hơn.

**Idempotency chỉ xử lý lặp; nó không tự xử lý mọi vấn đề out-of-order.**

### 13.6. Dual-write có thể làm lộ giới hạn downgrade

Nếu V2 cho phép 75,45% mà V1 chỉ cho phép phần trăm nguyên:

- **Không thể dual-write lossless** cho record ấy.
- Có thể tạm **khóa tính năng precision mới** cho tới khi ngừng V1 consumer.
- Hoặc phát triển V1 compatibility contract cho phép rounding, nhưng phải được phê duyệt và thông báo rằng V1 nhận kết quả xấp xỉ.

Không triển khai precision mới rồi để converter âm thầm làm tròn trong đường ghi.

## 14. Backfill: chuyển dữ liệu lịch sử có thể lặp lại

**Backfill** chuyển dữ liệu đã tồn tại từ một schema/layout sang schema/layout mới.

### 14.1. Một pipeline backfill

~~~text
Legacy storage V1
        |
        v
Read bounded page/chunk
        |
        v
Decode + validate
        |
        v
Write V2 with source ID/version
        |
        v
Reconcile committed output
        |
        v
Persist durable checkpoint
        |
        +----> Next page
~~~

Một chunk có thể có vài trăm hoặc vài nghìn row tùy kích thước payload và khả năng của nguồn/sink; không có một batch size tối ưu cho mọi môi trường.

### 14.2. Keyset và khóa ổn định

Ví dụ SQL minh họa đọc theo khóa:

~~~sql
SELECT enrollment_id, tenant_id, student_id,
       course_id, progress_percent, updated_at
FROM legacy_enrollments
WHERE enrollment_id > :last_committed_id
ORDER BY enrollment_id ASC
LIMIT :page_size;
~~~

Nếu enrollment_id là định danh ổn định có index phù hợp, keyset giảm một số vấn đề của OFFSET lớn. Tuy nhiên:

- Nếu nhiều tenant có cùng enrollment_id, phải dùng khóa ghép đúng.
- Nếu row bị thay đổi/xóa trong lúc scan, kết quả không tự là snapshot nhất quán.
- Nếu insert trễ với ID nhỏ hơn checkpoint, có thể bỏ sót.
- Nếu source version thay đổi giữa backfill và live updates, cần cơ chế reconcile.

### 14.3. Checkpoint phải sau commit

Một page gồm ID 1001–2000:

~~~text
Decode success
Write V2 success
Sink commit durable
Checkpoint = 2000
~~~

Nếu checkpoint = 2000 được ghi **trước** khi sink commit, crash có thể khiến 1001–2000 bị bỏ qua khi resume.

Nếu sink commit xong nhưng checkpoint chưa ghi, retry có thể lặp lại page. Vì vậy sink phải có **idempotent upsert/dedup** phù hợp.

### 14.4. Backfill cùng với live writes

Một race thường gặp:

~~~text
T1: backfill đọc progress revision 7
T2: live writer ghi progress revision 8 vào V2
T3: backfill ghi lại revision 7, đè revision 8
~~~

Để tránh:

- Ghi kèm **source revision**.
- Dùng conditional upsert chỉ chấp nhận revision không cũ hơn.
- Hoặc backfill vào staging snapshot rồi replay changes/CDC tới watermark.
- Hoặc áp dụng transaction/snapshot phù hợp với database.

Không chỉ so **updatedAt** nếu timestamp không được bảo đảm đơn điệu và duy nhất theo khóa.

### 14.5. Dữ liệu lỗi

Backfill gặp một row không chuyển được:

~~~text
row_id = 12345
error_code = PROGRESS_INVALID
schema = V1
converter = revision 4
~~~

Không tự bỏ qua rồi đánh dấu “100% hoàn thành”. Nên có:

- Counter rejected/quarantined.
- Danh sách ID để repair/replay.
- Ngưỡng dừng khi tỷ lệ lỗi bất thường.
- Báo cáo số row attempted, succeeded, unchanged và failed.
- Tiêu chí rõ liệu có cho phép chuyển read path khi còn lỗi hay không.

### 14.6. Reconciliation

Các kiểm tra có thể bao gồm:

- So tập **composite IDs**.
- So **count theo tenant/course**.
- So progress và presence qua canonical decode.
- So timestamp instant và note/null semantics.
- So checksum được tính trên canonical representation có quy tắc sắp xếp/serialization ổn định.
- Chọn mẫu dữ liệu biên và dữ liệu lịch sử.

**Count bằng nhau không chứng minh dữ liệu giống nhau**: có thể mất một row và trùng một row khác. Checksum cũng cần hiểu giới hạn collision và cách canonicalize.

### 14.7. Không giữ toàn bộ N row trong RAM

Backfill phù hợp với bounded chunks, streaming và retry. Nếu kết quả cũng lớn, ghi theo page; đừng gom toàn bộ V2 records vào một List rồi mới commit.

Đối với dữ liệu số nóng, converter có thể đẩy trực tiếp từng chunk sang SoA; nhưng vẫn phải giữ row alignment, presence và quyền sở hữu buffer.

### 14.8. Dữ liệu xóa và tombstone

Backfill chỉ copy các row hiện có có thể làm một **projection cũ giữ dữ liệu đã bị xóa** nếu không xử lý tombstone/delete events.

Cần xác định:

- Dữ liệu xóa có lưu tombstone hay hard-delete?
- Khi replay, consumer nhận delete ở thứ tự nào?
- Cách đối soát giữa source và projection sau khi retention thay đổi?
- Có quy định lưu/xóa dữ liệu cá nhân theo pháp lý không?

Không “sửa” lỗi thiếu bằng cách tái tạo một record đã được yêu cầu xóa.

## 15. Cờ chuyển đổi và điều kiện rollback

Một rollout có thể dùng feature flag theo tenant/endpoint/cohort:

~~~text
readMode = LEGACY | SHADOW | CURRENT
writeMode = LEGACY | DUAL | CURRENT
~~~

Đây là mô hình minh họa. Các tổ hợp flag không phải đều hợp lệ; cần chính sách chuyển trạng thái.

### 15.1. Trạng thái hợp lệ

| Pha | Read | Write | Điều kiện |
|---|---|---|---|
| Trước migration | Legacy | Legacy | V1 là nguồn sự thật |
| Shadow | Legacy + compare V2 | Legacy hoặc dual có kiểm soát | V2 chỉ dùng để đối soát |
| Canary read | Current cho cohort nhỏ | Dual/compatible | V2 đã đầy đủ với cohort |
| Current primary | Current | Current | Các writer/reader được hỗ trợ đã sẵn sàng |
| Legacy retired | Current | Current | Không cần đường V1 cho rollout/retention |

Nếu current primary nhưng một số record vẫn chỉ có V1, read path phải biết **fallback/version routing** theo hợp đồng, không trả “không tồn tại” cho dữ liệu chưa backfill.

### 15.2. Rollback phải kiểm thử trước

Rollback từ canary read V2 về V1 có thể đơn giản nếu V1 vẫn cập nhật đầy đủ và mất mát thông tin bằng 0.

Nhưng nếu:

- Đã ghi V2-only precision.
- Đã xóa cột V1.
- Đã thay semantics của status.
- Đã làm mất raw historical fields.

thì rollback V1 có thể **không còn an toàn**. Cần ghi “point of no return” và phương án forward fix/recovery, không hứa “chỉ tắt flag là xong”.

### 15.3. Contract rollback dữ liệu và rollback code

Rollback binary không đồng nghĩa rollback schema/data. Một binary cũ có thể không đọc được dữ liệu do binary mới đã ghi.

Vì vậy phải có ma trận:

~~~text
Old binary reads old data?
Old binary reads new data?
New binary reads old data?
New binary reads new data?
~~~

Kiểm tra trên cấu trúc storage/event/API thực, không chỉ unit test của class converter.

### 15.4. Đừng đặt flag ở từng inner loop

Nếu hot loop kiểm tra flag hoặc gọi converter mỗi phần tử:

~~~text
for each row:
  if V1: convert
  else: readCurrent
  compute
~~~

và quyết định version thực ra ổn định cho cả batch, có thể:

~~~text
Decode batch by version
      |
      v
Uniform canonical batch
      |
      v
Pure hot kernel
~~~

Giảm branch/data representation chồng lấn trong kernel giúp dễ suy luận và có thể tốt cho locality. Nhưng nếu batch trộn nhiều version, decoder vẫn phải nhận diện từng record đúng hợp đồng; không được dùng một version cho cả batch chỉ vì nhanh.

### 15.5. Một quy trình cutover có điểm kiểm tra

~~~text
State A: legacy read/write
   |
   | decoder V1/V2 ready + tests passed
   v
State B: shadow read, compare
   |
   | mismatch below agreed threshold
   v
State C: canary current read
   |
   | latency/errors/freshness acceptable
   v
State D: wider current read
   |
   | all supported producers compatible
   v
State E: current write primary
   |
   | historical data reconciled + retention requirements met
   v
State F: retire legacy path
~~~

Mỗi mũi tên cần **bằng chứng và điều kiện quay lại**; không chỉ dựa vào số ngày đã trôi qua.

## 16. Decommission converter cũ như một phần thiết kế

Bộ chuyển đổi V1 không nên tồn tại mãi chỉ vì “an toàn hơn nếu giữ”. Mỗi converter thêm:

- Code và test cần duy trì.
- Nhánh lỗi và security surface.
- Chi phí quan sát/metrics.
- Phức tạp trong model APIs.
- Khả năng các thay đổi mới vô tình phá hỗ trợ cũ.

### 16.1. Điều kiện gỡ bỏ

Một checklist có thể gồm:

1. Hợp đồng chính thức không còn hỗ trợ V1.
2. Không còn request/client V1 theo telemetry đủ dài, kể cả job hiếm.
3. Không còn V1 event trong retention/replay window cần đọc.
4. Storage đã được backfill và reconcile đầy đủ.
5. Không còn yêu cầu khôi phục từ backup chỉ chứa V1 mà thiếu khả năng phục hồi qua con đường khác.
6. Runbook và đội vận hành đã được cập nhật.
7. Rollback về binary V1 không còn là phương án được cam kết.
8. Feature flag/metric/adapter cũ được gỡ theo kế hoạch có review.

### 16.2. Archive converter cho dữ liệu lịch sử?

Nếu pháp lý/kiểm toán yêu cầu tái tạo bản ghi V1 từ backup nhiều năm trước, có thể cần:

- Giữ decoder phiên bản V1 dưới dạng artifact kiểm soát.
- Ghi schema cùng policy revision.
- Bảo quản golden fixtures và hướng dẫn replay.
- Cô lập khỏi hot path hiện tại.

**Gỡ khỏi runtime không đồng nghĩa xóa mọi khả năng đọc lịch sử.** Cần phân biệt thời hạn hỗ trợ client với thời hạn lưu trữ và khôi phục dữ liệu.

### 16.3. Cơ chế chống tái xuất hiện V1

Sau khi V1 ngừng được hỗ trợ, có thể:

- Bỏ endpoint V1.
- Từ chối producer schema version lỗi thời ở boundary.
- Dùng hợp đồng schema registry/check CI.
- Theo dõi event/record V1 xuất hiện bất ngờ.

Không để một job cũ âm thầm ghi lại V1 sau khi backfill hoàn tất.

## 17. Bộ kiểm thử converter phải đi cùng thời gian tồn tại của nó

Converter được dùng trong nhiều bản phát hành nên **hợp đồng kiểm thử cần bền hơn một lần migration**. Một test chỉ xác nhận "75" biến thành 7.500 bps chưa đủ.

### 17.1. Golden fixtures của dữ liệu cũ

**Golden fixtures** là các ví dụ đầu vào/đầu ra được kiểm soát đại diện cho hợp đồng lịch sử:

~~~text
Fixture 1:
  V1 progressPercent = null
  Expected current = absent

Fixture 2:
  V1 progressPercent = "0"
  Expected current = present(0)

Fixture 3:
  V1 progressPercent = "75"
  Expected current = present(7500)

Fixture 4:
  V1 progressPercent = "100"
  Expected current = present(10000)

Fixture 5:
  V1 progressPercent = "101"
  Expected = conversion error
~~~

Lý tưởng, fixture được trích từ **schema/contract được xác nhận** và những biến thể dữ liệu lịch sử hợp lệ đã được kiểm tra, không phải từ suy đoán của người viết converter.

### 17.2. Bảng kiểm tra giá trị biên

| Trường hợp | Input | Kết quả kỳ vọng |
|---|---|---|
| Missing progress | null | OptionalInt.empty |
| Biết tiến độ 0 | "0" | OptionalInt.of(0) |
| Biết tiến độ 100 | "100" | OptionalInt.of(10000) |
| Chuỗi âm | "-1" | Reject |
| Vượt miền | "101" | Reject |
| Chuỗi rỗng | "" | Reject theo hợp đồng ví dụ |
| Whitespace | " 75 " | Reject theo hợp đồng ví dụ |
| Ký tự khác | "xyz" | Reject |
| ID rỗng | studentId = "" | Reject |
| Note null | null | Giữ null |
| Note rỗng | "" | Giữ "" |
| V2 precision cao | 7545 bps | Reject khi encode V1 |
| V2 timestamp nano | 1 ns không chia hết millis | Reject khi encode V1 |
| Timestamp trước epoch | Epoch millis âm | Bảo toàn nếu trong miền long |

Không dùng kết quả thành công của một vài fixture để kết luận tất cả dữ liệu production đều có định dạng đúng; dữ liệu lịch sử cần kiểm tra phân phối và lỗi thực.

### 17.3. Property-based testing

Thay vì chọn cố định vài giá trị, có thể sinh nhiều V1 records hợp lệ:

~~~text
For each valid LegacyEnrollment x:
  y = decodeV1(x)
  z = encodeV1(y)
  require semanticallyEquivalent(x, z)
~~~

Với hợp đồng chuỗi chuẩn trong ví dụ Java, có thể kiểm tra **record equality** nếu mọi trường được bảo toàn chính xác.

Chiều còn lại chỉ đúng **trên miền con có thể encode V1**:

~~~text
For each CurrentEnrollment y that V1 can represent:
  x = encodeV1(y)
  z = decodeV1(x)
  require semanticallyEquivalent(y, z)
~~~

**Không** yêu cầu tính chất trên CurrentEnrollment có 7545 bps rồi sửa test bằng rounding ẩn.

### 17.4. Metamorphic tests

Một số tính chất không cần biết mọi output cụ thể:

- Decode hai lần cùng input/version/policy cho cùng kết quả.
- Đổi **note** không được đổi progress hoặc ID.
- Mọi V1 percentage nguyên trong 0–100 chuyển thành bps chia hết cho 100.
- Decode không phát network request hoặc làm thay đổi input nếu được thiết kế thuần.
- Reorder danh sách input chỉ được reorder output tương ứng, không thay giá trị từng ID nếu conversion độc lập.
- Re-run backfill theo cùng revision không làm tăng số record hay đếm trùng.

Các tính chất phải phù hợp hợp đồng. Nếu converter có enrich từ dữ liệu ngoài, quy tắc kiểm thử phải cố định revision của dependency.

### 17.5. Differential test giữa adapter cũ và mới

Khi sửa converter V1 để tối ưu parser:

~~~text
decodeV1_old(x) = result A
decodeV1_new(x) = result B
~~~

Trên tập dữ liệu hợp lệ, yêu cầu A và B tương đương theo nghiệp vụ. Với dữ liệu invalid, có thể cần so **mã lỗi** thay vì nội dung exception từng chữ.

Nếu có thay đổi có chủ đích về policy, ghi rõ fixture nào đổi kỳ vọng và ai phê duyệt. Không thay đổi golden fixtures âm thầm chỉ để test xanh.

### 17.6. Consumer-driven contract tests

Một client API V1 có thể:

- Từ chối field mới.
- Yêu cầu tên field chính xác.
- Yêu cầu timestamp theo đơn vị nhất định.
- Xử lý null khác missing.
- Có giới hạn phần trăm nguyên.

Do đó cần kiểm thử **serialized wire payload**, không chỉ CurrentEnrollment Java equals. Một decoder trong cùng JVM có thể đúng trong khi JSON/API output sai.

### 17.7. Migration integration tests

Thử toàn luồng:

~~~text
V1 source -> converter -> V2 storage
  -> V2 reader -> current API
  -> optional V1 encoder -> V1 consumer
~~~

Đánh giá:

- Transaction/revision.
- Số row và composite key.
- Duplicate/retry.
- Null, unknown field, out-of-range.
- Dữ liệu đã bị xóa.
- Backfill đối đầu với live update.
- Reader ở phiên bản binary cũ/phiên bản mới.

Unit tests không thay được integration tests khi lỗi nằm ở serialization, DB constraints hoặc event ordering.

### 17.8. Concurrency tests

Đặc biệt quan trọng khi converter trả view/SoA:

- Reader cũ đang đọc revision R trong khi builder chuyển R+1.
- Worker A hoàn thành muộn sau worker B.
- Backfill revision 7 về sau live writer revision 8.
- Buffer bị trả pool trước khi consumer xong.
- Một cột SoA được sort riêng.

Chạy các trường hợp này trong môi trường test kiểm soát và dùng invariant/assertions, không chỉ chờ race tái hiện trong production.

### 17.9. Fuzzing và dữ liệu không tin cậy

Với dữ liệu JSON/CSV/event từ ngoài:

- Giá trị quá dài.
- Số âm/overflow.
- Unicode và encoding bất thường.
- Trường lồng nhau quá sâu.
- Null/missing khác nhau.
- Phiên bản lạ.

Một converter phải có giới hạn byte/độ sâu thích hợp để tránh memory exhaustion. Nên kiểm tra cả input validation, không chỉ tính đúng trên dữ liệu đẹp.

## 18. Khi mô hình tiếp tục tiến hóa từ V2 sang V3

Migration V1 → V2 có thể chưa kết thúc khi một yêu cầu mới xuất hiện:

~~~text
V3:
  progressBasisPoints
  status: NOT_STARTED | LEARNING | COMPLETED | PAUSED
  source: USER | IMPORT | SYSTEM
~~~

Câu hỏi không chỉ là “thêm hai field” mà là **dữ liệu V1/V2 được hiểu như thế nào khi đọc thành V3**.

### 18.1. V3 thêm field có thể thiếu ở V1

Nếu **source** không tồn tại trong V1:

- Dùng **UNKNOWN** nếu semantics cho phép.
- Suy ra từ metadata nguồn có chứng cứ.
- Để optional và yêu cầu downstream xử lý.
- Backfill từ sự kiện lịch sử đáng tin cậy.

Không tự gán **USER** cho mọi bản ghi cũ vì dễ lập trình hơn.

### 18.2. Đổi tên không nhất thiết mất dữ liệu

~~~text
V1 studentId
V2 learnerId
~~~

Nếu chỉ đổi tên và định danh/miền không đổi, conversion có thể một-một. Nhưng nếu **learnerId** là ID mới được cấp ở một identity service, cần một bảng mapping có revision và policy cho ID chưa ánh xạ.

Đừng ghi:

~~~text
learnerId = studentId
~~~

nếu hai hệ thống định nghĩa ID khác nhau.

### 18.3. Split field

V1:

~~~text
fullName = "Nguyễn Minh An"
~~~

V2:

~~~text
familyName, givenName
~~~

Không thể suy tách tên chính xác cho mọi ngôn ngữ chỉ bằng vị trí dấu cách. Đây có thể là phép chuyển **không xác định duy nhất**.

Cần hỏi:

- Có giữ raw fullName không?
- Có trường bổ sung đáng tin cậy không?
- Có cho phép trạng thái UNKNOWN/PENDING_REVIEW không?
- Có cần người dùng xác nhận không?

### 18.4. Merge field

V1 lưu **street, city, postalCode**, V2 chỉ lưu **displayAddress**. Nếu merge thành chuỗi đẹp rồi xóa các trường cấu trúc, không phải lúc nào cũng phân tách trở lại chính xác.

Nếu yêu cầu rollback và xử lý địa chỉ cấu trúc, giữ bản gốc hoặc thiết kế reversible mapping; không giả định một chuỗi hiển thị là nguồn dữ liệu đầy đủ.

### 18.5. Unknown enum

V2 reader gặp V3 status **PAUSED** chưa biết:

- Reject nếu contract là closed enum.
- Hoặc preserve unknown raw value nếu định dạng và nghiệp vụ cho phép.
- Hoặc map UNKNOWN khi consumer chấp nhận mất chi tiết theo policy.

Không tự map PAUSED thành COMPLETED hay ACTIVE nếu điều đó thay đổi nghiệp vụ.

### 18.6. Event schema evolution

Với dữ liệu sự kiện, còn phải xem **schema registry**, ID/tag fields, defaults, aliases, reader/writer versions và retention.

Ví dụ, với Protobuf cần tránh tái sử dụng field number từng mang nghĩa khác; với Avro, tính tương thích phụ thuộc reader/writer schema, defaults và aliases cụ thể. Không chỉ so tên field trong generated class rồi kết luận compatibility.

### 18.7. Giảm sự phát triển tổ hợp N×M

Nếu có N storage/wire versions và M consumers, viết converter trực tiếp giữa từng cặp có thể tạo số đường chuyển rất lớn.

Một canonical contract có thể giảm gánh nặng:

~~~text
V1 decoder --+
V2 decoder --+--> Canonical --> API V1 encoder
V3 decoder --+             --> API V2 encoder
                           --> Analytics projection
~~~

Nhưng canonical không phải luôn tốt nhất: nếu một cặp version có semantics đặc biệt hoặc cần giữ raw bytes, có thể cần adapter trực tiếp. Mục tiêu là **giảm coupling mà không che mất thông tin**.

### 18.8. Version của converter khác version dữ liệu

Một bản ghi V1 có thể được đọc bằng:

~~~text
Source schema: V1
Decoder implementation: revision 7
Policy: migration-policy-2026-12
Target canonical: V3
~~~

Các mã này khác nhau và giúp audit khi backfill/replay. Đừng gọi tất cả là một trường **version** mơ hồ.

## 19. DOP: chuyển entity/AoS sang SoA theo batch mà không rò rỉ legacy

Khi phép xử lý cần quét nhiều bản ghi số, canonical typed records có thể được chuyển sang **Structure of Arrays (SoA)**.

### 19.1. Hai ranh giới rõ ràng

~~~text
V1/V2 storage -> converters -> CurrentEnrollment[]
                                      |
                                      v
                                Batch builder
                                      |
                                      v
               keys[] | bps[] | present[] | time[]
                                      |
                                      v
                         Pure statistics kernel
~~~

Không nên để kernel kiểm tra progressPercent là String ở mỗi vòng, vì việc parse và quy tắc legacy thuộc ranh giới converter.

### 19.2. Một batch layout có hợp đồng

~~~text
capacity = B
size = 0..B

keys[]        EnrollmentKey[B]
bps[]         int[B]
present[]     boolean[B]
epochSecond[] long[B]
nanos[]       int[B]
~~~

Tại chỉ số i nằm trong [0,size), mọi cột mô tả cùng một enrollment. Bản này **không chứa note** vì kernel chỉ cần tính tiến độ và thời gian: đây là **projection có chủ đích**, không phải phép chuyển đầy đủ có thể round-trip thành CurrentEnrollment.

### 19.3. Ví dụ Java 17 tạo batch SoA từ canonical

Đây là một fragment độc lập có thể đặt sau các record trong ví dụ phần 8 (khi đó các tên CurrentEnrollment và EnrollmentKey đã tồn tại):

~~~java
public static final class ProgressBatch {
    private final EnrollmentKey[] keys;
    private final int[] bps;
    private final boolean[] present;
    private final long[] epochSeconds;
    private final int[] nanos;
    private int size;

    public ProgressBatch(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity phải dương");
        }
        keys = new EnrollmentKey[capacity];
        bps = new int[capacity];
        present = new boolean[capacity];
        epochSeconds = new long[capacity];
        nanos = new int[capacity];
    }

    public void add(CurrentEnrollment value) {
        Objects.requireNonNull(value, "value");
        if (size == keys.length) {
            throw new IllegalStateException("Batch đã đầy");
        }
        int i = size;
        keys[i] = value.id();
        present[i] = value.progressBasisPoints().isPresent();
        bps[i] = present[i]
            ? value.progressBasisPoints().getAsInt() : 0;
        epochSeconds[i] = value.updatedAt().getEpochSecond();
        nanos[i] = value.updatedAt().getNano();
        size++;
    }

    public long sumKnownProgress() {
        long total = 0L;
        for (int i = 0; i < size; i++) {
            if (present[i]) {
                total += bps[i];
            }
        }
        return total;
    }

    public int size() {
        return size;
    }
}
~~~

Phần mã dùng **Objects** và các record đã được import/định nghĩa trong ví dụ phần 8. Mục đích là minh họa mapping và validity, không phải một API batch production hoàn chỉnh. Trong thực tế cần tính thêm reset/close/lease, memory limit, quyền truy cập và cách serialize output.

### 19.4. Chỉ số i là một phần hợp đồng

Nếu sort **bps[]** độc lập nhưng không áp cùng permutation cho keys[], present[] và timestamp[], dữ liệu sai dù tất cả mảng có cùng độ dài.

Cách an toàn có thể là:

- Sắp xếp một **mảng permutation/index** và truy cập cột qua index đó.
- Hoặc hoán đổi toàn bộ field của mỗi row trong mọi cột.
- Hoặc nhóm/chia chunk theo key ngay khi nạp nếu điều đó phù hợp.

### 19.5. Presence bitmap ảnh hưởng aggregate

Với bps [0,7500,0] và present [true,true,false]:

~~~text
Known count = 2
Sum bps    = 7500
Average    = 3750 bps = 37.5%
~~~

Nếu chia cho tổng số row **3** thay vì known count **2**, bạn đã âm thầm coi missing như 0. Đây là lỗi nghiệp vụ chứ không phải tối ưu hóa.

### 19.6. Tái sử dụng batch và ownership

Một pipeline đồng bộ có thể:

~~~text
fill batch -> process synchronously -> publish result -> reset -> refill
~~~

Nếu chuyển batch sang worker bất đồng bộ:

~~~text
reader owns buffer
  -> hand-off
worker owns lease
  -> finishes
buffer returned to pool
~~~

Reader không được reset hoặc ghi đè khi worker/sink còn tham chiếu. **Read-only view lên mảng đang bị ghi không phải snapshot bất biến**.

### 19.7. Không clone toàn tập vì muốn "immutable"

Với N rất lớn, copy N records chỉ để tạo một snapshot có thể làm peak RAM tăng đáng kể. Có thể dùng bounded chunks, versioned immutability, ownership transfer hoặc copy-on-write theo yêu cầu.

Nhưng không loại bỏ bản sao cần thiết cho concurrency/snapshot chỉ vì profiler cho thấy copy tốn thời gian.

### 19.8. ECS và migration

Trong ECS, một entity có thể được đặt vào archetype/chunk mới khi component schema thay đổi:

~~~text
Legacy components -> typed canonical components
   -> build new archetype chunks
   -> verify entity IDs and generation
   -> publish completed world revision
~~~

Giữ:

- Entity identity và generation/stale-handle checks.
- Quan hệ component ownership.
- Mapping entity → archetype/chunk/offset.
- Thứ tự/pha xử lý cần thiết.
- Version và khả năng rollback nếu có yêu cầu.

Không cho hai system cùng sửa hai layout cũ/mới thiếu đồng bộ, rồi kỳ vọng converter sẽ tự giải quyết race.

### 19.9. SIMD chỉ xuất hiện sau khi conversion đúng

Sau khi progress bps nằm trong int[], kernel số có thể thuận tiện hơn cho vectorization trong một số cấu hình JVM/CPU.

Nhưng SIMD không tự bảo đảm:

- Parser legacy được tối ưu.
- Validity bitmap được xử lý đúng.
- Kết quả tính toán giữ nguyên khi reorder.
- Memory bandwidth đủ cho nhiều threads.
- Tổng thời gian pipeline giảm sau chi phí chuyển layout.

Đo riêng conversion và kernel, sau đó đo **end-to-end** trên dữ liệu thật.

## 20. Vận hành converter: telemetry, alerts và tỷ lệ đối soát

Bộ converter sống qua nhiều release cần được **quan sát được**, nhất là trong thời gian chạy đồng thời V1/V2.

### 20.1. Chỉ số quan trọng

| Metric | Câu hỏi |
|---|---|
| **decode_attempts_total** theo source version | Có bao nhiêu bản ghi/requests vẫn dùng V1? |
| **decode_errors_total** theo error code | Các trường hợp không hợp lệ đang tăng ở đâu? |
| **encode_downgrade_rejected_total** | V2 nào không thể biểu diễn V1? |
| **conversion_duration** histogram | Converter có trở thành hot path không? |
| **shadow_mismatch_total** | Bao nhiêu kết quả không tương đương? |
| **version_skew_total** | Mismatch có đến từ đọc hai revision khác nhau? |
| **backfill_processed / failed** | Tiến độ và chất lượng dữ liệu lịch sử |
| **projection_lag** | Bản V2 có chậm hơn source of truth bao lâu? |
| **replay_duplicates / stale_version_rejects** | Có retry/out-of-order không? |
| **fallback_reads_total** | Current reader vẫn phải fallback sang V1 bao nhiêu? |

### 20.2. Labels có cardinality giới hạn

Không đưa trực tiếp **studentId**, **enrollmentId** hoặc payload vào label của hệ thống time-series metrics; cardinality có thể tăng vô hạn và làm tốn RAM/storage.

Labels hợp lý hơn:

~~~text
source_schema_version = V1 | V2 | V3
target_schema_version = CURRENT
error_code = INVALID_PERCENT | MISSING_ID | LOSSY_DOWNGRADE
route = api_read | backfill | event_consumer
~~~

Nếu cần điều tra ID riêng lẻ, dùng log/audit có quyền truy cập, retention và cơ chế bảo vệ dữ liệu nhạy cảm.

### 20.3. Alert theo tín hiệu thực

Một số cảnh báo đáng xây:

- Lỗi decode tăng đột ngột sau deploy.
- Không thể downgrade V2 khi vẫn còn consumer V1.
- Backfill không tiến triển trong thời gian dự kiến.
- Shadow mismatch vượt giới hạn đã phê duyệt.
- Projection lag vượt freshness SLA.
- Fallback V1 vẫn tăng trong khi chuẩn bị contract.

**Không bịa ngưỡng 0,1% hay 5 phút làm chuẩn cho mọi hệ thống.** Ngưỡng phải dựa trên rủi ro, throughput, SLA và dữ liệu lịch sử.

### 20.4. Tách tỷ lệ và số tuyệt đối

Nếu hôm nay có 3 mismatch trong 10 request shadow thì tỷ lệ 30%, nhưng mẫu quá nhỏ. Nếu có 100 mismatch trong một triệu request thì tỷ lệ nhỏ nhưng vẫn là 100 bản ghi cần phân tích.

Nên báo cả **số tuyệt đối, mẫu số, khoảng thời gian và phương pháp lấy mẫu**, không chỉ một tỷ lệ.

### 20.5. Quan sát chi phí conversion

Khi converter trở thành hot path, đo:

- Rows/s, bytes/s.
- CPU time và allocated bytes/row.
- Số lần parse/format.
- Peak memory và GC.
- Độ trễ đọc dữ liệu nguồn.
- Latency end-to-end.

Không kết luận “regex converter chậm” chỉ vì tên method xuất hiện trong flame graph; xác định self/inclusive time và phần wall-clock do conversion thực sự chi phối.

### 20.6. Telemetry cho decommission

Để biết khi nào có thể bỏ V1:

~~~text
V1 decoder call count
V1 API request count
V1 event consumer count
V1 backfill remaining
V1 data retention/backup requirements
~~~

Không chỉ dựa trên metric ở một instance, vì một job hiếm hoặc một service không instrument có thể vẫn sử dụng V1.

## 21. Tổ chức mã nguồn để converter không trở thành phụ thuộc xuyên hệ thống

Converter cần được duy trì ở một nơi có chủ sở hữu rõ và hạn chế tạo vòng phụ thuộc.

### 21.1. Một cách chia module

~~~text
domain-core/
  EnrollmentKey
  CurrentEnrollment
  BusinessRules

adapters-legacy-v1/
  LegacyEnrollmentV1
  LegacyV1Decoder
  LegacyV1Encoder
  LegacyV1Fixtures

adapters-storage-v2/
  StorageV2Row
  StorageV2Decoder
  StorageV2Encoder

compute-layout/
  ProgressBatch
  ProgressStatisticsKernel

application/
  ReadRouter
  MigrationCoordinator
  BackfillJob
  ShadowComparer
~~~

Đây là **sơ đồ cấu trúc minh họa**, không phải yêu cầu tạo các file/module trên đĩa trong bài thực hành này.

Quan hệ phụ thuộc đáng ưu tiên:

~~~text
legacy-v1-adapter ----> domain-core <---- storage-v2-adapter
                               ^
                               |
                         compute-layout
                               ^
                               |
                         application
~~~

Tùy ngôn ngữ và kiến trúc, hướng phụ thuộc có thể tổ chức khác nhưng mục tiêu là **domain core không phải import schema DTO cũ để tính toán hàng ngày**.

### 21.2. Converter không nên chứa repository ẩn

Một helper:

~~~text
convertV1ToCurrent(value)
  -> gọi database
  -> lấy timezone mới nhất
  -> sửa tiến độ
  -> gửi event
~~~

khó replay, benchmark và kiểm thử. Nên tách:

~~~text
read enrichment context at revision R
         |
         v
convert(value, context R)
         |
         v
persist/publish by application service
~~~

Như vậy có thể kiểm tra converter với input/context bất biến và biết lỗi đến từ chuyển đổi hay từ I/O.

### 21.3. Đặt tên theo source/target version

Tên **Mapper**, **DataConverter** hoặc **convert()** không cung cấp đủ thông tin khi có nhiều phiên bản.

Tên rõ hơn:

~~~text
LegacyEnrollmentV1Decoder
CurrentToLegacyV1Encoder
StorageV2ToCanonicalAdapter
ProgressBatchBuilder
~~~

Không nhất thiết tạo một class cho mỗi method trong dự án nhỏ, nhưng tên API cần tránh nhầm mục đích và chiều chuyển.

### 21.4. Chống vòng phụ thuộc

Nếu:

~~~text
domain-core -> legacy-adapter -> domain-core
~~~

thì một sửa đổi legacy có thể làm core phải thay đổi. Dùng interface/port ở ranh giới ứng dụng hoặc tách record canonical nếu cần.

### 21.5. Một nơi diễn giải schema lịch sử

Nếu ba service đều tự parse **progressPercent V1** bằng ba regex khác nhau, một trường hợp biên có thể được chấp nhận ở dịch vụ A nhưng từ chối ở B.

Cần xác định:

- Một thư viện converter được version hóa và phân phối có kiểm soát, hoặc
- Một protocol/schema test suite dùng chung, hoặc
- Một service adapter thực sự có ownership, nếu network boundary phù hợp.

Không bắt buộc mọi service phụ thuộc chung một binary, nhưng **ngữ nghĩa phải được kiểm tra tương thích**.

### 21.6. Không đưa converter legacy vào domain invariants

Core nên yêu cầu:

~~~text
CurrentEnrollment:
  stable key
  progress presence + basis points
  Instant timestamp
~~~

thay vì:

~~~text
if input came from V1:
    parse String and treat whitespace specially
~~~

Khi ngừng hỗ trợ V1, logic core vẫn giữ nguyên. Đây là lợi ích tổ chức quan trọng, ngay cả khi tốc độ không thay đổi.

## 22. Hiệu năng của conversion: đo cả chi phí và số lần sử dụng

Converter không miễn phí. Nó có thể parse, copy, validate, cấp phát và thay đổi layout.

### 22.1. Mô hình tổng chi phí

Với N row:

\[
T_{\mathrm{total}}
=T_{\mathrm{read}}+T_{\mathrm{convert}}
+T_{\mathrm{compute}}+T_{\mathrm{write}}+T_{\mathrm{overhead}}.
\]

Đây là mô hình cộng đơn giản cho một pipeline tuần tự. Nếu stages chạy chồng lấp trên nhiều threads, total wall time còn phụ thuộc queue/critical path, không nhất thiết bằng tổng thời gian từng stage.

### 22.2. Chỉ đo converter sẽ bỏ lỡ nút thắt chính

Nếu **T_convert** chiếm 3% thời gian, tăng tốc converter 2 lần chỉ tiết kiệm một phần nhỏ toàn job. Nếu conversion chiếm 60% CPU nhưng wall time lại chờ DB, cần xem cả hai mẫu số.

Không gộp **CPU sample percentage** với **wall-clock share** khi dùng công thức Amdahl.

### 22.3. Microbenchmark Java với JMH

Khi profile cho thấy decode/encode là hot path, dùng JMH để đo một phép chuyển:

~~~text
@Setup(Level.Trial): tạo input V1 hợp lệ, phân phối đại diện
@Benchmark: decode một input hoặc một batch có đơn vị rõ
@Warmup: làm nóng JVM
@Measurement: thu nhiều lượt đo
@Fork: chạy trên nhiều JVM độc lập
~~~

Cần bảo đảm:

- Kết quả được dùng/tiêu thụ để tránh loại bỏ phép tính.
- Input không chỉ là một hằng số có thể bị tối ưu quá mức.
- Batch/operation được định nghĩa rõ.
- Số lượng row cùng kiểu dữ liệu tương đương giữa phương án.
- Benchmark tách **pure conversion** khỏi database/network khi mục tiêu là CPU kernel.

### 22.4. Chi phí cấp phát

Một CurrentEnrollment immutable cho mỗi row vẫn là object; nhiều record có thể tăng allocation rate. Một batch SoA có thể giảm object per-row trong hot loop nhưng phải:

- Lưu validity.
- Giữ row mapping.
- Quản lý buffer lifecycle.
- Có thể mất field lạnh nếu projection chỉ giữ một phần.

**Đo B/row, GC, peak heap, RSS và end-to-end**, không chỉ thời gian hàm convert.

### 22.5. Khi converter hoạt động nhiều lần

Một anti-pattern:

~~~text
V1 -> Current -> V1 -> Current -> SoA -> Current -> V1
~~~

Nếu các đường chuyển ấy xảy ra trong một request, có thể có parse/format/copy dư thừa.

Có thể cải thiện bằng cách giữ **canonical representation** qua các stage nội bộ, chỉ encode tại boundary cần thiết. Nhưng không loại bỏ một conversion vốn tạo ra snapshot/ownership khác mà consumer phụ thuộc.

### 22.6. Lazy view so với materialized snapshot

**Lazy adapter/view** có thể tránh copy ngay, nhưng thường giữ tham chiếu tới backing data và có nguy cơ:

- Nguồn bị sửa giữa hai lần đọc.
- Lifetime của buffer kết thúc sớm.
- Chi phí parse xảy ra lặp lại khi truy cập.
- Reader vô tình phụ thuộc schema V1.

**Materialized snapshot** tốn allocation/copy nhưng có lifetime và semantics rõ hơn. Chọn theo data size, số lần đọc và yêu cầu đồng thời; không mặc định view luôn tốt hơn.

### 22.7. Benchmark mixed-version dataset

Nếu production có 30% V1 và 70% V2, benchmark chỉ V2 không thể mô tả chi phí thực:

- Version routing.
- Parse V1.
- Cache/reuse.
- Branch distribution.
- Số record lỗi.

Hãy thử nhiều phân phối phiên bản và kích thước batch. Sau khi hết V1, chi phí adapter trong production có thể tự giảm; đừng tối ưu một đường sắp nghỉ nếu chi phí bảo trì lớn hơn lợi ích.

## 23. Sự cố phổ biến và hướng chẩn đoán

### 23.1. Bản ghi có progress 0 bị coi là chưa có

**Triệu chứng:** số enrollment có tiến độ thấp giảm sau backfill.

**Nguyên nhân có thể:** converter dùng điều kiện **value == 0 → missing**.

**Cách kiểm tra:** fixture **"0"** và **null**, đối soát known count, audit decode policy. Không sửa bằng việc gán default 0 cho mọi null.

### 23.2. V1 client thấy 75% sau khi V2 lưu 75,45%

**Triệu chứng:** báo cáo hai phiên bản khác nhau.

**Nguyên nhân:** encoder V2 → V1 làm tròn hoặc chia nguyên thiếu thông báo.

**Cách kiểm tra:** downgrade capability, compatibility policy, test bps không chia hết cho 100. Đừng gọi đây là lossless.

### 23.3. Một số tenant mất dữ liệu khi chuyển read path

**Triệu chứng:** Current read trả not-found cho enrollment còn trong V1.

**Nguyên nhân:** backfill chưa đủ, routing version sai hoặc copy thiếu composite tenant key.

**Cách kiểm tra:** fallback count, row count theo tenant, key alignment, checkpoint và replication lag.

### 23.4. Mẫu shadow không trùng dù converter đúng

**Triệu chứng:** mismatch tăng sau giờ cao điểm.

**Nguyên nhân:** V1/V2 được đọc tại những business revisions khác nhau.

**Cách kiểm tra:** so source sequence/version và timestamp semantics; chỉ so cùng snapshot/revision nếu có thể.

### 23.5. Replay làm số liệu gấp đôi

**Triệu chứng:** aggregate V2 tăng khi retry một page/event.

**Nguyên nhân:** consumer cộng delta lặp nhưng không dedup/idempotent.

**Cách kiểm tra:** event ID, checkpoint sau sink commit, revision, sink transaction và logic rebuild.

### 23.6. Backfill đè cập nhật mới

**Triệu chứng:** progress revision 8 trở lại revision 7.

**Nguyên nhân:** backfill ghi source snapshot cũ sau live writer.

**Cách kiểm tra:** conditional upsert theo revision và conflict policy.

### 23.7. Memory spike sau khi thêm converter

**Triệu chứng:** heap/GC tăng tỷ lệ với số row.

**Nguyên nhân:** converter giữ tất cả CurrentEnrollment trong List, tạo object trung gian hoặc dual-read cache không giới hạn.

**Cách kiểm tra:** allocation/heap profile, batch size/bytes, queue length, retention và object graph.

### 23.8. Dữ liệu SoA sai ngẫu nhiên khi tăng threads

**Triệu chứng:** row IDs và progress không còn khớp sau khi chuyển layout.

**Nguyên nhân:** hai worker cùng sửa cột, sort một mảng riêng hoặc buffer bị trả pool quá sớm.

**Cách kiểm tra:** row alignment assertions, ownership protocol, immutable publication, concurrency tests.

### 23.9. Chỉ mất dữ liệu ở thời điểm đổi múi giờ

**Triệu chứng:** updatedAt có hai cách diễn giải hoặc timestamp không tồn tại.

**Nguyên nhân:** legacy local time thiếu zone/offset; converter tự giả định UTC.

**Cách kiểm tra:** lịch sử định nghĩa timezone, DST gap/overlap và fixture vùng thời gian.

### 23.10. Rollback binary chạy nhưng đọc sai dữ liệu

**Triệu chứng:** code cũ không parse được giá trị do code mới vừa ghi.

**Nguyên nhân:** binary rollback không đi kèm dữ liệu tương thích, V2-only features đã được bật.

**Cách kiểm tra:** compatibility matrix và điểm không thể rollback; nếu đã qua điểm ấy, dùng forward fix/recovery thay vì ép chạy binary cũ.

### 23.11. Không thể gỡ V1 dù code chính đã dùng V2

**Triệu chứng:** V1 decoder call count vẫn có.

**Nguyên nhân:** cron job hiếm, consumer event lịch sử, backup restore hoặc endpoint không được instrument.

**Cách kiểm tra:** inventory producers/consumers, retention, telemetry theo route và hợp đồng hỗ trợ.

### 23.12. Converter trả kết quả đúng một lần nhưng sai khi replay

**Triệu chứng:** chạy lại trên dữ liệu cũ cho kết quả khác.

**Nguyên nhân:** converter phụ thuộc clock hiện tại, timezone hệ thống, cấu hình default mới hoặc dữ liệu mapping đã đổi.

**Cách kiểm tra:** dependencies và policy revision; giữ converter thuần khi có thể, version hóa mọi ngữ cảnh ngoài cần thiết.

## 24. Checklist triển khai và duy trì

1. Xác định rõ **mô hình cũ, mô hình mới và phạm vi migration**.
2. Ghi từng source version và consumer được hỗ trợ.
3. Xác định một **nguồn sự thật** cho mỗi giai đoạn.
4. Xác định ID/composite keys ổn định, không mất số 0 đầu.
5. Phân biệt **missing, null, empty, 0, unknown**.
6. Ghi đơn vị, miền số và precision của mọi trường số.
7. Ghi timezone, epoch unit và mức chính xác timestamp.
8. Đánh dấu phép chuyển nào **lossless**, **lossy** hoặc không thể.
9. Thiết kế decoder/encoder tại ranh giới, tránh rò legacy vào core.
10. Cô lập I/O/enrichment khỏi pure conversion khi có thể.
11. Dùng typed errors, không bỏ row sai âm thầm.
12. Tạo golden fixtures từ hợp đồng lịch sử đáng tin cậy.
13. Kiểm tra round-trip trong đúng miền có thể chuyển ngược.
14. Kiểm tra contract serialization/wire ngoài unit tests.
15. Kiểm tra consumer cũ với dữ liệu mà writer mới có thể tạo.
16. Thiết kế dual-read/shadow không có side effect.
17. So sánh cùng snapshot/revision để giảm mismatch giả.
18. Dual-write có chính sách transaction/outbox và idempotency.
19. Chống backfill cũ đè live data mới bằng revision.
20. Checkpoint chỉ sau kết quả sink đã commit.
21. Reconcile IDs, count, value và presence, không chỉ count.
22. Xử lý delete/tombstone và retention có kiểm soát.
23. Giới hạn batch/queue/byte và giữ quyền sở hữu buffer.
24. Khi chuyển sang SoA, mọi cột phải cùng row alignment.
25. Có đường rollback **thật sự tương thích với dữ liệu**.
26. Bật canary theo cohort và có điều kiện chuyển pha.
27. Giám sát decode error, downgrade rejects và mismatch.
28. Giám sát freshness/lag, fallback và V1 consumer usage.
29. Không đưa ID cá nhân vào metric labels cardinality cao.
30. Profile conversion và đo toàn pipeline trước/sau tối ưu.
31. Có chủ sở hữu, review và version policy cho converter.
32. Ghi điều kiện decommission cùng retention/backup/replay.
33. Gỡ đường V1 khỏi hot path khi hợp đồng cho phép.
34. Giữ khả năng giải mã lịch sử khi có yêu cầu kiểm toán.

**Checklist là công cụ quyết định, không thay thế chấp nhận rủi ro của hệ thống cụ thể.** Một ứng dụng nhỏ có thể cần ít tầng hơn, nhưng không nên bỏ các bất biến dữ liệu chỉ để rút ngắn quy trình.

## 25. Bài tập vận dụng

### Bài 1. Xác định ranh giới converter

Một ứng dụng dùng ORM entity Enrollment, nhưng worker phân tích chỉ cần courseId và progress. Bạn muốn chuyển hot loop sang SoA.

**Câu hỏi:** Converter cần đặt ở đâu để core không phụ thuộc entity ORM?

**Gợi ý:** Tạo adapter từ persistence/DTO sang canonical typed value, rồi builder đưa canonical thành SoA. Kernel chỉ nhận batch đã chuẩn hóa.

### Bài 2. Missing khác zero

V1 cho phép:

~~~text
progressPercent = null
progressPercent = "0"
~~~

**Câu hỏi:** Có thể dùng int progress = 0 cho cả hai không?

**Đáp án:** Không. Cần presence flag/OptionalInt để giữ trạng thái chưa có và giá trị 0 thật.

### Bài 3. Chuyển phần trăm nguyên

V1 percent = "37".

**Câu hỏi:** V2 basis points bằng bao nhiêu?

**Đáp án:** 3700 bps nếu hợp đồng V1 dùng phần trăm nguyên và V2 dùng 100 bps cho mỗi 1%.

### Bài 4. Chuyển ngược mất thông tin

V2 progress = 7545 bps.

**Câu hỏi:** Có thể encode lossless về V1 phần trăm nguyên không?

**Đáp án:** Không. 7545 không chia hết cho 100; cần reject hoặc policy rounding được cho phép và đánh dấu phép chuyển mất thông tin.

### Bài 5. Round-trip theo ngữ nghĩa

V1 lưu chuỗi "075", parser biến thành 75 rồi encoder trả "75".

**Câu hỏi:** Round-trip byte-by-byte có đúng không? Round-trip theo ngữ nghĩa có thể đúng không?

**Gợi ý:** Byte khác nhau; nghĩa phần trăm có thể giống nhau nếu hợp đồng công nhận "075" là hợp lệ. Phải định nghĩa điều kiện tương đương trước khi test.

### Bài 6. Chuỗi ID có số 0 đầu

Học viên có ID "00042" nhưng converter gọi Integer.parseInt rồi String.valueOf.

**Câu hỏi:** Rủi ro?

**Đáp án:** ID biến thành "42", có thể thành định danh khác. Opaque ID nên được giữ nguyên theo hợp đồng.

### Bài 7. Composite tenant key

Hai tenant cùng có studentId = "S-01". Converter tạo key chỉ theo studentId.

**Câu hỏi:** Sai lầm nào có thể xảy ra?

**Gợi ý:** Mất phân biệt tenant, ghi đè dữ liệu, trả sai người dùng. Key phải bao gồm miền định danh đầy đủ, đồng thời vẫn kiểm tra authorization.

### Bài 8. Local timestamp mơ hồ

Legacy timestamp là "2026-11-01 01:30:00" không có zone. Nguồn từng hoạt động ở khu vực có DST.

**Câu hỏi:** Có nên mặc định chuyển thành Instant theo UTC không?

**Gợi ý:** Không. Cần biết timezone/offset và policy cho DST overlap/gap; có thể quarantine dữ liệu không xác định duy nhất.

### Bài 9. Timestamp quá chính xác

V2 Instant có nano giây không chia hết cho 1.000.000, V1 dùng epoch milliseconds.

**Câu hỏi:** Encoder lossless có thể làm gì?

**Đáp án:** Từ chối hoặc dùng một định dạng V1 khác thật sự chứa đủ precision; không âm thầm cắt phần nano.

### Bài 10. OptionalInt và SoA

V2 có ba giá trị **present(0)**, **present(7500)** và **absent**.

**Câu hỏi:** Mảng bps và present có thể là gì?

**Đáp án:** bps = [0,7500,0], present = [true,true,false]. Phần tử thứ ba không được tính là progress 0 đã biết.

### Bài 11. Tính trung bình đúng

Với dữ liệu bài 10, tính progress trung bình chỉ trên các giá trị đã biết.

**Đáp án:** (0+7500)/2 = 3750 bps = 37,5%. Không chia cho 3.

### Bài 12. Unit test chưa đủ

Unit test chuyển V1 "75" thành CurrentEnrollment đúng, nhưng JSON API V1 dùng field sai tên.

**Câu hỏi:** Cần thêm dạng test nào?

**Gợi ý:** Consumer-driven contract/integration tests trên serialized payload thực, không chỉ object equality.

### Bài 13. Một phiên bản bị thiếu

Event V1 không có schemaVersion, V2 có. Reader dùng “nếu field status không có thì chắc là V1”.

**Câu hỏi:** Có an toàn không?

**Gợi ý:** Chỉ khi đó là quy tắc phân loại đã được chứng minh từ hợp đồng/dữ liệu lịch sử. Thiếu một field có thể do corruption hoặc field optional; phải xác minh.

### Bài 14. Unknown enum

V3 có status PAUSED, V1 chỉ có ACTIVE/COMPLETED.

**Câu hỏi:** Có được map PAUSED thành COMPLETED để tránh lỗi?

**Đáp án:** Không nếu nghiệp vụ chưa cho phép. Có thể dùng UNKNOWN/không thể downgrade, giữ raw value hoặc thay hợp đồng consumer.

### Bài 15. Tách tên người

V1 chỉ lưu fullName, V2 yêu cầu givenName và familyName.

**Câu hỏi:** Có converter hai chiều luôn chính xác chỉ bằng split dấu cách không?

**Gợi ý:** Không. Nhiều tên có cấu trúc khác nhau; cần thông tin bổ sung, policy hoặc giữ trường raw.

### Bài 16. Shallow copy

LegacyEnrollment có tags: List<TagMutable>. Converter dùng List.copyOf(tags).

**Câu hỏi:** Đã tạo immutable snapshot sâu chưa?

**Đáp án:** Chưa. Container không sửa qua API được nhưng TagMutable vẫn có thể bị sửa từ nơi khác.

### Bài 17. Shadow read và side effect

Bạn muốn so logic V1/V2 bằng cách gọi cả hai command cập nhật điểm.

**Câu hỏi:** Nguy cơ và cách thay?

**Gợi ý:** Ghi hai lần hoặc phát event hai lần. Chỉ shadow pure computation/read hoặc dùng dry-run/sandbox có kiểm soát.

### Bài 18. Mismatch giả

Read V1 tại revision 9, V2 tại revision 10, tiến độ khác nhau.

**Câu hỏi:** Có chắc converter sai không?

**Đáp án:** Không. Phải so cùng revision/snapshot hoặc phân loại version skew.

### Bài 19. Dual-write một đích thất bại

Ghi V1 thành công nhưng ghi V2 sang database khác lỗi.

**Câu hỏi:** Có thể coi toàn bộ giao dịch đã đồng bộ không?

**Đáp án:** Không. Cần giao thức/outbox/repair, idempotency và trạng thái lỗi rõ.

### Bài 20. Event duplicate

Consumer nhận hai lần cùng event “thêm 10 bps” và cộng cả hai.

**Câu hỏi:** Lỗi gì và cơ chế cần?

**Gợi ý:** Double apply. Cần dedup/event ID hoặc idempotent state transition có version; giải quyết thêm ordering khi cần.

### Bài 21. Event out-of-order

Revision 12 được xử lý trước revision 11 và consumer không kiểm tra revision.

**Câu hỏi:** Trạng thái V2 có thể sai thế nào?

**Gợi ý:** Bản cũ ghi đè bản mới. Conditional write/sequence handling phải ngăn downgrade không chủ ý.

### Bài 22. Checkpoint trước commit

Job ghi checkpoint 2000 rồi sink V2 crash trước khi commit page 1001–2000.

**Câu hỏi:** Lỗi khôi phục?

**Đáp án:** Resume từ >2000 làm mất các row chưa ghi. Chỉ checkpoint sau commit durable.

### Bài 23. Sink commit trước checkpoint

Sink commit page nhưng process crash trước khi cập nhật checkpoint.

**Câu hỏi:** Làm sao retry an toàn?

**Gợi ý:** Idempotent upsert/dedup theo stable key/version để replay không nhân đôi dữ liệu.

### Bài 24. Backfill race

Backfill đọc revision 7, live update ghi revision 8, rồi backfill ghi 7 vào V2.

**Câu hỏi:** Cách ngăn?

**Gợi ý:** Conditional upsert theo revision, staging + CDC hoặc một giao thức snapshot/replay phù hợp.

### Bài 25. Tombstone

Một enrollment bị xóa trong V1 trong khi V2 projection còn bản ghi.

**Câu hỏi:** Vì sao chỉ backfill các row hiện có là chưa đủ?

**Gợi ý:** Delete/tombstone phải được truyền tới projection theo thứ tự và retention đúng; không tái tạo dữ liệu đã xóa.

### Bài 26. Chỉ so count

V1 có IDs A, B, C; V2 có A, B, B.

**Câu hỏi:** Hai hệ có cùng count không, và có tương đương không?

**Đáp án:** Cùng ba row nếu chỉ đếm số phần tử, nhưng V2 mất C và trùng B; phải đối soát composite keys và giá trị.

### Bài 27. Rollback không còn lossless

Hệ thống đã cho phép 75,45% và đã ngừng ghi V1.

**Câu hỏi:** Có thể rollback sang old binary chỉ bằng tắt flag không?

**Gợi ý:** Không chắc; old binary không thể đọc/ghi chính xác V2-only values. Cần đánh giá point of no return và forward recovery.

### Bài 28. Xóa converter quá sớm

Không thấy V1 requests trong một tuần, nhưng một monthly job chỉ chạy ngày cuối tháng.

**Câu hỏi:** Có đủ bằng chứng gỡ V1 reader chưa?

**Đáp án:** Chưa. Inventory consumers, chu kỳ job, event retention và backup/restore phải được xét.

### Bài 29. Telemetry có cardinality cao

Metric label chứa mọi studentId để đếm lỗi convert.

**Câu hỏi:** Rủi ro và cách thay?

**Gợi ý:** Cardinality và chi phí storage lớn, có thể rò rỉ dữ liệu. Dùng label version/error code/route; ID chi tiết trong audit an toàn.

### Bài 30. Benchmark conversion

Một nhóm so chi phí V1→SoA với V2→SoA nhưng chỉ đo vòng quét trên mảng sau khi đã chuẩn bị.

**Câu hỏi:** Kết luận nào chưa được chứng minh?

**Gợi ý:** Không đo parse/convert/allocate. Cần đo riêng conversion và end-to-end bên cạnh kernel-only.

### Bài 31. Batch bị lệch cột

Trong SoA, worker sort bps[] nhưng không sort keys[] và present[].

**Câu hỏi:** Bất biến nào bị phá?

**Đáp án:** Ở vị trí i, các cột không còn mô tả cùng row logic. Dùng permutation nhất quán hoặc index sắp xếp riêng.

### Bài 32. Use-after-return

Builder trả batch vào pool ngay sau khi enqueue, trong khi worker chưa xong.

**Câu hỏi:** Nguy cơ?

**Gợi ý:** Buffer có thể bị ghi đè khi còn reader; cần chuyển quyền sở hữu/lease hoặc copy đúng thời điểm.

### Bài 33. Version trong log

Một job báo “version=3” nhưng không rõ đó là source schema hay converter revision.

**Câu hỏi:** Nên ghi thế nào?

**Gợi ý:** Ghi source schema, target canonical, converter implementation revision, policy revision và job/source checkpoint riêng.

### Bài 34. Migration theo cohort

Bạn muốn chuyển 5% tenant sang reader V2 trước khi bật toàn bộ.

**Câu hỏi:** Cần những tín hiệu và điều kiện rollback nào?

**Gợi ý:** Decode errors, mismatch theo cùng revision, p95 latency, missing rows/fallback, projection lag, business correctness và khả năng dữ liệu vẫn đọc được bởi V1.

### Bài 35. Kết quả conversion khác sau deploy

Cùng V1 input, kết quả V2 khác khi triển khai vào một máy ở timezone mới.

**Câu hỏi:** Nguyên nhân đáng nghi và sửa ở đâu?

**Gợi ý:** Converter ngầm dùng default timezone. Cần ZoneId/policy version tường minh và kiểm thử DST/epoch.

### Bài 36. Property test có điều kiện

Một property test sinh mọi CurrentEnrollment hợp lệ rồi yêu cầu:

~~~text
decodeV1(encodeV1(current)) == current
~~~

**Câu hỏi:** Có đúng với mọi current không?

**Đáp án:** Không nếu current có progress không chia hết cho 100 hoặc Instant precision vượt milliseconds. Giới hạn generator vào miền V1 có thể biểu diễn hoặc kiểm tra encoder từ chối đúng.

## 26. Bài thực hành tổng hợp: vận hành migration trong sáu giai đoạn

### 26.1. Bài toán

Bạn tham gia đội phát triển nền tảng học tập. Có:

~~~text
Legacy Enrollment V1:
  tenantId, studentId, courseId
  progressPercent: String?
  updatedEpochMillis: long

New Enrollment V2:
  key: (tenantId, studentId, courseId)
  progressBasisPoints: optional int
  updatedAt: Instant

Source database: 50 triệu rows
Consumers:
  API V1, API V2, dashboard batch, event consumer V1
~~~

Các giá trị là **đầu bài giả định**, không phải số liệu một hệ thống cụ thể. Mục tiêu: chuyển dần sang V2 trong khi người dùng vẫn có thể đọc/ghi, job phải chịu lỗi và có khả năng rollback theo phạm vi được phép.

### 26.2. Giai đoạn A — Viết hợp đồng

Tạo một tài liệu ngắn trả lời:

- Dữ liệu nào là nguồn sự thật?
- ID có duy nhất theo tenant hay toàn hệ thống?
- progress null/zero được hiểu thế nào?
- V1 string nào hợp lệ?
- V2 có precision mới không?
- Timestamp là epoch milliseconds hay local time?
- Phải giữ consumer V1 bao lâu?
- Sau mốc nào rollback về V1 không còn khả thi?

Đầu ra mong đợi: **schema + invariants + compatibility matrix**.

### 26.3. Giai đoạn B — Viết converter và test

Triển khai:

~~~text
decodeV1 -> Current
decodeV2 -> Current
encodeV1 -> Result / rejection
encodeV2 -> V2 payload
~~~

Phải có test cho:

- 0, 100, null, invalid/out-of-range.
- ID có số 0 đầu và composite tenant key.
- Round-trip V1 trong miền biểu diễn.
- V2 7545 bps bị encoder V1 từ chối.
- Instant có nanos không chia hết milliseconds.
- note rỗng và null nếu field được duy trì.

Mã Java 17 ở phần 8 cung cấp một khung để bắt đầu, nhưng production phải kiểm thử đúng schema và wire format của dự án.

### 26.4. Giai đoạn C — Expand và shadow read

Tạo reader mới hiểu cả V1/V2. Chạy shadow comparison trên một tỷ lệ traffic:

~~~text
Primary V1 read --> normalize -> response
Shadow V2 read  --> normalize -> comparison
~~~

Quy định:

- So cùng revision/snapshot khi có thể.
- Không phát side effect từ shadow.
- Phân loại data mismatch và version skew.
- Báo numerator/denominator của tỷ lệ mismatch.
- Có cờ tắt shadow nhanh khi tăng tải.

### 26.5. Giai đoạn D — Backfill và live synchronization

Thiết kế:

- Bounded keyset pages.
- Stable source key và snapshot/cutoff.
- Converter revision cố định cho job.
- Conditional upsert không cho backfill cũ đè live revision mới.
- Durable checkpoint sau sink commit.
- Idempotent replay.
- Quarantine record lỗi.
- Tombstones/delete handling.

Đối soát theo tenant, composite ID, progress known count, value, timestamp và checksum canonical có quy tắc ổn định.

### 26.6. Giai đoạn E — Canary và chuyển writer

Chọn cohort nhỏ:

- Chuyển read path sang V2.
- Theo dõi latency, errors, fallback reads và freshness.
- Chỉ bật writer V2 khi các reader còn được hỗ trợ tương thích.
- Nếu cần dual-write, định nghĩa chính xác policy khi V2 không thể encode V1.
- Thực hành rollback trước khi đi qua điểm không thể quay lại.

Ghi tiêu chí dừng rollout và người có quyền quyết định.

### 26.7. Giai đoạn F — Contract và dọn đường cũ

Trước khi gỡ V1:

1. Kiểm tra không còn consumer/request/event V1 trong phạm vi hợp đồng.
2. Hoàn tất backfill và reconcile.
3. Đảm bảo retention/restore/backup được giải quyết.
4. Cập nhật runbook, schema docs và test fixtures.
5. Gỡ flag và V1 hot-path adapter theo kế hoạch.
6. Nếu vẫn cần audit lịch sử, giữ decoder dưới dạng artifact được quản lý riêng.

### 26.8. Tiêu chí hoàn thành bài thực hành

| Tiêu chí | Bằng chứng cần nộp |
|---|---|
| **Hợp đồng** | Có mô tả source, target, null, units, IDs, timestamps |
| **Tính đúng** | Golden/property/contract tests vượt qua |
| **Không mất thông tin âm thầm** | Các case lossy bị reject hoặc có policy công khai |
| **Đồng bộ** | Dual-write/CDC/backfill có revision và idempotency |
| **Phục hồi** | Có checkpoint, retry, rollback/recovery test |
| **Đối soát** | So IDs/count/values và phân loại mismatch |
| **Vận hành** | Metrics, alerts, job state, decommission criteria |
| **Hiệu năng** | Đo conversion + kernel + end-to-end và peak memory |
| **Quyền sở hữu** | SoA/chunks không bị ghi đè khi reader còn sử dụng |

Không tự báo một migration đã hoàn tất chỉ vì unit tests của converter xanh. Cần bằng chứng từ **storage, consumer, job, dữ liệu lịch sử và quá trình vận hành**.

## Tổng kết

**Duy trì bộ chuyển đổi giữa mô hình cũ và mô hình mới** là duy trì một **hợp đồng tương thích có thời hạn và có thể kiểm chứng**. Converter tốt không chỉ copy tên field: nó giữ **ngữ nghĩa, khóa định danh, presence/null, đơn vị, độ chính xác, thời gian, version và quyền sở hữu**. Phép chuyển phải công khai miền hợp lệ và những trường hợp **không thể chuyển ngược không mất thông tin**. Không sửa dữ liệu lỗi, tạo default hay làm tròn âm thầm chỉ để tránh exception.

Trong giai đoạn chuyển tiếp, **expand–migrate–contract**, dual-read/shadow compare, dual-write có kiểm soát, backfill theo batch, checkpoint sau commit, idempotency, revision ordering và reconciliation giúp hệ thống tiếp tục hoạt động. Rollback chỉ an toàn khi dữ liệu vẫn tương thích; **rollback binary không tự rollback schema**. Bộ converter phải có **golden fixtures, property/contract/integration tests, metrics, audit và chủ sở hữu**, đồng thời có điều kiện rõ để ngừng hỗ trợ phiên bản cũ.

Với **DATA_ORIENTED_PROGRAMMING**, tách converter khỏi core cho phép cùng một dữ liệu được đọc từ ORM/JSON/event cũ rồi chuẩn hóa thành representation có kiểu, sau đó đưa vào **SoA, ECS chunk hoặc batch số học** theo phép xử lý. Những layout mới chỉ có ý nghĩa khi giữ row alignment, snapshot và lifetime; chi phí conversion phải được tính vào phép đo đầu-cuối. **Hãy chuyển đổi từng ranh giới, giữ dữ liệu đúng qua mọi phiên bản được hỗ trợ, chứng minh bằng đối soát và chỉ gỡ bỏ cầu nối cũ khi không còn ai cần nó.**
