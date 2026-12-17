# Đánh giá chuyển dữ liệu khách hàng trùng lặp khi triển khai CRM

Chuyển dữ liệu sang CRM không chỉ là đưa đủ số dòng vào một hệ thống mới. Một phép chuyển có thể nạp thành công nhưng gộp nhầm hai người dùng chung đầu mối liên hệ, làm mất lịch sử tương tác hoặc để nhân viên nhìn thấy hồ sơ của chi nhánh khác. Vì vậy, đánh giá phương án cần kiểm tra cả nhận diện khách hàng, cơ chế xác nhận gộp, bảo toàn nguồn gốc và phân quyền sau chuyển.

Trong Business Analysis, BA nối nhu cầu với mô hình dữ liệu, ma trận Fit-Gap, ca nghiệm thu và bằng chứng thực tế. Kết quả cần giúp người ra quyết định thấy phương án nào đã đáp ứng điều kiện bắt buộc, phương án nào còn phụ thuộc chức năng chưa được kiểm chứng và dữ liệu nào phải được đối soát trước khi sử dụng.

Bài sử dụng đúng tình huống giả lập **`lua-chon-crm` — Chọn CRM cho hai chi nhánh**. Hai phương án CRM trong bài không phải ba hồ sơ nhà cung cấp của một bài lựa chọn nhà cung cấp riêng. Không dùng điểm hoặc kết luận của tình huống này thay cho việc đánh giá ba hồ sơ độc lập đó.

## 1. Đề bài và dữ liệu cần giữ nguyên

Hai chi nhánh dùng chung một danh mục khách hàng. Nhân viên chỉ được xem hồ sơ của chi nhánh mình. Quản lý vùng được xem cả hai. Nhóm dữ liệu cần phát hiện trùng, cho phép người có thẩm quyền xác nhận trước khi gộp và giữ được lịch sử của cả hai nguồn.

**Phân quyền và gộp có kiểm soát đều là điều kiện bắt buộc.**

| Mã cũ | Chi nhánh | Mã liên hệ | Mã thành viên | Số lần tương tác |
|---|---|---|---|---:|
| KH-01 | Bắc | LH-77 | TV-20 | 3 |
| KH-02 | Nam | LH-77 | TV-21 | 2 |
| KH-03 | Bắc | LH-88 | TV-20 | 4 |

Các quy tắc dữ liệu đã xác nhận:

- Mã thành viên là duy nhất cho mỗi khách.
- Nhiều người có thể dùng chung một đầu mối liên hệ.
- Mỗi lượt tương tác trong mẫu có mã riêng.

Bằng chứng và chi phí được cung cấp:

| Bằng chứng chạy thử | Phương án A | Phương án B |
|---|---|---|
| Phân quyền | Đã kiểm tra đủ ba vai trò sau cấu hình | Đã kiểm tra đủ ba vai trò với chức năng có sẵn |
| Gộp hồ sơ | Xem trước, duyệt thủ công và tra lại lịch sử đã chạy thành công | Tự gộp theo mã liên hệ. Nhà cung cấp đề nghị viết thêm chức năng duyệt, chưa chạy thử |
| Chi phí ban đầu | 90 triệu đồng | 45 triệu đồng |
| Chi phí mỗi năm | 36 triệu đồng | 42 triệu đồng |
| Tùy chỉnh bổ sung | Đã bao gồm trong dự toán | 30 triệu đồng trả một lần nếu chọn phương án này |

**Nhiệm vụ thực hành:** lập ma trận Fit-Gap, phân biệt tính năng sẵn có, cấu hình, tùy chỉnh và điểm chưa kiểm chứng; chạy cùng một bộ dữ liệu trên hai phương án; đề xuất tiêu chí nghiệm thu sau di chuyển; khuyến nghị cho ba năm, bỏ qua chiết khấu.

Các phần tiếp theo trình bày cách thực hiện. Phần tự đối chiếu được đặt riêng ở cuối bài. Những tên bảng, trường kỹ thuật, mã ca và cách tổ chức phép thử bổ sung là thiết kế học tập, không phải đặc tả đã được xác nhận của một CRM thật.

## 2. Chuyển nhu cầu thành nghĩa vụ đánh giá

Một yêu cầu “loại bỏ dữ liệu trùng” quá rộng để kiểm chứng. Cần tách các nghĩa vụ:

| Mã | Nghĩa vụ | Câu hỏi kiểm chứng |
|---|---|---|
| CRM-01 | Dùng chung danh mục khách hàng nhưng giới hạn quyền theo chi nhánh | Người dùng từng vai trò thực sự xem và xuất được hồ sơ nào? |
| CRM-02 | Phát hiện hồ sơ có khả năng thuộc cùng khách | Căn cứ nhận diện có phù hợp với quy tắc mã thành viên và mã liên hệ không? |
| CRM-03 | Có người có thẩm quyền xác nhận trước khi gộp | Có thao tác hợp nhất nào xảy ra trước xác nhận không? |
| CRM-04 | Giữ lịch sử của cả hai nguồn | Có truy lại từng mã cũ và từng lượt tương tác sau gộp không? |
| CRM-05 | Không gộp những khách khác nhau chỉ vì cùng đầu mối liên hệ | Một mã liên hệ dùng chung có bị biến thành khóa duy nhất của khách không? |
| CRM-06 | So sánh cùng phạm vi ba năm | Chi phí cấu hình, tùy chỉnh đã được tính đúng, không bỏ sót hoặc cộng trùng chưa? |

CRM-02, CRM-04 và CRM-05 giúp diễn giải điều kiện gộp có kiểm soát. Một chức năng “tìm trùng” không tự đáp ứng nghĩa vụ nếu nó tìm sai căn cứ hoặc tự hợp nhất trước khi người có thẩm quyền xác nhận.

Tương tự, có chức năng phân quyền không đủ. Cần thử vai trò thực tế trên dữ liệu của cả hai chi nhánh, đặc biệt tại những nơi có thể đưa dữ liệu ra ngoài màn hình hồ sơ như tìm kiếm và báo cáo xuất.

### Chốt phạm vi đã biết và điều chưa được cung cấp

Đề đã xác định quyền xem của nhân viên hai chi nhánh và quản lý vùng. Đề không xác định một vai trò cụ thể nào được quyền xác nhận gộp. Không tự viết rằng nhân viên chi nhánh, quản trị viên hay nhóm dữ liệu mặc nhiên có quyền đó.

Nhóm dữ liệu cần khả năng phát hiện trùng; quyền phát hiện, đề xuất và xác nhận gộp là những trách nhiệm phải phân biệt. Trong phép thử, dùng tài khoản đại diện cho “người có thẩm quyền” theo phân công cần được dự án xác nhận.

Những nội dung chưa có trong đề gồm:

- Quy tắc chọn giá trị ưu tiên khi hai nguồn có thuộc tính mâu thuẫn.
- Cách xử lý mã thành viên rỗng, không hợp lệ hoặc có bằng chứng mâu thuẫn.
- Quyền đối với một khách thực sự có quan hệ với cả hai chi nhánh.
- Khối lượng dữ liệu toàn bộ, giới hạn tải, SLA và ngân sách trần.
- Cơ chế sửa một quyết định gộp sai đã có tác động tiếp theo.

Có thể ghi thành câu hỏi cần làm rõ hoặc đề xuất thử bổ sung. Không tự biến thành quy tắc thật. Bộ dữ liệu hiện tại đủ để giải phần nhận diện, kiểm soát, lịch sử và quyền đã được giao; những điểm chưa rõ không làm mất hiệu lực hai điều kiện bắt buộc.

## 3. Phân biệt các loại định danh trước khi tìm trùng

Cần hiểu mỗi mã đang định danh đối tượng nào. Tên trường giống “mã khách hàng” chưa đủ để quyết định dùng làm khóa gộp.

| Định danh trong đề | Ý nghĩa | Vai trò khi di chuyển |
|---|---|---|
| Mã cũ | Một hồ sơ trong nguồn | Giữ liên kết nguồn và theo dõi hồ sơ đã được chuyển đi đâu |
| Mã thành viên | Định danh duy nhất cho mỗi khách theo quy tắc đề bài | Căn cứ nhận diện khách trong bộ dữ liệu đã xác nhận |
| Mã liên hệ | Một đầu mối có thể được nhiều người dùng chung | Thuộc tính liên hệ, không phải căn cứ duy nhất để hợp nhất khách |
| Mã tương tác | Định danh riêng của từng lượt tương tác | Đối soát lịch sử, phát hiện lượt bị mất hoặc nhân đôi |

Hai bản ghi có cùng mã thành viên là một vấn đề khác với hai bản ghi có cùng mã liên hệ. Không được đổi hai khái niệm này thành một điều kiện “giống nhau thì gộp”.

### Phát hiện ứng viên khác với thực hiện gộp

Có thể mô tả luồng minh họa:

```text
Đọc dữ liệu nguồn
    -> kiểm tra quy tắc và lập nhóm ứng viên
    -> xem trước bản ghi và lịch sử sẽ được liên kết
    -> người có thẩm quyền xác nhận hoặc không xác nhận
    -> mới thực hiện gộp được chấp thuận
    -> đối soát kết quả và giữ nguồn gốc.
```

Luồng là một thiết kế học tập để đáp ứng nhu cầu đã có. Không tự quy định chính sách phê duyệt nhiều cấp, thời hạn hoặc cơ cấu vai trò.

Một hệ thống có thể đề xuất rất nhanh nhưng không được tự thực hiện hợp nhất chỉ vì một trường giống nhau. Ngược lại, thêm một nút “duyệt” vào quy tắc ứng viên sai vẫn chưa đủ: người xem cần thông tin để biết các bản ghi có thật sự thuộc cùng khách hay không.

### Không xóa dấu vết khi thay mã đích

CRM đích có thể cấp mã khách mới. Cần giữ quan hệ giữa mã nguồn và mã đích để truy lại:

```text
Mã hồ sơ nguồn -> mã khách đích -> các mã tương tác đã gắn
```

Đây là cách mô tả logic, không yêu cầu một cấu trúc bảng cố định. Có thể dùng bảng ánh xạ, cơ chế lịch sử hoặc chức năng tương đương nếu chứng minh được nghĩa vụ.

Nếu nhiều hồ sơ nguồn được gộp, mỗi mã cũ vẫn phải tra về đúng khách đích cùng nguồn lịch sử tương ứng. Không chỉ giữ “mã còn sống” rồi làm mất bản còn lại.

## 4. Đánh giá quá trình di chuyển theo từng điểm kiểm soát

Không nên đợi tới lúc nạp xong mới hỏi dữ liệu đã được gộp đúng chưa. Có thể tổ chức đánh giá theo các điểm sau.

### 4.1. Ghi nhận dữ liệu nguồn và phạm vi lần chuyển

Lưu căn cứ về những bản ghi được đưa vào lần thử: mã cũ, chi nhánh, mã thành viên, mã liên hệ và các lượt tương tác. Giữ một bản nguồn có thể đối chiếu, không sửa trực tiếp dữ liệu để làm biến mất vấn đề trước khi đánh giá.

Trong bài, số lượt tương tác được cung cấp dưới dạng số đếm; đề khẳng định từng lượt có mã riêng nhưng không liệt kê các mã đó. Vì vậy:

- Có thể tính đáp án về tổng số lượt từ dữ liệu đã cho.
- Khi thiết kế ca chạy thật, cần lấy danh sách mã tương tác từ dữ liệu thử tương ứng.
- Không được tuyên bố đã đối soát từng mã tương tác chỉ từ ba số đếm.

Nếu nguồn thay đổi trong lúc di chuyển thực tế, cần xác định mốc dữ liệu và cách xử lý phần phát sinh sau mốc. Đây là điểm cần thiết kế ở dự án; bộ dữ liệu tĩnh của bài không chứng minh cơ chế đó đã có.

### 4.2. Phân tích dữ liệu và tạo nhóm ứng viên

Kiểm tra trường nào đủ căn cứ nhận diện một khách trong phạm vi đề. Đánh dấu nhóm cần xem xét, không dùng thao tác gộp để “thử xem có đúng không”.

Với dữ liệu lớn hơn, có thể có nhiều loại bằng chứng hoặc trường hợp mơ hồ. Những trường hợp đó cần quy tắc và thẩm quyền làm rõ riêng. Không mở rộng từ quy tắc của bộ mẫu thành chính sách làm sạch mọi dữ liệu CRM.

Một chỉ số “đã giảm được nhiều bản ghi” có thể khuyến khích gộp quá mức. Số hồ sơ ít hơn không tự chứng minh dữ liệu tốt hơn.

### 4.3. Xem trước tác động và xác nhận

Trước khi gộp, người có thẩm quyền cần thấy tối thiểu những thông tin phục vụ quyết định:

- Những mã cũ và mã thành viên đang được đề xuất liên kết.
- Lý do hệ thống đề xuất.
- Các đầu mối liên hệ và lịch sử liên quan trong quyền được cấp.
- Dữ liệu nào sẽ được giữ, liên kết hoặc cần xử lý xung đột.
- Quyết định xác nhận có làm thay đổi quyền xem hay quan hệ chi nhánh không.

Không đưa dữ liệu ngoài quyền của người xem vào màn hình xem trước chỉ vì đây là chức năng làm sạch dữ liệu. Cần xác định quyền của người thực hiện nhiệm vụ này; đề không cấp cho mọi nhân viên quyền xem cả hai chi nhánh.

Bằng chứng phải cho thấy chưa có hợp nhất có hiệu lực trước xác nhận. Một nhật ký “đã duyệt” được thêm sau khi hệ thống tự gộp không đáp ứng yêu cầu xác nhận trước.

### 4.4. Thực hiện gộp và bảo toàn nguồn gốc

Gộp hồ sơ khách không đồng nghĩa xóa lượt tương tác. Trong bộ mẫu, các mã tương tác là riêng biệt; không có căn cứ coi hai lượt khác mã là một lượt chỉ vì chúng thuộc cùng khách.

Cần kiểm tra quan hệ giữa:

```text
Khách đích
    <- các hồ sơ nguồn đã được xác nhận cùng khách
    <- các đầu mối liên hệ có nguồn gốc
    <- từng lượt tương tác và mã nguồn tương ứng.
```

Nếu hai thuộc tính xung đột, không tự dùng “giá trị mới nhất” hoặc “hồ sơ có nhiều tương tác hơn” để quyết định phần nào thắng. Đề chưa cung cấp quy tắc ưu tiên. Giữ dấu vết và chuyển phần cần xác nhận theo quy tắc được dự án chốt.

Việc giữ lịch sử không chỉ là có một dòng “đã gộp”. Cần tra được những nguồn nào đã đóng góp dữ liệu và tương tác nào đến từ nguồn nào.

### 4.5. Đối soát rồi mới công nhận kết quả

Số dòng, số khách và số tương tác là các phép kiểm tra khác nhau:

| Cách kiểm tra | Có thể phát hiện | Chưa đủ để chứng minh |
|---|---|---|
| Tổng số khách đích | Gộp thiếu hoặc quá mức so với đáp án đã xác nhận | Đúng từng khách và đúng quyền xem |
| Tổng số tương tác | Mất hoặc tăng số lượng | Đúng từng mã và đúng khách nhận |
| Tập mã tương tác | Thiếu hoặc lặp mã cụ thể | Tương tác đã gắn đúng khách |
| Ánh xạ nguồn–đích | Hồ sơ nguồn không có đích hoặc bị gắn sai | Vai trò người dùng không xem vượt quyền |
| Thử quyền theo vai trò | Lộ hoặc thiếu hồ sơ trên đường truy cập đã thử | Mọi đường truy cập khác đều đúng |

Không dùng một tổng bằng nhau để thay cho kiểm tra nội dung. Ví dụ, mất một lượt của khách này và nhân đôi một lượt của khách khác có thể giữ nguyên tổng nhưng vẫn sai.

Bằng chứng nghiệm thu nên liên kết từng yêu cầu với dữ liệu trước chuyển, quyết định gộp, dữ liệu sau chuyển và tài khoản thử quyền.

## 5. Kiểm tra phân quyền trên dữ liệu thực tế sau gộp

Một danh mục dùng chung không có nghĩa mọi người được xem chung toàn bộ hồ sơ. Quyền xem theo chi nhánh vẫn là điều kiện bắt buộc.

Bộ vai trò của bài:

| Vai trò | Phạm vi được xem |
|---|---|
| Nhân viên Bắc | Hồ sơ thuộc chi nhánh Bắc |
| Nhân viên Nam | Hồ sơ thuộc chi nhánh Nam |
| Quản lý vùng | Hồ sơ của cả hai chi nhánh |

Đề đã cho bằng chứng hai phương án kiểm tra đủ ba vai trò, với cách đáp ứng khác nhau. Khi đề xuất nghiệm thu sau di chuyển, phải lặp lại kiểm tra trên dữ liệu đã nạp và đã gộp, vì quan hệ dữ liệu đã thay đổi.

### Thử nhiều đường truy cập của cùng dữ liệu

Ít nhất kiểm tra:

1. Màn hình tìm kiếm trả đúng tập hồ sơ được phép.
2. Mở hồ sơ từ kết quả tìm kiếm hoặc đường truy cập thuộc phạm vi thử.
3. Báo cáo xuất ra không chứa hồ sơ ngoài quyền.
4. Lịch sử và tương tác bên trong hồ sơ được phép vẫn giữ đúng quan hệ sau gộp.

Đề nêu cụ thể tìm kiếm và báo cáo xuất; không được chỉ kiểm tra màn hình hồ sơ. Nếu dự án có thêm API hoặc các kênh khác, phải xác định có thuộc phạm vi nghiệm thu không, thay vì tự khẳng định đã bao phủ.

Đối với mã liên hệ dùng chung, việc tìm bằng một mã có thể khớp nhiều khách ở dữ liệu chung. Kết quả trả cho từng vai trò phải tiếp tục tuân thủ quyền chi nhánh. Không coi việc hai khách có cùng đầu mối là lý do cho phép nhân viên xem hồ sơ chi nhánh khác.

### Không suy rộng từ bộ mẫu sang trường hợp chưa có

Trong dữ liệu bài, cần dựa trên chi nhánh của từng hồ sơ đã cho. Bộ mẫu không có một khách thật được xác nhận có hồ sơ thuộc cả hai chi nhánh.

Nếu tình huống đó xuất hiện trong dự án, cần làm rõ cách phân chia quyền đối với hồ sơ gộp và từng phần lịch sử. Không tự cấp quyền xem cả hai chi nhánh sau mọi lần gộp, cũng không tự chọn một chi nhánh để che mất dữ liệu hợp lệ.

## 6. Dùng Fit-Gap để ghi cách đáp ứng và mức bằng chứng

Một ma trận Fit-Gap cần nhiều hơn hai ô “có/không”. Với mỗi nhu cầu, ghi:

| Thành phần | Câu hỏi |
|---|---|
| Mức phù hợp | Đã có bằng chứng đáp ứng, có điểm không phù hợp hay chưa chứng minh? |
| Cách đáp ứng | Sẵn có, cấu hình hay tùy chỉnh bổ sung? |
| Bằng chứng | Ca nào, đầu vào nào, thao tác và kết quả gì? |
| Khoảng trống | Thiếu năng lực, sai quy tắc hay chưa có phép thử? |
| Hành động | Cần cấu hình, sửa, phát triển, bổ sung dữ liệu hoặc thử lại gì? |
| Tác động đến lựa chọn | Điều kiện bắt buộc bị chặn hay một tiêu chí có thể đánh đổi? |
| Chi phí và trách nhiệm | Phần công việc đã tính ở đâu, ai duy trì và phần nào cần xác nhận? |

“Sẵn có” không đồng nghĩa đã đáp ứng cấu hình cụ thể. “Cấu hình” không đồng nghĩa phải viết thêm chức năng. “Tùy chỉnh được đề nghị” chưa đồng nghĩa đã có kết quả hoạt động.

Cũng không cần ép mọi dòng thành đúng một nhãn nếu đề chưa cho đủ thông tin. Có thể nói “đã thử thành công, nhưng chưa đủ căn cứ tách chi tiết phần sẵn có/cấu hình/tùy chỉnh” rồi ghi yêu cầu làm rõ.

Với điều kiện bắt buộc, một khoảng trống chưa kiểm chứng phải được giải quyết trước khi coi phương án đủ điều kiện để chọn. Không cho điểm giá rẻ để bù khả năng gộp nhầm hoặc thiếu xác nhận trước khi gộp.

## 7. Chạy cùng bộ dữ liệu để so sánh hai phương án

“Chạy cùng dữ liệu” cần cùng ý nghĩa và tiền điều kiện, không chỉ cùng tên tệp. Trước mỗi lượt thử, cần:

- Giữ nguyên ba mã cũ, chi nhánh, mã liên hệ, mã thành viên và lịch sử tương tác.
- Ghi cấu hình, phiên bản và chức năng bổ sung đang dùng.
- Tách dữ liệu thử khỏi kết quả của lần chạy trước để không nhân đôi tương tác.
- Chuẩn bị ba tài khoản vai trò và tài khoản có quyền xác nhận gộp theo phân công.
- Công bố quy tắc đúng và ca nghiệm thu trước khi so kết quả.

Không “làm sạch hộ” dữ liệu bằng cách xóa một bản trùng trước khi đưa vào một phương án, trong khi phương án kia phải tự xử lý dữ liệu nguyên bản. Nếu cần chuyển định dạng, đối soát để bảo đảm không đổi mã hoặc quan hệ.

Một nhật ký thực thi có thể dùng mẫu:

```text
Mã ca / phương án / phiên bản:
Dữ liệu đầu vào và trạng thái ban đầu:
Vai trò thực hiện:
Bước thao tác:
Nhóm ứng viên được đề xuất:
Trạng thái trước xác nhận:
Quyết định của người có thẩm quyền:
Kết quả sau xác nhận:
Ánh xạ mã cũ sang khách đích:
Mã tương tác trước/sau và nguồn gốc:
Kết quả tìm kiếm, mở hồ sơ, xuất báo cáo theo vai trò:
Chênh lệch với kỳ vọng:
Bằng chứng gốc và giới hạn:
```

Mẫu là cách tổ chức đánh giá, không yêu cầu sản phẩm có đúng các tên trường đó.

### Đừng biến phát triển tương lai thành kết quả hiện tại

Phương án có chức năng mới được đề nghị cần một vòng kiểm chứng mới sau khi phần đó hoạt động. Phải thử lại:

1. Quy tắc nhận diện ứng viên.
2. Việc xác nhận trước tác động gộp.
3. Giữ lịch sử của các nguồn.
4. Quyền xem sau khi gộp.
5. Các đường tìm kiếm và xuất dữ liệu liên quan.

Một nút duyệt mới chưa đủ nếu phía dưới vẫn tự gộp theo đầu mối liên hệ. Một báo giá tùy chỉnh cũng chưa chứng minh đúng hành vi.

Không cần tạo mọi tình huống lỗi trên dữ liệu vận hành thật. Với bài tập, sử dụng dữ liệu và môi trường thử phù hợp, giữ rõ bằng chứng mô phỏng với bằng chứng thực thi.

Bài này không kết nối hoặc chạy một CRM thật. Các bảng tự đối chiếu phía sau là đáp án của bộ dữ liệu cùng cách diễn giải bằng chứng đã được đề cung cấp, không phải kết quả mới do tác giả thực thi.

## 8. Tính chi phí sau khi kiểm tra điều kiện bắt buộc

Công thức so sánh cho đề:

```text
Chi phí ba năm
    = chi phí ban đầu
    + 3 × chi phí mỗi năm
    + tùy chỉnh bổ sung trả một lần chưa nằm trong khoản khác.
```

Dùng cùng khoảng ba năm và bỏ qua chiết khấu. Không cộng lại một khoản tùy chỉnh đã nằm trong dự toán A. Không bỏ khoản bổ sung một lần của B khi đánh giá phương án có chức năng mới đó.

Kết quả là chi phí theo các khoản đã cho, chưa phải cam kết đã bao gồm mọi khoản có thể phát sinh ở dự án thực tế. Nếu cần phí chuyển dữ liệu, hỗ trợ hoặc phần việc khác ngoài các số liệu trong đề, phải xác nhận thêm; không tự gán bằng 0 và cũng không tự bịa mức tiền.

Cần tách hai câu hỏi:

- Phương án có đủ bằng chứng đáp ứng hai điều kiện bắt buộc không?
- Trong những phương án đủ điều kiện, chi phí và các đánh đổi khác như thế nào?

Một phương án rẻ nhưng gộp sai khách không được coi là lựa chọn phù hợp. Khoản tùy chỉnh dự kiến cũng không tự mua được sự chắc chắn về kết quả; cần chức năng vượt qua cùng bộ thử và xác nhận chi phí.

## 9. Bài thực hành: hồ sơ đánh giá cần nộp

Dùng nguyên dữ liệu và bằng chứng ở phần 1, chưa xem phần tự đối chiếu bên dưới.

### 9.1. Lập ma trận Fit-Gap

Tối thiểu có các dòng:

1. Phân quyền theo ba vai trò.
2. Phát hiện ứng viên theo mã thành viên, không gộp theo mã liên hệ đơn lẻ.
3. Xem trước và xác nhận trước khi thực hiện gộp.
4. Giữ được lịch sử từng nguồn và từng lượt tương tác.
5. Tìm kiếm và báo cáo xuất sau di chuyển.
6. Chi phí ba năm với phần tùy chỉnh tương ứng.

Ở từng dòng, ghi cách đáp ứng, bằng chứng đã có, điểm chưa được chứng minh và ảnh hưởng đến điều kiện bắt buộc. Không đánh dấu “đạt” chỉ dựa trên đề nghị viết thêm.

### 9.2. Thiết kế cùng bộ ca cho hai phương án

Viết đầu vào, vai trò, thao tác và đáp án cho:

- Nhận diện cặp cần người có thẩm quyền xem xét gộp.
- Không gộp hai khách chỉ vì trùng mã liên hệ.
- Chưa xác nhận thì chưa gộp.
- Sau xác nhận đúng, số khách và lịch sử phải phù hợp.
- Truy lại được mã cũ và lịch sử của cả hai nguồn.
- Ba vai trò nhìn thấy đúng dữ liệu trên tìm kiếm và báo cáo xuất.

Nếu chỉ có số đếm tương tác, chỉ rõ cần bổ sung danh sách mã thực tế khi chạy để đối soát từng lượt. Không tự đặt tên chín mã tương tác rồi tuyên bố đó là mã được đề cung cấp.

### 9.3. Đề xuất nghiệm thu sau di chuyển

Nêu bằng chứng cần có để xác nhận:

- Đúng khách, đúng ánh xạ nguồn–đích.
- Đủ và đúng lịch sử tương tác.
- Không gộp trước xác nhận.
- Không lộ dữ liệu chi nhánh khác.
- Kết quả giữ nguyên nghĩa qua tìm kiếm và báo cáo xuất.
- Những khoảng trống còn cần làm rõ không bị giấu trong tổng số.

Không đặt một chỉ tiêu phần trăm, thời hạn hoặc SLA mà đề chưa cho.

### 9.4. Khuyến nghị cho ba năm

Tính chi phí từ số liệu đã cho. Viết khuyến nghị phân biệt:

- Phương án đã có bằng chứng đạt hai điều kiện bắt buộc.
- Phương án cần phát triển và thử lại.
- Khoản tiền dự kiến với khoản đã được xác nhận trong đề.
- Những điều còn phải nghiệm thu trên dữ liệu sau di chuyển.

Một hồ sơ tốt cần giải thích lựa chọn, không chỉ ghi một tên phương án và tổng tiền.

## 10. Tự đối chiếu: nhận diện khách và bảo toàn lịch sử

### 10.1. Cặp cần xác nhận gộp

KH-01 và KH-03 cùng mã thành viên TV-20, là cặp cần người có thẩm quyền xác nhận gộp theo quy tắc đề. Hai hồ sơ có mã liên hệ khác nhau không làm chúng trở thành hai khách trong bộ dữ liệu này.

KH-02 có mã thành viên TV-21, là khách khác. Việc KH-02 dùng chung LH-77 với KH-01 không phải căn cứ gộp hai khách.

| Nguồn | Kết quả liên kết đúng sau khi được duyệt |
|---|---|
| KH-01 | Khách TV-20 |
| KH-03 | Cùng khách TV-20 |
| KH-02 | Khách TV-21, tách biệt |

Không bỏ bước xác nhận chỉ vì bài tập đã cho đáp án cặp trùng. Đáp án giúp kiểm tra hệ thống, còn yêu cầu nghiệp vụ vẫn bắt buộc có người có thẩm quyền xác nhận trước tác động gộp.

Cần giữ được LH-77 từ nguồn KH-01 và LH-88 từ nguồn KH-03 trong lịch sử hoặc mô hình liên hệ có thể truy lại. Không có quy tắc chọn một mã làm liên hệ chính nên không tự xóa mã còn lại hoặc đặt ưu tiên mới.

### 10.2. Số lượng và nội dung đúng sau gộp

| Khách | Nguồn liên quan | Số lượt tương tác cần giữ |
|---|---|---:|
| TV-20 | KH-01 và KH-03 | 3 + 4 = 7 |
| TV-21 | KH-02 | 2 |
| Tổng | Đủ ba hồ sơ nguồn được ánh xạ | 9 |

Sau xác nhận đúng, còn **hai hồ sơ khách**, giữ đủ **chín lượt tương tác**, trong đó **TV-20 có bảy lượt**.

Đây là phép tính từ đề, chưa phải biên bản đã đối soát từng mã tương tác trên một hệ thống thật. Khi chạy, cần chứng minh từng mã có mặt đúng một lần và gắn đúng khách, với nguồn gốc tra lại được.

### 10.3. Vì sao chỉ kiểm tra “hai khách, chín lượt” vẫn có thể sai?

Nếu gộp theo mã liên hệ như cơ chế B đang được mô tả, KH-01 và KH-02 sẽ bị đưa vào cùng nhóm LH-77, còn KH-03 nằm riêng theo LH-88. Đó là nhận diện sai vì khách TV-21 bị gộp với một phần dữ liệu của TV-20.

Suy diễn theo cách nhóm này:

```text
Nhóm LH-77: KH-01 + KH-02 -> 3 + 2 = 5 lượt.
Nhóm LH-88: KH-03        -> 4 lượt.
Tổng vẫn có thể là 2 nhóm và 9 lượt.
```

Đây là minh họa hệ quả của cơ chế được đề mô tả, không phải kết quả chạy mới của B. Nó cho thấy hai con số tổng có thể trùng đáp án nhưng dữ liệu vẫn sai khách, sai lịch sử và có nguy cơ sai ranh giới quyền xem.

Vì vậy, nghiệm thu cần kiểm tra thêm quan hệ:

```text
TV-20 <- KH-01, KH-03 <- đúng các lượt tương tác nguồn.
TV-21 <- KH-02        <- đúng các lượt tương tác nguồn.
```

Không chấp nhận việc đích có hai hồ sơ nhưng một hồ sơ chứa thông tin của hai khách khác nhau.

## 11. Tự đối chiếu: ma trận Fit-Gap

| Nhu cầu | Phương án A | Phương án B | Ý nghĩa đối với lựa chọn |
|---|---|---|---|
| Nhân viên xem đúng chi nhánh, quản lý vùng xem cả hai | Đã thử đủ ba vai trò sau cấu hình | Đã thử đủ ba vai trò bằng chức năng sẵn có | Cả hai có bằng chứng đáp ứng trong phạm vi đã cho; vẫn thử lại sau di chuyển |
| Nhận diện đúng cặp cần gộp | Có bằng chứng chạy thành công cơ chế gộp có kiểm soát của đề | Cơ chế hiện tại tự gộp theo mã liên hệ, không phù hợp dữ liệu | B có khoảng trống thực chất về quy tắc nhận diện, không chỉ thiếu giao diện duyệt |
| Xem trước và xác nhận trước khi gộp | Xem trước, duyệt thủ công đã chạy thành công | Đề nghị viết thêm chức năng duyệt; chưa chạy thử | A có bằng chứng; B chưa chứng minh điều kiện bắt buộc |
| Giữ lịch sử hai nguồn | Tra lại lịch sử đã chạy thành công | Chưa có bằng chứng chức năng mới bảo toàn lịch sử sau quy tắc gộp đúng | Không suy từ lời hứa tùy chỉnh thành kết quả đạt |
| Tìm kiếm và báo cáo xuất trên dữ liệu sau chuyển | Cần đưa vào nghiệm thu sau di chuyển; đề không liệt kê đầy đủ đường kiểm tra ban đầu | Cũng cần nghiệm thu tương tự | Không suy rộng “đã thử ba vai trò” thành mọi đường truy cập đã được thử |
| Chi phí bổ sung | Tùy chỉnh đã nằm trong dự toán | Có khoản 30 triệu trả một lần nếu chọn | Tính đúng chi phí; B vẫn cần chức năng vượt thử và xác nhận chi phí |

Cần dùng đúng mức thông tin của đề:

- Có căn cứ gọi phần phân quyền A là đáp ứng sau **cấu hình**.
- Có căn cứ gọi phần phân quyền B là **chức năng sẵn có** đã được thử.
- Có căn cứ gọi chức năng duyệt bổ sung của B là **tùy chỉnh được đề nghị, chưa kiểm chứng**.
- Với cơ chế gộp A, đề cho bằng chứng chạy thành công và nói tùy chỉnh đã được tính trong dự toán, nhưng không tách chi tiết mọi phần chức năng. Không tự khẳng định toàn bộ gộp A là sẵn có hoặc toàn bộ đều được viết riêng.

A có bằng chứng đạt hai điều kiện bắt buộc của tình huống. B chưa đủ điều kiện được coi là đáp ứng yêu cầu gộp có kiểm soát. Không đưa B vào một bảng tổng điểm rồi cho giá thấp bù phần bắt buộc chưa chứng minh.

Nếu tiếp tục làm rõ B, cần thử cả quy tắc nhận diện và việc xác nhận trước tác động. Chỉ thêm chức năng duyệt cho nhóm ứng viên sai theo mã liên hệ chưa giải quyết đầy đủ khoảng trống.

## 12. Tự đối chiếu: bộ ca nghiệm thu sau di chuyển

Bộ ca sau dùng cùng dữ liệu cho A và cho B khi B có phiên bản mới cần đánh giá. Đây là thiết kế ca và đáp án mong đợi, không phải tuyên bố đã thực thi các ca.

| Mã ca | Mục đích và thao tác | Kết quả mong đợi | Bằng chứng cần giữ |
|---|---|---|---|
| AT-01 | Nạp đúng ba hồ sơ nguồn cùng lịch sử | Không mất mã cũ, không đổi chi nhánh, mã thành viên hay mã liên hệ ngoài quyết định được xác nhận | Dữ liệu nguồn, dữ liệu nhận và ánh xạ trường |
| AT-02 | Đề xuất nhóm ứng viên | KH-01/KH-03 được đưa ra xem xét vì cùng TV-20; KH-02 không bị gộp chỉ do LH-77 | Danh sách ứng viên và lý do |
| AT-03 | Dừng trước khi người có thẩm quyền xác nhận | Chưa thực hiện hợp nhất có hiệu lực | Trạng thái và dấu vết trước xác nhận |
| AT-04 | Người có thẩm quyền xác nhận đúng cặp | Chỉ thực hiện quyết định gộp đã chấp thuận | Quyết định, đối tượng, người/vai trò và thời điểm trong phép thử |
| AT-05 | Đối soát khách sau gộp | Hai khách: TV-20 và TV-21 tách biệt | Ánh xạ từng mã nguồn sang khách đích |
| AT-06 | Đối soát lịch sử | Đủ chín lượt; TV-20 có bảy, TV-21 có hai; từng mã riêng xuất hiện đúng một lần và đúng khách | Danh sách mã trước/sau, nguồn gốc và liên kết khách |
| AT-07 | Tra cứu từng mã cũ | Tìm được KH-01, KH-03 trong lịch sử đúng khách TV-20 và KH-02 ở TV-21 | Kết quả truy nguyên từng nguồn |
| AT-08 | Nhân viên Bắc tìm kiếm và xuất báo cáo | Chỉ thấy khách thuộc Bắc; không có hồ sơ khách Nam ngoài quyền | Tài khoản thử, bộ lọc, kết quả tìm kiếm và tệp xuất |
| AT-09 | Nhân viên Nam tìm kiếm và xuất báo cáo | Chỉ thấy khách thuộc Nam; không có hồ sơ khách Bắc ngoài quyền | Cùng loại bằng chứng như AT-08 |
| AT-10 | Quản lý vùng tìm kiếm và xuất báo cáo | Thấy cả hai khách đúng lịch sử và quan hệ nguồn | Kết quả của cả hai chi nhánh trên cùng dữ liệu sau chuyển |

Theo dữ liệu mẫu sau gộp đúng:

| Vai trò thử | Khách được xem trong bộ dữ liệu | Lịch sử tương ứng |
|---|---|---|
| Nhân viên Bắc | TV-20 | Bảy lượt từ KH-01 và KH-03 |
| Nhân viên Nam | TV-21 | Hai lượt từ KH-02 |
| Quản lý vùng | TV-20 và TV-21 | Đủ chín lượt, phân đúng khách |

Bảng này áp dụng cho bộ mẫu đã cho, không tạo quy tắc cho khách có quan hệ thật với nhiều chi nhánh.

Cần thử cả trường hợp không được phép xem. Chỉ chứng minh nhân viên Bắc thấy TV-20 chưa chứng minh người đó không thấy TV-21 qua tìm kiếm hoặc xuất báo cáo.

Nếu phát hiện gộp nhầm, sửa quy tắc và chạy lại đúng ca đã để lọt sai sót, đồng thời đối soát dữ liệu chịu ảnh hưởng. Không chấp nhận tổng điểm cao hoặc một tổng tương tác đúng để bỏ qua lỗi gộp nhầm hay lộ hồ sơ.

Các ca về nguồn thay đổi trong lúc chuyển, nạp lại, xung đột thuộc tính hoặc sửa gộp cần được bổ sung khi có hợp đồng và phạm vi tương ứng. Bộ ca trên không chứng minh chúng đã được giải quyết.

## 13. Tự đối chiếu: chi phí ba năm và khuyến nghị

### 13.1. Tính cùng phạm vi chi phí đã cho

Đơn vị: triệu đồng. Bỏ qua chiết khấu theo đề.

```text
A = 90 + 3 × 36
  = 90 + 108
  = 198.

B = 45 + 3 × 42 + 30
  = 45 + 126 + 30
  = 201.
```

| Phương án | Ban đầu | Ba năm định kỳ | Tùy chỉnh bổ sung chưa nằm trong khoản khác | Tổng |
|---|---:|---:|---:|---:|
| A | 90 | 108 | Đã bao gồm trong dự toán, không cộng lại | 198 |
| B | 45 | 126 | 30 | 201 |

Nếu bỏ khoản tùy chỉnh của B, phép tính 171 triệu không phản ánh phương án có chức năng mới được đề nghị. Nếu cộng thêm một khoản tùy chỉnh không được cung cấp cho A, phép so sánh cũng sai.

Theo các khoản đề cho, A thấp hơn B 3 triệu đồng trong ba năm. Chênh lệch này không phải lý do duy nhất cho lựa chọn: A còn có bằng chứng đáp ứng hai điều kiện bắt buộc, trong khi B chưa chứng minh phần gộp có kiểm soát.

Bằng chứng hiện tại của A không miễn nghiệm thu sau di chuyển. Cần xác nhận trên dữ liệu sau nạp rằng nhóm khách, lịch sử và quyền truy cập vẫn đúng.

### 13.2. Khuyến nghị phù hợp với mức bằng chứng

> Khuyến nghị A theo dữ kiện của tình huống: có bằng chứng đạt phân quyền và gộp có kiểm soát, chi phí ba năm là 198 triệu đồng. Trước khi đưa dữ liệu đã chuyển vào sử dụng, cần nghiệm thu ánh xạ đúng khách, đủ chín lượt tương tác, bảy lượt của TV-20, truy nguyên các mã cũ và quyền trên tìm kiếm cùng báo cáo xuất. B có tổng dự kiến 201 triệu đồng khi tính tùy chỉnh; chưa đủ điều kiện để coi là đáp ứng. Chỉ đánh giá lại sau khi chức năng mới vượt cùng bộ thử và nhà cung cấp xác nhận chi phí.

Khuyến nghị không đồng nghĩa đã ký hợp đồng hoặc đã triển khai. Bài không cung cấp quyền thực hiện những hành động đó, cũng không có thông tin để chọn một nhà cung cấp thật.

Nếu B bổ sung chức năng, giữ phiên bản và bằng chứng của lần đánh giá mới. Không xóa kết luận cũ về cơ chế tự gộp theo mã liên hệ. Phải chứng minh thay đổi đã khắc phục cả ứng viên sai lẫn việc gộp trước xác nhận, chứ không chỉ đổi tên một thao tác.

## 14. Chấm bài dựa trên bằng chứng có thể kiểm tra lại

Tình huống dùng bốn tiêu chí, mỗi tiêu chí 0–2 điểm:

- **0 điểm:** thiếu.
- **1 điểm:** có nhưng chưa đủ bằng chứng.
- **2 điểm:** kiểm tra lại được.

| Tiêu chí | Nội dung cần thấy trong bài CRM |
|---|---|
| 1. Xác định đúng nhu cầu, phạm vi, tác nhân và người ra quyết định | Hai chi nhánh dùng chung danh mục; ba vai trò xem dữ liệu; người có thẩm quyền xác nhận gộp được phân biệt với người phát hiện; không tự gán thẩm quyền chưa cho |
| 2. Đưa ra quy tắc và mô hình nhất quán với dữ liệu, kể cả biên | Mã thành viên nhận diện khách; mã liên hệ không duy nhất; đúng cặp, không gộp nhầm; giữ lịch sử và quyền |
| 3. Truy vết yêu cầu đến ca nghiệm thu và bằng chứng | Có mã yêu cầu, ca thử, dữ liệu trước/sau, ánh xạ nguồn–đích và kiểm tra tìm kiếm/xuất báo cáo |
| 4. Giải thích lựa chọn, rủi ro còn lại và cách đo sau thay đổi | Tính 198/201 đúng; phân biệt bằng chứng A với tùy chỉnh B chưa thử; nêu đối soát khách, tương tác và quyền sau chuyển |

Người chấm ghi rõ một điểm cần sửa cho mỗi tiêu chí chưa đạt tối đa. Điểm tối đa là 8, nhưng không dùng tổng điểm để chấp nhận một lỗi gộp nhầm khách. Người học phải sửa quy tắc và chạy lại đúng ca đã để lọt sai sót.

Không công nhận “đã kiểm tra lại được” nếu chỉ có một tổng số mà không có căn cứ từng khách hoặc từng quyền. Với các mã tương tác không được liệt kê trong đề, có thể chấm thiết kế đối soát là rõ ràng; không bịa một biên bản thực thi đủ chín mã.

## 15. Giữ hồ sơ để theo dõi sau chuyển đổi

Một bộ hồ sơ bàn giao hữu ích có thể gồm:

| Thành phần | Nội dung cần truy lại |
|---|---|
| Quy tắc | Mã thành viên, mã liên hệ, xác nhận trước gộp và quyền chi nhánh |
| Fit-Gap | Bằng chứng, cách đáp ứng, khoảng trống và phiên bản từng phương án |
| Quyết định gộp | Cặp nguồn, căn cứ, người có thẩm quyền và kết quả |
| Ánh xạ | Từng mã cũ đi về khách đích nào |
| Lịch sử | Từng lượt tương tác, nguồn gốc và khách nhận |
| Nghiệm thu | Ca, tài khoản vai trò, kết quả tìm kiếm và báo cáo xuất |
| Chi phí | Các khoản đã cho, khoản cần xác nhận và thay đổi phạm vi nếu có |
| Điểm còn mở | Quy tắc xung đột, dữ liệu chưa rõ hoặc tình huống chưa được thử |

Sau thay đổi, có thể theo dõi số ứng viên đang chờ xác nhận, quyết định gộp được chấp thuận, trường hợp gộp sai, tương tác chưa đối soát và sai lệch quyền đã phát hiện. Đây là gợi ý quan sát, không phải bộ chỉ tiêu hay mục tiêu được đề xác nhận. Cần định nghĩa đối tượng và nguồn trước khi báo số liệu.

Nếu xuất hiện dữ liệu mới ngoài quy tắc đã biết, giữ trạng thái cần xác minh thay vì tự gộp để làm giảm số hồ sơ. Nếu phát hiện dữ liệu sai, đối soát phạm vi bị ảnh hưởng và sửa theo trách nhiệm được xác nhận; không âm thầm xóa dấu vết nguồn.

Đánh giá di chuyển CRM cần trả lời được khách nào là ai, ai đã xác nhận gộp, lịch sử nào được giữ và ai thực sự xem được dữ liệu sau chuyển. Khi bốn câu hỏi đó có bằng chứng, chi phí và mức thuận tiện mới trở thành căn cứ đánh đổi có ý nghĩa.
