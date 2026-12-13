# Thêm, bỏ và đổi tên trường dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **thêm, bỏ hoặc đổi tên một trường** có thể ảnh hưởng đến nhiều phiên bản ứng dụng, API, dữ liệu lưu trữ và thông điệp đang được xử lý.
- Phân biệt **tương thích ngược (backward)**, **tương thích xuôi (forward)** và **tương thích hai chiều (full)**, đồng thời kiểm tra được tổ hợp reader/writer cụ thể.
- Phân biệt ba trạng thái **không có trường**, **trường có giá trị null** và **trường có giá trị mặc định**, kể cả khi giá trị 0 hoặc chuỗi rỗng có nghĩa nghiệp vụ.
- Thiết kế thay đổi **additive**, xử lý trường tùy chọn, khai báo giá trị mặc định và quản lý trường đã ngừng dùng.
- Hiểu vì sao **đổi tên** thường được xem như **thêm trường mới rồi bỏ trường cũ**, và khi nào cần đọc song song tên cũ/tên mới, dual-write hoặc alias.
- Áp dụng chu trình **expand → migrate → contract** cho API, cơ sở dữ liệu, sự kiện và dữ liệu lịch sử mà không bắt buộc mọi thành phần nâng cấp cùng lúc.
- Tách **wire schema**, **storage schema** và **mô hình dữ liệu nội bộ** để các kernel DOP, SoA, ECS và batch không phụ thuộc vào tên trường bên ngoài.
- Viết kiểm thử compatibility, dữ liệu biên, backfill, rollback và giám sát để quyết định an toàn khi loại bỏ trường cũ.

Bài thuộc chương **Tiến hóa lược đồ** của **DATA_ORIENTED_PROGRAMMING**. Module hướng đến tư duy lập trình lấy dữ liệu làm trung tâm: hợp đồng minh bạch, giảm trạng thái biến đổi khó kiểm soát, tách xử lý khỏi biểu diễn và cân nhắc cách bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô, SIMD. Một hợp đồng dữ liệu bền vững giúp các phép biến đổi không phải đổi theo mỗi lần một API bên ngoài thêm, bỏ hoặc đổi tên trường.

## 1. Bài toán: đổi một tên trường, vì sao nhiều hệ thống cùng hỏng?

Giả sử nền tảng học tập có API trả về dữ liệu tiến độ học viên:

~~~json
{
  "studentId": "S-101",
  "fullName": "Nguyễn Minh An",
  "progressPercent": 65,
  "legacyNickname": "An"
}
~~~

Đây là **phiên bản V1**. Một nhóm muốn:

1. Đổi **fullName** thành **displayName** vì tên hiển thị không nhất thiết là họ tên pháp lý.
2. Thêm **locale** để phục vụ giao diện đa ngôn ngữ.
3. Bỏ **legacyNickname** vì không còn dùng.

Nếu thay thẳng API thành:

~~~json
{
  "studentId": "S-101",
  "displayName": "Nguyễn Minh An",
  "progressPercent": 65,
  "locale": "vi-VN"
}
~~~

thì một ứng dụng di động cũ vẫn đang đọc **fullName** có thể gặp trường thiếu hoặc báo lỗi. Một consumer ghi báo cáo có thể còn dựa vào **legacyNickname**. Một phiên bản triển khai mới đọc trường **displayName** có thể không hiểu những sự kiện V1 đang nằm trong queue hoặc file lịch sử.

Vấn đề không nằm ở thao tác đổi tên trong editor. Vấn đề là **nhiều thành phần có thể đọc và ghi dữ liệu theo những hợp đồng và thời điểm khác nhau**.

### 1.1. Ba loại lược đồ cần phân biệt

~~~text
External API / event payload (wire schema)
                    |
               Decode & validate
                    |
                    v
            Canonical data model
                    |
              Transform / batch
                    |
                    v
             Storage projection
                    |
                    v
             Database / file
~~~

Một tên trường có thể xuất hiện trong:

- **Wire schema:** JSON/Avro/Protobuf gửi qua API, message hoặc file.
- **Storage schema:** cột SQL, document trong kho dữ liệu, Parquet/CSV hoặc schema registry.
- **Internal model:** record, dataclass, component, cột SoA và các phép tính trong bộ nhớ.

Ba lớp có thể được ánh xạ sang nhau, **không bắt buộc dùng cùng một tên**. Tách chúng giúp một thay đổi ở ranh giới bên ngoài không lan sang toàn bộ code xử lý nóng.

## 2. Schema là hợp đồng, không chỉ là tập tên trường

Một trường có nhiều thuộc tính quan trọng:

| Thuộc tính | Câu hỏi |
|---|---|
| **Tên hoặc ID trường** | Thành phần khác nhận diện trường bằng gì? |
| **Kiểu dữ liệu** | String, number, boolean, list, nested object hay union? |
| **Có bắt buộc không?** | Thiếu trường có được phép không? |
| **Có nullable không?** | Nếu trường xuất hiện, giá trị null có hợp lệ không? |
| **Giá trị mặc định** | Ai áp dụng mặc định, khi nào và theo quy tắc nào? |
| **Ngữ nghĩa** | Trường có đơn vị, phạm vi và ý nghĩa nghiệp vụ gì? |
| **Ràng buộc** | Độ dài, tính duy nhất, giá trị hợp lệ, quan hệ với trường khác? |
| **Quyền truy cập** | Trường có dữ liệu nhạy cảm hoặc chính sách retention không? |
| **Vòng đời** | Đang hoạt động, deprecated, chỉ đọc tương thích hay đã xóa? |
| **Định dạng** | Encoding, timezone, byte order hoặc quy tắc serialization nào? |

Ví dụ **progressPercent** kiểu số nguyên còn cần hợp đồng **0–100**; dùng 0 làm mã “chưa có dữ liệu” sẽ không chính xác nếu học viên thực sự hoàn thành 0%.

### 2.1. Thêm trường không chỉ là thêm một khóa

Giả sử thêm **locale**. Có ít nhất ba câu hỏi:

- Khi trường không tồn tại ở dữ liệu cũ, có thể suy ra locale không?
- Có cho phép null để biểu diễn “chưa xác định” không?
- Người đọc có cần locale để chạy đúng hay chỉ dùng để cải thiện hiển thị?

Nếu tự chọn **vi-VN** làm mặc định cho tất cả bản ghi cũ, dữ liệu người dùng không dùng tiếng Việt có thể bị diễn giải sai. **Một giá trị mặc định phải phản ánh quy tắc nghiệp vụ, không chỉ giúp qua validation.**

### 2.2. Bỏ trường không đồng nghĩa xóa lịch sử

Ngừng gửi **legacyNickname** từ API mới không tự xóa giá trị ấy khỏi:

- Dữ liệu V1 trong cơ sở dữ liệu.
- Message cũ còn trong queue.
- File archive, data lake, backup.
- Cache và bản sao ở những hệ thống khác.

Khi mục tiêu là **xóa dữ liệu nhạy cảm**, cần quy trình retention, purge và phạm vi pháp lý/kỹ thuật riêng; thay đổi schema chỉ là một phần.

### 2.3. Đổi tên đôi khi là đổi ngữ nghĩa

**fullName → displayName** có thể không chỉ là đổi chữ: **fullName** thường được hiểu là họ tên, còn **displayName** có thể là biệt danh hoặc tên được chọn để hiển thị.

Trước khi tự động copy dữ liệu cũ, cần xác định có thật hai trường tương đương không. Một phép đổi tên **không được âm thầm hợp thức hóa** một thay đổi đơn vị, ý nghĩa hoặc quyền truy cập khác.

## 3. Reader, writer và ba cách nói về tương thích

Trong tiến hóa lược đồ, **writer** tạo hoặc phát hành dữ liệu theo một schema; **reader** tiêu thụ hoặc giải mã dữ liệu.

### 3.1. Tương thích ngược: backward compatibility

**Reader mới đọc được dữ liệu do writer cũ tạo** trong phạm vi hợp đồng đã công bố.

~~~text
Writer V1 ──payload V1──> Reader V2   [backward]
~~~

Ví dụ Reader V2 biết cả **fullName** và **displayName**, trong khi dữ liệu V1 chỉ có **fullName**.

### 3.2. Tương thích xuôi: forward compatibility

**Reader cũ đọc được dữ liệu do writer mới tạo**.

~~~text
Writer V2 ──payload V2──> Reader V1   [forward]
~~~

Nếu Writer V2 bỏ **fullName** nhưng Reader V1 yêu cầu trường đó, forward compatibility **bị phá vỡ**.

### 3.3. Tương thích hai chiều: full compatibility

Cả hai hướng trên đều hoạt động:

~~~text
Writer V1 --> Reader V2
Writer V2 --> Reader V1
~~~

Các khái niệm này mô tả **quan hệ của các phiên bản cụ thể**, không phải thuộc tính vĩnh viễn của một tên file.

### 3.4. Tương thích cú pháp khác tương thích ngữ nghĩa

Một reader có thể parse JSON mới thành công nhưng vẫn tính sai nếu trường:

- Đổi từ mét sang centimet mà không thay đổi tên.
- Đổi cách tính **progressPercent** từ % số bài hoàn thành sang % thời gian.
- Đổi timezone, rounding hoặc đơn vị tiền.
- Tự áp dụng mặc định làm che dấu dữ liệu chưa được biết.

**Wire-compatible** không bảo đảm **semantically compatible**. Bài toán cần cả kiểm thử schema lẫn kiểm thử nghiệp vụ.

### 3.5. Ma trận đọc/ghi là cách kiểm tra rõ nhất

| Writer | Reader V1 | Reader V2 có adapter | Reader V3 chỉ nhận mới |
|---|---|---|---|
| V1: chỉ **fullName** | Thường PASS | PASS nếu đọc tên cũ | FAIL nếu không đọc tên cũ |
| V2 chuyển tiếp: **fullName + displayName** | PASS nếu cho phép trường lạ | PASS | PASS nếu hiểu tên mới |
| V3: chỉ **displayName** | FAIL nếu yêu cầu fullName | PASS | PASS |

**Điều kiện quan trọng:** Reader V1 có thể là **strict parser** và từ chối các trường lạ. Khi đó thêm **displayName** vào V2 cũng có thể khiến Reader V1 FAIL. Vì vậy ô “PASS” không phải bảo đảm tuyệt đối cho mọi hệ thống JSON.

Không được khẳng định “thêm trường luôn tương thích” mà không kiểm tra chính sách xử lý trường không biết của reader.

## 4. Ba thao tác schema: thêm, bỏ và đổi tên

### 4.1. Thêm trường (add)

Ví dụ V1 chưa có locale:

~~~json
{"studentId": "S-101", "fullName": "An", "progressPercent": 65}
~~~

V2 thêm locale:

~~~json
{"studentId": "S-101", "fullName": "An", "progressPercent": 65, "locale": "vi-VN"}
~~~

Thêm trường thường có thể triển khai từng bước nếu:

- Reader mới vẫn hiểu bản ghi cũ **không có locale**.
- Writer mới không yêu cầu mọi reader cũ phải biết locale.
- Reader cũ chấp nhận/loại bỏ trường không biết hoặc được nâng cấp trước.
- Giá trị mặc định hoặc trạng thái thiếu có **ngữ nghĩa rõ ràng**.

Nếu ngay lập tức bắt buộc locale trong tất cả bản ghi, reader mới có thể từ chối dữ liệu V1 cũ.

### 4.2. Bỏ trường (remove)

V1 có:

~~~json
{"studentId":"S-101","legacyNickname":"An"}
~~~

V3 không còn legacyNickname:

~~~json
{"studentId":"S-101"}
~~~

Không phải cứ field “optional” trên giấy là xóa an toàn. Một consumer cũ có thể **dùng trường tùy chọn như dữ liệu bắt buộc thực tế**, hoặc dùng giá trị mặc định sai khi trường biến mất.

Trước khi xóa, cần khảo sát **tất cả reader còn hoạt động**, kể cả pipeline phân tích, message replay, công cụ quản trị, ứng dụng di động không thể buộc cập nhật ngay và job định kỳ.

### 4.3. Đổi tên (rename)

Với JSON hoặc định dạng nhận diện trường bằng tên, đổi:

~~~text
fullName -> displayName
~~~

về mặt tương thích thường là hai hành động:

~~~text
ADD displayName
REMOVE fullName
~~~

Chỉ thao tác rename trong class hoặc cơ sở dữ liệu **không làm consumer cũ tự biết tên mới**.

Chiến lược phổ biến là **dual-read** trong giai đoạn chuyển tiếp và **dual-write** ở những ranh giới cần hỗ trợ reader cũ.

## 5. Presence, null và default: ba trường hợp không tương đương

Xét ba bản ghi:

~~~json
{"studentId":"S-101"}
~~~

~~~json
{"studentId":"S-101","locale":null}
~~~

~~~json
{"studentId":"S-101","locale":"vi-VN"}
~~~

Chúng có ý nghĩa khác nhau nếu hợp đồng quy định:

- **Absent:** writer cũ chưa biết trường hoặc giá trị chưa được gửi.
- **Null:** writer biết trường nhưng cố ý biểu diễn “không xác định” (nếu nullable).
- **Value:** locale được biết và có giá trị.

Không phải hệ thống nào cũng cần phân biệt absent với null, nhưng **việc gộp chúng phải là một quyết định có chủ ý**.

### 5.1. Mặc định không nhất thiết được áp dụng tự động

Trong **JSON Schema**, từ khóa **default** được hiểu chủ yếu là **annotation** mô tả giá trị gợi ý. Một JSON Schema validator thông thường **không có nghĩa vụ tự chèn trường thiếu** vào dữ liệu.

Trong API, database, Avro hay code ứng dụng, cơ chế default có thể khác. Phải xác định rõ:

1. Mặc định được áp dụng ở **writer**, **reader**, database hay migration?
2. Chỉ áp dụng khi **absent** hay cả khi **null**?
3. Dùng mặc định lúc giải mã hay lưu một giá trị mới?
4. Mặc định có thay đổi theo thời gian không?

### 5.2. Zero, false và chuỗi rỗng là dữ liệu thật

Ví dụ:

~~~json
{"progressPercent":0}
~~~

khác với:

~~~json
{}
~~~

Không nên dùng **if progressPercent** trong Python hoặc điều kiện tương đương trong ngôn ngữ khác để kiểm tra có trường; giá trị 0 có thể bị coi như “không có”.

Tương tự **false** có thể là giá trị chính xác của một trường boolean. Xác thực presence theo **khóa có tồn tại hay không**, rồi xác thực kiểu và phạm vi.

### 5.3. Khi bắt buộc trường mới

Muốn tiến tới trạng thái **locale bắt buộc**, cần lộ trình:

1. Thêm trường nhưng **cho phép thiếu** ở reader mới.
2. Cập nhật writer và thu thập dữ liệu thật.
3. Backfill hoặc yêu cầu bổ sung dữ liệu còn thiếu theo hợp đồng.
4. Xác minh không còn dữ liệu thiếu trong phạm vi sẽ dùng.
5. Chỉ sau đó mới bật ràng buộc bắt buộc tại các ranh giới cần thiết.

Không được tự tạo locale sai cho các bản ghi lịch sử chỉ để đạt tỉ lệ NOT NULL.

## 6. Chiến lược expand → migrate → contract

Đây là mẫu triển khai giúp tránh cần một thời điểm “mọi thứ phải nâng cấp cùng lúc”.

~~~text
V1                    V2 chuyển tiếp                  V3
---------             -----------------               ---------
fullName              fullName + displayName          displayName
legacyNickname        legacyNickname (deprecated)     không còn
                      locale (optional)               locale (optional)

       EXPAND  -------->  MIGRATE  -------->  CONTRACT
~~~

### 6.1. Expand: thêm khả năng trước khi bỏ cái cũ

- Thêm trường mới, chưa xóa trường cũ.
- Cho reader mới hiểu cả tên cũ và mới.
- Giữ khả năng đọc bản ghi lịch sử.
- Cấu hình theo dõi reader/writer version.
- Thêm kiểm thử cho dữ liệu chỉ có tên cũ, chỉ có tên mới và có cả hai.

Đối với cơ sở dữ liệu, expand có thể là thêm cột nullable hoặc cột mới chưa bắt buộc.

### 6.2. Migrate: dịch chuyển dữ liệu và traffic

- Writer mới có thể ghi **cả hai tên** trong giai đoạn cần tương thích.
- Backfill dữ liệu cũ theo batch có checkpoint.
- Chuyển consumer đọc **tên mới** qua adapter hoặc feature flag.
- Theo dõi việc còn truy cập tên cũ.
- So sánh giá trị hai trường, phát hiện lệch nếu dual-write.

**Quan trọng:** việc “ghi cả hai” chỉ an toàn nếu rõ **một nguồn sự thật**. Nếu fullName và displayName bị sửa độc lập, hai bản sao có thể mâu thuẫn.

### 6.3. Contract: xóa khi chứng minh không còn phụ thuộc

Chỉ bỏ trường cũ khi:

- Consumer còn hoạt động đã chuyển sang schema mới hoặc đã được loại bỏ theo chính sách.
- Dữ liệu lịch sử còn được replay vẫn có đường đọc phù hợp.
- Không còn writer cũ có thể ghi dữ liệu thiếu trường mới vào nguồn đang yêu cầu field mới.
- Backfill và đo đối soát đã đạt tiêu chí.
- Có kế hoạch rollback/phục hồi nếu phát hiện reader chưa được liệt kê.

Contract là bước có nguy cơ cao nhất vì **mất dữ liệu hoặc mất khả năng tương thích** có thể khiến rollback không còn dễ.

## 7. Kịch bản xuyên suốt: schema học viên V1 → V2 → V3

### 7.1. V1: hợp đồng cũ

~~~json
{
  "studentId": "S-101",
  "fullName": "Nguyễn Minh An",
  "progressPercent": 65,
  "legacyNickname": "An"
}
~~~

Trong V1:

- **studentId**: định danh ổn định, bắt buộc.
- **fullName**: chuỗi bắt buộc cho consumer cũ.
- **progressPercent**: số nguyên 0–100.
- **legacyNickname**: tùy chọn, dự kiến deprecated.

### 7.2. V2: hợp đồng chuyển tiếp

~~~json
{
  "studentId": "S-101",
  "fullName": "Nguyễn Minh An",
  "displayName": "Nguyễn Minh An",
  "progressPercent": 65,
  "locale": "vi-VN",
  "legacyNickname": "An"
}
~~~

**fullName** và **displayName** chỉ được ghi cùng nhau khi chúng thực sự cùng biểu diễn một giá trị theo chính sách chuyển tiếp. Writer không được tự viết hai chuỗi khác nhau rồi để reader đoán.

**locale** là trường tùy chọn; không phải mọi dữ liệu lịch sử đều biết ngôn ngữ hiển thị.

**legacyNickname** có thể vẫn xuất hiện trong sự kiện lịch sử hoặc writer cũ; việc deprecated không đồng nghĩa tự mất khỏi dữ liệu.

### 7.3. V3: hợp đồng mục tiêu

~~~json
{
  "studentId": "S-101",
  "displayName": "Nguyễn Minh An",
  "progressPercent": 65,
  "locale": "vi-VN"
}
~~~

V3 bỏ **fullName** và **legacyNickname** khỏi giao thức mới **sau khi** ranh giới tương thích cho phép.

Một kho dữ liệu có lịch sử V1 vẫn có thể cần adapter đọc V1, kể cả khi writer production đã lên V3.

### 7.4. Kiểm tra bất biến qua phiên bản

Không chỉ so tên:

1. **studentId** không đổi qua migration.
2. **progressPercent** giữ nguyên quy tắc 0–100.
3. **displayName** biểu diễn đúng tên hiển thị theo nghiệp vụ.
4. **locale** vắng mặt không được tự coi là locale của một quốc gia.
5. Bản ghi không bị nhân đôi hoặc mất khi backfill/replay.
6. Những reader có quyền truy cập cũ không vô tình được cấp thêm dữ liệu nhạy cảm mới.

## 8. Đặt mô hình canonical ở giữa các phiên bản wire

Một thiết kế DOP nên tách **hợp đồng nhập/xuất** khỏi **dữ liệu cốt lõi**.

~~~text
V1 payload --decode V1--+
                        |
V2 payload --decode V2--+--> CanonicalStudent
                        |           |
V3 payload --decode V3--+           v
                               core logic
                                   |
                        +----------+----------+
                        |                     |
                    encode V1              encode V3
                 (khi còn cần)           (giao thức mới)
~~~

CanonicalStudent chỉ cần những trường logic mà ứng dụng thực sự xử lý, không cần giữ cả **fullName** và **displayName** như hai giá trị có thể sửa độc lập.

### 8.1. Ví dụ Python: mô hình dữ liệu nội bộ

Trong Python 3.10+, có thể dùng dataclass bất biến ở ranh giới:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class StudentState:
    student_id: str
    display_name: str
    progress_percent: int
    locale: str | None
~~~

**locale=None** là quyết định của **mô hình nội bộ minh họa**: absent và null ở wire được chuẩn hóa thành “chưa xác định”. Trong hệ thống cần phân biệt absent và null, phải giữ thông tin presence riêng, ví dụ một enum trạng thái hoặc sentinel.

### 8.2. Hàm đọc tương thích V1/V2/V3

~~~python
from collections.abc import Mapping

MISSING = object()

def require_non_empty_text(raw: Mapping, field: str) -> str:
    value = raw.get(field, MISSING)
    if type(value) is not str or not value.strip():
        raise ValueError(f"Thiếu hoặc sai trường {field}")
    return value.strip()

def decode_student(raw: Mapping[str, object]) -> StudentState:
    student_id = require_non_empty_text(raw, "studentId")

    old_name = raw.get("fullName", MISSING)
    new_name = raw.get("displayName", MISSING)
    if old_name is MISSING and new_name is MISSING:
        raise ValueError("Thiếu fullName hoặc displayName")

    names = []
    for value in (old_name, new_name):
        if value is MISSING:
            continue
        if type(value) is not str or not value.strip():
            raise ValueError("Tên không hợp lệ")
        names.append(value.strip())

    if len(names) == 2 and names[0] != names[1]:
        raise ValueError("fullName và displayName mâu thuẫn")

    progress = raw.get("progressPercent", MISSING)
    if type(progress) is not int or not (0 <= progress <= 100):
        raise ValueError("progressPercent phải là int từ 0 đến 100")

    locale = raw.get("locale", MISSING)
    if locale is MISSING or locale is None:
        locale_value = None
    elif type(locale) is str and locale.strip():
        locale_value = locale.strip()
    else:
        raise ValueError("locale không hợp lệ")

    return StudentState(
        student_id=student_id,
        display_name=names[0],
        progress_percent=progress,
        locale=locale_value,
    )
~~~

Các lựa chọn được viết rõ:

- Đọc **fullName** nếu chỉ có V1, **displayName** nếu chỉ có V3.
- Nếu cả hai có mặt nhưng khác giá trị, **báo lỗi** thay vì âm thầm chọn một.
- Kiểm tra **type(progress) is int** để không chấp nhận Python **True** như số 1; trong Python, bool là một lớp con của int.
- Chấp nhận progress bằng **0** vì đây là giá trị hợp lệ.
- Trong ví dụ, absent và null của locale đều được ánh xạ thành **None** theo hợp đồng nội bộ.
- Không làm biến đổi dict nguồn; trả một bản ghi trạng thái mới.

**Giới hạn:** đây là adapter minh họa, không phải toàn bộ cơ chế validation production. Một hệ thống thật còn cần giới hạn kích thước input, kiểm tra schema version, quyền truy cập, chính sách trường lạ, cú pháp locale và xử lý duplicate key ở bước parse JSON.

### 8.3. Hàm ghi cho ba phiên bản

~~~python
def encode_v1(s: StudentState) -> dict[str, object]:
    return {
        "studentId": s.student_id,
        "fullName": s.display_name,
        "progressPercent": s.progress_percent,
    }

def encode_v2_bridge(s: StudentState) -> dict[str, object]:
    result = {
        "studentId": s.student_id,
        "fullName": s.display_name,
        "displayName": s.display_name,
        "progressPercent": s.progress_percent,
    }
    if s.locale is not None:
        result["locale"] = s.locale
    return result

def encode_v3(s: StudentState) -> dict[str, object]:
    result = {
        "studentId": s.student_id,
        "displayName": s.display_name,
        "progressPercent": s.progress_percent,
    }
    if s.locale is not None:
        result["locale"] = s.locale
    return result
~~~

Hàm V1 **không** cố tái tạo legacyNickname đã bị bỏ khỏi canonical model. Điều đó an toàn **chỉ khi legacyNickname là optional và các consumer V1 còn hỗ trợ hoạt động thiếu trường này**. Nếu consumer V1 thật sự cần nó, migration phải giữ trường lịch sử ở một nguồn riêng hoặc chưa bỏ projection cũ.

### 8.4. Kiểm tra bằng dữ liệu cũ và mới

~~~python
v1 = {
    "studentId": "S-101",
    "fullName": "An",
    "progressPercent": 0,
}

student = decode_student(v1)
assert student.display_name == "An"
assert student.progress_percent == 0
assert student.locale is None

bridge = encode_v2_bridge(student)
assert bridge["fullName"] == bridge["displayName"]
assert "locale" not in bridge

v3 = encode_v3(student)
assert "fullName" not in v3
assert decode_student(v3) == student

bad = {
    "studentId": "S-101",
    "fullName": "An",
    "displayName": "Bình",
    "progressPercent": 65,
}

try:
    decode_student(bad)
except ValueError:
    pass
else:
    raise AssertionError("Phải phát hiện hai tên không khớp")
~~~

Trong production, không nhất thiết dùng một decoder đa phiên bản vô hạn. Có thể dispatch theo **schemaVersion** hoặc schema ID; mỗi adapter chuyển về cùng canonical model. Nếu một version không được hỗ trợ, trả lỗi tường minh thay vì suy đoán mơ hồ.

## 9. Kiểm tra lược đồ JSON Schema

JSON Schema hỗ trợ mô tả kiểu, bắt buộc, nullability và ràng buộc. Ví dụ schema V1 rút gọn:

~~~json
{
  "type": "object",
  "required": ["studentId", "fullName", "progressPercent"],
  "properties": {
    "studentId": {"type": "string", "minLength": 1},
    "fullName": {"type": "string", "minLength": 1},
    "progressPercent": {
      "type": "integer", "minimum": 0, "maximum": 100
    },
    "legacyNickname": {"type": "string"}
  },
  "additionalProperties": false
}
~~~

**additionalProperties: false** làm schema nghiêm ngặt: một V1 consumer dùng schema này có thể từ chối bản ghi V2 có **displayName** hoặc **locale**. Vì thế **additive** không luôn đồng nghĩa forward-compatible.

### 9.1. Schema chuyển tiếp V2

~~~json
{
  "type": "object",
  "required": ["studentId", "progressPercent"],
  "properties": {
    "studentId": {"type": "string", "minLength": 1},
    "fullName": {"type": "string", "minLength": 1},
    "displayName": {"type": "string", "minLength": 1},
    "progressPercent": {
      "type": "integer", "minimum": 0, "maximum": 100
    },
    "locale": {"type": ["string", "null"]},
    "legacyNickname": {"type": "string"}
  },
  "anyOf": [
    {"required": ["fullName"]},
    {"required": ["displayName"]}
  ]
}
~~~

Schema này cho phép có tên cũ hoặc tên mới và chấp nhận locale null. Nó **chưa kiểm tra** rằng hai tên phải bằng nhau khi cùng xuất hiện; quy tắc ấy cần validation nghiệp vụ hoặc schema/keyword mở rộng phù hợp.

Không khai báo **additionalProperties: false** ở V2 minh họa nghĩa là schema này không tự cấm các trường khác. Trong hệ thống thật, cần chọn chính sách trường lạ có ý thức và bảo vệ những field nhạy cảm/đặc quyền.

### 9.2. Optional khác nullable

Trong JSON Schema:

- Nếu **locale** không có trong mảng **required**, trường đó là tùy chọn về presence.
- Nếu **type** chỉ là **string**, trường xuất hiện với **null** là không hợp lệ.
- Nếu **type** là **["string", "null"]**, trường xuất hiện có thể mang null.

Muốn một trường vừa bắt buộc vừa nullable, đặt nó trong **required** và cho phép null ở **type**. Không được coi hai điều kiện này là cùng một khái niệm.

### 9.3. default không phải phép biến đổi

~~~json
{
  "properties": {
    "locale": {"type": "string", "default": "vi-VN"}
  }
}
~~~

Schema mô tả default, nhưng một validator thông thường không bắt buộc sửa JSON input và thêm locale. Nếu ứng dụng cần default, hãy định nghĩa rõ adapter hoặc writer thực hiện nó như thế nào và có hợp lý về nghiệp vụ không.

## 10. SQL: thêm cột, backfill rồi bỏ cột

Schema của cơ sở dữ liệu có vòng đời riêng. Giả sử bảng lưu tên cũ ở cột **full_name**. Đổi ứng dụng sang **display_name** ngay khi cột mới chưa có sẽ gây lỗi truy vấn hoặc ghi.

### 10.1. Expand: thêm cột mới

Ví dụ SQL mang tính minh họa, cần kiểm tra cú pháp/khóa/ràng buộc theo hệ quản trị đang dùng:

~~~sql
ALTER TABLE students
ADD COLUMN display_name VARCHAR(200);
~~~

Để cột ban đầu **nullable** cho phép hàng cũ chưa có giá trị, tránh ngay lập tức ép mọi phiên bản writer phải cung cấp tên mới.

### 10.2. Deploy ứng dụng tương thích

Ứng dụng giai đoạn chuyển tiếp có thể:

- Đọc **display_name** nếu được ghi hợp lệ.
- Đọc **full_name** nếu chưa migrate.
- Ghi cả hai cột khi cập nhật tên, từ **một** giá trị canonical.
- Theo dõi mismatch giữa hai cột.

Việc dual-write phải xác định transaction, cách cập nhật và nguồn sự thật; không thể để hai dịch vụ tự sửa hai tên độc lập.

### 10.3. Backfill từng batch

Ví dụ nguyên tắc:

~~~sql
UPDATE students
SET display_name = full_name
WHERE display_name IS NULL;
~~~

Trong một bảng lớn, không nên mặc định chạy một transaction khổng lồ. Thường cần backfill **theo khóa chính/batch**, giới hạn tải và giữ checkpoint.

Đoạn SQL trên chỉ là **mẫu minh họa**. Nếu giá trị null có ngữ nghĩa thật, dùng null làm cờ “chưa migrate” là không đủ; cần một trạng thái hoặc marker riêng. Khi production vẫn nhận write mới, còn phải xét **cạnh tranh giữa backfill và writer**.

### 10.4. Nguy cơ lost update trong backfill

Xem tình huống:

1. Backfill đọc **full_name = A**.
2. Người dùng đổi display name thành **B**.
3. Backfill ghi **A** lên display_name muộn hơn.

Nếu không có điều kiện đồng bộ, dữ liệu mới bị ghi đè bởi bản cũ.

Giải pháp tùy hệ quản trị:

- Bật dual-write trước khi backfill.
- Dùng các điều kiện **WHERE** đủ chặt, hoặc version/CAS.
- Giao dịch theo hàng/batch với khóa thích hợp.
- Thiết kế backfill idempotent và có thể tiếp tục từ checkpoint.
- Đối soát sau khi hoàn tất, kể cả những thay đổi phát sinh trong khi chạy.

### 10.5. Đặt ràng buộc rồi mới contract

Sau khi mọi writer và dữ liệu hiện tại hỗ trợ display_name, có thể cân nhắc:

~~~sql
-- Minh họa, cú pháp và mức lock phụ thuộc hệ quản trị:
ALTER TABLE students
ALTER COLUMN display_name SET NOT NULL;
~~~

Chỉ đặt NOT NULL nếu hợp đồng nghiệp vụ thực sự cấm thiếu tên và đã xác minh không còn hàng vi phạm.

Cuối cùng, **khi chắc chắn không còn reader/writer cũ cần cột**:

~~~sql
ALTER TABLE students
DROP COLUMN full_name;
~~~

**Cảnh báo:** DDL có thể tạo lock, rebuild hoặc thay đổi tốc độ theo hệ quản trị và kích thước bảng. Không chạy trên production mà chưa có kế hoạch migration, rollback, quyền truy cập và giám sát.

### 10.6. Vì sao không chỉ RENAME COLUMN?

Một lệnh **RENAME COLUMN full_name TO display_name** có thể hợp lý khi tất cả consumer được cập nhật đồng bộ hoặc có lớp tương thích khác.

Nhưng trong triển khai rolling deployment, bản ứng dụng cũ có thể còn dùng **full_name**. Đổi vật lý tên cột ngay lập tức có thể phá vỡ phiên bản cũ. **Add + dual-read/write + backfill + drop** cho phép các phiên bản cùng tồn tại lâu hơn.

## 11. Event streaming và dữ liệu lịch sử

Một event đã phát hành thường được xem là **bản ghi về điều đã xảy ra tại một thời điểm**. Thay schema của producer hôm nay không làm những event V1 đã lưu trong log tự biến thành V3.

~~~text
Event log:
  [V1] [V1] [V1] [V2] [V2] [V3] ...
                   |
                   v
Replay consumer tại thời điểm tương lai
~~~

### 11.1. Reader mới phải đọc lịch sử

Nếu consumer cần replay từ đầu, phải có adapter/schema để đọc những phiên bản cũ tồn tại trong retention. Việc ngừng phát V1 không đồng nghĩa xóa được decoder V1 ngay.

### 11.2. Schema version hoặc schema ID

Một payload có thể mang **schemaVersion** hoặc đi kèm **schema ID** trong envelope/hệ thống registry. Consumer biết cần dùng quy tắc giải mã nào.

Ví dụ envelope minh họa:

~~~json
{
  "eventId": "EV-501",
  "eventType": "StudentProgressUpdated",
  "schemaVersion": 2,
  "payload": {
    "studentId": "S-101",
    "fullName": "An",
    "displayName": "An",
    "progressPercent": 65
  }
}
~~~

Đừng chỉ suy version bằng cách thấy có **displayName**, vì payload chuyển tiếp có thể chứa cả hai tên. Schema ID/version giúp điều phối decoder và kiểm toán thay đổi.

### 11.3. Upcasting hoặc projection

Có thể dùng một adapter:

~~~text
Event V1 --upcast--> canonical event
Event V2 --upcast--> canonical event
Event V3 ----------> canonical event
                              |
                              v
                       Projection hiện tại
~~~

Không nhất thiết sửa các event lịch sử. Có thể giữ chúng nguyên trạng và nâng cấp consumer/projection.

### 11.4. Snapshot và phiên bản dữ liệu

Một event log có thể dùng snapshot để tránh replay toàn bộ mỗi lần. Snapshot cũng có schema riêng, phải được nâng cấp/đọc tương thích theo quy tắc tương ứng.

Đừng nhầm “đã đổi schema event” với “đã đổi tất cả snapshot, backup và file analytics”.

### 11.5. Lỗi khi nhận event chưa hỗ trợ

Nếu gặp schemaVersion không biết, consumer không nên âm thầm diễn giải dữ liệu theo phiên bản gần nhất. Có thể:

- Từ chối với lỗi có thể giám sát.
- Đưa vào dead-letter queue theo chính sách.
- Dừng partition/khóa để bảo vệ thứ tự nếu cần.
- Triển khai hỗ trợ phiên bản trước khi xử lý lại.

Không bỏ qua một event chỉ vì thiếu field nếu hành động đó làm hỏng chuỗi trạng thái nghiệp vụ.

## 12. Avro và Protobuf: tên trường không luôn là định danh ở wire

Chiến lược thay đổi trường phụ thuộc định dạng serialization.

### 12.1. Protobuf: trường có số hiệu

Trong Protocol Buffers, định dạng nhị phân nhận diện field bằng **field number**. Ví dụ:

~~~proto
syntax = "proto3";

message Student {
  string student_id = 1;
  string full_name = 2;
  int32 progress_percent = 3;
}
~~~

Nếu đổi tên **full_name** thành **display_name** nhưng giữ **tag = 2**, dữ liệu nhị phân có thể vẫn được ánh xạ qua cùng số trường và kiểu wire tương thích. Tuy nhiên, **mã nguồn generated API, JSON mapping, tài liệu và ngữ nghĩa** có thể bị ảnh hưởng. Không nên tuyên bố rename Protobuf luôn hoàn toàn tương thích trên mọi giao diện.

### 12.2. Bỏ field trong Protobuf

Khi bỏ một field, **không tái sử dụng số field đã bỏ** cho ý nghĩa khác. Ví dụ:

~~~proto
syntax = "proto3";

message Student {
  reserved 2;
  reserved "full_name";

  string student_id = 1;
  int32 progress_percent = 3;
  string display_name = 4;
}
~~~

**reserved** giúp ngăn tái sử dụng field number/name cũ trong các bản sửa tiếp theo của cùng message. Nếu cần giai đoạn dual-write song song, phải thiết kế message chuyển tiếp phù hợp **trước** khi loại bỏ/đặt reserved trường cũ.

Ngoài tên, còn phải xét **field presence**, default và tương thích wire type, đặc biệt với những trường scalar tùy chọn trong các phiên bản Protobuf khác nhau.

### 12.3. Avro: reader/writer schema, alias và default

Avro có cơ chế phân giải giữa **writer schema** và **reader schema**. Trường mới và trường đổi tên có thể dùng **default** hoặc **aliases** trong những trường hợp được định nghĩa bởi quy tắc schema resolution.

Nhưng:

- Alias chỉ có tác dụng theo quy tắc và công cụ Avro hỗ trợ nó.
- Default dùng trong quá trình giải mã theo hợp đồng Avro, không đồng nghĩa sửa dữ liệu lịch sử.
- Không phải mọi thao tác thay tên/đổi kiểu đều tương thích.
- Định dạng và quy tắc schema registry cần được xác minh trên phiên bản thư viện thực tế.

### 12.4. Không sao chép một quy tắc cho mọi định dạng

| Định dạng | Điều cần xem khi đổi tên |
|---|---|
| JSON object | Tên khóa thường là định danh trực tiếp |
| SQL | Tên cột là phần của query, view, index và mapping |
| Protobuf binary | Field number quan trọng; tên vẫn ảnh hưởng source/JSON |
| Avro | Reader/writer schema resolution, alias, default |
| CSV | Vị trí cột và header; reader có thể phụ thuộc thứ tự |
| Parquet/data lake | Schema evolution, field mapping và khả năng đọc file lịch sử theo engine |

Đừng đổi tên một field trong JSON rồi giả định Protobuf, SQL, CSV và data lake đều có cùng mức tương thích.

## 13. Tên trường trong mô hình DOP, SoA và ECS

Khi dữ liệu đi vào lõi xử lý, nên **chuẩn hóa về một mô hình nội bộ** phù hợp thao tác.

### 13.1. Một hệ thống hướng đối tượng

~~~java
record StudentDtoV1(
    String studentId,
    String fullName,
    int progressPercent
) {}

record StudentState(
    String studentId,
    String displayName,
    int progressPercent
) {}
~~~

Trong Java 17, **record** có thể biểu diễn dữ liệu ở hai ranh giới khác nhau. Adapter V1 → StudentState xử lý việc đổi tên; các phép tính ở lõi chỉ cần hiểu StudentState.

**Tách DTO và core không tự tạo compatibility** nếu adapter không được triển khai đúng; mục tiêu là đặt logic chuyển đổi tại một nơi có thể kiểm thử.

### 13.2. SoA cho phép giữ hot data ổn định

Ví dụ một hệ thống xử lý hàng triệu tiến độ:

~~~text
studentIds[]          [S-101 S-102 S-103 ...]
progressPercents[]    [  65    20    100  ...]
displayNames[]        [ "An"  "Bình"  "Chi" ...]
indexByStudentId      {studentId -> row index}
~~~

Một phép tính trung bình hoặc phát hiện quá trình học chậm có thể chỉ quét **progressPercents[]**, không cần đọc **fullName** hay **displayName**.

Lợi ích: nếu wire field đổi tên từ **fullName** sang **displayName**, lõi xử lý số chỉ cần adapter đầu vào được cập nhật; hot array và kernel tính toán vẫn giữ nguyên.

### 13.3. Không làm lệch chỉ số khi thêm cột

Khi thêm **locale[]** vào SoA:

- Cột mới phải có cùng định nghĩa thứ tự/row ID.
- Những hàng lịch sử thiếu locale phải có trạng thái “unknown” hoặc validity mask nếu cần.
- Thêm/xóa/sắp xếp học viên phải cập nhật mapping và cột liên quan.
- Không tự mặc định locale cho mọi phần tử bằng một giá trị không có căn cứ.

Nếu **progressPercents[i]** thuộc S-101 nhưng **locale[i]** thuộc S-102, schema có thể hợp lệ từng trường nhưng dữ liệu toàn tập vẫn **sai**.

### 13.4. ECS: thêm component không phải thêm trường miễn phí

Trong Entity-Component-System, một **Locale component** mới có thể được gắn vào một số entity. Với ECS archetype/chunk, việc thêm component có thể khiến entity di chuyển sang archetype khác và các offset/index cũ mất hiệu lực.

Do đó thay đổi schema trong ECS cần quan tâm:

- Định danh entity ổn định.
- Component optional hay required?
- Migration của entity cũ.
- Mapping ID → archetype/chunk.
- Đồng bộ giữa system đọc component cũ và mới.

**Bố trí bộ nhớ** và **schema compatibility** là hai trục riêng nhưng ảnh hưởng lẫn nhau.

### 13.5. Batching và SIMD trong quá trình migrate

Backfill hàng triệu bản ghi thường cần xử lý theo batch để giới hạn transaction, byte và bộ nhớ. Nếu phép biến đổi trên trường số đồng nhất, SoA/SIMD có thể hữu ích.

Tuy nhiên, việc đổi tên một trường String trong JSON thường bị chi phối bởi parse, I/O, serialization và ghi database, không nên mặc định dùng SIMD là tối ưu chính.

## 14. Giá trị mặc định, tính bất biến và quyền sở hữu

Trong Data-Oriented Programming, giảm trạng thái biến đổi chia sẻ giúp migration dễ suy luận hơn.

Một mô hình tốt:

~~~text
Payload V1/V2/V3 (read-only)
           |
           v
Validate + normalize
           |
           v
Canonical immutable value
           |
           v
Transform / batch builder (owner riêng)
           |
           v
Publish schema version mới
~~~

**normalize** không tự sửa payload nguồn; nó tạo một bản dữ liệu đã được xác thực theo hợp đồng.

### 14.1. Một nguồn sự thật khi dual-write

Không lưu:

~~~text
fullName <- writer A sửa
displayName <- writer B sửa
~~~

mà không có cơ chế xung đột. Thay vào đó, canonical model giữ một **display_name**, projection cũ và mới được tạo từ cùng giá trị.

### 14.2. Snapshot và live view

Một reader dùng **view chỉ đọc** của một dict/list nguồn đang được sửa vẫn có thể nhìn thấy dữ liệu thay đổi. Nếu migration cần đối soát tại một revision cụ thể, phải dùng snapshot nhất quán hoặc cơ chế đọc có version/transaction.

Sao chép nông một dict chứa object con mutable cũng chưa bảo đảm snapshot bất biến của toàn bộ dữ liệu.

### 14.3. Không sao chép cả tập sau mỗi bản ghi

Với N bản ghi, nếu mỗi lần migrate một bản ghi lại sao chép toàn bộ tập N, chi phí có thể tăng theo **O(N²)**. Một builder/buffer do một worker sở hữu, áp dụng nhiều thay đổi rồi công bố một phiên bản cuối, có thể hiệu quả hơn.

Phải cân đối dung lượng tạm, thời gian giao dịch và quyền truy cập các phiên bản đang sống.

## 15. Backfill đúng và có thể tiếp tục

Backfill là quá trình biến dữ liệu lịch sử sang biểu diễn mới theo một hợp đồng rõ.

### 15.1. Chia nhỏ công việc

~~~text
Rows ordered by stable key
   |
   +--> Batch 1 [keys A..C]
   +--> Batch 2 [keys D..H]
   +--> Batch 3 [keys I..M]
   ...
   +--> Checkpoint: last committed key
~~~

Kích thước batch có thể bị giới hạn theo **số hàng**, **tổng byte**, **thời gian transaction** và **khả năng của database**.

### 15.2. Idempotency

Một migration tốt nên có thể chạy lại phần chưa hoàn tất mà không nhân đôi side effect hoặc ghi đè dữ liệu mới.

Ví dụ, nếu record có **migration_version** và version được cập nhật cùng transaction với dữ liệu, worker có thể phát hiện hàng đã migrate. Nhưng phải xử lý cả trường hợp writer mới cập nhật hàng trong lúc migration chạy.

### 15.3. Checkpoint sau commit

Không nên ghi checkpoint rằng “đã xử lý tới key X” trước khi các thay đổi tới X được commit bền vững.

Nếu batch lỗi giữa chừng:

- Xác định transaction nào đã commit.
- Đọc checkpoint và trạng thái từng record.
- Retry với idempotency/version guard.
- Không bỏ qua bản ghi chưa xong.

### 15.4. Đối soát

Đo:

- Tổng số bản ghi trước/sau.
- Số bản ghi thiếu trường mới.
- Số bản ghi có cả tên cũ/mới nhưng không bằng nhau.
- Tỉ lệ validation fail theo lý do.
- Số lượng lỗi mỗi batch và số retry.
- Những writer còn tạo bản ghi V1.

Đừng chỉ dùng số batch hoàn tất làm bằng chứng migration đúng.

### 15.5. Lịch sử, backup và quyền riêng tư

Nếu mục tiêu là **bỏ một trường nhạy cảm**, cần kiểm tra cả backup, log, warehouse và retention policy. “DROP COLUMN” ở database chính không xóa mọi bản sao từng tồn tại.

## 16. Rollback và tương thích khi triển khai luân phiên

Một triển khai không downtime thường có nhiều phiên bản ứng dụng đồng thời:

~~~text
API instances:
  V1 V1 V2 V2 V2

Background workers:
  V1 V2

Mobile clients:
  V1 ... V1 ... V2
~~~

### 16.1. Rollback sau expand

Nếu mới chỉ **thêm** trường/cột tùy chọn và reader cũ vẫn chịu được payload mới, rollback ứng dụng thường dễ hơn: trường cũ vẫn tồn tại.

Nhưng nếu writer mới đã tạo dữ liệu mà writer/reader cũ không hiểu, rollback vẫn có thể thất bại. Phải kiểm thử đường này.

### 16.2. Rollback khi đang dual-write

Trong giai đoạn dual-write:

- Trường cũ vẫn được cập nhật đầy đủ.
- Consumer cũ vẫn có thể chạy.
- Có thể tắt writer mới theo feature flag nếu cần.

Tuy nhiên cần bảo đảm các bản ghi được tạo trong thời gian V2 cũng có dữ liệu mà V1 thực sự cần.

### 16.3. Rollback sau contract

Khi đã **drop full_name**, rollback binary về phiên bản chỉ biết cột ấy có thể không còn khả thi.

Một kế hoạch contract nghiêm túc cần:

- Điểm kiểm tra trước bước xóa.
- Xác nhận không còn binary/consumer cũ.
- Backups và quy trình phục hồi phù hợp.
- Hoặc khả năng dựng lại projection legacy nếu cần, kèm đánh giá thời gian/khả năng mất dữ liệu.

Không coi **rollback ứng dụng** và **rollback schema/data** là cùng một thao tác.

### 16.4. Client offline và TTL

Một thiết bị di động có thể offline nhiều tháng. Một job báo cáo có thể chạy hàng quý. Một consumer có thể replay event 2 năm tuổi.

Thời điểm xóa field cũ phải dựa trên **vòng đời và chính sách hỗ trợ thực tế** của các phụ thuộc ấy, không chỉ dựa vào kết quả “100% pod production đã deploy V2”.

Nếu bắt buộc ngừng hỗ trợ client quá cũ, đó là một thay đổi hợp đồng cần công bố và quản lý version rõ.

## 17. Khả năng tương thích ở nhiều tầng

| Tầng | Thay đổi thêm/bỏ/đổi tên ảnh hưởng đến gì? |
|---|---|
| API request | Client gửi payload thiếu/thừa trường; validation và authorization |
| API response | Client cũ đọc tên cũ; strict decoder có thể từ chối trường mới |
| Database | SQL query, ORM mapping, index, constraint, migration và backfill |
| Event/message | Schema registry, replay, ordering, producer/consumer version |
| Data lake/analytics | Bản ghi lịch sử, truy vấn, schema-on-read, cột xuất báo cáo |
| Cache | Cache key, TTL, payload được lưu trước nâng cấp |
| Generated code | Tên property/method, source/binary compatibility |
| DOP in-memory | Adapter, canonical values, SoA columns, ECS mapping |
| Security | Quyền truy cập, PII, retention, log và audit |

**Không có một thao tác rename duy nhất áp dụng đúng cho tất cả các tầng này.**

## 18. Quy trình kiểm thử compatibility

### 18.1. Ma trận phiên bản

Với hai phiên bản, kiểm tra ít nhất:

| Dữ liệu | Reader cũ | Reader mới |
|---|---|---|
| Payload V1 | Kết quả mong đợi | Đọc/normalize đúng |
| Payload V2 chuyển tiếp | Có thể đọc nếu hợp đồng cho phép | Đọc/normalize đúng |
| Payload V3 | Có thể FAIL nếu không còn hỗ trợ | Đọc/normalize đúng |

Khi một ô FAIL, phải xác định nó có nằm **ngoài phạm vi hỗ trợ đã chủ động công bố** hay là regression.

### 18.2. Trường hợp biên cần có

- Trường mới **absent**.
- Trường mới **null**.
- Trường mới có giá trị **0**, **false**, **""** nếu kiểu/ngữ nghĩa cho phép.
- Cả tên cũ và tên mới có mặt, **giống nhau**.
- Cả tên cũ và tên mới có mặt, **khác nhau**.
- Tên cũ có mặt nhưng sai kiểu.
- Tên mới có mặt nhưng sai kiểu.
- Trường không biết, nested field, duplicate JSON keys.
- Dữ liệu lịch sử có schema version cũ.
- Dữ liệu có kích thước lớn hoặc payload có ký tự Unicode.
- Reader/writer chạy theo thứ tự triển khai khác nhau.
- Rollback khi đã phát sinh dữ liệu mới.

### 18.3. Contract tests

Producer có thể xuất bản một schema và các mẫu payload; consumer có thể cung cấp kỳ vọng về field cần đọc. Kiểm thử hợp đồng giúp phát hiện thay đổi gây lỗi trước production.

Tuy nhiên, các mẫu thử vẫn có thể bỏ sót consumer không được đăng ký. Cần kết hợp **khảo sát phụ thuộc, quan sát traffic và chính sách version**.

### 18.4. Property-based và round-trip tests

Với adapter:

\[
\operatorname{decodeV3}(\operatorname{encodeV3}(s))=s
\]

cho mọi **StudentState hợp lệ** trong phạm vi hợp đồng.

Với V1, có thể mất thông tin **locale** vì V1 không có trường ấy. Khi đó không nên yêu cầu:

\[
\operatorname{decodeV1}(\operatorname{encodeV1}(s))=s
\]

cho mọi s có locale đã biết. Thay vào đó cần so sánh các trường **V1 thực sự biểu diễn được**, hoặc định nghĩa phép projection.

Đây là khác biệt giữa **chuyển đổi không mất thông tin** và **chuyển đổi tương thích có mất thông tin theo hợp đồng**.

## 19. Bằng chứng vận hành trước khi bỏ trường

Các chỉ số hữu ích:

- **Reader version distribution:** bao nhiêu consumer V1 còn hoạt động?
- **Writer version distribution:** còn writer nào phát payload chỉ có fullName?
- **Legacy field reads:** số lần hệ thống vẫn phải fallback sang fullName.
- **Legacy field writes:** số bản ghi chỉ được ghi tên cũ.
- **Mismatch:** fullName và displayName khác nhau bao nhiêu?
- **Missing field rate:** bao nhiêu record còn thiếu displayName?
- **Decode/validation errors:** lỗi tăng theo rollout không?
- **Replay tests:** consumer mới có đọc được dữ liệu cũ nhất trong retention?
- **Backfill progress:** checkpoint, retry, lag, DB load.
- **Rollback readiness:** có thể trở lại binary cũ mà vẫn đọc dữ liệu hiện tại?

### 19.1. Đừng dựa duy nhất vào log của server

Một mobile client cũ có thể offline nên không xuất hiện trong log của tuần này. Một batch job chạy hàng tháng cũng có thể chưa kích hoạt. Tình trạng “không thấy truy cập” không tự chứng minh trường cũ không còn ai dùng.

Kết hợp inventory consumer, SLA hỗ trợ client, thời gian retention, dữ liệu cũ và kế hoạch ngừng hỗ trợ chính thức.

### 19.2. Ngân sách hiệu năng của migration

Dual-write tăng số byte ghi; adapter có thể tăng parse/serialize; backfill tăng I/O và transaction. Với hệ thống lớn, cần:

- Giới hạn batch theo số record và byte.
- Điều tiết tải/backpressure.
- Checkpoint và retry idempotent.
- Theo dõi p95/p99 latency của traffic production.
- Không để backfill chiếm toàn bộ tài nguyên phục vụ request tương tác.

Thay đổi schema **đúng** nhưng làm toàn bộ dịch vụ hết tài nguyên vẫn là migration không đạt yêu cầu vận hành.

## 20. Những sai lầm thường gặp

### “Thêm trường không bao giờ gây lỗi”

Sai. Reader strict có thể từ chối trường không biết; trường mới có thể thay đổi ngữ nghĩa hoặc vượt giới hạn kích thước.

### “Trường optional thì xóa lúc nào cũng được”

Sai. Consumer có thể phụ thuộc thực tế vào nó; dữ liệu lịch sử và các client cũ vẫn tồn tại.

### “Rename chỉ là đổi một dòng code”

Sai khi field nằm trong wire schema, query, generated code, cache, dữ liệu lịch sử hoặc báo cáo. Rename theo tên thường cần **add + migrate + remove**.

### “Absent và null như nhau trong mọi hệ thống”

Sai. Chúng có thể mang ngữ nghĩa khác; chỉ gộp khi hợp đồng quyết định rõ.

### “Có default trong JSON Schema thì dữ liệu đã được điền”

Sai. **default** không bắt buộc validator tự sửa payload. Đặt nơi và điều kiện áp dụng default rõ ràng.

### “Dual-write nghĩa là có hai nguồn sự thật”

Không nên. Dual-write nên phát sinh hai biểu diễn từ một canonical value, tránh cho hai field bị sửa độc lập.

### “Backfill luôn chạy lại an toàn”

Không nếu lần chạy lại nhân đôi tác dụng phụ, ghi đè dữ liệu mới hoặc checkpoint trước commit. Cần idempotency/version/đối soát.

### “Schema mới parse thành công nghĩa là nghiệp vụ vẫn đúng”

Không. Đơn vị, ràng buộc, null semantics và quyền truy cập có thể đã đổi.

### “Bỏ field khỏi API là xóa dữ liệu nhạy cảm”

Sai. Log, backup, event archive, cache và warehouse có thể còn lưu.

### “Schema registry giải quyết mọi vấn đề”

Registry có thể kiểm tra quy tắc tương thích theo định dạng/chính sách đã cấu hình, nhưng không tự biết mọi phụ thuộc nghiệp vụ, SQL query, mobile client và semantic mismatch.

### “SoA hoặc ECS tự làm schema evolution an toàn”

Không. Layout có thể tăng tốc hot path, nhưng mapping, presence, ID, version và migration vẫn cần hợp đồng riêng.

## 21. Checklist trước khi triển khai

1. Đã ghi **schema hiện tại và mục tiêu** cùng ý nghĩa từng field chưa?
2. Đã biết **reader/writer** nào đang dùng phiên bản cũ chưa?
3. Có **ma trận backward/forward** cho các cặp còn được hỗ trợ không?
4. Trường thêm là optional, nullable hay required, và tại sao?
5. Có phân biệt **absent/null/0/false** theo nghiệp vụ không?
6. Nếu rename, liệu tên mới có giữ **ngữ nghĩa tương đương** không?
7. Reader có chấp nhận trường lạ hay dùng strict validation?
8. Có cần dual-read, dual-write hoặc alias không?
9. Khi cả hai tên hiện diện nhưng khác nhau, chính sách xử lý là gì?
10. Backfill có checkpoint, idempotency, tránh lost update và giới hạn tải không?
11. Event history, cache, snapshot và file cũ có thể được đọc/replay không?
12. Khi nào được contract/drop mà không phá rollback hoặc client offline?
13. Đã kiểm thử generated code, SQL, JSON/Avro/Protobuf theo đúng định dạng chưa?
14. Có theo dõi mismatch, fallback, lag và validation error không?
15. Schema mới có làm lộ field nhạy cảm hoặc vi phạm retention không?
16. Có đo chi phí migration và tác động tới latency/throughput không?

## 22. Bài tập vận dụng

### Bài 1. Phân biệt tương thích

Writer V1 chỉ phát **fullName**. Reader V2 chấp nhận cả fullName và displayName. Reader V1 yêu cầu fullName. Writer V2 chỉ phát displayName.

**Câu hỏi:** Hướng nào tương thích và hướng nào bị phá?

**Đáp án:** Writer V1 → Reader V2 có thể backward-compatible. Writer V2 → Reader V1 không forward-compatible vì thiếu fullName bắt buộc.

### Bài 2. Trường mới và strict reader

Reader V1 dùng JSON Schema có **additionalProperties: false**. Writer V2 thêm locale.

**Câu hỏi:** Vì sao thêm field vẫn có thể phá vỡ V1?

**Gợi ý:** Reader V1 từ chối khóa không khai báo. Cần nâng cấp reader, dùng schema/version khác hoặc giữ projection V1 trong giai đoạn chuyển tiếp.

### Bài 3. Presence và null

Phân biệt:

~~~json
{}
~~~

~~~json
{"locale":null}
~~~

~~~json
{"locale":"en-US"}
~~~

**Gợi ý:** Absent, explicit unknown và known value có thể mang nghĩa khác; không tự hợp nhất nếu nghiệp vụ cần phân biệt.

### Bài 4. Số 0 có phải thiếu?

Một bản ghi có **progressPercent: 0**. Adapter dùng biểu thức tương đương **progress = raw.get("progressPercent") or 100**.

**Câu hỏi:** Lỗi gì?

**Đáp án:** 0 bị coi là false và thay bằng 100, làm sai nghiệp vụ. Kiểm tra sự tồn tại/kiểu riêng, không dùng truthiness cho presence.

### Bài 5. Đổi tên an toàn

Một API đổi fullName thành displayName trong khi mobile client cũ còn dùng fullName.

**Câu hỏi:** Mô tả chu trình expand → migrate → contract.

**Gợi ý:** Reader đọc cả hai; writer tạm xuất hai tên khi cần; canonical chỉ một tên; đo client cũ, backfill; chỉ bỏ fullName sau khi hết phụ thuộc hoặc đã ngừng hỗ trợ hợp đồng cũ.

### Bài 6. Hai field không khớp

Payload có **fullName = "An"**, **displayName = "Bình"**.

**Câu hỏi:** Vì sao không được tùy ý chọn tên mới?

**Gợi ý:** Có thể là lỗi dual-write hoặc hai trường đã có ngữ nghĩa khác nhau. Hợp đồng phải định nghĩa precedence, cảnh báo hoặc từ chối; ví dụ trong bài chọn từ chối.

### Bài 7. Default sai nghiệp vụ

Hệ thống thêm locale và đặt default **vi-VN** cho mọi học viên lịch sử.

**Câu hỏi:** Khi nào sai?

**Gợi ý:** Khi không có bằng chứng người dùng chọn tiếng Việt. Có thể giữ unknown/None và hỏi hoặc suy ra bằng quy tắc đã được xác minh.

### Bài 8. SQL migration

Một ứng dụng rolling deployment có bản cũ dùng cột **full_name**, bản mới dùng **display_name**.

**Câu hỏi:** Vì sao chạy RENAME COLUMN ngay có thể nguy hiểm?

**Gợi ý:** Binary cũ vẫn query cột cũ. Expand bằng cột mới, deploy adapter/dual-write, backfill, contract sau khi hết consumer cũ.

### Bài 9. Lost update trong backfill

Backfill đọc tên A, người dùng sửa tên thành B rồi backfill ghi A lên cột mới.

**Câu hỏi:** Cần thiết kế gì?

**Gợi ý:** Bật dual-write, dùng CAS/version/transaction, điều kiện cập nhật và đối soát; không ghi đè dữ liệu mới bằng snapshot cũ.

### Bài 10. Rollback sau drop

Đã xóa cột full_name; đội vận hành muốn chạy lại phiên bản ứng dụng chỉ biết cột đó.

**Câu hỏi:** Có an toàn không?

**Đáp án:** Không. Rollback binary có thể thất bại; cần phục hồi projection/schema legacy, backup hoặc kế hoạch rollback khác. Contract nên là bước sau khi đã chắc chắn.

### Bài 11. Protobuf rename

Một message Protobuf đổi tên trường nhưng giữ field number.

**Câu hỏi:** Vì sao vẫn cần kiểm tra nhiều hơn wire binary?

**Gợi ý:** Generated code, JSON mapping và semantic contract có thể thay đổi. Tên source và tag number không có cùng vai trò.

### Bài 12. Protobuf reserved

Một field Protobuf số 7 bị bỏ. Lập trình viên muốn dùng số 7 cho trường mới mang nghĩa khác.

**Câu hỏi:** Rủi ro và cách phòng?

**Gợi ý:** Dữ liệu cũ có thể bị diễn giải sai. Không tái sử dụng tag; khai báo reserved number/name theo thiết kế message.

### Bài 13. Event replay

Producer đã lên V3 hai tháng trước, nhưng consumer được yêu cầu replay event của năm ngoái.

**Câu hỏi:** Có thể xóa decoder V1 chưa?

**Gợi ý:** Chưa nếu event V1 còn trong retention hoặc snapshot/backups cần đọc. Có thể upcast từ V1 vào canonical event.

### Bài 14. SoA và locale

Hệ thống có **studentIds[]**, **progressPercents[]**. Nó thêm **locale[]**, nhưng chỉ điền locale cho 30% học viên.

**Câu hỏi:** Làm sao giữ cấu trúc đúng?

**Gợi ý:** Giữ mapping row/ID nhất quán và dùng validity mask hoặc biểu diễn unknown, không làm các cột bị lệch chỉ số.

### Bài 15. Round-trip dữ liệu cũ

StudentState có **locale = "en-US"**. Writer V1 không có field locale.

**Câu hỏi:** Có thể kỳ vọng decodeV1(encodeV1(s)) bằng đúng s không?

**Đáp án:** Không, nếu locale không được lưu ở định dạng V1. Kiểm thử projection chỉ trên các trường V1 biểu diễn được, hoặc dùng writer mới.

### Bài 16. Giới hạn batch backfill

Một bảng có 10 triệu hàng, mỗi hàng có payload khác nhau. Nhóm định backfill theo batch 100.000 hàng mà không giới hạn byte.

**Câu hỏi:** Cần bổ sung ràng buộc nào?

**Gợi ý:** Giới hạn byte, thời gian transaction, I/O/DB load, checkpoint, retry idempotent và backpressure.

### Bài 17. Xóa dữ liệu nhạy cảm

Một field legacy có dữ liệu cá nhân được bỏ khỏi API V3.

**Câu hỏi:** Có thể nói dữ liệu ấy đã được xóa hoàn toàn không?

**Gợi ý:** Không. Cần xét database, backup, log, cache, event archive, warehouse và retention.

### Bài 18. Lập kế hoạch kiểm thử compatibility

Viết danh sách kiểm thử tối thiểu trước khi xóa fullName.

**Gợi ý:** Reader V1/V2 với payload V1/V2/V3 theo phạm vi hỗ trợ; absent/null; cả hai tên bằng/khác nhau; strict unknown fields; dữ liệu lịch sử; mobile offline; backfill/retry; rollback và mismatch metrics.

## Tổng kết

**Thêm, bỏ và đổi tên trường dữ liệu** không chỉ là sửa cấu trúc một bản ghi. Đây là thay đổi hợp đồng giữa các **writer, reader, dữ liệu lưu trữ, event lịch sử và các phiên bản ứng dụng còn tồn tại**. Thêm trường có thể làm hỏng strict reader; bỏ trường có thể làm consumer cũ mất dữ liệu; đổi tên thường cần xem như thêm tên mới rồi bỏ tên cũ, trừ khi định dạng có quy tắc định danh trường cụ thể.

Chiến lược **expand → migrate → contract** cho phép tiến hóa từng bước: thêm khả năng đọc/ghi mới, chuẩn hóa dữ liệu qua adapter, backfill có kiểm soát, kiểm thử cả hai hướng compatibility, giám sát phụ thuộc cũ, rồi mới loại bỏ trường không còn cần. Hãy phân biệt **absent, null, default**, giữ **một nguồn sự thật** khi dual-write và không coi rollback schema là thao tác đơn giản sau khi đã xóa dữ liệu.

Trong **DATA_ORIENTED_PROGRAMMING**, tách wire/storage schema khỏi canonical model giúp các phép biến đổi, SoA/ECS/chunk và xử lý theo lô ít bị ảnh hưởng bởi thay đổi tên ở ranh giới. **Đặt tính đúng đắn và hợp đồng lên trước; chỉ contract khi có bằng chứng tương thích, dữ liệu đã được đối soát và đường vận hành/rollback đã được kiểm chứng.**
