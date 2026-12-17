# Bảo vệ dữ liệu thô phục vụ truy vết và tái xử lý

Một phép biến đổi có thể được sửa nhanh, nhưng dữ liệu cần để tính lại không còn thì kết quả quá khứ vẫn khó khôi phục. Ngược lại, giữ mọi tệp nguồn mà không có quyền, metadata hoặc thời hạn cũng tạo ra một kho dữ liệu khó quản lý và có thể bị sử dụng ngoài phạm vi cho phép.

Bảo vệ dữ liệu thô là giữ được đầu vào cần thiết, cùng bằng chứng về nguồn và lần tiếp nhận, trong điều kiện truy cập, toàn vẹn, lưu giữ và phục hồi đã xác định. Trong Data Engineering, lớp này hỗ trợ kho dữ liệu, lakehouse và pipeline theo lô hoặc thời gian thực. dbt, Spark, bộ điều phối, kiểm tra chất lượng, lineage và DataOps cần liên kết được đầu ra với phần dữ liệu thô thực sự đã dùng.

## 1. Kết quả cần đạt sau bài học

Sau bài học, bạn có thể:

- Xác định dữ liệu thô cần giữ và những trường phải hạn chế ngay khi tiếp nhận.
- Thiết kế metadata để truy từ một chỉ số về nguồn, phạm vi và phiên bản đầu vào.
- Phân biệt tính toàn vẹn byte, tính đầy đủ và tính đúng nghiệp vụ.
- Thiết kế quyền, chống ghi đè, mã hóa và lưu giữ theo mục tiêu cụ thể.
- Lập quy trình replay có phiên bản, kiểm tra và cách công bố an toàn.
- Kiểm chứng phục hồi bằng dữ liệu thay vì chỉ bằng việc tệp còn tồn tại.

## 2. Dữ liệu thô có nghĩa gì trong một hợp đồng dữ liệu?

### 2.1. Chọn ranh giới tiếp nhận

“Raw” có thể là:

- Payload sự kiện đã được nền truyền giao tới.
- Nội dung tệp đối tác cung cấp.
- Ảnh chụp một bảng tại mốc nguồn.
- Dòng thay đổi CDC cùng metadata thao tác và vị trí đọc.
- Kết quả một lần gọi API cùng cursor và phạm vi đã được phép lấy.

Cần ghi rõ giữ biểu diễn nào. Dữ liệu trong cơ sở dữ liệu nguồn có thể khác tệp xuất, payload đã giải mã hoặc thông điệp bao bọc. Không gọi bản đã bỏ trường và đổi kiểu là bản gốc từng byte nếu điều đó không đúng.

### 2.2. Raw không có nghĩa giữ mọi thứ

Một số trường không cần thiết hoặc không được phép đưa vào nền tảng. Có thể phải giảm trường, loại bí mật, che hoặc biến đổi ở ranh giới tiếp nhận theo chính sách được áp dụng.

Nếu có xử lý đó, ghi rõ phiên bản quy tắc và giới hạn replay. Một khi trường đã không được lưu, không thể hứa tính lại những chỉ số cần chính trường ấy, trừ khi còn một nguồn hợp lệ khác.

Mục tiêu là giữ đủ đầu vào cho nhu cầu được xác định trong phạm vi quyền và thời hạn, không phải thu thập tối đa để phòng mọi câu hỏi có thể xuất hiện.

### 2.3. Raw có thể chứa bản sao hoặc dữ liệu chưa hợp lệ

Một nguồn giao nhận ít nhất một lần có thể gửi lại cùng sự kiện. Lớp raw có thể giữ những lần nhận đó để truy vết, miễn hợp đồng nói rõ grain là lần nhận hay sự kiện nguồn.

Bản ghi chưa parse được cũng có thể cần được cách ly để điều tra. Phải có quyền, metadata và quy trình xử lý. Chỉ chuyển lỗi sang một thư mục rồi bỏ quên không tạo ra khả năng phục hồi.

## 3. Hai mục tiêu: truy vết và tái xử lý

| Mục tiêu | Câu hỏi cần trả lời | Bằng chứng cần có |
|---|---|---|
| Truy vết | Kết quả này đến từ đâu và qua những lần xử lý nào? | Định danh nguồn, phạm vi, phiên bản, mã logic, lần chạy và lần công bố |
| Tái xử lý | Có thể tính lại một kết quả hoặc áp logic mới trên lịch sử không? | Đầu vào còn đủ, schema đọc được, phụ thuộc có phiên bản và cơ chế ghi an toàn |

Hai mục tiêu hỗ trợ nhau nhưng không đồng nghĩa. Một đường lineage có tên bảng nguồn không chứng minh tệp lịch sử còn tồn tại. Một thư mục giữ nhiều tệp không giúp giải thích kết quả nếu không biết lần chạy đã đọc những tệp nào.

Có thể cần hai chế độ tái xử lý:

- **Tái hiện:** dùng cùng đầu vào, logic và tham số để đối chiếu kết quả cũ.
- **Tính lại theo thay đổi:** chủ đích áp logic, nguồn chỉnh sửa hoặc mốc biết mới để tạo phiên bản kết quả mới.

Cần ghi mục đích rõ để phân biệt sai khác ngoài ý muốn với thay đổi được mong đợi.

## 4. Metadata biến tệp thành đầu vào có thể quản lý

### 4.1. Những thông tin cần xem xét

| Nhóm metadata | Ví dụ nội dung |
|---|---|
| Nguồn | Hệ thống, namespace, đối tượng, giao diện và chủ sở hữu |
| Định danh tiếp nhận | Batch, sự kiện, tệp nguồn hoặc manifest có khóa ổn định |
| Phạm vi | Cursor/vị trí đầu-cuối, phân vùng nguồn, snapshot hoặc bộ lọc đã áp dụng |
| Thời gian | Thời gian nguồn nếu có, thời gian nhận và thời gian công bố raw |
| Schema | Phiên bản schema, định dạng, encoding và codec |
| Toàn vẹn | Byte, checksum theo ranh giới được định nghĩa và trạng thái xác minh |
| Đầy đủ | Manifest, số đối tượng hoặc phạm vi nguồn được xác nhận |
| Biến đổi tiếp nhận | Trường bị loại, quy tắc che/chuẩn hóa và phiên bản |
| Vị trí | Định danh đối tượng/tệp hoặc snapshot mà engine đọc được |
| Quản trị | Phân loại, quyền, thời hạn và trạng thái vòng đời |

Không phải mọi nguồn cung cấp đầy đủ các trường trên. Những phần chưa có cần được ghi là chưa biết hoặc giới hạn, không tự điền một giá trị giả rồi dùng làm bằng chứng.

### 4.2. Ví dụ manifest học tập

Manifest sau là cấu trúc minh họa, không phải một giao thức nhà cung cấp. Các giá trị checksum trong dấu ngoặc là chỗ điền digest thực, không phải digest hợp lệ đã được tính:

```json
{
  "dataset": "orders_change_events",
  "capture_id": "orders-capture-0042",
  "source_namespace": "training-source",
  "source_range": {
    "start_inclusive": "1000",
    "end_exclusive": "1100"
  },
  "schema_version": "orders.v3",
  "capture_transform_version": "intake.v2",
  "record_count_observed": 100,
  "objects": [
    {
      "object_id": "raw/orders/capture-0042/part-a",
      "checksum_algorithm": "sha256",
      "checksum": "<digest-of-stored-bytes-a>"
    },
    {
      "object_id": "raw/orders/capture-0042/part-b",
      "checksum_algorithm": "sha256",
      "checksum": "<digest-of-stored-bytes-b>"
    }
  ]
}
```

Số 100 là số bản ghi đã quan sát trong fixture manifest, không tự được suy ra bằng phép trừ cursor 1100–1000. Cursor nguồn có thể không liên tục hoặc không tăng theo đơn vị bản ghi. Cần hiểu semantics của giao diện.

Manifest không nên chứa token, mật khẩu hoặc payload nhạy cảm không cần thiết. Metadata cũng cần quyền vì có thể tiết lộ nguồn, định danh hoặc cấu trúc hệ thống.

### 4.3. Chọn grain của manifest

Một manifest có thể đại diện một lần nạp hữu hạn, một phạm vi nguồn hoặc một phiên bản tập dữ liệu. Nếu chạy lại cùng phạm vi, cần biết đó là cùng capture, một bản đọc lại để đối soát hay một phiên bản nguồn đã sửa.

Không dùng tên ngẫu nhiên mới mỗi lần rồi coi mọi capture là dữ liệu nghiệp vụ mới. Đồng thời, không gộp hai capture khác nhau chỉ vì số dòng giống nhau.

## 5. Toàn vẹn byte, đầy đủ và đúng nghiệp vụ là ba điều khác nhau

### 5.1. Checksum phát hiện điều gì?

Checksum tính trên byte đã lưu giúp so sánh việc sao chép, đọc lại hoặc phát hiện nội dung thay đổi so với giá trị tham chiếu được giữ. Cần ghi rõ tính trên dữ liệu nén, dữ liệu đã giải mã hay một biểu diễn chuẩn khác.

Nếu chỉ đổi encoding, thứ tự JSON hoặc codec, byte có thể khác dù giá trị logic tương đương. Ngược lại, giữ đúng byte từ nguồn không chứng minh nguồn đã tạo giá trị nghiệp vụ đúng.

Checksum không tự chứng minh tính xác thực của nguồn hoặc bảo vệ trước mọi sửa đổi có chủ đích nếu người sửa cũng có thể thay manifest và digest. Cần quyền và bảo vệ metadata cùng nội dung; xác thực nguồn là một trách nhiệm riêng theo thiết kế.

### 5.2. Đầy đủ cần một tập kỳ vọng

Muốn biết đã nhận đủ một lô, cần manifest nguồn, phạm vi vị trí, tín hiệu hoàn tất hoặc một cơ chế tham chiếu đáng tin. Số dòng không đổi chưa chứng minh tập khóa không bị thiếu/thừa.

Một tệp có checksum đúng nhưng chỉ là một trong hai tệp cần nhận vẫn chưa hoàn chỉnh. Một lô có đủ số dòng nhưng thiếu một đơn và thừa một bản sao khác cũng có thể sai phạm vi.

### 5.3. Dữ liệu gốc vẫn có thể sai nghĩa

Đơn vị tiền sai, timestamp thiếu múi giờ hoặc mã trạng thái đổi nghĩa đều có thể được lưu nguyên vẹn. Kiểm tra chất lượng và hợp đồng nguồn phải phát hiện những điều có ảnh hưởng; raw không phải nhãn “đúng tuyệt đối”.

Giữ raw giúp điều tra và sửa phép biến đổi, nhưng không tạo lại thông tin nguồn chưa từng cung cấp. Nếu nguồn chỉ xuất trạng thái hiện tại, không thể mặc định raw có mọi phiên bản đã mất trước lần xuất.

## 6. Quyền và chống ghi đè có chủ đích

### 6.1. Phân biệt vai trò

Một thiết kế có thể tách:

- Thành phần tiếp nhận được phép tạo đối tượng và metadata theo phạm vi.
- Thành phần biến đổi được đọc những tập cần thiết, không tự sửa raw.
- Người vận hành có quyền điều tra được giới hạn và ghi dấu vết.
- Thành phần vòng đời được xóa hoặc chuyển trạng thái theo chính sách.
- Người dùng phân tích chủ yếu đọc lớp nghiệp vụ/tiêu thụ phù hợp.

Đây là nguyên tắc phân trách nhiệm, không bắt buộc tạo một tài khoản riêng cho mọi bước nhỏ. Chọn ranh giới có tác dụng kiểm soát và vận hành được.

### 6.2. Dữ liệu thêm nối tiếp và định danh ổn định

Thay vì ghi đè cùng vị trí tệp mà không có dấu vết, có thể dùng capture hoặc phiên bản riêng, rồi công bố manifest đúng. Nếu nhận tệp sửa từ nguồn, giữ quan hệ giữa bản trước và bản sửa theo thời hạn được phép.

Khả năng versioning hoặc khóa ghi của lưu trữ có thể hỗ trợ bảo vệ, nhưng phải kiểm tra cấu hình, phạm vi và quyền có thể vượt qua. Không coi bật một tùy chọn là đã giải quyết mọi sửa/xóa ngoài ý muốn.

### 6.3. Bất biến có thời hạn không đồng nghĩa không bao giờ xóa

Một số nhu cầu có thể dùng cơ chế chống sửa trong một khoảng. Phải phù hợp chính sách lưu giữ và yêu cầu xử lý dữ liệu của sản phẩm. Không đặt bất biến vô hạn theo mặc định rồi mới tìm cách xử lý khi cần kết thúc vòng đời.

Nếu có yêu cầu sửa hoặc xóa theo chính sách, cần quy trình cho cả lịch sử, bản sao, metadata và đầu ra liên quan trong phạm vi đó. “Raw không được sửa” không phải lý do bỏ qua chính sách áp dụng.

## 7. Mã hóa và quản lý khả năng đọc lại

### 7.1. Mã hóa không thay quyền

Mã hóa khi truyền và khi lưu có thể bảo vệ dữ liệu trong những phạm vi thiết kế. Một người có quyền đọc cùng quyền dùng khóa vẫn có thể truy cập dữ liệu, nên quyền, cấp thông tin xác thực và audit vẫn cần được quản lý.

Cache, checkpoint, log và vùng cách ly cũng có thể chứa dữ liệu raw hoặc bản dẫn xuất. Không chỉ bảo vệ nơi lưu chính rồi bỏ những bản sao vận hành ngoài phạm vi.

### 7.2. Khóa mã hóa là một phụ thuộc phục hồi

Tệp còn tồn tại nhưng khóa không còn truy cập được có thể khiến replay không thực hiện được. Cần biết vòng đời, xoay khóa, quyền phục hồi và sự phụ thuộc vào dịch vụ quản lý khóa.

Thử đọc lại dữ liệu cũ sau thay đổi khóa/cấu hình theo kịch bản phù hợp. Không giữ bí mật giải mã trong manifest hoặc log để “tiện phục hồi”.

Nếu chính sách xóa sử dụng cơ chế liên quan đến khóa, phải hiểu phạm vi dữ liệu cùng chịu ảnh hưởng và điều kiện thực thi. Không mặc định mọi cấu hình mã hóa đều có cùng khả năng xử lý vòng đời.

## 8. Lưu giữ, sao lưu và khả năng phục hồi

### 8.1. Chọn thời hạn từ nhu cầu và ràng buộc

Các yếu tố gồm:

- Khoảng cần truy vết hoặc tái tính toán.
- Thời gian phát hiện sai sót và xử lý sự cố.
- Chu kỳ nghiệp vụ và dữ liệu đến muộn.
- Quyền sử dụng, phân loại và chính sách lưu giữ.
- Chi phí lưu, truy xuất và vận hành.
- Khả năng lấy lại từ nguồn sau khi raw hết hạn.

Không có thời hạn chung cho mọi tập dữ liệu. Các trường hoặc nhóm dữ liệu khác nhau có thể có thời hạn khác, với cách quản lý phù hợp.

### 8.2. Chuyển lớp lưu ảnh hưởng thời gian replay

Một lớp lưu ít truy cập có thể cần quy trình hoặc thời gian lấy lại, và có thể có chi phí riêng. Nếu RTO của replay ngắn, thời gian khôi phục dữ liệu phải nằm trong kế hoạch.

Số byte lưu rẻ không đủ nếu mỗi lần điều tra mất nhiều thời gian chờ. Cần đo thời gian từ yêu cầu phục hồi tới dữ liệu có thể đọc và đầu ra được kiểm chứng, không chỉ thời gian bắt đầu job.

### 8.3. Bản sao không tự thay sao lưu và kiểm chứng

Nhân bản có thể hỗ trợ một số lỗi hạ tầng nhưng cũng có thể phản ánh thao tác xóa hoặc ghi sai theo cơ chế của hệ thống. Versioning, bản sao lưu hoặc snapshot có giới hạn và vòng đời riêng.

Cần xác định RPO: có thể mất phạm vi dữ liệu nào theo mục tiêu; và RTO: khi nào dữ liệu cùng khả năng phục vụ được khôi phục. Thử phục hồi vào môi trường phù hợp và đối chiếu nội dung trước khi coi kế hoạch đã được chứng minh.

### 8.4. Kết thúc vòng đời có dấu vết

Khi dữ liệu hết hạn, cần dọn theo chính sách và ghi được phạm vi đã xử lý. Nếu metadata vẫn được giữ, phải phù hợp quyền và không vô tình giữ lại nội dung đáng lẽ đã kết thúc vòng đời.

Một yêu cầu replay vượt thời hạn có thể không còn khả thi. Sản phẩm cần công bố giới hạn này trước, thay vì hứa giữ mọi lịch sử rồi phụ thuộc vào may mắn còn một bản sao.

## 9. Đủ điều kiện replay cần nhiều hơn payload

| Điều kiện | Vì sao cần |
|---|---|
| Đầu vào còn đủ và đọc được | Tệp thiếu hoặc không giải mã được làm tái xử lý không hoàn chỉnh |
| Schema và cách parse có phiên bản | Cùng byte có thể được đọc sai nếu đổi kiểu hoặc đơn vị |
| Khóa sự kiện và phiên bản | Chống trùng, xử lý thứ tự và cập nhật/xóa |
| Mốc chốt hoặc snapshot | Xác định phần dữ liệu đã biết của lần công bố |
| Logic và cấu hình có phiên bản | Phân biệt tái hiện với áp quy tắc mới |
| Dữ liệu tham chiếu phù hợp | Không dùng phân loại hiện tại thay lịch sử ngoài chủ đích |
| Tài nguyên và thời gian | Replay phải có khả năng hoàn tất và không phá dịch vụ hiện tại |
| Đầu ra ghi an toàn | Không cộng lại hoặc phát hành lại tác động nghiệp vụ ngoài ý muốn |

Ví dụ, nguồn giữ sự kiện đúng nhưng bảng tỷ giá chỉ có giá trị hiện tại thì chưa chắc tái hiện được một phép tính dùng tỷ giá quá khứ. Một thông báo cũ được replay cũng không có nghĩa được gửi lại email hoặc cập nhật hệ thống ngoài một lần nữa.

Cần tách phép tính dữ liệu khỏi tác động bên ngoài hoặc có cơ chế kiểm soát tương ứng. Nhãn exactly once trong một thành phần không tự bảo đảm mọi tác động đầu cuối.

## 10. Quy trình tiếp nhận và công bố raw

```mermaid
flowchart LR
    A[Nguồn được phép thu thập] --> B[Tiếp nhận và metadata phạm vi]
    B --> C[Kiểm tra toàn vẹn và điều kiện hoàn tất]
    C --> D[Đối tượng raw/cách ly theo chính sách]
    D --> E[Manifest hoặc snapshot được công bố]
    E --> F[Biến đổi và kiểm tra]
    F --> G[Lớp phục vụ]
    H[Quyền, lưu giữ và audit] -.-> B
    H -.-> D
    H -.-> E
```

### 10.1. Tránh dữ liệu nửa chừng

Có thể ghi tệp theo capture riêng, xác minh rồi công bố manifest hoặc dùng giao thức bảng phù hợp. Người đọc phải có cách nhận diện tập đã hoàn tất, không chỉ quét mọi tệp đang xuất hiện trong vị trí.

Nếu lỗi trước công bố, tệp dở hoặc không được tham chiếu cần đường xử lý. Không tự coi chúng đã thành dữ liệu chính thức, cũng không xóa chúng tùy tiện nếu chưa biết tác vụ còn ghi.

### 10.2. Idempotency có hai grain

- **Lần tiếp nhận/capture:** thử lại cùng thao tác không đăng ký một tập hoàn chỉnh hai lần ngoài thiết kế.
- **Sự kiện nghiệp vụ:** bản gửi lại có thể xuất hiện ở nhiều capture; downstream cần nhận diện theo định danh sự kiện nguồn.

Raw giữ nhiều lần nhận là lựa chọn hợp lệ nếu hợp đồng nói rõ. Điều không hợp lệ là downstream đếm mọi lần nhận thành sự kiện mới khi yêu cầu là sự kiện duy nhất.

## 11. Quy trình tái xử lý có thể kiểm chứng

1. **Nêu mục đích.** Tái hiện kết quả cũ, sửa lỗi logic hay nhận thêm dữ liệu hồi tố?
2. **Chọn phạm vi.** Snapshot, manifest, vị trí nguồn và mốc chốt nào?
3. **Xác nhận quyền và khả năng truy cập.** Dữ liệu còn trong thời hạn, schema/khóa giải mã/nguồn tham chiếu có sẵn không?
4. **Chuẩn bị phiên bản logic.** Giữ tham số, múi giờ, kiểu tiền và phụ thuộc liên quan.
5. **Tính vào đầu ra ứng viên.** Tách khỏi kết quả đang phục vụ theo cơ chế phù hợp.
6. **Kiểm tra.** Khóa, số lượng, phiên bản, giá trị, phần cách ly và các điều kiện nghiệp vụ.
7. **So chênh lệch.** Phân loại phần được mong đợi và phần chưa giải thích được.
8. **Công bố.** Thay phạm vi hoặc chuyển phiên bản an toàn, quản lý đồng thời và downstream.
9. **Ghi bằng chứng.** Manifest đầu vào, mã logic, kiểm tra, mục đích, người/chủ sở hữu và phiên bản đầu ra.

Không nhất thiết mọi replay cần một quy trình thủ công. Có thể tự động hóa trong phạm vi đã có hợp đồng và kiểm soát, nhưng không bỏ qua các điều kiện bắt buộc của dữ liệu hoặc việc công bố.

## 12. Vai trò của dbt, Spark và DataOps

Spark có thể thực hiện parse, chuẩn hóa và replay với dữ liệu phân tán. Cần dùng kết nối, schema và cấu hình đã xác định; đọc được tệp không chứng minh nguồn đầy đủ hoặc thuộc đúng mốc chốt.

dbt có thể quản lý mô hình biến đổi, phụ thuộc và kiểm tra trên các lớp được engine hỗ trợ. Tái chạy một mô hình với nguồn hiện tại không tự tái hiện một báo cáo lịch sử; phải cung cấp đúng phiên bản đầu vào và tham số.

Bộ điều phối truyền phạm vi và theo dõi lần thử. DataOps nối quản lý phiên bản, triển khai, metric, cảnh báo và runbook. Lineage cần liên kết được tới manifest/snapshot cụ thể hoặc bằng chứng tương đương, thay vì chỉ tên một thư mục raw không có phiên bản.

Nên theo dõi tỷ lệ capture không hoàn tất, checksum không khớp, nguồn bị trễ, bản ghi không parse, thời gian lấy lại dữ liệu và kết quả thử phục hồi. Ngưỡng cần gắn với hành động và chủ sở hữu.

## 13. Bài tập thiết kế bảo vệ raw

### 13.1. Đề bài

Một pipeline giả định nhận hai tệp trong mỗi capture. Đối với capture C42:

- Manifest nguồn xác nhận hai tệp A và B thuộc cùng phạm vi đã chốt.
- A đã được lưu và checksum đọc lại khớp tham chiếu.
- B chưa tới do kết nối gián đoạn.
- Tệp A có 60 bản ghi; tệp B theo manifest có 40 bản ghi. Những số này là số lượng do manifest cung cấp, không suy từ cursor.
- Trong 100 bản ghi nguồn có một bản gửi lại của cùng sự kiện đã xuất hiện trong capture trước. Hợp đồng raw giữ lần tiếp nhận; bảng nghiệp vụ chỉ tính sự kiện duy nhất.
- Một tác vụ muốn công bố raw ngay khi thấy A, xóa bản A cũ mỗi lần thử lại và dùng thời điểm chạy hiện tại làm `event_time` cho mọi bản ghi replay.

Hãy:

1. Capture C42 đã đủ điều kiện công bố là hoàn tất chưa?
2. Checksum A khớp đã chứng minh những điều gì và chưa chứng minh điều gì?
3. Nêu cách quản lý bản gửi lại ở raw và downstream.
4. Phân tích các đề xuất ghi đè A và thay `event_time` khi replay.
5. Liệt kê ít nhất năm metadata cần giữ cho truy vết/tái xử lý.
6. Đề xuất ba kiểm tra phục hồi trước khi bàn giao.

### 13.2. Phần tự đối chiếu

**Câu 1:** Chưa. Manifest yêu cầu A và B, hiện thiếu B. Có thể giữ trạng thái đang tiếp nhận hoặc dữ liệu một phần theo giao diện đã định nghĩa, nhưng không tuyên bố capture hoàn chỉnh. Nếu sản phẩm cho phép dữ liệu tạm thời, phải thể hiện trạng thái và giới hạn đó.

**Câu 2:** Checksum khớp hỗ trợ xác nhận byte A ở ranh giới tính đã khớp tham chiếu. Nó không chứng minh B đã tới, phạm vi nguồn đầy đủ ngoài manifest, hay giá trị trong A đúng nghiệp vụ. Cũng cần bảo vệ tham chiếu checksum và provenance.

**Câu 3:** Raw có thể giữ lần nhận theo hợp đồng. Bảng nghiệp vụ phải chống trùng bằng định danh sự kiện và namespace phù hợp, không coi 100 dòng nhận là 100 sự kiện mới duy nhất. Không đủ dữ kiện để tính tổng sự kiện duy nhất của toàn lịch sử vì chưa biết các capture khác; bài chỉ cho một bản gửi lại trong C42.

**Câu 4:** Ghi đè không có phiên bản hoặc bằng chứng có thể mất khả năng biết đầu vào cũ và xử lý lỗi giữa chừng. Thử lại nên giữ capture/định danh ổn định cùng cơ chế công bố an toàn. Dùng giờ chạy làm event time làm sai thời gian nghiệp vụ và có thể chuyển sự kiện sang kỳ khác. Có thể ghi riêng `reprocessed_at`, nhưng không thay mốc gốc ngoài chủ đích đã định nghĩa.

**Câu 5:** Nguồn/namespace, capture id, manifest, vị trí từng tệp, checksum cùng ranh giới tính, schema/codec/encoding, phạm vi nguồn, thời gian nhận, biến đổi tiếp nhận, phiên bản logic và mốc chốt. Chọn các trường thật sự có nghĩa với nguồn; không tự bịa thông tin thiếu.

**Câu 6:** Khôi phục đủ A/B và kiểm tra toàn vẹn; parse đúng schema và các kiểu biên; tái chạy giữ event time và tổng/khóa đúng; thử lại không nhân nghiệp vụ; công bố không để người đọc thấy tập dở; xác nhận quyền/khóa giải mã và thời gian phục hồi. Cần dữ liệu và điều kiện thử phù hợp phạm vi bảo đảm.

## 14. Câu hỏi tự kiểm tra

- Vì sao lưu nguyên byte vẫn có thể chưa đủ tái hiện một phép biến đổi?
- Raw giữ lần tiếp nhận khác raw giữ sự kiện duy nhất như thế nào?
- Một checksum và một manifest nguồn hỗ trợ hai mục tiêu khác nhau ra sao?
- Khi nào cần giữ phiên bản dữ liệu tham chiếu ngoài payload nguồn?
- Tại sao vòng đời khóa mã hóa và schema là một phần của kế hoạch phục hồi?
- Những giới hạn nào phải được công bố khi dữ liệu đã hết thời hạn lưu giữ?

Bảo vệ raw có giá trị khi dữ liệu còn đọc được, có provenance và nằm trong một vòng đời được quản lý. Khi giữ đúng đầu vào, metadata và cơ chế truy cập, nhóm có thể truy từ kết quả về nguồn, tái xử lý với mục đích rõ ràng và kiểm chứng việc phục hồi mà không đánh đổi quyền hoặc ngữ nghĩa dữ liệu.