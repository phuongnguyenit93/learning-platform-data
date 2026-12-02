# Label inheritance

Trong chương **Label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **label inheritance** (*kế thừa nhãn*) là tập hợp quy tắc xác định **nhãn phân loại và các ràng buộc xử lý của dữ liệu được truyền từ nguồn sang bản sao, tập con, đối tượng chứa hoặc dữ liệu dẫn xuất như thế nào**. Khi một bảng chứa dữ liệu khách hàng được xuất thành CSV, gửi qua email, đồng bộ vào kho phân tích hoặc sao vào môi trường test, dữ liệu không trở nên ít nhạy cảm chỉ vì đã đổi định dạng hay vị trí lưu.

Vấn đề thực tế không chỉ là “copy nhãn”. Một dữ liệu đầu ra có thể chứa tất cả thông tin gốc, một phần thông tin, hoặc kết quả của phép biến đổi làm thay đổi khả năng nhận diện và hậu quả khi bị lộ. Vì vậy, thiết kế kế thừa nhãn phải phân biệt **quy tắc kế thừa bảo thủ**, **đánh giá lại sau biến đổi**, **thẩm quyền phê duyệt thay đổi nhãn**, và **chính sách được thực thi tại nơi nhận**.

> **Nguyên tắc cốt lõi:** Khi dữ liệu được sao chép hoặc chuyển sang nơi khác mà nội dung và khả năng khai thác thông tin chưa được giảm một cách có thể kiểm chứng, **không tự hạ nhãn**. Kế thừa nhãn là cách giữ tính liên tục của chính sách, nhưng không thay thế kiểm tra dữ liệu thực tế, mục đích sử dụng, quyền truy cập, retention hay xóa dữ liệu.

Bài học trình bày cách xác định nhãn đầu ra từ các nhãn nguồn, cách xử lý bản sao và luồng dữ liệu, những trường hợp ngoại lệ hợp lệ, mô hình metadata, ví dụ vận hành và kiểm thử. Nội dung gắn trực tiếp với mục tiêu của module: kiểm kê, phân loại, tối thiểu hóa, masking, phạm vi chia sẻ, bảo vệ log, backup, test và toàn bộ vòng đời dữ liệu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa **kế thừa nhãn** và **truyền chính sách thực thi**.
2. Phân biệt nhãn nguồn, nhãn thành phần, nhãn đối tượng chứa, nhãn dữ liệu dẫn xuất và nhãn đầu ra được phê duyệt.
3. Xây dựng quy tắc kế thừa khi copy, move, export, join, aggregate, filter, redact, mask, tokenize và pseudonymize.
4. Đánh giá mức tác động **Confidentiality / Integrity / Availability (C/I/A)** và các tag nghĩa vụ song song với mức nhạy cảm nội bộ.
5. Xử lý trường hợp nhiều nguồn có nhãn khác nhau, nhãn thiếu, xung đột hoặc metadata bị rơi khi chuyển hệ thống.
6. Phân biệt trường hợp tự động kế thừa với trường hợp cần **đánh giá lại và phê duyệt hạ nhãn**.
7. Thiết kế data lineage, metadata, policy engine và cơ chế kiểm tra trước khi chia sẻ.
8. Áp quy tắc đối với API, ETL, file, email, log, cache, backup, bản xuất, dữ liệu test và nhà cung cấp.
9. Kết nối nhãn kế thừa với minimization, masking, retention và xóa dữ liệu.
10. Thiết kế test case để phát hiện tình huống label propagation thất bại.

## 2. Label inheritance giải quyết vấn đề gì?

Một bảng dữ liệu giao hàng được gắn nhãn **Confidential** vì có tên, số điện thoại và địa chỉ người nhận. Một lập trình viên dùng một câu lệnh xuất dữ liệu thành CSV để gửi cho đội phân tích. Nếu cơ chế xuất **không truyền nhãn và ràng buộc**, file mới có thể bị lưu vào thư mục chung, đính kèm email hoặc tải lên dịch vụ khác dưới giả định nhầm rằng “file không được gắn nhãn thì là Internal”.

Đây là **label propagation gap**: hệ thống biết dữ liệu gốc cần bảo vệ, nhưng mất hoặc không áp được thông tin đó ở bản sao.

Kế thừa nhãn giúp:

- Không vô tình hạ bảo vệ khi thay định dạng hay nơi lưu.
- Xác định mức bảo vệ tối thiểu cho bản sao và đầu ra kết hợp.
- Gợi ý người nhận, quyền đọc, quyền sửa, masking và kiểm soát export.
- Kích hoạt DLP hoặc quy trình phê duyệt khi dữ liệu sang ranh giới mới.
- Giữ quan hệ nguồn–đích để tìm dữ liệu khi cần sửa, xóa, điều tra sự cố hoặc rà soát retention.
- Cho phép đánh giá lại có bằng chứng sau những phép biến đổi thực sự giảm thông tin nhạy cảm.

**Không có label inheritance tốt**, việc gắn nhãn ở database nguồn chỉ tạo một lớp metadata cục bộ, không bảo vệ những nơi dữ liệu tiếp tục tồn tại.

### 2.1. Ví dụ lỗi điển hình

~~~text
Nguồn:
  orders.delivery_contact
  label = CONFIDENTIAL
  personal_data_tag = applicable

Xuất dữ liệu:
  delivery-contacts.csv
  label = (missing)
  stored_in = shared_download_folder

Sao chép tiếp:
  analytics-test.csv
  label = INTERNAL (default)

Kết quả:
  Nội dung nhạy cảm vẫn còn, nhưng nhãn và quyền bị hạ sai.
~~~

Hệ thống phải coi **nhãn không có** là trạng thái chưa rõ cần kiểm soát, không mặc định là nhãn thấp nhất. Khi bản xuất được tạo, nên có policy buộc xác định nhãn từ nguồn và phạm vi dữ liệu thực tế.

## 3. Những đối tượng có thể nhận hoặc kế thừa nhãn

| Đối tượng | Ví dụ | Quan hệ nhãn cần xác định |
|---|---|---|
| **Trường dữ liệu** | Số điện thoại, mã đơn, mã truy cập | Nhãn theo nội dung và hậu quả của trường |
| **Bản ghi** | Một hồ sơ đơn có nhiều trường | Nhãn khi kết hợp các trường trong một bản ghi |
| **Bảng/dataset** | Kho thông tin giao hàng | Nhãn theo trường, quy mô và khả năng truy vấn toàn tập |
| **View/query result** | Báo cáo chỉ chọn một số cột | Kế thừa theo dữ liệu thật sự được trả ra |
| **File** | CSV, JSON, PDF, XLSX | Kế thừa nhãn từ dữ liệu được xuất và thành phần trong file |
| **Đối tượng chứa** | Bucket, folder, database, mailbox | Quy tắc bảo vệ cho toàn bộ nội dung có thể tồn tại bên trong |
| **Thông điệp/event** | Event đơn hàng, email đính kèm | Nhãn theo payload và phần nội dung được phép truy cập |
| **Bản sao kỹ thuật** | Cache, index, replica, snapshot, backup | Kế thừa theo nội dung và quy mô bản sao |
| **Dữ liệu dẫn xuất** | Tổng hợp, mô hình thống kê, embedding | Đánh giá khả năng suy ra hoặc liên kết dữ liệu nguồn |
| **Hệ thống downstream** | CRM, BI, SaaS, công cụ giám sát | Ràng buộc xử lý theo nội dung, mục đích, quyền và luật áp dụng |

Cần phân biệt **nhãn của dữ liệu** và **nhãn hoặc mức bảo vệ của môi trường chứa dữ liệu**. Một bucket được thiết kế cho Restricted có thể chứa file Public; điều đó không tự biến file Public thành dữ liệu mật. Ngược lại, nếu một file Restricted được đưa vào bucket chỉ có mức bảo vệ Internal, phải phát hiện và chặn hoặc sửa cấu hình, không tự hạ nhãn file cho khớp bucket.

### 3.1. Nhãn nội dung và mức bảo vệ tối thiểu của container

Một quy tắc vận hành đơn giản:

> **Môi trường nhận phải có khả năng đáp ứng yêu cầu bảo vệ của dữ liệu được chứa.** Nếu không đáp ứng, chuyển dữ liệu phải bị từ chối, chuyển sang môi trường thích hợp hoặc có ngoại lệ được xét duyệt theo quy trình.

Đây là **kiểm tra tương thích chính sách**, không nhất thiết là thao tác thay đổi nhãn của container. Với hệ thống có nhiều mức dữ liệu, có thể dùng quyền theo đối tượng hoặc phân tách vùng để tránh một đối tượng nhạy cảm làm cả kho trở nên khó sử dụng.

## 4. Phân biệt label, policy và nghĩa vụ áp dụng

Một record có thể có nhiều lớp metadata.

| Lớp | Ví dụ | Nội dung cần kế thừa hoặc đánh giá lại |
|---|---|---|
| **Classification label** | Public, Internal, Confidential, Restricted | Mức bảo vệ dựa trên tác động |
| **C/I/A impact** | C=High, I=Moderate, A=Low | Hậu quả theo ba chiều, có thể khác nhau |
| **Obligation tags** | Dữ liệu cá nhân theo luật áp dụng; hạn chế theo hợp đồng | Điều kiện pháp lý và phạm vi xử lý có liên quan |
| **Processing purpose** | Giao hàng, hỗ trợ, phân tích tổng hợp | Mục đích nào được phép; không tự mở rộng khi copy |
| **Sharing constraints** | Chỉ nội bộ; chỉ đối tác đã duyệt; không export thô | Ràng buộc đối với điểm chia sẻ |
| **Retention policy** | Trigger khi đóng yêu cầu, action khi hết hạn | Giữ/xóa theo căn cứ của bản sao và mục đích |
| **Lineage/provenance** | Tài sản nguồn, phép biến đổi, người duyệt | Bằng chứng để truy vết và đánh giá lại |
| **Technical controls** | Masking, RBAC, encryption, audit | Cơ chế phải được cấu hình ở nơi dữ liệu tồn tại |

**Kế thừa nhãn không đồng nghĩa sao chép y nguyên mọi policy.** Ví dụ, file báo cáo nhận dữ liệu từ nguồn phải được bảo vệ theo mức tác động tương ứng, nhưng thời hạn lưu file có thể khác thời hạn của bản ghi nguồn vì mục đích và điều kiện xử lý khác. Thời hạn đó **không được tự đặt**, phải được xác định trong hồ sơ chính sách và thẩm quyền áp dụng.

Tương tự, người có quyền xem database không đương nhiên có quyền xem mọi bản export; hệ thống đích phải tự thực thi quyền với danh tính và nhiệm vụ của người nhận.

### 4.1. Regulated tag không phải một mức nhãn

Một email có thể chứa thông tin cá nhân với nhãn Confidential; một dữ liệu khác có thể không phải thông tin cá nhân nhưng vẫn là Restricted vì bí mật thương mại. Khi biến đổi và chia sẻ, cần kiểm tra **tag nghĩa vụ còn áp dụng cho đầu ra không**, dựa trên định nghĩa pháp luật/hợp đồng và khả năng nhận diện thực tế.

Không dùng một phép lấy nhãn cao nhất để quyết định các vấn đề pháp lý như “đã vô danh” hoặc “được phép công bố”. Đó là quyết định riêng có bằng chứng.

## 5. Quy tắc kế thừa mặc định: bảo thủ nhưng có điều kiện

Với một thang nhãn minh họa:

~~~text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
~~~

Nếu bản sao chứa nguyên toàn bộ nội dung một tài sản và không làm giảm thông tin, có thể kế thừa nguyên nhãn.

~~~text
Source asset:       CONFIDENTIAL
Exact copy:         CONFIDENTIAL
Same-content PDF:   CONFIDENTIAL
Backup copy:        CONFIDENTIAL (có thể tăng impact do quy mô)
~~~

Nếu đầu ra kết hợp nhiều nguồn, một chính sách thường dùng là **mức nhãn ít nhất bằng mức cao nhất của các nguồn góp dữ liệu có thể tiếp cận**. Ví dụ:

~~~text
Source A: INTERNAL
Source B: CONFIDENTIAL
Join output with fields from A and B: CONFIDENTIAL (baseline)
~~~

Đây là **quy tắc bảo thủ để khởi tạo mức bảo vệ**, không phải định lý rằng mọi phép biến đổi đều phải giữ vĩnh viễn nhãn cao nhất. Một phép tính tổng hợp được thiết kế để giảm khả năng nhận diện có thể làm thay đổi hậu quả. Khi đó phải đánh giá và phê duyệt đầu ra theo điều kiện của tổ chức.

### 5.1. Điều kiện để áp phép gộp “lấy nhãn cao nhất”

Quy tắc này hợp lý khi:

- Thang nhãn có thứ tự rõ ràng, được tổ chức phê duyệt.
- Đầu ra thật sự chứa hoặc cho phép suy ra nội dung từ các nguồn liên quan.
- Không có phép biến đổi đã được xác minh khiến hậu quả giảm đáng kể.
- Nhãn nguồn đang còn hiệu lực và không mâu thuẫn về phạm vi.
- Không có điều kiện pháp lý hoặc hợp đồng yêu cầu xử lý khác ngoài mức nhãn.

Nếu thang nhãn không có thứ tự toàn phần, ví dụ các nhãn theo **nhiều chiều tác động hoặc nhiều mục đích**, không tự gán số thứ tự rồi chọn max. Có thể cần **phép hợp chính sách (join) được định nghĩa** hoặc duy trì nhiều tag song song.

### 5.2. Không dùng phép trung bình

Giả sử hai file có nhãn INTERNAL và RESTRICTED. Một file zip chứa cả hai không được gắn CONFIDENTIAL bằng cách “lấy trung bình”. Nội dung Restricted vẫn có thể truy xuất từ zip, nên chính sách bảo vệ toàn bộ đối tượng chứa phải đủ mạnh.

### 5.3. Trường hợp không có nhãn

**Unknown/Unclassified** nên là trạng thái quản trị cần xử lý, không được xem như PUBLIC.

Tùy mức hậu quả có thể:

- Giữ bản sao trong vùng hạn chế và yêu cầu đánh giá.
- Tạm kế thừa nhãn của nơi chứa hoặc nguồn gần nhất nếu đáng tin.
- Chặn export hay chia sẻ ra ngoài khi chưa xác định.
- Ghi rõ nhãn tạm, người chịu trách nhiệm và hạn rà soát.

Không nên “chữa” lỗi thiếu nhãn bằng cách tự tạo nhãn thấp để pipeline tiếp tục chạy.

## 6. Kế thừa khi sao chép, di chuyển và đổi định dạng

Một số thao tác chỉ làm thay đổi vị trí hoặc biểu diễn mà **không làm thay đổi nội dung có thể hiểu được**.

| Thao tác | Quy tắc khởi tạo | Điều cần xác minh |
|---|---|---|
| Copy file | Giữ nhãn nguồn | Nội dung, metadata và quyền mới |
| Move giữa folder/bucket | Không hạ nhãn vì đổi vị trí | Chính sách vùng đích có đáp ứng không |
| Export bảng ra CSV | Kế thừa theo trường và bản ghi thực tế được xuất | Có export cả dữ liệu nhạy cảm và sheet/metadata phụ không |
| Chuyển JSON sang XML | Giữ nhãn nếu cùng thông tin | Có bổ sung trường hoặc loại bỏ trường không |
| Convert DOCX sang PDF | Giữ nhãn theo thông tin còn truy xuất | Trường ẩn, comment, metadata và attachment |
| Nén ZIP | Mức bảo vệ bao phủ tệp bên trong | File nén có mật khẩu không đồng nghĩa nội dung ít nhạy cảm |
| Replication database | Kế thừa nội dung và tác động của tập sao | Scope, vùng lưu, quyền quản trị, volume |
| Backup/snapshot | Không tự hạ nhãn; cân nhắc tác động tích lũy | Quyền tải/restore, thời hạn và các dữ liệu khác trong cùng backup |

Ví dụ, bảng CONTACTS bị gắn RESTRICTED vì chứa thông tin định danh cùng lịch sử tương tác. Xuất toàn bộ bảng thành file XLSX không làm file thành INTERNAL. Nếu workbook có một sheet khác chứa thông tin RESTRICTED, chỉ ẩn sheet đó không đủ để hạ nhãn workbook.

### 6.1. Metadata bị mất không làm dữ liệu hết nhạy cảm

Nhiều định dạng và công cụ **không bảo toàn nhãn gắn trong metadata**. Một label trên tài liệu có thể không được đọc bởi công cụ chuyển PDF, file attachment hoặc SaaS của bên nhận.

Khi metadata không thể đi cùng payload, nên có cơ chế khác để duy trì liên hệ:

- Ghi **asset ID / lineage ID** trong bản ghi xuất.
- Tạo record riêng trong data catalog hoặc hệ thống trao đổi.
- Áp nhãn trên đối tượng đích qua API của nền tảng nhận nếu hỗ trợ.
- Chặn đường truyền không thể bảo đảm chính sách cần thiết.
- Gắn nhãn/bằng chứng vào manifest được quản trị, không chứa nội dung nhạy cảm.

Không ghi token, password hoặc khóa mật mã vào manifest để “gắn nhãn” dữ liệu.

### 6.2. Phân biệt nhãn và quyền sau khi move

Move tài liệu Confidential sang folder mới có thể giữ nhãn đúng, nhưng folder cho phép “anyone with link” đọc thì **vẫn là lỗ hổng truy cập**. Cần kiểm tra cả hai: **nhãn được bảo toàn** và **chính sách được thực thi ở đích**.

## 7. Kế thừa khi chọn trường và lọc bản ghi

Một kết quả chỉ chọn một số cột hoặc dòng từ nguồn có thể chứa **ít dữ liệu hơn**. Không nhất thiết giữ nguyên nhãn cao nhất của bảng nếu các trường quyết định mức đó **thật sự không có trong đầu ra** và không thể suy ra đáng kể qua dữ liệu còn lại.

Ví dụ bảng đơn gồm:

| Trường | Ví dụ dữ liệu | Mức gợi ý |
|---|---|---|
| order_ref | Mã đơn | Cần đánh giá liên kết |
| order_date | Ngày đơn | Có thể nhạy cảm theo ngữ cảnh |
| recipient_phone | Số liên hệ | Dữ liệu cá nhân |
| shipping_address | Địa chỉ nhận hàng | Dữ liệu cá nhân |
| product_category | Nhóm hàng | Tùy khả năng suy ra |
| order_total | Tổng tiền | Tùy ảnh hưởng và khả năng liên kết |

Một truy vấn chỉ xuất số lượng đơn theo **ngày và danh mục sản phẩm** có thể giảm độ chi tiết; nhưng nếu mỗi nhóm chỉ có một người hoặc bên nhận có dữ liệu bổ trợ, vẫn có thể suy ngược. Vì vậy cần đánh giá **khả năng nhận diện qua kết hợp**, không chỉ kiểm tra cột có chứa tên hay không.

### 7.1. Hai loại kiểm tra khi giảm trường

1. **Kiểm tra cấu trúc:** trường nhạy cảm có còn xuất hiện trực tiếp trong output, bao gồm nested object, metadata, tên file, error và trace không?
2. **Kiểm tra ngữ nghĩa:** trường còn lại có cho phép suy ra thông tin nhạy cảm qua các mối quan hệ, định danh gián tiếp hoặc tập dữ liệu bên ngoài không?

Nếu chỉ loại bỏ cột tên nhưng giữ mã khách hàng có bảng ánh xạ ở đích, không được kết luận đã loại bỏ khả năng nhận diện.

### 7.2. Nhãn của phần được trích xuất

Nếu nguồn là bảng pha trộn nhiều nhóm dữ liệu, có thể tách các view/API theo mục đích, ví dụ view cho nhân viên giao hàng và view báo cáo tổng hợp. Mỗi đầu ra nên có **record provenance và decision riêng**, thay vì sửa nhãn của bảng nguồn theo đầu ra có mức thấp nhất.

## 8. Join, union và tập hợp nhiều nguồn

Khi dữ liệu từ nhiều nguồn kết hợp, một đầu ra có thể gây hậu quả lớn hơn từng nguồn riêng vì **liên kết** hoặc **quy mô**.

### 8.1. Join

Ví dụ:

~~~text
Dataset A:
  user_ref, purchase_date, product_category
  label = INTERNAL

Dataset B:
  user_ref, full_name, phone, home_address
  label = CONFIDENTIAL

JOIN A+B:
  thông tin định danh + hành vi mua sắm
  baseline = CONFIDENTIAL
  có thể phải đánh giá impact cao hơn do khả năng liên kết
~~~

Chọn max của hai nhãn chỉ cho **mức tối thiểu ban đầu**; có thể cần nâng mức tác động nếu kết hợp tạo thông tin mới đặc biệt nhạy cảm hoặc cho phép truy xuất diện rộng.

### 8.2. Union và tích lũy

Union giữa các bảng cùng nhãn có thể làm số lượng người bị ảnh hưởng tăng từ vài trăm lên vài triệu. Dù nhãn nguồn giống nhau, **quy mô tập hợp** có thể làm C/I/A thay đổi. Không xem union là phép bảo toàn impact tuyệt đối.

### 8.3. Thêm dữ liệu ngoài tổ chức

Nếu kết hợp dữ liệu nội bộ với dữ liệu đối tác, cần kiểm tra:

- Nhãn và tiêu chí phân loại của đối tác có tương đương hệ thống nội bộ không?
- Có điều khoản về mục đích, người nhận, thời hạn và chuyển tiếp không?
- Có các tag nghĩa vụ riêng phải giữ hoặc đánh giá lại không?
- Người có quyền truy cập kết quả có được phép nhận dữ liệu từ cả hai nguồn không?

Không được coi hai nhãn có cùng **tên chữ** là tương đương nếu rubric và phạm vi khác nhau. Cần chính sách ánh xạ nhãn giữa các tổ chức.

## 9. Aggregate, mask, redact và anonymize: có được hạ nhãn không?

Đây là phần dễ sai nhất của label inheritance. **Biến đổi dữ liệu không tự động giảm impact hay nghĩa vụ**.

| Phép biến đổi | Dữ liệu gốc còn đâu? | Kết luận về nhãn đầu ra |
|---|---|---|
| **Masking hiển thị** | Thường còn nguyên ở database hoặc API | Nhãn nguồn không đổi; đầu ra cần đánh giá theo phần hiển thị và quyền truy cập |
| **Redaction thực chất** | Phần bị loại khỏi bản đầu ra, nhưng có thể còn trong nguồn | Có thể đánh giá lại bản đầu ra nếu chắc chắn phần đã loại không thể đọc/phục hồi ở bản đó |
| **Pseudonymization** | Có thể liên kết lại bằng bảng ánh xạ hoặc dữ liệu phụ | Không mặc định hạ về Public; nghĩa vụ dữ liệu cá nhân có thể còn |
| **Tokenization** | Giá trị gốc ở vault hoặc kho ánh xạ | Token có thể dùng để truy cập/khôi phục giá trị, cần đánh giá theo khả năng và scope |
| **Hashing** | Có thể kiểm tra/đoán/đối chiếu với nguồn khác | Hash không đồng nghĩa ẩn danh |
| **Aggregation** | Thông tin chi tiết giảm ở output, nguồn vẫn còn | Có thể đánh giá lại nếu nhóm đủ và kiểm soát suy ngược |
| **Anonymization đã xác minh** | Mục tiêu là không còn khả năng nhận diện hợp lý theo bối cảnh | Có thể đánh giá lại tag/nhãn trong phạm vi và bằng chứng cụ thể |
| **Encryption** | Nội dung có thể giải mã với khóa hợp lệ | Không làm mất nhạy cảm hay mục đích xử lý gốc |

**Hạ nhãn (*declassification/downgrading*) là quyết định có thẩm quyền và bằng chứng**, không phải thao tác kỹ thuật “đã chạy hash nên gắn PUBLIC”.

### 9.1. Ví dụ masking không làm mất nhãn nguồn

~~~text
Database:
  phone = 0901234567
  label = CONFIDENTIAL

UI cho nhân viên hỗ trợ:
  phone = ******4567
  output handling = đánh giá theo role và mục đích

API raw/export:
  vẫn có thể trả phone đầy đủ nếu không kiểm soát
  source label = CONFIDENTIAL
~~~

Nếu chỉ che số trên giao diện nhưng response trả số đầy đủ, **đầu ra kỹ thuật chưa được tối thiểu hóa**. Cần kiểm soát tại server/điểm chia sẻ.

### 9.2. Dữ liệu tổng hợp không tự động Public

Một báo cáo tổng số đơn theo nhóm hàng và khu vực có thể không chứa tên. Nhưng nhóm có một khách hàng, thời điểm hiếm hoặc dữ liệu bổ sung có thể khiến số liệu gắn với một người cụ thể. Đánh giá lại cần xét:

- Quy mô nhóm và rủi ro nhóm nhỏ.
- Dữ liệu phụ sẵn có với người nhận.
- Khả năng suy ra trường nhạy cảm từ nhiều báo cáo có bộ lọc khác nhau.
- Quyền truy vấn lặp lại và kết hợp các kết quả.
- Bảo vệ tính toàn vẹn nếu báo cáo được công bố.

**Nhãn công khai cần quyết định công bố riêng**, không được tự suy từ lệnh GROUP BY.

### 9.3. Kiểm tra redaction trong tài liệu

Đối với PDF/ảnh/tài liệu, việc đặt hình chữ nhật đen phía trên văn bản chưa chắc là redaction thật; lớp text, comment hoặc metadata có thể vẫn chứa giá trị gốc. Phải sử dụng phương pháp loại bỏ nội dung phù hợp và **kiểm thử đọc, trích xuất hoặc phục hồi** đầu ra theo điều kiện được phép trước khi đánh giá hạ nhãn.

## 10. Kế thừa nhãn trong luồng API, event và ETL

### 10.1. API response

Một endpoint đọc bảng chứa nhiều trường nhưng chỉ trả dữ liệu đã duyệt cần gắn nhãn cho **response cụ thể** và bảo đảm:

- Schema đầu ra dùng allowlist.
- Quyền theo người nhận, tenant và bản ghi được kiểm tra ở server.
- Không có trường nhạy cảm rò qua lỗi, headers, logs hoặc đường export khác.
- Nếu API có nhiều response profile, mỗi profile có chính sách riêng.
- Nhãn hoặc ràng buộc truy xuất được truyền sang consumer khi khả thi.

**Phân loại API không chỉ là nhãn ở endpoint**; một endpoint có thể trả các tập dữ liệu khác nhau theo role, scope và thao tác.

### 10.2. Event và queue

Một event chứa cả thông tin giao hàng và token có thể phải kế thừa nhãn phù hợp với thành phần đó. Nếu chỉ cần báo trạng thái, thay event đầy đủ bằng mã đơn và trạng thái giúp giảm dữ liệu được sao đến nhiều consumer.

Cần kiểm tra:

- Schema và trường thực sự publish.
- Topic/queue, danh sách consumer, quyền subscribe và replay.
- Message retention, dead-letter queue và bản sao ở các consumer.
- Việc thêm trường không tự lộ dữ liệu sang mọi subscriber.
- Nhãn có được truyền qua header/metadata hay phải ánh xạ bằng registry.

Nếu nhãn nằm trong message header, **nội dung dữ liệu vẫn có thể bị sao riêng không kèm header**; consumer phải tuân thủ hợp đồng schema và policy ở nơi lưu.

### 10.3. ETL/ELT và kho phân tích

Pipeline thường tạo bảng mới từ nhiều nguồn. Mỗi bước cần biết:

- Input asset IDs và nhãn tại phiên bản dữ liệu đang xử lý.
- Phép biến đổi: chọn trường, lọc hàng, join, aggregate, masking, enrichment.
- Output schema và khả năng nhận diện/khai thác thực tế.
- Bên có quyền query/export kết quả.
- Retention, refresh, snapshot và đường xóa.

Đừng gắn nhãn thấp cho toàn kho phân tích chỉ vì mục đích “BI”. Kho có thể lưu các bảng thô, staging, feature store và báo cáo tổng hợp với mức khác nhau.

### 10.4. Bảng quy tắc cho pipeline

| Phép xử lý | Kế thừa mặc định | Khi nào cần đánh giá lại? |
|---|---|---|
| Load nguyên bản sang staging | Giữ nhãn nguồn | Khi staging bổ sung dữ liệu hoặc thay quy mô |
| Rename cột | Giữ nhãn theo thông tin | Không hạ vì đổi tên |
| Select subset | Kế thừa theo trường/bản ghi có mặt | Khi phần gây tác động đã được loại và không thể suy ra |
| Join | Gộp nhãn bảo thủ, xem tác động liên kết | Khi join tạo hồ sơ nhạy cảm hơn |
| Aggregate | Giữ nhãn bảo thủ đến khi đánh giá | Khi có bằng chứng giảm độ chi tiết/suy ngược |
| Pseudonymize/tokenize | Kế thừa các nghĩa vụ còn áp dụng | Khi khả năng liên kết thay đổi có thể chứng minh |
| Export CSV | Giữ nhãn của nội dung xuất | Khi output chính thức được giảm và phê duyệt |
| Publish dashboard | Phải đánh giá dữ liệu hiển thị và quyền tải | Khi thay filter, drill-down, nhóm nhỏ hoặc dữ liệu phụ |
| Write to log | Log phải phản ánh nội dung đã ghi | Khi redaction được triển khai và xác minh |
| Restore backup | Giữ nhãn nguồn thích hợp và kiểm tra trạng thái hiện hành | Khi dữ liệu hoặc nghĩa vụ đã thay đổi từ lúc tạo backup |

## 11. Kế thừa nhãn theo C/I/A và điều kiện đa chiều

Nhiều mô hình quản trị dùng một nhãn tổng hợp, nhưng quyết định impact gốc có thể là vector ba chiều:

~~~text
Source A: C=High, I=Moderate, A=Low
Source B: C=Low,  I=High,     A=Moderate
~~~

Khi đầu ra chứa thông tin từ cả hai nguồn, có thể áp **quy tắc hợp từng chiều** như:

~~~text
Output baseline:
  C = max(High, Low)       = High
  I = max(Moderate, High)  = High
  A = max(Low, Moderate)   = Moderate
~~~

Đây là quy tắc **minh họa khi có một thang C/I/A tương thích và quan hệ đóng góp rõ ràng**. Availability đặc biệt phụ thuộc nghiệp vụ: nếu đầu ra là bản tổng hợp không quan trọng, mức A có thể cần đánh giá theo nhu cầu sử dụng riêng thay vì sao chép cơ học mức A của database nguồn.

Một dữ liệu I cao có thể cần bảo vệ tính toàn vẹn khi xuất báo cáo; nếu chỉ nhìn nhãn C cao hay thấp, hệ thống dễ bỏ sót quyền sửa, chữ ký, đối soát hoặc tính chính xác của thông tin được công bố.

### 11.1. Rủi ro của nhãn tổng hợp duy nhất

Nếu hệ thống gắn RESTRICTED vì C cao, các kiểm soát có thể tập trung quá nhiều vào mã hóa và bí mật mà quên I hoặc A. Nên giữ metadata **C/I/A riêng** trong hồ sơ quyết định để chọn kiểm soát đúng:

- C cao: hạn chế đọc, export, sao chép, masking và mã hóa.
- I cao: kiểm soát quyền sửa, kiểm chứng dữ liệu và đối soát.
- A cao: bảo đảm khả năng truy cập đúng thời điểm, backup và thử phục hồi.
- Nhiều nghĩa vụ: thêm điều kiện chia sẻ, retention và chứng cứ theo phạm vi áp dụng.

## 12. Kế thừa tag nghĩa vụ, mục đích và điều kiện chia sẻ

Không phải mọi tag đều có thể cộng hoặc copy một cách máy móc. Ví dụ **personal_data** có thể vẫn áp dụng với đầu ra giả danh, nhưng cần xem lại với đầu ra đã được ẩn danh thực chất theo định nghĩa áp dụng. Một tag hợp đồng có thể giới hạn sử dụng tài liệu của đối tác cho dự án nhất định, ngay cả khi một số thông tin được trích tách.

Các yếu tố cần xét:

1. **Phạm vi tag:** tag áp cho trường nào, hoạt động nào, chủ thể dữ liệu nào?
2. **Nguồn và phiên bản:** quy định/hợp đồng nào tạo ra điều kiện này?
3. **Phép biến đổi:** dữ liệu gốc hoặc khả năng liên kết nào còn lại?
4. **Bên nhận:** quyền, vai trò và mục đích ở đích có được phép không?
5. **Nghĩa vụ mới:** dữ liệu ghép/tổng hợp có tạo ra điều kiện xử lý mới?
6. **Đầu mối quyết định:** ai phê duyệt hạ/bỏ tag trong trường hợp xác định?

Một công thức vận hành hữu ích:

> **Obligation tags của output = các nghĩa vụ còn áp dụng từ nguồn, sau khi xét phạm vi và biến đổi, cộng với nghĩa vụ mới phát sinh; mọi thay đổi phải có căn cứ và thẩm quyền.**

Không đồng nghĩa lấy union vô điều kiện trong mọi trường hợp. Với phần dữ liệu đã được loại bỏ hoàn toàn và không thể suy ra, một nghĩa vụ vốn gắn riêng với phần đó có thể không còn áp dụng ở output; cần kiểm chứng và ghi lý do.

### 12.1. Mục đích không tự mở rộng khi copy

Data analyst sao chép dữ liệu đơn hàng để phân tích hiệu quả giao hàng. Việc bản sao được gắn Confidential đúng **không tự cấp quyền** dùng dữ liệu để quảng cáo hoặc huấn luyện mô hình. Mục đích và phạm vi xử lý là quyết định riêng theo điều kiện áp dụng.

### 12.2. Kế thừa điều kiện nhà cung cấp

Nếu một dữ liệu được nhận theo hợp đồng chỉ cho phép dùng để hỗ trợ khách hàng, bản sao trong hệ thống ticket hoặc BI không tự được dùng cho mục đích khác. Data map và catalog phải lưu **nghĩa vụ gắn với nguồn**, các điểm chia sẻ và bên nhận tiếp theo.

Khi hợp đồng chấm dứt, cần kiểm tra **quyền tiếp tục sử dụng và nghĩa vụ trả lại/xóa** ở những bản sao đã nhận, không chỉ ngừng kết nối API.

## 13. Nhãn của email, attachment và tài liệu phi cấu trúc

Email là trường hợp inheritance đặc biệt vì có body, subject, quoted history, attachment và link tới tài liệu.

Một quy tắc bảo thủ minh họa:

~~~text
Subject: Internal
Body: Internal
Quoted history: Confidential
Attached workbook: Restricted
Whole message handling label: Restricted
~~~

Khi forward, reply-all hoặc gửi email ra ngoài, thông điệp mới cần kế thừa nhãn của **tất cả nội dung còn được người nhận truy cập**. Nếu một attachment đã bị loại bỏ thực sự, có thể phân loại lại thông điệp mới theo nội dung còn lại, sau khi kiểm tra quoted history, link và metadata.

**Không dùng nhãn ở subject hoặc disclaimer làm bằng chứng bảo vệ.** Người nhận có thể tải attachment, sao chép nội dung, hoặc đưa email vào CRM. Một file đính kèm được gắn nhãn trong nền tảng nguồn có thể mất metadata khi gửi ra ngoài.

### 13.1. Với tài liệu có thành phần ẩn

- File Excel có sheet ẩn, công thức, biểu đồ hoặc dữ liệu nguồn.
- Tài liệu Word có comment, track changes và metadata.
- PDF có text layer dưới lớp che hoặc file đính kèm.
- Hình ảnh có chữ, khuôn mặt hoặc metadata liên quan.
- File ZIP chứa nhiều tài liệu với mức khác nhau.

Đánh giá nhãn theo nội dung **có thể truy xuất được**, không chỉ phần nhìn thấy đầu tiên.

### 13.2. Link không đồng nghĩa dữ liệu không được chia sẻ

Email chỉ chứa URL tới tài liệu Confidential vẫn có thể cung cấp khả năng truy cập nếu link mở được cho mọi người. Cần xem quyền ở đích, thời hạn, danh tính và quyền tải. Nếu URL chứa token truy cập, bản thân URL có thể là bí mật cần bảo vệ.

## 14. Kế thừa nhãn tại API gateway, DLP và hệ thống nhận

Một nhãn chỉ hữu ích khi có cách liên kết từ metadata tới **quy tắc cho phép hoặc chặn hành động**.

Ví dụ:

| Hành động | Đầu vào cần kiểm tra | Phản ứng minh họa |
|---|---|---|
| API đọc một bản ghi | Nhãn trường, role, tenant, purpose | Trả đúng field allowlist |
| API export hàng loạt | Nhãn tập, phạm vi bản ghi, quyền export | Yêu cầu quyền riêng, quota, audit |
| Email gửi ra ngoài | Nhãn nội dung/attachment, bên nhận, mục đích | Cho phép qua kênh duyệt, yêu cầu review hoặc chặn |
| Tải file lên SaaS | Nhãn file, vùng nhận, hợp đồng, retention | Chỉ cho phép điểm nhận đã phê duyệt |
| Sao dữ liệu production sang test | Nhãn nguồn, khả năng giảm dữ liệu, quyền test | Ưu tiên synthetic, chỉ ngoại lệ có kiểm soát |
| Tạo dashboard công khai | Nhãn output, khả năng suy ngược, quyền công bố | Phải qua review phát hành |
| Ghi log request | Trường thực sự xuất hiện trong log | Redact nguồn, gắn nhãn log và hạn chế truy cập |

**DLP có thể hỗ trợ phát hiện**, nhưng không phải bằng chứng rằng tất cả dữ liệu đã được phân loại đúng. Một file nén mã hóa, ảnh khó đọc hoặc nhãn bị mất có thể vượt ngoài khả năng của công cụ. Thiết kế phải xử lý cả **unknown/scan failure**, không coi “không thấy tín hiệu” là Public.

### 14.1. Khác biệt giữa propagation và enforcement

- **Propagation:** nhãn và metadata của nguồn được truyền hoặc ánh xạ tới đầu ra.
- **Enforcement:** hệ thống đích thực sự giới hạn đọc, ghi, export, chia sẻ và lưu theo policy.
- **Verification:** kiểm tra cho thấy nhãn khớp nội dung và quyền/chính sách đang hoạt động.

Một API có thể trả header nhãn CONFIDENTIAL, nhưng nếu consumer lưu dữ liệu vào bucket công khai thì propagation **đúng** mà enforcement **sai**. Phải đánh giá cả hai.

## 15. Label inheritance cho log, cache, search index và backup

### 15.1. Log và telemetry

Một ứng dụng có dữ liệu Confidential nhưng chỉ ghi log **mã tham chiếu và lỗi kỹ thuật** có thể cần đánh giá riêng cho log. Ngược lại, nếu log lưu nguyên request body chứa dữ liệu nhạy cảm thì log phải được phân loại theo nội dung thực.

~~~text
Không nên:
  ERROR request failed phone=0901234567 token=secret
  log label=INTERNAL

Nên:
  ERROR request failed request_ref=REQ-2048 code=INVALID_INPUT
  log label=đánh giá theo khả năng liên kết và nội dung
~~~

Việc bỏ phone/token khỏi log là **minimization**, nhưng mã tham chiếu vẫn có thể gắn với người dùng qua hệ thống khác. Không tự kết luận mọi log sau redaction là Public.

### 15.2. Cache và search index

Cache và index có thể giữ một phần hoặc toàn bộ dữ liệu nguồn, đôi khi thêm các trường biến đổi phục vụ tìm kiếm. Cần biết:

- Những trường nào được index/cache?
- Ai có thể query hoặc tải dữ liệu?
- Dữ liệu có thể tìm kiếm bằng khóa nào, có liên kết ngược về cá nhân không?
- TTL và cơ chế invalidate có hoạt động khi dữ liệu nguồn đổi hoặc bị xóa không?
- Metadata nhãn có được truyền trong quá trình đồng bộ không?

Nếu index chỉ chứa mã đơn và trạng thái, có thể đánh giá riêng; nếu chứa toàn bộ ghi chú khách hàng, phải kế thừa mức tương xứng.

### 15.3. Backup và snapshot

Backup thường chứa dữ liệu của **nhiều tài sản cùng lúc**. Mức bảo vệ của backup phải đáp ứng các nội dung trong đó, đồng thời xét tác động tăng do quy mô, khả năng restore hoặc khả năng truy cập hàng loạt.

**Mã hóa không làm backup hết nhạy cảm.** Quyền tải, quyền giải mã, lưu khóa, vùng lưu, bản sao và lịch quay vòng phải được kiểm soát.

Sau restore, nhãn và policy cần được **đối chiếu với trạng thái hiện hành**. Nếu snapshot cũ khôi phục bản ghi đã xóa hợp lệ, hệ thống phải tái áp yêu cầu xóa/giới hạn trước khi dữ liệu được dùng lại.

### 15.4. Dev/test

Khi copy dataset từ production sang test, nhãn không được tự hạ xuống INTERNAL chỉ vì tên môi trường là TEST. Ưu tiên dữ liệu giả lập, dữ liệu tổng hợp đã đánh giá hoặc bản test được xử lý giảm dữ liệu có thể kiểm chứng.

Nếu dữ liệu production thực sự cần trong test theo ngoại lệ được phê duyệt, phải áp quyền, thời hạn, kiểm soát log, backup, snapshot và quy trình dọn dẹp phù hợp.

## 16. Data lineage: điều kiện để inheritance có thể kiểm chứng

Không biết dữ liệu đầu ra đến từ đâu thì khó giải thích vì sao nó có nhãn hiện tại. Một mô hình lineage cần ghi:

- **Input assets:** ID nguồn và phiên bản nhãn tại thời điểm tạo.
- **Transformation:** phép xử lý thực tế, version của pipeline hoặc công cụ.
- **Output assets:** ID đầu ra, schema, nơi lưu, scope và bên nhận.
- **Propagation rule:** quy tắc áp dụng và version policy.
- **Reclassification decision:** quyết định mới, lý do, bằng chứng, người duyệt.
- **Operational evidence:** thời gian tạo, job/run ID, kiểm thử và sự kiện lỗi.
- **Lifecycle links:** retention, các bản sao, lệnh xóa và phản hồi downstream.

### 16.1. Sơ đồ ví dụ

~~~mermaid
flowchart LR
    A["orders.delivery_contact\nConfidential"] -->|Copy nguyên| B["Staging raw\nConfidential"]
    B -->|Chọn trường cần thiết| C["Delivery API payload\nLabel theo scope thực tế"]
    B -->|Join với lịch sử mua| D["Analytics raw joined\nĐánh giá tác động kết hợp"]
    D -->|Aggregate + kiểm chứng| E["Báo cáo tổng hợp\nCó thể tái phân loại"]
    A -->|Backup| F["Snapshot\nBảo vệ theo dữ liệu và quy mô"]
    B -->|Redacted log events| G["Observability\nĐánh giá nội dung log"]
    C -->|Gửi cho đối tác| H["Đối tác giao vận\nNghĩa vụ + retention đích"]
~~~

Dữ liệu biến đổi khác nhau dẫn đến **nhánh quyết định riêng**. Bản staging giữ nguyên dữ liệu và nhãn nguồn; báo cáo tổng hợp có thể có nhãn khác khi được chứng minh; backup vẫn cần bảo vệ mạnh; payload API chỉ được gửi nếu phạm vi đúng mục đích.

### 16.2. Nhãn thay đổi ở nguồn có lan tới đích không?

Khi nguồn được nâng nhãn vì phát hiện trường nhạy cảm, phải tìm các bản sao và dữ liệu dẫn xuất liên quan để đánh giá lại. Có thể triển khai cơ chế:

1. Ghi **label_changed** event với asset ID, version và thời điểm.
2. Truy vấn lineage downstream có thể bị ảnh hưởng.
3. Đánh dấu các đầu ra cần re-evaluation; áp bảo vệ tạm nếu phù hợp.
4. Cập nhật quyền, DLP, storage policy và nhãn của bản sao khi được xác minh.
5. Kiểm tra hành vi thực tế và ghi trạng thái hoàn thành.

Không nhất thiết mọi output đều được nâng nhãn y nguyên: bản tổng hợp đã được phê duyệt có thể không còn thông tin bị ảnh hưởng. Nhưng không được bỏ qua việc **kiểm tra** chỉ vì output có tên “public_report”.

## 17. Cơ chế hạ nhãn có kiểm soát

**Declassification** là quá trình xác định một đầu ra không còn cần mức bảo vệ cũ do nội dung hoặc bối cảnh đã thực sự thay đổi và được phê duyệt theo chính sách.

Một quy trình tối thiểu:

1. **Định danh:** tài sản đầu ra và nguồn, phạm vi trường/bản ghi.
2. **Giải thích biến đổi:** đã loại bỏ hoặc tổng hợp thông tin nào, bằng cách nào?
3. **Đánh giá hậu quả:** C/I/A ở đầu ra còn ra sao, có thể liên kết hay suy ngược không?
4. **Xét nghĩa vụ:** tag luật/hợp đồng nào vẫn áp dụng, có mục đích mới không?
5. **Đánh giá người nhận:** dự định chia sẻ cho ai, dưới quyền nào?
6. **Kiểm tra kỹ thuật:** quét/trích xuất đầu ra, kiểm tra metadata, hidden fields, file phụ, inference nếu liên quan.
7. **Phê duyệt:** người có thẩm quyền kết luận bằng văn bản hoặc record tương đương.
8. **Lưu bằng chứng:** version, kết quả test, người duyệt, thời điểm và trigger rà soát.
9. **Phát hành:** chỉ gắn nhãn thấp/công khai cho đầu ra đã được kiểm tra, không sửa nhãn dữ liệu nguồn.
10. **Rà soát lại:** khi thay dataset, thuật toán, nhóm người nhận hoặc dữ liệu phụ.

### 17.1. Không tự động hạ nhãn vì “đã masking”

Một dashboard có thể hiển thị số điện thoại đã che, nhưng API backend vẫn gửi số thật; người dùng có thể xem network response. Khi đó không có cơ sở để coi **API output** đã giảm nhạy cảm chỉ dựa vào giao diện.

### 17.2. Phân biệt hạ nhãn và cấp ngoại lệ

Nếu công ty cần chia sẻ một file Confidential với đối tác có mục đích hợp lệ, có thể **phê duyệt chia sẻ có kiểm soát** mà không đổi nhãn sang Public. Hạ nhãn chỉ để vượt qua DLP là anti-pattern.

Ngược lại, nếu dữ liệu đã thực sự được biến đổi thành báo cáo được duyệt công bố, có thể phát hành **đầu ra riêng** với nhãn phù hợp mà không cần giữ nhãn cũ cho mọi người nhận.

## 18. Khi có xung đột, thiếu metadata hoặc nhãn không tương đương

### 18.1. Hai nguồn cùng tên nhãn, khác rubric

Đối tác A gọi dữ liệu “Restricted” nghĩa là chỉ cấm công bố bên ngoài, còn tổ chức B dùng “Restricted” cho mức tác động tối cao và yêu cầu kiểm soát xuất đặc biệt. Không thể gộp chỉ bằng tên chữ.

Cần **label mapping agreement** xác định thang nguồn, thang đích, phiên bản, phạm vi và tác động, cùng người duyệt. Khi không ánh xạ được, dùng trạng thái cần rà soát với biện pháp bảo vệ tạm tương xứng.

### 18.2. Nhãn của một object xung đột với nội dung

File có metadata INTERNAL nhưng công cụ phát hiện danh sách khách hàng và bảng lineage cho biết được xuất từ nguồn CONFIDENTIAL. Cần coi đó là **bất đồng cần điều tra**, không mặc định metadata là chân lý.

Hành động có thể gồm quarantine, hạn chế tải/xuất, xác minh nội dung và nguồn, sửa nhãn khi có căn cứ, và khắc phục pipeline gây mất nhãn.

### 18.3. Metadata bị sửa trái phép

Label của tài sản cần được bảo vệ khỏi thay đổi không có thẩm quyền. Nếu bất kỳ người dùng nào có thể sửa nhãn RESTRICTED thành PUBLIC để gửi ra ngoài, policy dễ bị vô hiệu hóa.

Cần:

- RBAC tách quyền gắn nhãn, đề xuất hạ nhãn và phê duyệt.
- Audit thay đổi trước/sau, lý do, người thực hiện và policy version.
- Kiểm soát tự động phát hiện nhãn thấp bất thường so với lineage.
- Quy trình xử lý sự cố và phục hồi metadata đáng tin.

### 18.4. Không thể xem nội dung vì mã hóa

Khi dữ liệu được mã hóa end-to-end hoặc attachment không thể đọc, không được xem là Public vì công cụ DLP không quét được. Có thể dựa vào nhãn nguồn có độ tin cậy, tuyên bố của người có trách nhiệm và workflow phê duyệt, kết hợp chính sách chặn/rà soát khi không đủ dữ kiện.

## 19. Kết nối label inheritance với retention và xóa dữ liệu

Nhãn giúp chọn **cách bảo vệ**; retention xác định **giữ vì sao, từ khi nào, tới khi nào và xử lý lúc hết hạn**. Không suy ra “Confidential = 90 ngày” hay “Public = giữ mãi”.

Khi dữ liệu được tạo bản sao, cần xét:

| Nội dung | Câu hỏi |
|---|---|
| Mục đích của bản sao | Có thật sự cần lưu để thực hiện công việc riêng không? |
| Nghĩa vụ ở đích | Có pháp luật, hợp đồng hoặc điều kiện giữ nào áp dụng? |
| Trigger hết hạn | Tính từ đơn hoàn thành, ticket đóng, job tạo hay hợp đồng kết thúc? |
| Phạm vi giữ | Giữ toàn bộ trường hay chỉ chứng từ tối thiểu? |
| Hệ thống phụ | Cache, index, log, export, archive, backup, SaaS có bản nào? |
| Ngoại lệ | Hold được duyệt cho dữ liệu nào và tới khi nào rà soát? |
| Xóa/giảm dữ liệu | Có job, retry, xác nhận và bảo vệ sau restore không? |
| Người chịu trách nhiệm | Custodian nào có thể thực thi tại nguồn và từng nơi nhận? |

### 19.1. Đánh giá lại nhãn sau khi hết mục đích

Khi một số trường đã được xóa nhưng các trường khác được giữ vì nghĩa vụ hợp lệ, có thể cần **tái phân loại tài sản còn lại**, đồng thời bảo toàn metadata lịch sử về các bước xử lý. Không được hạ nhãn nguồn chỉ vì một bản sao riêng đã giảm trường.

Ví dụ, sau khi giao hàng, phần địa chỉ/ghi chú đã được xử lý theo chính sách; chứng từ tối thiểu còn lại trong archive có thể có nhãn và retention riêng. Nếu chứng từ vẫn cho phép nhận diện người hoặc chứa thông tin nhạy cảm, vẫn phải bảo vệ tương ứng.

### 19.2. Xóa phải theo lineage

Một yêu cầu xóa hợp lệ có thể liên quan đến dữ liệu đã được chuyển sang index, cache, kho phân tích, email, file export và đối tác. Label inheritance và lineage giúp tìm các nơi cần đánh giá/xử lý; **chỉ thay nhãn hoặc xóa record catalog không xóa dữ liệu thực**.

Cần có lệnh xử lý tới từng hệ thống, trạng thái, retry và xác nhận. Với backup bất biến không hỗ trợ xóa bản ghi riêng, cần đánh giá nghĩa vụ, vòng quay backup, quyền restore và cơ chế tái áp yêu cầu xóa trước khi sử dụng dữ liệu phục hồi.

## 20. Thiết kế policy engine cho label inheritance

Một cơ chế kỹ thuật có thể gồm:

- **Data catalog** quản lý asset IDs, nhãn, impact C/I/A, obligation tags, owner, custodian và retention.
- **Lineage collector** thu quan hệ nguồn–đích, phép biến đổi và phiên bản pipeline.
- **Policy registry** lưu thang nhãn, quy tắc kế thừa, mapping giữa các nền tảng và điều kiện hạ nhãn.
- **Classification service** đề xuất/kiểm tra nhãn từ metadata và nội dung khi phù hợp.
- **Authorization/enforcement** thực thi quyền, kênh chia sẻ, masking, export và storage policy.
- **Review workflow** phê duyệt quyết định thay đổi nhãn, xử lý xung đột và ngoại lệ.
- **Audit & monitoring** kiểm tra nhãn, thay đổi, bản sao mới, cảnh báo thiếu label hoặc drift.
- **Lifecycle controller** theo dõi retention, deletion và trạng thái bản sao theo lineage.

### 20.1. Mẫu YAML quy tắc inheritance

Đây là **mẫu policy minh họa**, không phải chuẩn bắt buộc của sản phẩm hay YAML metadata bài học.

~~~yaml
policy_id: DATA-LABEL-INHERITANCE-EXAMPLE
version: 1
status: illustrative_not_approved

classification:
  scale: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
  order: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
  impact_dimensions: [confidentiality, integrity, availability]

default_rules:
  exact_copy: preserve_source_label
  move: preserve_source_label
  format_conversion: preserve_unless_verified_change
  union: conservative_join_then_assess_volume
  join: conservative_join_and_linkage_assessment
  projection: inherit_contributing_fields_and_assess_output
  aggregation: preserve_provisional_until_reviewed
  masking: do_not_downgrade_source
  pseudonymization: preserve_applicable_obligations
  backup: protect_by_contents_and_scale
  unknown_source_label: hold_for_review

obligation_handling:
  propagate_applicable_tags: true
  reassess_when_data_removed_or_anonymized: true
  require_legal_or_privacy_review_when_applicable: true
  do_not_copy_retention_duration_without_basis: true

downgrade:
  require_approved_decision: true
  evidence:
    - output_schema
    - transformation_version
    - lineage_inputs
    - linkability_assessment
    - intended_recipients
    - reviewer_identity
  never_change_source_label_by_output_downgrade: true

enforcement:
  verify_target_meets_source_controls: true
  reject_unlabeled_external_exports: true
  audit_label_changes: true
  check_access_and_purpose_at_destination: true
  prevent_unapproved_public_release: true

review_triggers:
  - source_label_changed
  - schema_changed
  - data_volume_increased
  - new_join_or_enrichment
  - new_recipient
  - new_processing_purpose
  - transform_changed
  - retention_or_legal_requirement_changed
~~~

Một file policy có nội dung như trên **không tự làm hệ thống tuân thủ**. Cần có bộ điều khiển thật, tích hợp với các điểm dữ liệu, thử nghiệm và bằng chứng. Nếu một nền tảng không hỗ trợ truyền nhãn, phải bổ sung cơ chế bù hoặc chặn đường chia sẻ không bảo đảm.

### 20.2. Metadata record cho đầu ra có lineage

~~~yaml
asset_id: analytics.delivery_daily_summary
label_decision:
  state: approved_for_documented_output
  internal_label: INTERNAL
  ci_a:
    confidentiality: LOW
    integrity: MODERATE
    availability: LOW
  decision_reference: CONTROLLED-REVIEW-ID

lineage:
  inputs:
    - asset_id: orders.delivery_contact
      source_label_at_run: CONFIDENTIAL
    - asset_id: orders.order_items
      source_label_at_run: CONFIDENTIAL
  transform:
    id: daily_aggregated_counts
    version: "2.1"
    actions:
      - select_required_fields
      - remove_direct_identifiers
      - aggregate_by_day_and_category
      - review_small_groups
  output_schema_reference: approved_output_schema

applicability:
  purpose: internal_delivery_reporting
  recipient_scope: approved_analytics_roles
  external_publication: not_approved
  obligation_review_reference: CONTROLLED-LEGAL-REVIEW

lifecycle:
  retention_policy_reference: approved_reporting_retention
  deletion_lineage_tracking: required

governance:
  reviewer_role: data_owner_and_security
  evidence_reference: CONTROLLED-OUTPUT-REVIEW
  triggers:
    - change_in_group_granularity
    - change_in_source_fields
    - new_data_linkage
    - external_publication_request
~~~

Trạng thái approved và các reference là **giả định bài tập**; trong thực tế chỉ dùng nếu có quyết định được xác minh. Lưu ý: một output được đánh giá INTERNAL để dùng trong báo cáo nội bộ không có nghĩa **được công bố công khai**; quyết định chia sẻ là riêng.

## 21. Pseudocode xác định nhãn đầu ra

~~~text
function proposeOutputClassification(inputs, transformation, outputContext):
    assert inputs.notEmpty()
    assert outputContext.purpose.isDocumented()

    sourceMetadata = loadVerifiedMetadata(inputs)
    if sourceMetadata.hasUnknownOrConflictingLabel():
        return NEEDS_REVIEW_WITH_PROTECTIVE_HANDLING

    lineage = recordInputsAndTransformVersion(
        sourceMetadata,
        transformation.version
    )

    provisionalLabel = policy.conservativeJoin(
        sourceMetadata.classificationLabels
    )
    provisionalCIA = policy.combineCIAWhenApplicable(
        sourceMetadata.impactVectors,
        transformation,
        outputContext
    )

    if transformation.isExactCopyOrFormatOnly():
        proposed = preserveAppropriateSourceHandling(
            provisionalLabel,
            provisionalCIA,
            sourceMetadata.obligations
        )
    else:
        proposed = assessActualOutput(
            outputSchema = transformation.outputSchema,
            transforms = transformation.operations,
            abilityToReidentify = outputContext.linkability,
            recipients = outputContext.recipients,
            scale = outputContext.recordVolume,
            sourceLabels = provisionalLabel
        )

    if proposed.isLessRestrictiveThan(provisionalLabel):
        proposed.state = "PENDING_DECLASSIFICATION_APPROVAL"
        proposed.requireEvidenceAndAuthorizedReviewer()

    proposed.obligations = evaluateApplicableObligations(
        sourceMetadata.obligations,
        transformation,
        outputContext
    )
    proposed.retention = resolveApprovedOutputRetention(outputContext)
    proposed.lineage = lineage

    assert destinationCanEnforce(proposed.handlingRequirements)
    return proposed
~~~

Pseudocode minh họa logic, không phải một thuật toán đủ để kết luận pháp lý. Các hàm **assessActualOutput** và **evaluateApplicableObligations** phải dùng tiêu chí, quy trình và người có thẩm quyền thực sự. Trong hệ thống vận hành cần tính đến concurrency, dữ liệu đến muộn, idempotency, lỗi metadata, trường hợp schema thay đổi, chính sách versioned và khả năng rollback.

### 21.1. Đừng chỉ tin vào thông tin người dùng tự khai

Nếu một người xuất tài liệu Restricted rồi tự chọn nhãn Public, hệ thống cần xét **nhãn nguồn và output**, người có quyền declassification và bằng chứng. Nhãn do người dùng chọn là đầu vào đánh giá, không phải lý do để bỏ qua kiểm soát DLP.

### 21.2. Không để pipeline “fail open”

Nếu không đọc được nhãn nguồn, thiếu kết quả review hoặc không thể ghi metadata đích, pipeline không nên mặc định hạ nhãn để giữ tiến độ. Hệ thống có thể giữ dữ liệu trong vùng hạn chế, chặn chia sẻ ra ngoài hoặc phát cảnh báo và xử lý theo policy đã duyệt.

## 22. Ví dụ xuyên suốt: dữ liệu đơn hàng và báo cáo

Giả sử nền tảng bán hàng có bảng **orders.delivery_contact** được gắn Confidential và một bảng **orders.order_items** chứa thông tin giao dịch.

Mục tiêu là cho nhóm vận hành gửi thông tin cần thiết cho đối tác giao nhận, đồng thời tạo báo cáo doanh số theo ngày.

### 22.1. Nhánh A — Tạo payload giao vận

Thông tin cần có thể gồm mã vận đơn, tên, số điện thoại và địa chỉ giao nhận. Đầu ra vẫn chứa dữ liệu cá nhân và phải được phân loại, chia sẻ, lưu giữ tương xứng. Không có cơ sở hạ nhãn chỉ vì số trường ít hơn bảng nguồn.

Cần:

- Field allowlist và lọc đúng đơn của đối tác đã được phân công.
- Client identity riêng; quyền theo bản ghi và mục đích.
- Kiểm soát log không ghi payload nhạy cảm.
- Điều kiện xử lý của đối tác, dữ liệu chuyển tiếp và xóa ở đích.
- Metadata lineage từ nguồn tới outbound API và bản copy tại đối tác nếu có thể theo dõi.

### 22.2. Nhánh B — Tạo báo cáo tổng hợp

Một truy vấn minh họa:

~~~sql
-- Mẫu SQL có mục tiêu chỉ tạo thống kê theo ngày và danh mục.
-- Bản tổng hợp vẫn phải kiểm tra nhóm nhỏ và khả năng suy ngược.
SELECT
    CAST(created_at AS DATE) AS order_day,
    product_category,
    COUNT(*) AS order_count
FROM approved_orders_reporting_view
GROUP BY CAST(created_at AS DATE), product_category;
~~~

Không xuất trực tiếp số điện thoại hay địa chỉ. Tuy nhiên, nếu một danh mục tại một ngày chỉ có một giao dịch, vẫn có thể suy ra thông tin trong một số ngữ cảnh. Vì vậy, đầu ra được gắn **provisional label** và yêu cầu kiểm tra khả năng suy ngược, quyền xem, khả năng drill-down và việc công bố.

Sau khi có bằng chứng và phê duyệt, báo cáo nội bộ có thể có nhãn phù hợp riêng; nguồn gốc vẫn giữ nhãn cũ. Nếu muốn công bố báo cáo, **phải có quyết định phát hành riêng**.

### 22.3. Nhánh C — Sao sang test

Đội QA muốn dùng dữ liệu đơn thật để tái hiện lỗi. **Label inheritance** không cho phép tự động đổi Confidential thành Internal khi copy sang test. Cần xem liệu dữ liệu giả lập hoặc bản biến đổi đã kiểm chứng có đủ mục đích.

Nếu cần ngoại lệ cho dữ liệu thật, yêu cầu phê duyệt cụ thể và thời hạn xóa. Kiểm tra snapshot, test logs, file export và backup của môi trường test.

### 22.4. Nhánh D — Backup production

Backup phải được kiểm soát theo nội dung tích lũy và phạm vi restore. Nếu nguồn nâng nhãn do thêm trường nhạy cảm, policy backup và quyền tải/restore cũng cần được xem lại. Khi restore dữ liệu cũ, kiểm tra trạng thái quyền, retention và yêu cầu xóa hiện tại.

### 22.5. Bảng tổng hợp quyết định

| Output | Kế thừa/đánh giá | Có thể hạ nhãn tự động không? | Điểm quan trọng |
|---|---|---|---|
| Raw staging copy | Kế thừa nhãn nguồn | **Không** | Cùng nội dung, khác nơi lưu |
| Payload giao vận | Đánh giá theo trường thực tế và bên nhận | **Không chỉ vì ít trường** | Vẫn có định danh, quyền/mục đích chia sẻ |
| Báo cáo tổng hợp | Kế thừa bảo thủ rồi đánh giá lại | **Không trước khi có bằng chứng** | Nhóm nhỏ, liên kết và quyết định công bố |
| Dữ liệu test copy | Kế thừa nội dung thật | **Không** | Môi trường test không làm hậu quả thấp |
| Synthetic test data độc lập | Phân loại theo nội dung đã tạo | Có thể đánh giá riêng | Không chứa thông tin cá nhân thật và không liên kết nguồn |
| Backup nguyên database | Kế thừa và xem quy mô tích lũy | **Không** | Quyền restore, mã hóa, vòng đời |
| Log đã loại trường nhạy cảm | Đánh giá nội dung và mã tham chiếu còn lại | Có thể đánh giá lại sau kiểm chứng | Tránh sao payload, vẫn xét liên kết |

## 23. Kiểm thử label inheritance

Bộ kiểm thử nên bao phủ **truyền nhãn, tính đúng của nhãn và khả năng thực thi**. Chỉ kiểm tra rằng một trường metadata được copy không đủ.

| Test case | Kết quả mong đợi |
|---|---|
| Copy file Confidential sang folder mới | File giữ nhãn phù hợp; vùng đích phải đủ kiểm soát |
| Convert DOCX Confidential sang PDF | Output không tự hạ nhãn; kiểm tra hidden/comment và metadata |
| Export CSV chỉ chọn các trường ít nhạy cảm hơn | Có nhãn tạm và quy trình đánh giá output theo nội dung thực |
| Join dữ liệu định danh với dữ liệu hành vi | Mức bảo vệ ban đầu không thấp hơn nguồn; đánh giá liên kết có thể nâng impact |
| Union nhiều dataset giống nhãn | Đánh giá thêm tác động quy mô tích lũy |
| Aggregate theo nhóm nhỏ | Không tự phát hành Public, cần kiểm tra suy ngược |
| Mask UI nhưng API trả nguyên giá trị | Phát hiện việc không giảm dữ liệu ở response |
| Pseudonymize nhưng giữ mapping table | Không tự bỏ tag dữ liệu cá nhân hoặc hạ nhãn |
| Backup data Restricted | Backup đáp ứng mức bảo vệ, có quyền restore và retention |
| Copy dữ liệu production sang test | Không tự đổi thành Internal; kiểm tra yêu cầu ngoại lệ |
| Event thêm trường mới | Consumer nhận được cảnh báo review nhãn và schema trước khi chia sẻ |
| Label bị mất khi xuất file | Chặn/đánh dấu cần rà soát, không mặc định Public |
| File source và detector báo nhãn khác | Tạo xung đột để người có thẩm quyền xác minh |
| Người dùng tự hạ Restricted → Public | Từ chối khi không có quyền/phê duyệt |
| Source được nâng nhãn sau khi tạo nhiều bản sao | Xác định downstream, đánh giá và áp policy phù hợp |
| Dữ liệu đã xóa được phục hồi từ backup cũ | Tái áp yêu cầu xử lý trước khi cho phép truy cập |
| Export hợp lệ cho đối tác với nhãn Confidential | Cho phép qua kênh/phạm vi được duyệt, không đòi hạ nhãn |
| Bên nhận không hỗ trợ label metadata | Có policy mapping, enforcement bù hoặc chặn |
| Thay đổi thuật toán aggregation | Bắt buộc rà soát lại đầu ra trước khi giữ nhãn đã hạ |
| Hết retention của bản export | Xử lý dữ liệu và bản sao, không chỉ xóa label record |

### 23.1. Bằng chứng cần lưu

- Asset IDs, label versions và lineage.
- Quy tắc inheritance áp dụng, policy version.
- Schema/output thực tế ở mức không chứa dữ liệu nhạy cảm không cần thiết.
- Kết quả đánh giá linkage hoặc khả năng suy ngược khi hạ nhãn.
- Danh tính/thẩm quyền người phê duyệt và ngày hiệu lực.
- Kết quả kiểm thử quyền, export, masking và DLP.
- Kết quả job retention, xóa ở downstream và kiểm thử restore.
- Danh sách lỗi, ngoại lệ, ngày rà soát và người xử lý.

Bằng chứng cũng có thể chứa metadata liên quan tới cá nhân hoặc bí mật nghiệp vụ; cần phân quyền, giảm trường và retention riêng.

## 24. Các lỗi thường gặp

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| File không có nhãn thì mặc định Public | Dữ liệu nhạy cảm thoát qua định dạng mất metadata | Unknown phải được kiểm tra/bảo vệ tạm |
| Copy sang test thì hạ một bậc | Môi trường yếu quyền chứa dữ liệu thật | Giữ nhãn theo nội dung, ưu tiên synthetic data |
| Lấy nhãn thấp nhất của các nguồn khi join | Lộ phần thông tin nhạy cảm trong output | Kế thừa bảo thủ rồi đánh giá hợp dữ liệu |
| Lấy trung bình mức nhãn | Hạ sai dữ liệu Restricted trong tập pha trộn | Dùng quy tắc join được duyệt |
| “Đã hash nên Public” | Có thể tái nhận diện bằng đối chiếu | Đánh giá kỹ thuật và bối cảnh |
| “Đã GROUP BY nên vô danh” | Nhóm nhỏ hoặc truy vấn nhiều lần vẫn suy ngược | Kiểm tra granularities và linkability |
| Chỉ gắn nhãn ở bảng chính | Log, file export, cache, email và backup thiếu bảo vệ | Kết nối lineage và các bản sao |
| Có label nhưng bucket public | Metadata không thành kiểm soát quyền | Kiểm tra enforcement ở đích |
| Hạ nhãn để tránh DLP | Bỏ qua phê duyệt và mục đích | Giữ nhãn, xin quyền chia sẻ có kiểm soát |
| Copy nguyên thời hạn retention của nguồn | Giữ quá lâu hoặc xóa thiếu căn cứ | Retention riêng theo mục đích và nghĩa vụ |
| Bỏ tag pháp lý sau masking UI | Dữ liệu gốc vẫn tồn tại | Tách label output với nghĩa vụ nguồn |
| Không xử lý nhãn khi schema thay đổi | Field mới rò vào report/consumer cũ | Review nhãn và allowlist theo version |
| Hai hệ thống dùng nhãn cùng tên | Hiểu sai mức bảo vệ do rubric khác | Mapping theo phạm vi và policy version |
| Không có quyền duyệt hạ nhãn rõ ràng | Người dùng tự đổi nhãn tùy tiện | RBAC, evidence, audit và workflow |
| Chỉ sửa nhãn trong catalog sau khi xóa | Dữ liệu còn ở bản sao thực | Theo dõi deletion tới từng đích |

## 25. Bài tập tình huống

### Tình huống A — Export sang CSV

Một bảng Confidential có tên, số điện thoại và địa chỉ. Nhân viên export toàn bộ thành CSV; công cụ export không giữ nhãn file gốc. Sau đó file được tải lên thư mục nhóm Internal.

**Câu hỏi:** Kế thừa nhãn nào và cần kiểm tra điều gì?

**Gợi ý:** Nội dung chưa đổi nên CSV cần bảo vệ tương ứng nguồn; nhãn bị mất là lỗi truyền metadata. Kiểm tra quyền folder, danh sách người nhận, retention và cách xử lý file đã chia sẻ. Có thể chặn hoặc chuyển file sang vùng đủ bảo vệ.

### Tình huống B — Join tạo thông tin mới

Dataset A có mã khách và lịch sử hành vi, nhãn Internal; dataset B có mã khách và thông tin liên hệ, nhãn Confidential. Nhóm analytics join hai bảng để nghiên cứu.

**Câu hỏi:** Nhãn output có thể là Internal vì dữ liệu hành vi ban đầu Internal không?

**Gợi ý:** Không. Output chứa thông tin định danh kết hợp hành vi; baseline ít nhất phải phản ánh nguồn Confidential, có thể đánh giá tác động tăng do liên kết và quy mô.

### Tình huống C — Tổng hợp theo ngày

Một truy vấn xuất số đơn theo ngày và khu vực từ nguồn Restricted. Một số khu vực trong một ngày chỉ có một giao dịch.

**Câu hỏi:** Có thể tự gắn Public không?

**Gợi ý:** Chưa. Cần xem rủi ro suy ngược, dữ liệu phụ, truy vấn lặp, quyền người xem và mục đích công bố. Có thể gộp nhóm/ẩn ô khi cần; phải phê duyệt đầu ra đã kiểm chứng.

### Tình huống D — Masking trên giao diện

Ứng dụng che số điện thoại cho nhân viên hỗ trợ nhưng API response vẫn chứa giá trị đầy đủ. Nhóm kỹ thuật gắn nhãn Public cho response vì UI không hiển thị số.

**Câu hỏi:** Sai ở đâu?

**Gợi ý:** Phân loại theo nội dung kỹ thuật có thể truy cập, không theo lớp hiển thị. Cần giới hạn trường ở API và kiểm tra quyền theo tác vụ; không hạ nhãn response khi dữ liệu gốc vẫn được gửi.

### Tình huống E — Backup restore và yêu cầu xóa

Khách hàng đã được xử lý yêu cầu xóa hợp lệ. Bản backup được tạo trước đó còn dữ liệu; sau restore, bản ghi quay lại hệ thống.

**Câu hỏi:** Label inheritance có giúp gì và còn thiếu kiểm soát nào?

**Gợi ý:** Lineage giúp xác định backup chứa tập dữ liệu nào và bảo vệ tương ứng. Còn cần retention/rotation, kiểm tra trạng thái xóa sau restore và cơ chế tái áp xử lý. Nhãn không thay thế deletion.

### Tình huống F — Nhà cung cấp không hỗ trợ nhãn

Đối tác nhận file XLSX Confidential nhưng nền tảng của họ không đọc sensitivity label. Hợp đồng cho phép xử lý đúng một mục đích.

**Câu hỏi:** Có thể gửi không và cần làm gì?

**Gợi ý:** Phụ thuộc điều kiện phê duyệt chia sẻ và khả năng kiểm soát ở đích. Có thể cần kênh bảo vệ, quyền riêng, manifest/metadata quản trị, hạn chế export, retention/xóa và xác nhận. Không tự hạ nhãn để đối tác dễ xử lý.

### Tình huống G — Đổi nhãn nguồn

Một dataset Internal bất ngờ có thêm trường sức khỏe do nâng cấp ứng dụng. Nhiều báo cáo và index đã được tạo từ dataset cũ.

**Câu hỏi:** Nhãn ở downstream phải xử lý thế nào?

**Gợi ý:** Cập nhật inventory, đánh giá tác động và nghĩa vụ; dùng lineage xác định đầu ra có sử dụng trường mới hay không. Nâng nhãn/protect tạm cho nơi có nguy cơ, kiểm tra schema, thông báo nhóm quản trị và rà soát quyết định giảm nhãn nếu có.

### Tình huống H — Kế thừa retention nhầm

Một báo cáo tổng hợp được giữ lâu hơn dữ liệu nguồn vì có nhu cầu phân tích theo năm. Nhóm kỹ thuật cho rằng label inheritance buộc báo cáo phải có cùng TTL với nguồn.

**Câu hỏi:** Quan điểm này đúng không?

**Gợi ý:** Không. Nhãn và retention là hai lớp khác nhau. Cần đánh giá mục đích/nghĩa vụ của báo cáo, khả năng nhận diện, xử lý quyền dữ liệu và thời hạn hợp lệ. Không tự sao TTL nguồn cũng không được tùy tiện kéo dài giữ dữ liệu.

## 26. Checklist triển khai label inheritance

- [ ] Có thang nhãn, thứ tự hoặc quy tắc hợp chính sách được phê duyệt.
- [ ] Phân biệt nhãn nội bộ với vector C/I/A, tag nghĩa vụ, mục đích và retention.
- [ ] Có asset IDs, lineage, Data owner, steward, custodian và đầu mối phê duyệt.
- [ ] Xác định quy tắc copy, move, export, format conversion, backup và replication.
- [ ] Xác định quy tắc join, union, projection, aggregation và biến đổi dữ liệu.
- [ ] Không coi hash, masking, tokenization hay mã hóa là bằng chứng hạ nhãn.
- [ ] Có đánh giá liên kết, suy ngược và mức tác động theo quy mô dữ liệu.
- [ ] Nhãn thiếu/xung đột được xử lý an toàn, không tự coi là Public.
- [ ] Có mapping khi trao đổi với nền tảng hoặc đối tác dùng thang nhãn khác.
- [ ] Hệ thống đích được kiểm tra khả năng thực thi quyền và chính sách của dữ liệu.
- [ ] Có quy trình phê duyệt declassification và audit không thể sửa tùy tiện.
- [ ] Hệ thống có test đối với file export, email, attachment, API, event, ETL, BI và SaaS.
- [ ] Log, search index, cache, backup và môi trường test được đánh giá theo nội dung thực.
- [ ] Có chính sách hạn chế thu thập và chia sẻ theo mục đích, không chỉ dựa vào nhãn.
- [ ] Retention, hold và xóa được quyết định theo căn cứ riêng, có liên kết lineage.
- [ ] Có quy trình re-evaluation khi thêm trường, tăng volume, thay transform hoặc thêm bên nhận.
- [ ] Có kết quả kiểm chứng policy propagation, enforcement và dữ liệu thực tế.
- [ ] Có bằng chứng phê duyệt, version policy, người chịu trách nhiệm và ngày rà soát.

---

**Điểm cần ghi nhớ:** **Label inheritance** giữ yêu cầu bảo vệ đi cùng dữ liệu khi copy, di chuyển, kết hợp, chuyển định dạng, xuất file hoặc tạo bản sao. Với bản sao không đổi nội dung, phải giữ nhãn phù hợp; với join và tập tích lũy, cần xét tác động liên kết/quy mô; với dữ liệu đã giảm hoặc biến đổi, chỉ hạ nhãn khi có **bằng chứng và phê duyệt đúng thẩm quyền**. Kế thừa nhãn không tự cấp quyền chia sẻ, không tự xác định thời hạn lưu và không xóa dữ liệu ở bản sao. Giá trị thực của nó đến từ liên kết **inventory, lineage, classification, nghĩa vụ, minimization, masking, retention, deletion và enforcement** ở từng hệ thống trong toàn bộ vòng đời.
