# Thiết kế vùng lưu trữ dữ liệu thô, đã chuẩn hóa và đã công bố

Một object storage có hàng nghìn tệp chưa phải là một data lake có thể sử dụng đáng tin cậy. Người dùng cần biết tệp nào là dữ kiện nguồn, bảng nào đã được chuẩn hóa và phiên bản nào đã qua kiểm tra để phục vụ báo cáo. Nếu mọi tác vụ cùng đọc và ghi vào một thư mục, dữ liệu đang xử lý có thể bị hiểu nhầm thành kết quả chính thức.

Thiết kế vùng lưu trữ tạo ra ranh giới giữa tiếp nhận, chuẩn hóa và công bố. Mỗi vùng cần có mục đích, danh tính ghi/đọc, metadata, vòng đời và quy tắc chuyển trạng thái. Trong lakehouse, các ranh giới đó kết hợp với giao thức bảng và catalog; trong một kiến trúc có warehouse, chúng cũng có thể nối các vùng tệp với những bảng phục vụ bên trong kho.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định vai trò của vùng thô, vùng chuẩn hóa và vùng đã công bố.
- Chọn cách phân tách bằng tài nguyên lưu trữ, namespace, schema hoặc bảng theo yêu cầu thực tế.
- Thiết kế đường dẫn, phân vùng và metadata phục vụ truy vết và xử lý dữ liệu muộn.
- Phân biệt ghi tệp thành công, commit bảng và công bố sản phẩm dữ liệu.
- Ngăn người đọc sử dụng đầu ra ghi dở hoặc phiên bản chưa qua kiểm tra.
- Lập chính sách quyền, lưu giữ, xóa, phục hồi và quản trị chi phí xuyên các vùng.

## 2. Một vùng lưu trữ là một hợp đồng

| Vùng | Mục đích | Bảo đảm nên được mô tả | Người đọc chính |
|---|---|---|---|
| Thô — raw | Giữ những gì đã nhận trong phạm vi được phép và bằng chứng tiếp nhận | Nguồn, phạm vi, thời điểm, phiên bản và khả năng đọc lại theo thời hạn | Pipeline, điều tra lỗi và xử lý lại có kiểm soát |
| Chuẩn hóa — standardized | Tạo biểu diễn có kiểu, khóa và quy tắc dữ liệu nhất quán | Grain, schema, phiên bản, dữ liệu lỗi và provenance | Các mô hình dùng chung và nhóm xử lý được cấp quyền |
| Đã công bố — published | Cung cấp phiên bản đủ điều kiện cho mục đích sử dụng | Định nghĩa, phạm vi, kết quả kiểm tra, độ mới, trạng thái và quyền | Báo cáo, phân tích, dịch vụ hoặc học máy |

Các tên như bronze/silver/gold có thể biểu đạt những vai trò gần tương tự, nhưng ý nghĩa phải được nền tảng định nghĩa rõ. Không có bảo đảm chất lượng tự sinh ra từ tên bucket, thư mục hay schema.

Vùng chuẩn hóa có thể đã đúng về kiểu và khóa nhưng chưa đủ điều kiện phục vụ một báo cáo cụ thể. Vùng đã công bố có thể chứa bảng chi tiết, không chỉ bảng tổng hợp. Một phiên bản tạm được công bố cũng cần hợp đồng riêng; “được công bố” không luôn có nghĩa đã chốt toàn bộ dữ liệu.

## 3. Tách lớp logic khỏi ranh giới vật lý

### 3.1. Có nhiều cách hiện thực

Một vùng có thể là:

- Một bucket/container hoặc tài nguyên lưu trữ tách biệt.
- Một prefix trong lớp lưu trữ đối tượng.
- Một nhóm bảng hoặc schema trong warehouse/lakehouse.
- Một không gian quản lý qua catalog với quyền và chính sách riêng.
- Một tổ hợp các cơ chế trên.

Chọn cách tách theo quyền, vị trí dữ liệu, vòng đời, khôi phục, chi phí và khả năng quản lý. Ba vùng logic không bắt buộc phải có ba dịch vụ khác nhau; cũng không bắt buộc sao chép toàn bộ dữ liệu thành ba bộ đầy đủ.

### 3.2. Prefix không mặc định là ranh giới bảo mật

Một cấu trúc `raw/`, `standardized/`, `published/` giúp tổ chức dữ liệu, nhưng cần chính sách thực thi phù hợp. Nếu mọi tài khoản đều có quyền đọc toàn bộ tài nguyên gốc, chia prefix không hạn chế người dùng đọc raw.

Trong lakehouse, cần xem cả quyền qua engine/catalog và quyền đọc tệp trực tiếp. Bị chặn tại một view không đủ nếu người dùng vẫn đọc được các tệp nguồn bằng đường khác.

### 3.3. Object storage không tự là hệ thống tệp cục bộ

Trong mô hình lưu trữ đối tượng, một đường dẫn hiển thị thường là khóa đối tượng có prefix. Không suy ra các thao tác liệt kê, đổi tên thư mục, khóa tệp hoặc di chuyển nhiều tệp có cùng bảo đảm với hệ thống tệp cục bộ.

Khả năng nhất quán, cập nhật có điều kiện, phiên bản đối tượng và thao tác nguyên tử tùy dịch vụ. Kiến trúc cần dựa trên các bảo đảm được xác minh của nền tảng đang dùng, thay vì giả định một thao tác đổi tên cả thư mục là giao dịch công bố.

## 4. Phác thảo luồng dữ liệu và trạng thái

```mermaid
flowchart LR
    S[Nguồn và manifest/vị trí nguồn] --> I[Tiếp nhận]
    I --> R[(Raw và metadata tiếp nhận)]
    R --> T[Chuẩn hóa và kiểm tra]
    T --> C[(Bảng chuẩn hóa)]
    T --> Q[(Vùng cách ly có kiểm soát)]
    C --> B[Xây đầu ra chuẩn bị công bố]
    B --> V[Kiểm tra và đối soát]
    V --> P[(Phiên bản đã công bố)]
    P --> U[Người dùng và dịch vụ]
    Q --> F[Điều tra, sửa và xử lý lại]
    F --> T
```

Có thể quản lý một lần xử lý bằng các trạng thái khái niệm:

```text
RECEIVED → VALIDATED → PREPARED → PUBLISHED
                    ↘ BLOCKED hoặc QUARANTINED theo phạm vi lỗi
```

Tên trạng thái tùy thiết kế. Điều cần rõ là ai được chuyển trạng thái, điều kiện nào phải đạt và người đọc nhìn thấy những dữ liệu nào ở mỗi trạng thái.

Một tệp có thể đã RECEIVED trong khi cả lô chưa đủ. Một bảng chuẩn bị có thể đã ghi hoàn tất nhưng chưa PUBLISHED vì đối soát nguồn thất bại.

## 5. Vùng thô: giữ dữ kiện tiếp nhận có thể giải thích

### 5.1. Xác định chính xác thứ gì được giữ

Raw có thể giữ tệp nguồn, payload, nhật ký thay đổi hoặc bản trích xuất theo schema nguồn. Cần nêu rõ những phép xử lý đã diễn ra trước vùng này:

- Chọn cột và phạm vi.
- Loại dữ liệu không được phép thu thập.
- Che hoặc thay thế một số định danh.
- Chuyển encoding, giải nén hoặc chuyển biểu diễn.
- Bổ sung metadata tiếp nhận.

Nếu đã bỏ một trường hoặc tổng hợp dữ liệu, không quảng bá raw như bản sao nguyên văn đầy đủ. Khả năng xử lý lại bị giới hạn bởi thông tin thực sự được giữ.

### 5.2. Metadata cho một đơn vị tiếp nhận

Một manifest hoặc bảng điều khiển có thể ghi:

```text
source_system, source_object
batch_id hoặc source_position_range
object_key hoặc table_snapshot_id
received_at và thời điểm nguồn công bố nếu có
schema_version hoặc định danh cấu trúc nguồn
file_count, byte_count, record_count nếu đo được đáng tin
checksum theo cơ chế được chọn khi cần
ingestion_status, code_version
classification và retention_policy liên quan
```

Không phải checksum hay trường count nào cũng có sẵn. Cần biết count đang đếm thông điệp, dòng vật lý, bản ghi nghiệp vụ hay khóa distinct. Một tệp có checksum đúng chỉ chứng minh khớp với căn cứ checksum tương ứng, không chứng minh dữ liệu nghiệp vụ đầy đủ hoặc chính xác.

### 5.3. Giữ lần nhận khác với đếm giao dịch

Nguồn có thể gửi lại cùng sự kiện. Raw có thể chủ động giữ các lần nhận đó để điều tra, trong khi lớp chuẩn hóa nhận diện đúng một sự kiện nghiệp vụ.

Retry của chính tác vụ tiếp nhận lại là một vấn đề khác: nếu đọc lại cùng vị trí nguồn, cần cơ chế nhận diện phạm vi đã ghi để không tạo bản sao ngoài hợp đồng. Có thể dùng vị trí nguồn, manifest hoặc định danh tiếp nhận ổn định theo thiết kế.

Không đặt một quy tắc chung rằng “raw luôn có mọi bản sao” hoặc “raw luôn phải unique theo event ID”. Grain của raw phải được chọn và ghi rõ trước.

### 5.4. Tổ chức theo tiếp nhận khi cần đọc lô mới

Một đường dẫn minh họa:

```text
raw/source=shop_a/entity=payment/ingest_date=2026-05-03/batch=B001/part-0001.jsonl
```

Các thành phần có ý nghĩa vận hành, không có email, số điện thoại, token hay bí mật trong tên. `ingest_date` giúp tìm dữ liệu nhận mới; nó không thay thế ngày nghiệp vụ bên trong bản ghi.

Một tệp có thể chứa nhiều ngày nghiệp vụ nếu nguồn gửi muộn hoặc theo snapshot. Không suy từ đường dẫn nhận ngày 03/05 rằng mọi sự kiện trong đó xảy ra ngày 03/05.

### 5.5. Bất biến có phạm vi, vòng đời vẫn phải quản lý

Có thể thiết kế raw ưu tiên ghi thêm và không sửa âm thầm để giữ dấu vết. Điều đó không đồng nghĩa giữ vô hạn hoặc bỏ qua yêu cầu xóa, giới hạn mục đích và chính sách lưu trữ.

Khi phải sửa hoặc loại dữ liệu, cần phương thức có quản lý và metadata thích hợp. Lịch sử, sao lưu và bản sao cũng thuộc phạm vi chính sách đã xác định.

## 6. Vùng chuẩn hóa: biến dữ liệu nhận được thành bảng có hợp đồng

### 6.1. Các bảo đảm cần có

Ví dụ một bảng thanh toán chuẩn hóa:

```text
standardized_payment_current
grain: một thanh toán ở phiên bản hiện hành theo hợp đồng nguồn
key: (source_system, payment_id)
columns: source_version, status, paid_at, business_date,
         amount_vnd, provenance và trạng thái kiểm tra cần thiết
```

Cần kiểm tra kiểu, khóa, phiên bản, trạng thái, thời gian, đơn vị và quy tắc xung đột. Một bản cũ đến sau không được tự ghi đè bản mới chỉ vì timestamp tiếp nhận lớn hơn.

Nếu cần lịch sử, giữ một bảng phiên bản với grain tương ứng. Bảng upsert hiện tại không tự tái dựng được mọi trạng thái quá khứ.

### 6.2. Quyết định tệp, định dạng bảng và catalog riêng nhau

- Định dạng tệp quyết định cách một tệp lưu giá trị và cấu trúc.
- Giao thức/định dạng bảng xác định cách tập tệp, phiên bản, commit và thay đổi được quản lý.
- Catalog giúp tìm và quản lý metadata/quyền theo khả năng của hệ thống.

Một thư mục chứa tệp dạng cột chưa có đủ mọi bảo đảm của một bảng lakehouse được quản lý. Nhiều engine đọc cùng định dạng tệp cũng chưa chứng minh cùng ghi/cập nhật bảng an toàn.

Nếu chỉ dùng bộ tệp hữu hạn không cập nhật, vẫn cần manifest và cách công bố phù hợp. Không bắt buộc chọn giao thức bảng phức tạp cho mọi tập dữ liệu nhỏ, nhưng phải nêu những thao tác được và không được hỗ trợ.

### 6.3. Tổ chức theo ngày nghiệp vụ khi tải cần như vậy

Một cách đặt tên minh họa cho tập tệp chuẩn hóa:

```text
standardized/domain=commerce/dataset=payment_event/business_date=2026-05-01/...
```

Với bảng có giao thức quản lý, đường dẫn và partition vật lý nên do cơ chế tương ứng quản lý. Người dùng truy vấn tên bảng hoặc phiên bản, không tự chọn tệp dựa trên phỏng đoán.

Ngày nhận mới và ngày nghiệp vụ có thể khác. Pipeline cần xác định các partition nghiệp vụ bị ảnh hưởng để cập nhật sau dữ liệu muộn.

### 6.4. Vùng cách ly là một vùng dữ liệu cần vận hành

Một bản ghi sai kiểu hoặc xung đột nên có mã lỗi, định danh nguồn, lần nhận và khả năng xử lý lại. Nếu giữ payload chi tiết, cần quyền và thời hạn phù hợp.

Không chuyển lỗi sang một folder rồi coi đã hoàn tất. Phải đo số đối tượng bị ảnh hưởng, số tiền đã biết, tuổi hàng chờ và đầu ra bị thiếu. Không có cách biết số tiền của một bản ghi lỗi không có nghĩa ảnh hưởng tiền bằng 0.

Vùng cách ly có thể nằm gần raw hoặc gần bước chuẩn hóa tùy thiết kế, nhưng không được mở quyền rộng hơn chỉ vì nó phục vụ kỹ sư.

## 7. Vùng đã công bố: người dùng đọc phiên bản nào?

### 7.1. Hợp đồng công bố

Một đầu ra nên có:

```text
Tên sản phẩm/tập dữ liệu và chủ sở hữu
grain, khóa, schema, đơn vị và định nghĩa
phạm vi nguồn và kỳ nghiệp vụ
phiên bản đầu vào/code/quy tắc liên quan
kết quả kiểm tra và đối soát
data_cutoff, published_at và độ mới cần đo
trạng thái tạm/chốt nếu áp dụng
quyền truy cập, hạn sẵn sàng và hỗ trợ
```

`published_at` cho biết lúc phiên bản được công bố, không tự cho biết dữ liệu mới đến đâu. Một bảng vừa xây hôm nay từ snapshot tuần trước vẫn là dữ liệu cũ đối với người dùng cần ngày hiện tại.

### 7.2. Không đọc trực tiếp toàn bộ thư mục đang ghi

Nếu reader quét một prefix trong lúc writer mới ghi được vài tệp, kết quả có thể thiếu hoặc trộn nhiều lần chạy. Có thể dùng một trong những cơ chế phù hợp nền tảng:

- Commit bảng theo giao thức được hỗ trợ, rồi trỏ người dùng đến snapshot đã kiểm tra.
- Viết một phiên bản hữu hạn vào namespace riêng, kiểm tra manifest rồi công bố tham chiếu đến phiên bản đó.
- Dùng bảng/view phục vụ với cơ chế thay thế hoặc giao dịch đủ bảo đảm trong phạm vi cần thiết.

Một phương án versioned files minh họa:

```text
published/product=cash_daily/version=V001/data/...
published/product=cash_daily/version=V001/manifest.json
```

Consumer đọc phiên bản được catalog hoặc metadata công bố chỉ định, không chọn “thư mục có tên lớn nhất” và không quét lẫn staging.

Nếu cần cập nhật một con trỏ đến manifest, phải dùng thao tác và kiểm soát đồng thời có bảo đảm phù hợp dịch vụ. Không mặc định ghi nhiều tệp rồi đổi tên cả prefix là thao tác nguyên tử.

### 7.3. Commit và công bố là hai ranh giới khác nhau

Một commit bảng có thể tạo snapshot đọc nhất quán của một bảng. Sản phẩm dữ liệu có thể còn cần đối soát, làm mới cache và quyền.

Với nhiều bảng phụ thuộc, commit riêng từng bảng không tự tạo cùng một phiên bản sản phẩm. Có thể cần metadata ghi tập snapshot hoặc cơ chế công bố phối hợp. Chỉ sau khi điều kiện đầu cuối đạt mới coi đầu ra dùng được theo hợp đồng.

### 7.4. Khi công bố lỗi

Có thể giữ phiên bản đã kiểm tra trước đó và hiển thị rõ ngày dữ liệu, hoặc từ chối sử dụng khi dữ liệu cũ không an toàn cho mục đích. Chính sách phụ thuộc đầu ra.

Không tự ghi đè phiên bản đang phục vụ bằng một phần kết quả mới chỉ để dashboard có ngày cập nhật gần hơn. Độ tươi hiển thị không thay thế tính đầy đủ và chính xác.

## 8. Tình huống xuyên suốt: tiếp nhận một lô sự kiện thu tiền

Đây là dữ liệu học tập giả định. Tiền dùng **VND nguyên**, thời gian theo **Asia/Ho_Chi_Minh**, năm **2026**. Mỗi `event_id` định danh một sự kiện thu tiền trong SHOP_A. Nguồn cho phép hiệu chỉnh bằng `source_version` tăng, và phiên bản mới thay thế phiên bản cũ của cùng sự kiện.

### 8.1. Lô B001 nhận ngày 03/05

Manifest nguồn xác nhận có năm thông điệp nhận, tương ứng bốn event ID. Các metadata khóa/phiên bản đều đọc được; một trường tiền sai hợp đồng.

| ingest_id | event_id | source_version | business_date | amount_vnd trong payload | Ghi chú |
|---|---|---:|---|---|---|
| I1 | E1 | 1 | 2026-05-01 | 100000 | Hợp lệ |
| I2 | E2 | 1 | 2026-05-01 | 200000 | Hợp lệ |
| I3 | E2 | 1 | 2026-05-01 | 200000 | Gửi lại cùng nội dung nghiệp vụ |
| I4 | E3 | 1 | 2026-05-02 | 150000 | Đến sau ngày nghiệp vụ |
| I5 | E4 | 1 | 2026-05-02 | Chuỗi `unknown` | Sai kiểu tiền |

Hợp đồng yêu cầu số tiền là số nguyên không âm. Không được đổi `unknown` thành 0, và không tự dùng tên cột để đoán giá trị thật.

### 8.2. Raw và chuẩn hóa giữ gì?

Trong thiết kế của bài, raw có grain một lần nhận nguồn và giữ năm thông điệp cùng metadata trong phạm vi cho phép. Lần gửi lại E2 vẫn có dấu vết riêng.

Lớp chuẩn hóa nhận diện ba sự kiện hiện hành hợp lệ E1/E2/E3, tổng **450000**. E4 hiện chưa đủ điều kiện vì phiên bản hiện hành có tiền sai kiểu; nó xuất hiện trong bảng trạng thái lỗi với nguồn, khóa và vị trí raw.

Có một lần gửi lại, một event ID lỗi và bốn event ID kỳ vọng. Không gọi ba sự kiện hợp lệ là đầy đủ bốn sự kiện chỉ vì đã cách ly E4.

### 8.3. Quyết định công bố sau B001

Giả sử báo cáo chính thức cần đủ mọi event ID và số tiền hợp lệ. B001 chưa đạt điều kiện công bố chính thức.

Nếu nghiệp vụ đã cho phép một bản tạm, có thể công bố phần hợp lệ với:

```text
Tiền đã tính được: 450000 VND
Sự kiện hiện hành hợp lệ: 3 / 4 event ID kỳ vọng
Sự kiện chưa đủ điều kiện: 1
Trạng thái: tạm, chưa có tổng tiền đầy đủ
```

Không nói sai số tiền tối đa là một con số nếu chưa biết giá trị E4. Tỷ lệ event ID đủ điều kiện 75% không chứng minh đã có 75% số tiền.

Nếu không có hợp đồng cho bản tạm, giữ phiên bản phục vụ trước theo chính sách và báo trạng thái lần cập nhật chưa đạt. Không tự thêm ngoại lệ chỉ để kịp lịch.

### 8.4. Nguồn hiệu chỉnh trong lô B002

Ngày 04/05, nguồn gửi:

| ingest_id | event_id | source_version | business_date | amount_vnd |
|---|---|---:|---|---:|
| I6 | E4 | 2 | 2026-05-02 | 50000 |

Đây là một hiệu chỉnh được hợp đồng nguồn cho phép, khác với cùng phiên bản nhưng nội dung xung đột. Raw có tổng sáu lần nhận sau hai lô. Dấu vết I5 không bị sửa âm thầm thành 50000.

Lớp hiện hành chọn E4 phiên bản 2, ghi nhận lỗi của phiên bản 1 đã được giải quyết theo quan hệ thay thế. Không tiếp tục tính phiên bản lỗi cũ là một sự kiện bắt buộc còn thiếu trong tổng hiện hành; lịch sử lỗi vẫn được giữ theo chính sách.

Kết quả đủ điều kiện:

| Ngày nghiệp vụ | Sự kiện hiện hành hợp lệ | Tiền thu, VND |
|---|---:|---:|
| 2026-05-01 | 2 | 300000 |
| 2026-05-02 | 2 | 200000 |
| Tổng | 4 | 500000 |

Ngày nhận B002 là 04/05 nhưng partition nghiệp vụ cần cập nhật là 02/05. Phiên bản published mới chỉ được công bố sau kiểm tra khóa, phiên bản, tiền, độ bao phủ và khả năng truy cập.

Nếu sau này một phiên bản mới nhất lại sai kiểu, không tự quay về phiên bản cũ hợp lệ rồi tuyên bố hiện hành đã đúng. Phải có trạng thái và chính sách rõ cho phiên bản mới chưa đủ điều kiện.

## 9. Phân vùng, kích thước tệp và khả năng đọc

### 9.1. Chọn phân vùng theo tải và vòng đời

Raw thường cần đọc lô tiếp nhận mới và truy theo nguồn. Chuẩn hóa/phục vụ có thể cần lọc ngày nghiệp vụ, miền hoặc phạm vi khác. Mỗi lớp có thể dùng cách tổ chức khác nhau vì truy cập khác nhau.

Không phân vùng theo một trường cardinality cao như event ID chỉ vì nó là khóa. Điều đó có thể tạo rất nhiều partition/tệp nhỏ và chi phí metadata.

Cũng không nên đưa dữ liệu nhạy cảm vào khóa object hoặc tên partition. Đường dẫn có thể xuất hiện trong log, catalog và công cụ quản lý dù nội dung tệp bị hạn chế.

### 9.2. Không có một kích thước tệp tối ưu chung

Nhiều tệp nhỏ có thể làm tăng thời gian liệt kê, mở tệp, lập kế hoạch và yêu cầu storage. Tệp quá lớn hoặc tổ chức không phù hợp cũng có thể giảm mức song song hoặc làm một thay đổi phải ghi lại quá nhiều dữ liệu.

Đo trên engine và tải đại diện: số tệp, byte đọc, thời gian lập kế hoạch, thời gian thực thi, shuffle và chi phí áp dụng. Compaction cần được đưa vào kế hoạch tài nguyên và đi qua cơ chế bảng tương thích.

### 9.3. Nén và định dạng không thay thế schema

Định dạng theo cột có thể phù hợp cho quét phân tích; định dạng dòng có thể tiện khi tiếp nhận thông điệp. Việc chọn định dạng cần xét kiểu lồng, khả năng đọc nhiều engine, nén, tiến hóa schema và thao tác ghi.

Đọc được tệp chưa chứng minh hiểu đúng timestamp, số tiền hoặc JSON null. Giữ một fixture có giá trị biên giúp kiểm chứng khi đổi định dạng hoặc engine.

## 10. Phân quyền theo vai trò của vùng

| Chủ thể | Raw | Chuẩn hóa | Published | Vùng chuẩn bị/cách ly |
|---|---|---|---|---|
| Tiếp nhận | Ghi đúng phạm vi cần thiết | Không mặc định | Không | Theo nhiệm vụ tiếp nhận |
| Chuẩn hóa | Đọc đầu vào được giao | Ghi bảng được giao | Không tự có quyền công bố | Ghi/đọc lỗi trong phạm vi được phép |
| Xây mô hình nghiệp vụ | Không mặc định cần mọi raw | Đọc tập được giao | Ghi phiên bản chuẩn bị theo nhiệm vụ | Theo phạm vi xử lý |
| Dịch vụ công bố | Theo nhu cầu tối thiểu | Theo nhu cầu tối thiểu | Thực thi công bố đã kiểm tra | Kiểm tra metadata/đầu ra cần thiết |
| Người dùng báo cáo | Không mặc định | Không mặc định | Đọc hàng/cột được phép | Không mặc định |

Bảng là ví dụ phân công logic, không buộc tạo đúng năm tài khoản hoặc năm công cụ. Nền tảng có thể gộp một số vai trò, nhưng quyền hiệu lực phải đáp ứng nhiệm vụ và phạm vi được cho phép.

Không cấp quyền quản trị storage cho tài khoản báo cáo chỉ để xử lý một lỗi truy cập. Xem quyền trên catalog, bảng, tệp, mã hóa và danh tính liên quan để sửa đúng chỗ.

Các cơ chế mã hóa khi lưu/truyền không thay thế giới hạn đọc/ghi/xuất. Người có quyền truy vấn quá rộng vẫn có thể lấy dữ liệu qua đường hợp lệ.

## 11. Vòng đời, dọn dẹp và phục hồi

### 11.1. Xác định thời hạn cho từng loại dữ liệu

| Loại | Câu hỏi vòng đời |
|---|---|
| Raw | Cần đọc lại bao lâu, tính từ thời điểm nào, trường nào được phép giữ? |
| Bảng chuẩn hóa | Giữ trạng thái hiện tại, lịch sử phiên bản hay cả hai? |
| Published | Người dùng cần truy lại bao nhiêu phiên bản và để làm gì? |
| Dữ liệu chuẩn bị | Khi nào xác nhận không còn lần chạy cần tiếp tục từ đó? |
| Cách ly | Ai xử lý, giữ đến bao lâu, có chứa payload hạn chế không? |
| Checkpoint/metadata | Cần giữ gì để phục hồi và giải thích những phiên bản còn tồn tại? |
| Snapshot/sao lưu | Vòng đời và quy trình khôi phục có tuân thủ chính sách dữ liệu không? |

Không đặt mọi dữ liệu vào một thời hạn chỉ vì cùng nằm trên object storage. Cũng không xóa raw trước khi hết nhu cầu backfill mà chưa đánh giá khả năng tái trích xuất nguồn.

### 11.2. Không dọn tệp đang được snapshot tham chiếu

Trong bảng được quản lý, một tệp không xuất hiện ở trạng thái hiện tại có thể vẫn cần cho snapshot, reader hoặc cơ chế phục hồi được giữ. Dọn tệp phải theo giao thức và chính sách của bảng.

Với versioned files, cần biết phiên bản nào đang được consumer dùng. Không xóa phiên bản cũ ngay khi công bố mới nếu còn thời gian chuyển hoặc yêu cầu đọc lại.

Tệp do lần ghi lỗi để lại cũng cần được xác định và dọn có kiểm soát. Một lifecycle rule xóa theo tuổi mà không xét metadata có thể xóa dữ liệu vẫn được tham chiếu.

### 11.3. Sao lưu không chỉ gồm dữ liệu

Cần xem catalog, metadata bảng, manifest công bố, cấu hình, quyền và các checkpoint thực sự cần cho mục tiêu phục hồi. Có tệp mà không biết snapshot nào hợp lệ hoặc cách tìm bảng có thể chưa đủ để khôi phục sản phẩm.

Diễn tập phục hồi trên phạm vi được phép. Khả năng storage giữ dữ liệu bền vững không tự chứng minh người vận hành có thể phục hồi sau xóa nhầm, hỏng metadata hoặc triển khai sai.

### 11.4. Xóa và giới hạn sử dụng phải đi theo bản sao

Dữ liệu có thể xuất hiện ở raw, chuẩn hóa, published, cache, snapshot và tệp xuất. Dùng lineage và danh mục để xác định phạm vi theo chính sách đã thống nhất.

Backfill hoặc khôi phục không được tự đưa dữ liệu đã xử lý xóa trở lại đầu ra sử dụng. Cần quy tắc vòng đời và cơ chế tiếp tục thực thi những quyết định còn hiệu lực. Chi tiết đối với sao lưu và lịch sử phụ thuộc yêu cầu áp dụng và cơ chế nền tảng.

## 12. Vận hành bằng Spark, dbt và điều phối

### 12.1. Spark ghi dữ liệu cần một ranh giới commit rõ

Một tác vụ có thể hoàn thành việc ghi một số tệp rồi thất bại. Khi retry, cần biết phần nào đã commit và cách tránh hiệu ứng lặp. Không xem sự xuất hiện của tệp là bằng chứng cả bảng hoặc cả sản phẩm đã hoàn tất.

Khi nhiều engine cùng dùng bảng lakehouse, xác minh giao thức, phiên bản, tính năng đọc/ghi, catalog và quyền. Không để một tác vụ sửa trực tiếp vài tệp ngoài cơ chế quản lý bảng.

### 12.2. dbt tổ chức biến đổi theo hợp đồng lớp

Trên nền tảng được hỗ trợ, dbt có thể tổ chức nguồn, mô hình chuẩn hóa và mô hình phục vụ, cùng phụ thuộc, kiểm tra và tài liệu. Cú pháp và cơ chế ghi vẫn do adapter/engine quyết định.

Một mô hình incremental cần đọc được bối cảnh và phạm vi thay đổi. B002 của tình huống yêu cầu sửa đầu ra ngày 02/05, dù lần chạy là 04/05. Full refresh đúng chưa chứng minh cập nhật tăng dần đúng.

Không cần tạo một bản vật chất hóa cho mọi bước nhỏ. Dùng view, bảng hoặc mô hình trung gian theo nhu cầu hiệu năng, quyền, lịch sử và khả năng phục hồi.

### 12.3. Bộ điều phối quản lý phạm vi và công bố

Bộ điều phối cần biết lô, nguồn, kỳ, checkpoint, trạng thái kiểm tra và phiên bản đầu ra. “Job raw thành công” không đủ nếu raw mới có một phần tệp của manifest.

Các lần chạy chồng cần kiểm soát quyền ghi và công bố. Không để một lần xử lý cũ hoàn tất muộn rồi trỏ consumer về phiên bản cũ hơn ngoài chính sách đã định.

Retry tự động cần kết hợp tính lặp an toàn. Backfill cần giới hạn tài nguyên và phạm vi để không làm ảnh hưởng đầu ra đang phục vụ ngoài mức chấp nhận.

### 12.4. Quan sát theo dữ liệu và tài nguyên

Theo dõi:

- Nguồn/kỳ kỳ vọng, đã nhận và thiếu.
- Count ở grain tiếp nhận, sự kiện/phiên bản và đầu ra.
- Lỗi, xung đột, gửi lại, tuổi dữ liệu cách ly.
- Mốc nguồn, tiếp nhận, chuẩn hóa và công bố để đo độ tươi đầu cuối.
- Số tệp, byte, lượng quét, chi phí compute/I/O và dữ liệu tạm còn lại.
- Phiên bản đang phục vụ và chênh lệch với phiên bản mới nhất đủ điều kiện.

Một timestamp công bố mới không chứng minh không có sự kiện thiếu. Một biểu đồ storage tăng cũng cần phân tích theo raw, lịch sử bảng, snapshot, dữ liệu chuẩn bị và các bản sao khác.

### 12.5. DataOps quản lý thay đổi ranh giới

Thêm nguồn, đổi đường dẫn, thay partition hoặc giảm thời hạn lưu đều có thể làm thay khả năng truy vấn và khôi phục. Quản lý phiên bản cấu hình cùng code và hợp đồng.

Với thay đổi quan trọng, kiểm chứng từ tiếp nhận đến người dùng bằng fixture có trùng, muộn và lỗi. Lưu bằng chứng, giới hạn thử và người chịu trách nhiệm; không chỉ kiểm tra rằng các thư mục mới đã được tạo.

## 13. Checklist thiết kế có thể nghiệm thu

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Mỗi vùng giữ gì và dành cho ai? | Hợp đồng, sơ đồ và ma trận quyền hiệu lực |
| Đọc lại được đúng phạm vi nào? | Raw/manifest, thời hạn lưu và thử xử lý lại |
| Dữ liệu muộn đi về đúng kỳ chưa? | Ca như E3/E4, kết quả theo ngày nghiệp vụ |
| Reader có thấy ghi dở không? | Diễn tập dừng giữa ghi, reader chỉ nhận phiên bản đủ điều kiện |
| Có phân biệt lỗi với không phát sinh không? | Trạng thái kiểm tra, cách ly và báo cáo phần thiếu |
| Nhiều engine cùng dùng bảng an toàn không? | Ma trận tương thích, kiểm tra đọc/ghi/quyền |
| Có thể khôi phục metadata và đầu ra không? | Runbook và bằng chứng diễn tập phù hợp |
| Dọn dữ liệu có làm mất snapshot đang dùng không? | Chính sách vòng đời và kiểm tra tham chiếu |
| Chi phí đến từ đâu? | Số đo theo vùng, bảng, lần chạy hoặc sản phẩm |

Checklist này hỗ trợ việc kiểm chứng thiết kế, không thay thế các ngưỡng và yêu cầu cụ thể của sản phẩm dữ liệu.

## 14. Bài tập tự kiểm tra

### Bài 1: Chọn ranh giới vật lý

Một đội chia cùng bucket thành raw/standardized/published, nhưng mọi tài khoản vẫn được đọc toàn bộ bucket. Người phân tích chỉ được phép đọc published theo hợp đồng.

Điều gì chưa được thực thi? Cần khảo sát những đường truy cập và cơ chế quyền nào? Có bắt buộc chuyển ngay sang ba dịch vụ riêng không?

### Bài 2: Đếm đúng các lớp

Dùng B001 của bài. Raw giữ mọi lần nhận. Có năm thông điệp, E2 gửi lại một lần và E4 sai kiểu tiền.

Có bao nhiêu event ID kỳ vọng, bao nhiêu sự kiện hiện hành hợp lệ và tổng tiền tính được? Có thể gọi đó là tổng đầy đủ hoặc kết luận phần tiền đã có bằng 75% không?

### Bài 3: Công bố bằng rename

Một tác vụ ghi mười tệp vào thư mục tạm rồi dự định đổi tên cả thư mục thành published. Nhóm cho rằng thao tác này nguyên tử trên mọi object storage.

Giả định nào cần được xác minh? Hãy đề xuất một phương án dùng phiên bản/manifest hoặc giao thức bảng và nêu consumer cần đọc theo cách nào.

### Bài 4: Dữ liệu hiệu chỉnh đến muộn

B002 chứa E4 phiên bản 2, tiền 50000, business_date 02/05 nhưng được nhận 04/05.

Vùng raw có bao nhiêu lần nhận sau hai lô? Kết quả cuối theo ngày và tổng là gì? Cần xử lý lịch sử lỗi E4 phiên bản 1 thế nào để không tính nó như một sự kiện hiện hành thiếu mãi mãi?

### Bài 5: Dọn tệp cũ

Một lifecycle rule định xóa mọi tệp dữ liệu đã hơn 30 ngày theo ngày tạo. Bảng đang giữ snapshot có thể tham chiếu các tệp đó.

Vì sao tuổi object chưa đủ để quyết định xóa? Cần xem metadata, reader, snapshot và mục tiêu khôi phục nào? Vì sao không tự xóa tệp ngoài cơ chế quản lý bảng?

## 15. Gợi ý tự đối chiếu

**Bài 1:** Tên prefix chưa thực thi giới hạn quyền. Cần xem policy storage, quyền qua catalog/engine, bảng/view và đường đọc hoặc xuất trực tiếp. Có thể sửa bằng cơ chế nền tảng đủ bảo đảm ở cùng dịch vụ hoặc tách tài nguyên nếu cần; số dịch vụ không tự quyết định mức bảo vệ. Nghiệm thu bằng các danh tính kiểm thử trong phạm vi cho phép.

**Bài 2:** Có bốn event ID kỳ vọng, ba hợp lệ, tổng tính được 450000. E4 chưa có tiền hợp lệ nên chưa biết tổng đầy đủ. Độ bao phủ event ID đủ điều kiện là 75%, không phải tỷ lệ số tiền; không được gán giá trị tiền cho phần chưa biết.

**Bài 3:** Cần xác minh semantics của rename/move, nhiều object và cập nhật đồng thời trên dịch vụ cụ thể. Có thể ghi phiên bản riêng, kiểm tra rồi công bố tham chiếu được quản lý đến manifest; hoặc dùng commit/snapshot bảng phù hợp và bước công bố. Consumer đọc phiên bản được chỉ định, không quét cả khu vực đang ghi hoặc chọn thư mục tùy ý.

**Bài 4:** Raw có sáu lần nhận. Hiện hành hợp lệ có bốn event ID: ngày 01/05 là 300000, ngày 02/05 là 200000, tổng 500000. Giữ dấu vết lỗi phiên bản 1 theo vòng đời và đánh dấu quan hệ giải quyết/thay thế; mô hình hiện hành dùng phiên bản 2 theo hợp đồng. Ngày nghiệp vụ 02/05 mới là partition đầu ra cần cập nhật, không phải 04/05.

**Bài 5:** Một tệp cũ có thể vẫn thuộc snapshot hoặc trạng thái hiện hành của bảng. Cần xét những phiên bản được giữ, reader đang dùng, metadata tham chiếu và chính sách phục hồi. Dùng cơ chế bảo trì/dọn tệp tương thích giao thức cùng quy tắc vòng đời đã xác định. Xóa tùy ý có thể làm bảng mất dữ liệu dù catalog vẫn coi tệp là hợp lệ.

## 16. Ghi nhớ

Vùng thô, chuẩn hóa và đã công bố là các ranh giới trách nhiệm về dữ liệu, quyền và vòng đời. Tên thư mục không tạo ra những bảo đảm đó; manifest, schema, khóa, kiểm tra, giao thức bảng và cơ chế công bố mới hiện thực chúng.

Thiết kế storage cần giúp lần theo dữ liệu, xử lý lại đúng phạm vi, giữ người đọc khỏi đầu ra ghi dở và dọn dữ liệu mà không phá khả năng sử dụng/khôi phục. Khi các ranh giới này được quản lý cùng Spark, dbt, điều phối và DataOps, data lake hoặc lakehouse mới trở thành nền tảng có thể vận hành và giải thích được.