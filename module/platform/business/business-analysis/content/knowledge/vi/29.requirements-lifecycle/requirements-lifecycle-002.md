# Quản lý phiên bản và đường cơ sở của tập yêu cầu đã được phê duyệt

Một nhóm có thể đang đọc tài liệu yêu cầu phiên bản 3, kiểm thử theo bảng quyết định phiên bản 2 và xây dựng từ một bản cấu hình khác. Từng tệp đều tồn tại, nhưng không ai biết tập nào đã được thống nhất. Khi phát hiện một phiếu được giao sai cấp, câu hỏi “chúng ta đã phê duyệt điều gì?” trở nên khó trả lời.

Quản lý phiên bản giúp nhận diện các trạng thái nội dung theo thời gian. Đường cơ sở giúp chỉ rõ một tập phiên bản nhất quán được chọn làm căn cứ cho một mục đích và được kiểm soát khi thay đổi. Hai việc này hỗ trợ trao đổi, ước lượng, thực hiện, kiểm chứng và giải thích lịch sử; chúng không làm yêu cầu bất biến mãi mãi.

Trong Business Analysis, BA giúp giữ nguồn yêu cầu, phạm vi, thay đổi và liên kết đến mô hình, dữ liệu cùng bằng chứng. Quyền phê duyệt, quyền triển khai và quyền duyệt một giao dịch phải được xác định riêng theo tổ chức. Bài sử dụng tình huống duyệt phiếu giả lập; mọi mã phiên bản, bản ghi phê duyệt, đường cơ sở và diễn biến bổ sung là học liệu, không phải quyết định đã được thực hiện cho một doanh nghiệp thật.

## 1. Phân biệt bốn đối tượng thường bị gọi chung là “bản mới nhất”

| Đối tượng | Câu hỏi nó trả lời | Ví dụ học tập |
|---|---|---|
| Mục yêu cầu | Đang nói đến nghĩa vụ nào? | RQ-03: phân cấp dưới 20 triệu |
| Phiên bản của mục | Nội dung và thuộc tính của mục ở trạng thái nào? | RQ-03@v1 |
| Cấu hình/tập phiên bản | Những mục phiên bản nào được chọn cùng nhau? | RQ-01@v1, RQ-02@v1, RQ-03@v1, RQ-04@v1 |
| Đường cơ sở | Tập nào được giữ ổn định, kiểm soát thay đổi và dùng làm căn cứ cho mục đích xác định? | BL-REQ-01 tham chiếu chính xác tập mục đã chọn |

Theo IREB, baseline là một cấu hình ổn định được kiểm soát thay đổi; requirements baseline là đường cơ sở cho một tập yêu cầu. Cấu hình nhận diện những mục có quan hệ logic, với phiên bản xác định của từng mục. [IREB — CPRE Glossary](https://cpre.ireb.org/en/downloads-and-resources/glossary)

Trong phạm vi bài này, đường cơ sở của tập yêu cầu đã phê duyệt phải cho biết rõ nội dung nào nằm trong tập và phê duyệt nào áp dụng cho chính tập đó. Một bản chụp để trao đổi hoặc một commit lưu công việc đang làm có thể có ích, nhưng chưa tự là đường cơ sở được phê duyệt.

### Số phiên bản không phải trạng thái phê duyệt

RQ-03@v2 có thể là bản nháp đang tranh luận, trong khi RQ-03@v1 vẫn thuộc đường cơ sở đã được chọn. “v2 lớn hơn v1” chỉ cho biết cách đặt phiên bản, không chứng minh v2 đúng, được chấp thuận hay đã có hiệu lực.

Tên tệp như “final”, “approved-latest” hoặc “bản cuối mới” cũng chưa đủ căn cứ. Cần liên kết nội dung xác định với bản ghi quyết định, phạm vi và người/vai trò có quyền thực tế.

Không bắt buộc dùng cách đánh số v1/v2. Có thể dùng hệ thống phiên bản hoặc định danh khác nếu các bên tìm đúng nội dung, so được thay đổi và không nhầm bản đang làm với bản đã được chọn.

### Bản yêu cầu khác bản thực hiện

Một build hoặc cấu hình có thể được tạo từ một đường cơ sở nhưng thực hiện sai nó. Ngược lại, build có thể đã đổi trong khi hồ sơ yêu cầu chưa được cập nhật.

Cần giữ liên kết giữa:

```text
Đường cơ sở yêu cầu
    -> mô hình/thiết kế/hợp đồng dữ liệu tương ứng
    -> bản thực hiện và cấu hình
    -> ca, lần chạy và bằng chứng.
```

Liên kết “thực hiện theo BL-REQ-01” là một phát biểu cần được kiểm chứng, không phải bảo đảm mọi ca đã đúng.

## 2. Làm rõ trạng thái, hiệu lực và phạm vi

Một số trạng thái phục vụ các câu hỏi khác nhau:

| Khía cạnh | Ví dụ trạng thái cần phân biệt | Không được suy ra |
|---|---|---|
| Nội dung | Đang soạn, đang xem xét, có bản thay thế | Bản được sửa gần nhất là bản được phê duyệt |
| Quyết định yêu cầu | Chưa xác nhận, đã được phê duyệt trong phạm vi, bị từ chối | Được duyệt yêu cầu là đã được triển khai |
| Vai trò đường cơ sở | Đang được dùng làm căn cứ cho phạm vi nào, đã được thay thế ở phạm vi nào | Cũ là được xóa, hoặc chỉ có thể tồn tại một đường cơ sở cho mọi môi trường |
| Thực hiện | Chưa xây, đang thử, đã áp dụng ở môi trường/nhóm cụ thể | Đang chạy là có hiệu lực nghiệp vụ hợp lệ |
| Kiểm chứng | Chưa chạy, phù hợp, không phù hợp, chưa đủ bằng chứng | Có phê duyệt nội dung là mọi ca đã đạt |

Đây là các khía cạnh để thiết kế quản lý, không phải bộ trạng thái công cụ hay chuỗi ký duyệt bắt buộc của mọi dự án.

### Phê duyệt yêu cầu khác quyền duyệt phiếu

Một người xác nhận tập yêu cầu chưa tự có quyền duyệt phiếu tiền. Một Product Owner hoặc BA cũng không được suy quyền nghiệp vụ chỉ từ chức danh.

Các quy tắc của tình huống đã cho cấp duyệt theo số tiền. Bài chưa cho cơ cấu phê duyệt yêu cầu, hội đồng thay đổi, người quyết định triển khai hay người được sửa công việc đã tạo. Những quyền đó cần được tổ chức xác nhận; không tự điền một tên hoặc thêm một bước bắt buộc.

### Ba mốc thời gian khác nhau

Có thể cần giữ:

- Thời điểm nội dung được tạo hoặc sửa.
- Thời điểm quyết định phê duyệt tập nội dung được ghi nhận.
- Thời điểm và điều kiện áp dụng theo phạm vi đã được xác nhận.

Ngoài ra, bản thực hiện có thời điểm triển khai thực tế. Không tự coi bốn mốc là một.

Một yêu cầu được duyệt hôm nay có thể còn chờ việc thực hiện. Một bản được đưa vào môi trường thử hôm qua chưa tự được phép áp dụng với phiếu thật. Khi đọc lịch sử, cần biết phạm vi và căn cứ đã dùng tại thời điểm đó.

### Có thể có nhiều căn cứ cùng thời điểm, nhưng phải rõ phạm vi

Một nhóm thử bản ứng viên trong khi môi trường đang dùng bản đã được xác nhận là tình huống bình thường. Cần biết bản nào cho thử, bản nào cho phần đang vận hành và dữ liệu nào thuộc mỗi phạm vi.

Không dùng một nhãn “current” duy nhất để che việc các môi trường hoặc kênh dùng tập phiên bản khác nhau. Nếu có khác biệt chưa được dự kiến, ghi vấn đề và đối soát; không tự hợp thức hóa bằng cách đổi nhãn đường cơ sở.

## 3. Xác định phạm vi đường cơ sở yêu cầu

Các quy tắc được cung cấp cho ví dụ:

| Mã học tập | Nội dung đã xác nhận |
|---|---|
| RQ-01 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| RQ-02 | Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| RQ-03 | Phiếu hợp lệ, đủ chứng từ, dưới 20.000.000 đồng do trưởng bộ phận duyệt |
| RQ-04 | Phiếu hợp lệ, đủ chứng từ, từ 20.000.000 đồng do giám đốc duyệt |

Cần đo thời gian chờ và tỷ lệ sai cấp. Chưa có SLA, mục tiêu giảm, danh sách chứng từ, ngưỡng tiền tối đa hoặc cơ chế ủy quyền được cung cấp.

Các mã không phải mã chính sách thực tế. Trong bài, nguồn của nội dung là tình huống giả lập; dự án thật cần nguồn và vai trò xác nhận có căn cứ.

Có thể chọn đường cơ sở cho một phạm vi được mô tả rõ: yêu cầu định tuyến qua kênh đang xét, dữ kiện cần thiết và định nghĩa đo. Không cần đưa mọi ý tưởng tương lai của sản phẩm vào cùng đường cơ sở.

### Không giấu câu hỏi mở trong một tập “đã phê duyệt”

Ví dụ, nguồn chứng từ chưa xác minh được khác với đã xác nhận thiếu. Nếu chưa có hợp đồng xử lý, ghi câu hỏi riêng:

```text
OPEN-01:
  Nguồn nào xác nhận đủ/thiếu?
  Trạng thái chưa xác minh có thể đến theo đường nào?
  Quy tắc xử lý và trách nhiệm xác minh là gì?
  Bước áp dụng nào còn bị chặn?
```

Không tự đưa một đáp án “mặc định đủ” vào đường cơ sở để đóng câu hỏi.

Có thể phê duyệt một phạm vi giới hạn theo cơ chế dự án, nhưng giới hạn phải có thật và không bị hiểu như chấp thuận toàn quy trình. Nếu những phiếu ngoài miền vẫn có thể đi vào luồng, việc nói “ngoài phạm vi” chưa giải quyết nghĩa vụ xử lý.

Một đường cơ sở hẹp vẫn phải đủ nhất quán cho mục đích được nêu. Nó không phải lời chứng nhận toàn hệ thống đã đầy đủ.


## 4. Lập danh mục phiên bản thay vì chỉ gửi một thư mục

Một đường cơ sở cần một cách nhận diện chính xác tập nội dung. Có thể gọi đó là danh mục đường cơ sở, manifest hoặc cấu trúc tương đương trong công cụ.

Mẫu học tập:

```text
Mã đường cơ sở:
Mục đích và phạm vi:
Mốc thành lập:
Danh sách mục và phiên bản chính xác:
Vị trí có thể dựng lại nội dung:
Quan hệ phụ thuộc trong tập:
Mô hình, dữ liệu và ca tham chiếu:
Bản ghi phê duyệt cho tập:
Phạm vi/điều kiện áp dụng:
Những phần không thuộc tập và câu hỏi còn mở:
Đường cơ sở trước, nếu có:
Nơi chỉ ra bản thay thế ở từng phạm vi:
```

Một manifest không nhất thiết là tệp riêng. Công cụ có thể lưu một tập phiên bản được gắn nhãn. Điều cần đạt là người khác có thể dựng lại đúng tập, không dựa vào thư mục mà nội dung thay đổi theo ngày.

### Ví dụ BL-REQ-01

**Giả định học tập:** BL-REQ-01 đã có bản ghi AP-01 phê duyệt cho phạm vi lập kế hoạch và kiểm chứng được nêu trong bài. AP-01 là định danh giả lập; bài không tạo một phê duyệt thật, không chỉ định người có quyền trong tổ chức và không xác nhận áp dụng vận hành.

| Mục nằm trong tập yêu cầu | Phiên bản được chọn | Nội dung chính |
|---|---|---|
| RQ-01 | v1 | Kiểm tra số nguyên dương trước |
| RQ-02 | v1 | Trả thiếu chứng từ trước chọn cấp |
| RQ-03 | v1 | Trưởng bộ phận dưới 20 triệu khi đủ điều kiện |
| RQ-04 | v1 | Giám đốc từ 20 triệu khi đủ điều kiện |
| DATA-01 | v1 | Tiền theo đồng; dữ kiện tại lần đánh giá; cấp đầu khác cấp hiện tại |
| METRIC-01 | v1 | Định nghĩa sai cấp lần đầu và chờ của lần giao đầu theo phần 9 |

DATA-01 và METRIC-01 là **cụ thể hóa giả lập** để luyện quản lý tập phiên bản. Chúng không thêm SLA, quyền xem, chính sách lưu trữ hoặc thay RQ-01–RQ-04.

Thông tin liên quan được tham chiếu riêng:

| Tạo tác liên quan | Phiên bản | Vai trò |
|---|---|---|
| FLOW-01 | v1 | Diễn giải đúng thứ tự của RQ-01/RQ-02 và phân cấp |
| CASESET-01 | v1 | Danh mục ca và đáp án dựa trên tập yêu cầu |
| MAP-K1 | v1 | Ánh xạ dự kiến cho kênh K1 giả lập |
| QLOG-01 | v1 | Câu hỏi chưa thuộc nội dung đã được chốt, gồm OPEN-01 |

Tập yêu cầu và những tạo tác liên quan cần nhất quán về nghĩa, nhưng không gọi mọi tệp tham chiếu là một yêu cầu đã phê duyệt. Nếu dự án chọn quản lý chúng trong một cấu hình tổng hợp, cần ghi rõ loại mục, phiên bản và ý nghĩa phê duyệt của từng phần.

CASESET-01 có đáp án không có nghĩa các ca đã được chạy. MAP-K1 có phiên bản không có nghĩa đã được tích hợp hoặc đã đúng. Cần bằng chứng riêng.

### Không tham chiếu “bản mới nhất” cho tập đã chốt

Nếu manifest ghi “RQ-02 mới nhất”, một lần sửa tiếp có thể âm thầm đổi nghĩa BL-REQ-01 mà không thay mã đường cơ sở. Tập đó không còn dựng lại ổn định.

Cần tham chiếu phiên bản cố định hoặc một định danh nội dung bất biến tương đương. Một mã băm có thể giúp phát hiện nội dung bị thay, nhưng chưa chứng minh nội dung đúng hoặc được phê duyệt. Một tên cố định cũng không đủ nếu tệp bị ghi đè mà không giữ lịch sử.

Một mục xuất hiện hai phiên bản khác nhau trong cùng phạm vi phải được giải thích. Không vừa ghi RQ-04@v1 vừa dùng RQ-04@v2 cho cùng một quyết định mà không có điều kiện chọn rõ.

## 5. Liên kết phê duyệt với đúng tập nội dung

Một bản ghi phê duyệt cần đủ để trả lời:

| Câu hỏi | Thông tin cần giữ |
|---|---|
| Đã xem và chấp thuận điều gì? | Mã đường cơ sở hoặc danh mục phiên bản xác định |
| Ai xác nhận? | Danh tính/vai trò và căn cứ quyền theo cơ chế thực tế |
| Xác nhận cho mục đích nào? | Lập kế hoạch, phát triển, một phạm vi yêu cầu hoặc mục đích được nêu |
| Có điều kiện hoặc phần loại trừ không? | Nội dung, phạm vi và ảnh hưởng của điều kiện |
| Kết quả quyết định là gì? | Chấp thuận, yêu cầu sửa, chưa quyết định hoặc từ chối theo cách tổ chức dùng |
| Khi nào được ghi nhận? | Thời điểm và nguồn bản ghi |
| Bản áp dụng nào còn chờ? | Hiệu lực, việc thực hiện, kiểm chứng và quyền triển khai tương ứng |

Không tự yêu cầu mọi dự án có hội đồng thay đổi, nhiều chữ ký hoặc một biểu mẫu cứng. Cơ chế phải tương xứng với phạm vi, rủi ro và quyền hạn đã được xác nhận.

Phê duyệt có thể được lưu trong công cụ với danh mục phiên bản thay vì một tệp ký riêng. Cần kiểm tra bản ghi thực sự gắn với đúng tập, không chỉ một bình luận “OK” không rõ đang nói bản nào.

### “Có điều kiện” phải chỉ rõ phần đã được chấp thuận

Ví dụ, một quyết định cho phép tiếp tục thử trên dữ liệu đã chuẩn hóa trong môi trường thử chưa cho phép nhận dữ liệu nguồn thật chưa có hợp đồng.

Nếu còn điều kiện bắt buộc chưa giải quyết, không ghi toàn bộ là đã được duyệt vô điều kiện. Cần nói tập/phạm vi nào được chấp thuận, phần nào còn chờ và bước nào không được suy ra.

Một người không trả lời chưa tự được coi là đồng ý. Một người có mặt tại cuộc họp cũng không tự có quyền chấp thuận thay mọi bên liên quan.

### Nội dung đã duyệt không tự là nội dung đang chạy

Có thể có một đường cơ sở yêu cầu phù hợp nhưng bản thực hiện chọn sai tại ngưỡng. Kết luận cần là bản thực hiện không đáp ứng yêu cầu trong ca đã quan sát, không phải âm thầm sửa đường cơ sở cho giống hệ thống.

Ngược lại, một sửa lỗi mã để làm đúng RQ-04 không nhất thiết là thay quy tắc nghiệp vụ. Cần cập nhật liên kết bản thực hiện và bằng chứng; nếu mô hình/tài liệu diễn giải sai, sửa phiên bản đó theo cơ chế phù hợp.

## 6. Thay đổi có kiểm soát mà không ghi đè lịch sử

Quản lý yêu cầu cần cho phép thay đổi có lý do, giữ liên kết và phân tích ảnh hưởng. Một đường cơ sở hỗ trợ việc xác định tập đã được thống nhất, nhờ đó xem xét tác động của phần thêm, sửa hoặc bỏ. [SEBoK — Requirements Management](https://sebokwiki.org/wiki/Requirements_Management)

Một trình tự đề xuất:

1. Nêu thay đổi và đối tượng/phiên bản gốc.
2. Phân loại làm rõ, sửa lỗi thể hiện, thay đổi nghĩa vụ hay thay đổi hợp đồng dữ liệu.
3. So nội dung và xem ảnh hưởng đến mô hình, story, ca, nguồn, consumer, công việc mở.
4. Lấy xác nhận phù hợp với quyền và phạm vi thực tế.
5. Tạo các phiên bản mới, giữ nguồn cũ để dựng lại.
6. Chọn một tập ứng viên nhất quán; không tự gom mọi bản mới nhất.
7. Xác lập đường cơ sở mới khi đủ căn cứ và có quyết định tương ứng.
8. Liên kết việc thực hiện, kiểm chứng và phạm vi áp dụng; truyền đạt phần thay đổi có ý nghĩa.

Đây là cách tổ chức học tập, không phải yêu cầu ký duyệt thêm trong mọi thao tác của dự án. Không cần chờ một chu kỳ văn bản dài để làm rõ lỗi nếu cơ chế đã cho phép xử lý phù hợp. Vẫn cần biết điều gì thay đổi và căn cứ nào được giữ.

### Mỗi loại thay đổi có câu hỏi riêng

| Loại | Ví dụ | Cách xem xét |
|---|---|---|
| Sửa chữ không đổi nghĩa | Sửa lỗi chính tả | Giữ lịch sử theo công cụ/quy ước; không tự tạo phê duyệt nghiệp vụ mới |
| Làm rõ cách diễn đạt | Viết rõ “chưa chọn cấp” mà không đổi RQ-02 đã xác nhận | Kiểm tra không vô tình thêm/giảm nghĩa vụ, cập nhật nơi liên quan |
| Sửa mô hình thực hiện trái quy tắc | Bỏ dấu bằng khỏi nhánh trưởng bộ phận | Giữ RQ-03/RQ-04, sửa mô hình/ca/bản thực hiện theo ảnh hưởng |
| Đổi nghĩa dữ liệu | Kênh muốn gửi tiền theo triệu thay vì đồng | Cần hợp đồng, phiên bản, ánh xạ và thử consumer |
| Đề xuất đổi quy tắc | Chọn cấp trước chứng từ hoặc đổi ngưỡng | Không thuộc thay đổi được phép suy ra từ đề; cần nguồn có quyền xác nhận nếu dự án thật xem xét |

“Làm rõ” có thể làm lộ ảnh hưởng lớn trong cách hiểu. Không phân loại theo số ký tự sửa. Một dấu bằng hoặc đổi `null` thành 0 có thể đổi kết quả nghiệp vụ.

### Không thay BL-REQ-01 bằng việc sửa nội dung tại chỗ

Mô hình bài chọn cách giữ nguyên danh mục/nội dung của BL-REQ-01, rồi tạo tập và mã đường cơ sở mới nếu cần. Những công cụ có thao tác cập nhật đường cơ sở vẫn phải giữ được bản trước và lịch sử thay đổi tương đương.

Cần phân biệt “đường cơ sở mới thay thế bản cũ ở một phạm vi” với “bản cũ chưa từng tồn tại”. Những phiếu trước đó có thể vẫn cần căn cứ của bản cũ để giải thích và kiểm tra.

Không xóa bằng chứng sai lệch cũ chỉ vì phiên bản mới đã đạt. Sửa hiện tại và báo cáo lịch sử là hai mục đích khác nhau.


## 7. Quản lý nhiều thay đổi song song

Giả sử một nhóm làm rõ câu chữ RQ-02, trong khi nhóm khác đề nghị đổi biểu diễn tiền của K2. Hai nhánh công việc có thể cùng dựa trên BL-REQ-01, nhưng không tự hợp thành một tập nhất quán.

Một bản ghi thay đổi cần có:

```text
Mã thay đổi:
Đường cơ sở/mục/phiên bản nguồn:
Nội dung trước và nội dung đề nghị:
Lý do, loại thay đổi và căn cứ:
Phạm vi mục tiêu:
Mô hình, dữ liệu, story, ca và consumer chịu ảnh hưởng:
Điểm xung đột hoặc phụ thuộc:
Quyết định và điều kiện còn chờ:
Phiên bản kết quả:
Tập ứng viên sẽ dùng:
Bằng chứng và phạm vi áp dụng:
```

Không có nhánh Git hoặc công cụ quản lý yêu cầu cũng có thể làm việc này bằng mã và bảng. Công cụ giúp lưu lịch sử, nhưng không tự phát hiện mọi mâu thuẫn nghiệp vụ.

### Gộp nội dung khác với giải quyết xung đột nghĩa

Một tệp có thể gộp tự động vì hai người sửa hai đoạn khác nhau. Nhưng một đoạn nói tiền theo đồng, đoạn khác đổi ngưỡng thành 20 vì nghĩ đơn vị triệu; toàn tập có thể sai dù không có xung đột văn bản.

Cần kiểm tra sau gộp:

- Điều kiện và thuật ngữ còn cùng nghĩa không?
- Dữ liệu đưa vào đúng đơn vị mà quy tắc chờ không?
- Mô hình có còn thực hiện tiền trước, chứng từ trước chọn cấp không?
- Ca nghiệm thu có dùng đáp án theo nguồn đã xác nhận không?
- Lịch sử và chỉ số có bị đổi nghĩa?
- Quyền và phạm vi áp dụng có bị suy rộng?

Không lấy người sửa sau cùng làm người có quyền quyết định. Nếu có bất đồng về quy tắc, đi về nguồn xác nhận; nếu về thiết kế, nhóm thực hiện cần bằng chứng/cách lựa chọn; nếu về ưu tiên, dùng cơ chế quyết định sản phẩm đã chọn.

### Khi một thay đổi chỉ được chấp thuận một phần

Không tạo một đường cơ sở ghi “tất cả yêu cầu mới” nếu quyết định chỉ chấp thuận làm rõ câu chữ, còn hợp đồng dữ liệu chưa được xem xét.

Có thể chọn tập mới chỉ chứa phần đã được quyết định, vẫn giữ phiên bản cũ của những mục chưa đổi, nếu toàn tập nhất quán. Phần bị hoãn hoặc từ chối được giữ như lịch sử đề xuất, không lẫn vào nội dung đã chốt.

Phải đánh giá lại toàn tập liên quan sau việc chọn từng phần. Một phiên bản riêng được chấp thuận không bảo đảm tổ hợp bất kỳ với phiên bản khác đều phù hợp.

## 8. Gắn kiểm chứng với đường cơ sở và bản thực hiện

Một ca cần có căn cứ đáp án; một lần chạy cần có phiên bản được thử. Bằng chứng đủ để nói “phiên bản này phù hợp trong ca này” phải dựng lại được bối cảnh đó.

| Lớp | Nội dung cần nhận diện |
|---|---|
| Căn cứ yêu cầu | Đường cơ sở và mục/phiên bản áp dụng |
| Mô hình/hợp đồng | Quy trình, quyết định, dữ liệu và ánh xạ liên quan |
| Bản thực hiện | Build, cấu hình, môi trường và kênh |
| Ca | Phiên bản đầu vào, kỳ vọng và tiền điều kiện |
| Lần chạy | Thời điểm, dữ liệu thực dùng, kết quả thô, tác động và giới hạn |
| Kết luận | Phù hợp, không phù hợp, chưa chạy hoặc chưa đủ căn cứ |

Không dùng trạng thái yêu cầu “đã phê duyệt” thay trạng thái ca “đã đạt”. Không dùng một ca có kết quả phù hợp để đánh toàn đường cơ sở đã được thực hiện đầy đủ.

### Bộ ca nền của tập yêu cầu

| Mã ca | Tiền, đồng | Chứng từ | Kỳ vọng |
|---|---:|---|---|
| TC-01 | -1 | Thiếu | Dừng ở kiểm tra tiền; chưa chọn cấp |
| TC-02 | 0 | Đủ | Dừng ở kiểm tra tiền; chưa chọn cấp |
| TC-03 | 1 | Đủ | Trưởng bộ phận |
| TC-04 | 19.999.999 | Đủ | Trưởng bộ phận |
| TC-05 | 20.000.000 | Đủ | Giám đốc |
| TC-06 | 20.000.001 | Đủ | Giám đốc |
| TC-07 | 20.000.000,5 | Đủ | Dừng vì tiền không nguyên; chưa chọn cấp |
| TC-08 | 19.000.000 | Thiếu | Trả bổ sung trước chọn cấp/công việc |
| TC-09 | 25.000.000 | Thiếu | Trả bổ sung trước chọn cấp/công việc |

Đây là thiết kế ca, chưa có kết quả thực thi trên một engine hoặc hệ thống. Khi tạo payload JSON, số phần lẻ dùng dấu chấm, không có dấu phân cách hàng nghìn trong giá trị số.

TC-01 kiểm tra tiền trước khi xử lý thiếu chứng từ. TC-05 kiểm tra dấu bằng tại ngưỡng. TC-07 kiểm tra điều kiện nguyên, không chỉ điều kiện dương.

Bộ ca cần đi qua đường xử lý tương ứng khi kết luận đầu-cuối. Kết quả đúng trên đầu vào chuẩn chưa chứng minh ánh xạ kênh hoặc công việc thực tế.

### Kết quả cuối không thay dấu vết thứ tự

Với TC-09, nếu bản thực hiện chọn giám đốc, tạo công việc rồi trả lại, phản hồi “cần bổ sung” vẫn không đáp ứng RQ-02.

Cần bằng chứng về điều đã xảy ra theo đúng phiếu/lần xử lý: đầu vào dùng thật, bước quyết định hoặc nguồn quan sát tương đương, công việc đã tạo và thứ tự liên quan. Không cần mọi sản phẩm xuất cùng định dạng nhật ký; cần trả lời được cùng nghĩa vụ.

Một mô hình hoặc tài liệu đã phê duyệt đúng RQ-02 chưa chứng minh engine và tích hợp thực hiện đúng. Ngược lại, thấy sai ở bản thực hiện không tự là căn cứ đổi RQ-02.

### Chọn kiểm tra lại theo phạm vi thay đổi

Nếu chỉ đổi một nội dung hiển thị không đổi dữ liệu/quy tắc, có thể chọn kiểm tra theo phần chịu ảnh hưởng. Nếu đổi ánh xạ tiền, cần xem ca tiền sai, ngưỡng và consumer dùng giá trị đó. Nếu đổi thành phần quyết định chung, nhiều kênh có thể cùng chịu ảnh hưởng.

Không bắt buộc chạy lại toàn bộ mọi ca sau mỗi sửa chữ. Cũng không bỏ kiểm tra đường khác chỉ vì story của nó đã đóng.

Bằng chứng của bản cũ có thể còn có ích để giải thích lịch sử hoặc một thành phần không đổi. Cần lý do khi dùng lại; không coi một nhãn “đã đạt” chuyển tự động sang bản mới.

## 9. Giữ đường cơ sở đo lường cùng nghĩa dữ liệu

Trong bài, METRIC-01@v1 là cụ thể hóa giả lập của nhu cầu đo. Nó phải gắn với DATA-01@v1 để số liệu không đổi nghĩa khi cập nhật báo cáo.

### Sai cấp lần đầu

```text
Mẫu số:
  Phiếu có tiền nguyên dương, đủ chứng từ,
  cấp thực tế giao lần đầu đã xác minh.

Tử số:
  Phiếu trong mẫu số có cấp đầu khác RQ-03/RQ-04.

Tỷ lệ sai cấp lần đầu = tử số / mẫu số × 100%.
```

Nếu cấp sau sửa được dùng thay cấp đầu, đó là một định nghĩa khác. Không giữ tên chỉ số cũ rồi sửa tử số về 0.

Báo riêng phiếu đủ điều kiện chưa rõ cấp và phiếu tiền sai/thiếu chứng từ đã bị chọn cấp. Các nhóm vi phạm không thuộc mẫu số trên nhưng không được bỏ qua. Mẫu số bằng 0 thì ghi chưa tính được theo tập quan sát, không báo 0% như bằng chứng không có lỗi.

### Khoảng chờ của lần giao đầu

```text
Khoảng chờ hoàn tất
  = lúc người nhận lần đầu bắt đầu - lúc giao lần đầu.
```

Tách ba nhóm:

- Có đủ hai mốc: khoảng chờ hoàn tất.
- Xác nhận chưa bắt đầu tại mốc chốt: tuổi chờ mở, báo riêng.
- Mốc hoặc trạng thái bắt đầu chưa xác minh: dữ liệu chưa rõ.

Thiếu mốc không phải 0 và không tự là chưa bắt đầu. Không dùng thời điểm nạp dữ liệu hay mốc chốt thay lúc giao/bắt đầu thật.

Chờ ở người nhận sai cấp khác với chờ đến người có đúng thẩm quyền sau sửa. Cần thêm mốc để tính chỉ số sau. Chưa có SLA thì không kết luận tuân thủ; phút chờ không tự là giờ công hoặc tiền.

### Khi đổi định nghĩa chỉ số

Nếu dự án có lý do hợp lệ đo thêm cấp hiện tại hoặc khoảng chờ từ lúc gửi đến một mốc khác, có thể tạo chỉ số/phiên bản khác với tên và phạm vi rõ. Không xóa định nghĩa cũ nếu còn báo cáo cần giải thích.

Muốn so hai kỳ, cần cùng căn cứ hoặc một cách tính lại/giải thích khác biệt có bằng chứng. Một đường cơ sở đo mới không tự cho phép nói chất lượng đã tốt hơn chỉ vì cách tính thuận lợi hơn.

## 10. Triển khai, thay thế và quay lại cần liên kết riêng

Một đường cơ sở yêu cầu có thể được dùng cho nhiều bản sửa triển khai cùng đáp ứng. Một bản triển khai cũng có thể dùng một tập cấu hình cần nhận diện riêng.

Có thể giữ một bảng phạm vi:

| Phạm vi | Tập yêu cầu làm căn cứ | Bản thực hiện/cấu hình | Trạng thái bằng chứng | Điều còn chờ |
|---|---|---|---|---|
| Môi trường thử K1 giả lập | BL-REQ-01 | BUILD-A, cấu hình được ghi | Theo từng lần chạy | Chưa suy ra áp dụng thật |
| K2 đang nghiên cứu | Tập ứng viên chưa chốt | Bản thử tương ứng | Còn giả định ánh xạ | Hợp đồng và quyền còn cần xác nhận |
| Vận hành thực tế | Phải có nguồn ghi nhận thật | Phải nhận diện bản đang dùng | Theo phạm vi thực tế | Bài không cung cấp hoặc xác nhận |

Bảng không tạo một lịch triển khai hoặc quyền áp dụng. Nó làm lộ những ô chưa có thông tin thay vì tự điền “mới nhất”.

Khi đổi bản, cần biết phiếu đang mở tiếp tục ở đâu và theo quy tắc nào nếu có đánh giá lại. Đề chưa quy định chính sách đó. Không tự cho mọi phiếu cũ dùng bản mới hoặc cố định mãi bản cũ.

Quay lại một cấu hình không tự hoàn tác công việc, khoản hoàn hoặc thông báo đã được tạo. Việc khắc phục tác động cần quyền và bằng chứng riêng. Nếu bản cũ có lỗi đã biết, quay về nó cũng không tự là phương án phù hợp nghiệp vụ.

Một đường cơ sở cũ được giữ không có nghĩa được phép đưa nó trở lại sử dụng bất kỳ lúc nào. Nó có thể chỉ còn vai trò giải thích lịch sử và so thay đổi.


## 11. Thực hành: kiểm tra tập ứng viên trước khi gọi là đường cơ sở mới

### 11.1. Bối cảnh và danh mục gốc

Dùng BL-REQ-01 ở phần 4. **Trong tình huống giả lập**, AP-01 đã xác nhận tập RQ-01@v1, RQ-02@v1, RQ-03@v1, RQ-04@v1, DATA-01@v1 và METRIC-01@v1 cho mục đích lập kế hoạch/kiểm chứng được nêu. Không có xác nhận áp dụng thật.

FLOW-01@v1 và CASESET-01@v1 là các tạo tác tham chiếu đúng căn cứ. Không có kết quả thực thi được suy ra chỉ từ việc chúng có phiên bản.

Có các thay đổi song song:

| Mã thay đổi | Nội dung đề nghị hoặc phát hiện | Trạng thái trong bài |
|---|---|---|
| CH-01 | RQ-02@v2 làm rõ rằng tiền hợp lệ nhưng thiếu chứng từ phải trả lại khi chưa chọn cấp; không đổi nghĩa vụ RQ-02@v1 | AP-02 giả lập xác nhận nội dung làm rõ của riêng RQ-02@v2; chưa có quyết định về một tập ứng viên tổng hợp |
| CH-02 | RQ-03@v2 viết “trưởng bộ phận duyệt dưới hoặc bằng 20 triệu”, RQ-04@v2 viết “giám đốc duyệt trên 20 triệu” | Bản nháp chưa có căn cứ thay quy tắc; trái RQ-03/RQ-04 đã được cung cấp |
| CH-03 | DATA-01@v2 đề nghị K2 gửi tiền theo triệu đồng thay vì đồng, chưa có cách phân biệt phiên bản/ánh xạ | Đang khảo sát, chưa xác nhận hợp đồng |
| CH-04 | METRIC-01@v2 dùng cấp hiện tại sau sửa; mốc bắt đầu trống được gán chờ 0 | Bản nháp làm đổi nghĩa và cách xử lý dữ liệu; chưa được xác nhận |
| CH-05 | FLOW-01@v2 chọn cấp trước rồi mới kiểm tra chứng từ; đầu trang vẫn ghi tham chiếu BL-REQ-01 | Có mâu thuẫn nội dung với căn cứ; chưa có bằng chứng thực thi |
| CH-06 | Một màn hình đã sửa một lỗi chính tả không làm đổi nghĩa nghiệp vụ | Có lịch sử sửa nội dung hiển thị; không có thông tin về cơ chế phân loại thay đổi của dự án |
| CH-07 | CASESET-01@v2 đổi đáp án đúng 20 triệu thành trưởng bộ phận để giống một bản chạy thử | Trái nguồn quy tắc; không có quyết định đổi nghiệp vụ |
| CH-08 | BUILD-B được đánh số sau BUILD-A và chạy được một ca 25 triệu đủ chứng từ | Chỉ có quan sát hẹp; chưa có bằng chứng toàn tập yêu cầu hoặc quyền áp dụng |

Các trạng thái và AP là dữ kiện được đặt ra riêng cho bài học. Không có người thật được gán quyền phê duyệt.

Một bản danh mục mang nhãn “BL-REQ-02-final” được đề nghị:

```text
RQ-01: phiên bản mới nhất
RQ-02: v2
RQ-03: v2
RQ-04: v2
DATA-01: v2
METRIC-01: v2

Tạo tác tham chiếu:
  FLOW-01: v2
  CASESET-01: v2
  BUILD-B: mới nhất

Căn cứ phê duyệt:
  AP-01 và AP-02.
```

Chưa có quyết định phê duyệt chính tập trên. Việc nó có chữ “final” là một phần vấn đề cần đánh giá.

### 11.2. Lịch sử vận hành giả lập cần giải thích

Bộ dữ liệu độc lập sau không phải kết quả của BUILD-A hay BUILD-B. Nó là lịch sử học tập để kiểm tra khả năng dùng đúng căn cứ, giữ sai lệch và dựng chỉ số.

Tất cả thời điểm cùng ngày 15/12/2026, múi giờ `+07:00`; mốc chốt 10:00. Các phiếu độc lập.

| Phiếu | Tiền nguồn, đồng | Chứng từ | Cấp/hành vi thực tế lần đầu | Cấp hiện tại | Giao lần đầu | Người nhận lần đầu bắt đầu |
|---|---:|---|---|---|---|---|
| H01 | 19.000.000 | Đủ | Trưởng bộ phận | Trưởng bộ phận | 09:00 | 09:10 |
| H02 | 20.000.000 | Đủ | Trưởng bộ phận | Giám đốc, đã sửa | 09:05 | 09:25 |
| H03 | 25.000.000 | Đủ | Giám đốc | Giám đốc | 09:10 | 09:40 |
| H04 | 18.000.000 | Đủ | Trưởng bộ phận; xác nhận chưa bắt đầu tại 10:00 | Trưởng bộ phận | 09:20 | Chưa bắt đầu |
| H05 | 19.000.000 | Đủ | Trưởng bộ phận; nguồn bắt đầu chưa xác minh | Trưởng bộ phận | 09:30 | Chưa biết |
| H06 | 25.000.000 | Thiếu | Chọn giám đốc/tạo công việc trước trả lại | Chưa cung cấp | — | — |
| H07 | 20.000.000,5 | Đủ | Chọn giám đốc và tạo công việc | Chưa cung cấp | — | — |

Bằng chứng và giới hạn:

- Tiền nguồn, chứng từ, cấp đầu và hành vi trong bảng đã được xác minh trong tình huống học tập.
- Đề yêu cầu dùng RQ-01–RQ-04 của BL-REQ-01 để đối chiếu các phiếu này; không có thay đổi ngưỡng hoặc thứ tự nào được xác nhận cho chúng.
- H05 có đủ bằng chứng cấp đầu dù nguồn bắt đầu chưa rõ.
- H06/H07 đã thực sự tạo công việc, không chỉ có mã hiển thị.
- Chưa có mốc người nhận đúng cấp bắt đầu sau sửa H02, phê duyệt cuối hoặc SLA.
- Dấu gạch không có nghĩa thời gian chờ bằng 0.
- Bộ dữ liệu không có kế hoạch lấy mẫu để suy rộng tỷ lệ toàn bộ vận hành; không có công sức hoặc tiền lợi ích.
- Trong dự án thật cần liên kết phiên bản bản thực hiện/config của từng lượt để chẩn đoán kỹ thuật. Bảng này chưa cung cấp liên kết đó nên không được suy nguyên nhân thuộc BUILD-A/B.

### 11.3. Nhiệm vụ

1. Phân biệt trạng thái phiên bản, phê duyệt riêng mục, phê duyệt tập và triển khai trong CH-01–CH-08.
2. Chỉ ra vì sao nhãn “BL-REQ-02-final” chưa đủ căn cứ làm đường cơ sở đã phê duyệt.
3. Lập một danh mục ứng viên sửa đúng: chọn mục/phiên bản cố định, giữ phần chưa được chấp thuận ở ngoài nội dung đã chốt.
4. Nêu phần gì cần được xem xét và xác nhận tiếp trước khi lập đường cơ sở mới; không tự bịa người phê duyệt.
5. Xác định tạo tác, story, dữ liệu và ca chịu ảnh hưởng của CH-03/CH-05.
6. Đối chiếu H01–H07 với căn cứ đúng và tính hai chỉ số theo METRIC-01@v1.
7. Mô tả những kết quả sai mà CH-04 có thể tạo ra.
8. Viết một bản ghi trạng thái có giới hạn, giữ nguyên khả năng dựng BL-REQ-01 và lịch sử đã xảy ra.

## 12. Tự đối chiếu: nội dung được chọn, quyết định và bằng chứng

### 12.1. Không hợp thức hóa bản nháp bằng tên hoặc số thứ tự

| Mục | Kết luận |
|---|---|
| CH-01 | Có căn cứ giả lập cho riêng RQ-02@v2, không tự phê duyệt mọi v2 khác |
| CH-02 | Trái quy tắc đã xác nhận tại điểm bằng 20 triệu; chưa được dùng thay căn cứ |
| CH-03 | Là thay đổi hợp đồng dữ liệu còn mở; không tự ghép với những mục chờ tiền theo đồng |
| CH-04 | Đổi nghĩa chỉ số và gán sai dữ liệu thiếu; không lấy bản nháp làm đáp án hiện hành |
| CH-05 | Có mâu thuẫn trong mô hình với RQ-02, dù đầu trang ghi đường cơ sở đúng |
| CH-06 | Cần phân loại theo ảnh hưởng thật và cơ chế đã xác nhận; không tự yêu cầu một vòng phê duyệt nghiệp vụ mới chỉ từ sửa chữ |
| CH-07 | Ca bị sửa theo hành vi sai thay vì theo nguồn; phải sửa lại kỳ vọng và giữ lý do |
| CH-08 | Số build lớn hơn và một ca chạy được không chứng minh toàn bộ nghĩa vụ hoặc quyền áp dụng |

AP-01 tham chiếu tập cũ, AP-02 tham chiếu riêng phần làm rõ RQ-02@v2. Không thể cộng hai mã này để suy ra AP-01 đã phê duyệt DATA-01@v2 hoặc AP-02 đã duyệt cả danh mục.

Đề nghị đang dùng các tham chiếu “mới nhất”, trộn nội dung chưa được xác nhận và tạo tác mâu thuẫn. Nó chưa là một tập nhất quán có thể dựng lại.

Không gọi đề nghị đó là đường cơ sở được phê duyệt. Có thể giữ như tập ứng viên cần sửa, với mã và trạng thái rõ theo cách công cụ sử dụng.

### 12.2. Một tập ứng viên có thể đưa ra xem xét

Nếu mục đích chỉ đưa phần làm rõ CH-01 vào căn cứ tiếp theo, có thể đề nghị:

| Mục | Phiên bản ứng viên |
|---|---|
| RQ-01 | v1 |
| RQ-02 | v2, nội dung làm rõ đã được AP-02 đề cập |
| RQ-03 | v1 |
| RQ-04 | v1 |
| DATA-01 | v1 |
| METRIC-01 | v1 |

Đây là **đề nghị tập ứng viên**, chưa tự có phê duyệt của chính tập. Cần kiểm tra RQ-02@v2 đúng nghĩa, quan hệ toàn tập, phạm vi và bản ghi quyết định theo cơ chế dự án.

FLOW-01@v1 và CASESET-01@v1 có thể là căn cứ để xem lại tính nhất quán. Không tự cho rằng chúng đã cần đổi chỉ vì số v2 xuất hiện, cũng không dùng FLOW-01@v2/CASESET-01@v2 đang trái quy tắc. Nếu phiên bản ca/mô hình được sửa, ghi nội dung và liên kết đúng.

BUILD-B phải được nhận diện chính xác nếu dùng làm bằng chứng; không đặt “mới nhất”. Nó không nhất thiết là một mục của đường cơ sở yêu cầu. Có thể liên kết build với tập yêu cầu và cấu hình của lần kiểm chứng trong một hồ sơ khác.

Giữ CH-02/CH-03/CH-04 và những câu hỏi liên quan ở nơi quản lý đề xuất, cùng trạng thái và lý do. Không xóa để che nội dung từng được xem xét, không lẫn chúng vào tập đã chốt.

Nếu chưa đủ căn cứ lập tập mới, tiếp tục dùng BL-REQ-01 cho mục đích/phạm vi đã xác nhận trong bài. Việc tiếp tục dùng căn cứ yêu cầu không tự là quyền tiếp tục một bản chạy có sai lệch.

### 12.3. Tác động cần lần qua

CH-03 ảnh hưởng ít nhất nghĩa tiền nguồn, cách phân biệt phiên bản, bộ ánh xạ K2, đầu vào quyết định, nơi lưu/trình bày lại tiền và các ca theo kênh. Nếu số 20 triệu được gửi là 20, phải chuyển đổi theo hợp đồng có căn cứ trước khi dùng trường chờ đồng, hoặc thiết kế hợp đồng khác tường minh.

Không đổi ngưỡng chung thành 20 để bù riêng dữ liệu K2 sai nghĩa. K1 và lịch sử có thể vẫn dùng đồng, nên giải pháp bù đó làm toàn tập khó nhất quán.

CH-05 ảnh hưởng mô hình thứ tự, cách tạo công việc, ca thiếu chứng từ dưới/trên ngưỡng, dấu vết và những story dùng đường xử lý chung. Phải sửa theo RQ-02, không chỉ đổi trường cấp cuối về rỗng.

CH-07 phải được so lại với nguồn quy tắc. Ca đúng 20 triệu có thể giúp phân biệt một phiên bản sai; đổi đáp án theo bản sai sẽ làm mất khả năng phát hiện. Cần giữ lịch sử ca để giải thích kết quả cũ từng dùng đáp án nào.

Các thay đổi cần phép kiểm chứng theo phạm vi bị tác động, không chỉ một ca thuận lợi 25 triệu. Có thể dùng lại bằng chứng phần không đổi khi có căn cứ, nhưng không dùng EV của kênh này thay việc thử ánh xạ kênh khác.

### 12.4. Đối chiếu lịch sử theo căn cứ đúng

H02 sai cấp lần đầu theo RQ-04: đúng 20 triệu, hợp lệ và đủ chứng từ, phải giám đốc.

H06 vi phạm RQ-02 vì chọn cấp/tạo công việc trước trả lại. H07 vi phạm RQ-01 vì tiền có phần lẻ vẫn được chọn cấp/tạo công việc.

Giữ ba loại sai lệch riêng. Không gọi cả ba là ba phiếu sai cấp trong tập chỉ gồm phiếu hợp lệ, đủ chứng từ.

Mẫu số của METRIC-01@v1 là H01–H05: năm phiếu đủ điều kiện và cấp đầu đã xác minh.

```text
Tỷ lệ sai cấp lần đầu = 1/5 × 100% = 20%.

Chờ hoàn tất:
  H01 = 10 phút.
  H02 = 20 phút.
  H03 = 30 phút.
Trung bình = (10 + 20 + 30)/3 = 20 phút.
```

H04 có tuổi chờ mở được xác nhận 40 phút tại 10:00, báo riêng. H05 chưa rõ nguồn bắt đầu; không gán 0 hoặc tự coi đang mở 30 phút. H05 vẫn ở mẫu số sai cấp vì cấp đầu đã rõ.

H06/H07 không thuộc mẫu số đủ điều kiện, nhưng các vi phạm vẫn cần được ghi. Chưa tính được thời gian đến khi giám đốc bắt đầu sau sửa H02, phê duyệt cuối, SLA, tiền hoặc tỷ lệ toàn vận hành.

Không có thông tin đủ để nói lỗi thuộc BUILD-A hay BUILD-B. Muốn chẩn đoán cần liên kết lượt xử lý với bản thực hiện, cấu hình, dữ liệu và ánh xạ thực tế.

### 12.5. Những số sai có thể xuất hiện từ CH-04

Nếu lấy cấp hiện tại thay cấp đầu, H02 trông đã đúng nên tỷ lệ có thể bị báo sai thành 0/5 = 0%. Đó không phải cải thiện lịch sử lần giao đầu.

Nếu đổi cả H04/H05 thành chờ 0 và trộn vào trung bình:

```text
Trung bình sai = (10 + 20 + 30 + 0 + 0)/5
              = 12 phút.
```

12 phút khác 20 phút do định nghĩa/tập tính bị đổi, không chứng minh quy trình nhanh hơn.

Một phê duyệt mới trong dự án thực tế nếu đo một chỉ số khác phải có tên và nghĩa tương ứng. Không được dùng nó để viết lại dữ kiện cũ hoặc giả vờ hai chuỗi số cùng cơ sở.

Đường cơ sở cũ và các bản chỉ số cũ cần được giữ đủ để giải thích. Khi báo cáo bị sai, có thể đính chính với lý do và phiên bản, không âm thầm ghi đè rồi xóa căn cứ.

### 12.6. Mẫu ghi nhận trạng thái

> **Căn cứ đang được xác nhận trong tình huống:** BL-REQ-01 với danh mục phiên bản cố định. AP-02 chỉ xác nhận phần làm rõ RQ-02@v2.  
> **Tập mang nhãn “final”:** chưa đủ điều kiện coi là đường cơ sở đã phê duyệt vì dùng tham chiếu động, nội dung chưa được xác nhận và mô hình/ca trái quy tắc.  
> **Bước đề nghị:** lập lại tập ứng viên nhất quán, tách các đề xuất chưa chốt, đánh giá ảnh hưởng và lấy quyết định đúng phạm vi theo cơ chế thực tế.  
> **Bằng chứng thực hiện:** một ca BUILD-B chưa chứng minh toàn tập; cần nhận diện build/cấu hình và lần chạy.  
> **Lịch sử:** giữ sai cấp đầu H02, vi phạm H06/H07 và nhóm dữ liệu chưa rõ; không dùng bản nháp chỉ số để làm số liệu đẹp hơn.  
> **Giới hạn:** đây là đề xuất xử lý hồ sơ học tập, chưa có phê duyệt thật, lịch hoặc quyền áp dụng được tạo.

Một kết luận rõ như vậy có ích hơn việc yêu cầu mọi người “chỉ dùng bản cuối” mà chưa biết bản nào và cho phạm vi nào.


## 13. Hai ví dụ độc lập về phiên bản và lịch sử tác động

### Hoàn tiền có yêu cầu gửi trùng

Dữ kiện độc lập: đơn hàng 900.000 đồng có hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai gửi trùng.

Nếu mỗi yêu cầu được thực hiện thành công đúng một lần, tổng hoàn là 500.000 đồng và giá trị còn lại là 400.000 đồng. Không coi bản gửi lại là một yêu cầu hoàn mới để được tổng 700.000 đồng.

Nếu thay bản tích hợp hoặc chuyển hệ thống, cần biết hợp đồng nhận diện yêu cầu, phiên bản ánh xạ và lịch sử thực hiện nào vẫn có hiệu lực. Nơi nhận mới không được mặc nhiên coi một yêu cầu đã xử lý ở nơi cũ là mới chỉ vì không thấy nó trong kho cục bộ.

Một đường cơ sở có thể ghi nghĩa vụ nhận diện cùng yêu cầu và cách đối soát. Bằng chứng vẫn phải nối tới bút toán thực tế. Một phản hồi “đã nhận trước đó” không tự chứng minh không có khoản hoàn lặp.

Không dùng riêng số tiền làm khóa vì hai yêu cầu độc lập có thể cùng số tiền. Khóa, phạm vi, cách xử lý cùng khóa khác nội dung và trạng thái chưa rõ cần hợp đồng được xác nhận. Bài không đặt chính sách hoàn hoặc quyền hủy/bù giao dịch.

Quay lại một build không tự đảo khoản hoàn đã xảy ra. Sửa dữ liệu hoặc thực hiện tác động bù cần căn cứ, quyền và bằng chứng riêng, không suy từ quyền quản lý yêu cầu.

### API giao hàng sai thứ tự, trùng hoặc thất lạc

Dữ kiện độc lập: đối soát theo mã vận đơn và mã sự kiện. Khi thay phiên bản schema hoặc bộ xử lý, phải giữ nghĩa cặp khóa, thời điểm và quy tắc thứ tự mà các producer/consumer đang dựa vào.

Cùng mã sự kiện ở vận đơn khác không tự là bản trùng. Bản nhận sau cùng không tự là sự kiện nghiệp vụ mới nhất. Thiếu bản ghi chưa chứng minh hoạt động chưa xảy ra.

Một phiên bản mới của tài liệu trạng thái chưa tự cho phép diễn giải lại mọi sự kiện cũ bằng nghĩa mới. Cần xác định cách phân biệt phiên bản và giữ căn cứ tương ứng.

Nếu thay bộ xử lý có thể nhận lại sự kiện cũ, cần kiểm chứng không áp dụng lặp tác động, gồm thông báo nếu nằm trong phạm vi. Chỉ đổi nhãn đường cơ sở không giải quyết trạng thái nguồn/đích trong giai đoạn bàn giao.

Chưa có hợp đồng chuyển trạng thái, nguồn đối soát hoặc thời hạn chờ thì ghi câu hỏi mở. Không tự thêm SLA, tên trạng thái hoặc chính sách giao hàng để gọi tập yêu cầu là đầy đủ.

Hai ví dụ này độc lập với duyệt phiếu và với nhau. Không cộng giao dịch, sự kiện hoặc tiền của chúng vào bộ H01–H07 hay chỉ số tương ứng.

## 14. Giữ cơ chế quản lý tương xứng với phạm vi

Một sáng kiến nhỏ có thể dùng lịch sử công cụ, mã yêu cầu và một danh mục phiên bản ngắn. Một sáng kiến nhiều nhóm/kênh có thể cần phân biệt phiên bản từng phần, ánh xạ, tập kiểm chứng và phạm vi áp dụng. Không tăng thủ tục chỉ vì có một nhãn “baseline”; cũng không bỏ kiểm soát cần thiết vì đang làm theo từng vòng ngắn.

Có thể kiểm tra bằng các nhiệm vụ:

- Dựng lại được chính xác tập yêu cầu đã được chọn tại một mốc không?
- Bản ghi phê duyệt có nói đúng tập, mục đích và điều kiện không?
- Từ một yêu cầu thay đổi, tìm được những mô hình, dữ liệu, story và ca cần xem lại không?
- Từ một lần chạy, biết đáp án dựa trên căn cứ nào và bản thực hiện nào được thử không?
- Từ một phiếu từng sửa, giữ được dữ kiện/cấp đầu và bối cảnh lịch sử không?
- Khi có hai phiên bản song song, biết phạm vi nào dùng bản nào không?
- Bản thay thế có làm mất đường tra bản cũ hoặc bằng chứng không phù hợp không?

Nếu không trả lời được, xác định thiếu định danh, nội dung, quyết định, liên kết hay bằng chứng. Thêm đúng phần đang thiếu thay vì tạo thêm nhiều bản sao giống nhau.

Trách nhiệm tạo/cập nhật cũng cần rõ: người sửa quy tắc, tạo ca, thay ánh xạ và ghi lần chạy có thể cung cấp thông tin gần công việc. BA có thể tổ chức truy vết và phát hiện khoảng trống; không nên phải đoán lại mọi phiên bản sau cùng. Người có quyền xác nhận nội dung và quyền áp dụng vẫn cần được tổ chức xác định.

Một đường cơ sở có ích khi nó làm rõ điều đã được thống nhất, cho phép so thay đổi và giữ khả năng giải thích lịch sử. Quản lý tốt không phải chỉ tìm một tệp “mới nhất”, mà biết tập nội dung nào được dùng cho mục đích nào, thay đổi theo căn cứ nào và đã được kiểm chứng đến đâu.
