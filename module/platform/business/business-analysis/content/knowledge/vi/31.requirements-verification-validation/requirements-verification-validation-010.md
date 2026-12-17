# Quản lý phê duyệt theo từng phần trong môi trường thích ứng

Trong môi trường thích ứng, nhu cầu và cách đáp ứng được làm rõ dần qua phản hồi. Nhóm không nhất thiết phải hoàn tất đặc tả mọi khả năng tương lai mới bắt đầu phần việc đã đủ căn cứ. Tuy nhiên, một phần được chấp thuận phải có ranh giới rõ: chấp thuận nội dung nào, phiên bản nào, cho mục đích gì và dưới điều kiện nào.

Phê duyệt theo từng phần giúp công việc tiến lên với lượng thông tin phù hợp. Nó không cho phép triển khai một hành vi thiếu điều kiện chỉ vì phần còn lại sẽ được làm sau. Một nhóm có thể chốt quy tắc phân cấp trước khi hoàn thiện cách trình bày báo cáo; nhóm vẫn phải bảo toàn điều kiện đầu vào và chứng từ khi thực hiện phân cấp.

Bài học dùng tình huống, mã và hồ sơ giả lập. Những cơ chế quản lý dưới đây là gợi ý thực hành BA, không phải các bước phê duyệt bắt buộc cho mọi tổ chức.

## 1. Kết quả học tập

Sau bài học, người học có thể:

- Chọn đơn vị và phạm vi phê duyệt đủ nhỏ nhưng có ý nghĩa nghiệp vụ.
- Phân biệt xác nhận hiểu, chấp thuận yêu cầu, hoàn thành công việc và cho phép vận hành.
- Ghi rõ phiên bản, mục đích, phạm vi, phụ thuộc và điều kiện của quyết định.
- Xử lý thông tin còn mở mà không khóa toàn bộ công việc hoặc che điều kiện quan trọng.
- Duy trì lịch sử và đánh giá lại phần bị ảnh hưởng khi yêu cầu thay đổi.
- Phối hợp phê duyệt nhẹ gọn với cách làm thích ứng và kiểm chứng giá trị.

IIBA mô tả chấp thuận yêu cầu và thiết kế là việc đạt được sự đồng thuận phù hợp để tiếp tục các hoạt động sau đó; cách chấp thuận có thể nhẹ gọn trong sáng kiến thích ứng. Điều cần làm rõ là nội dung và cơ chế quản trị phù hợp, không phải tạo cùng một bộ chữ ký cho mọi hạng mục. [IIBA — Approve Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=41)

## 2. “Theo từng phần” có nghĩa gì?

### 2.1. Một phần cần có ý nghĩa cụ thể

Có thể xác nhận hoặc chấp thuận theo:

- Một nhóm quy tắc có phạm vi đã hiểu.
- Một kịch bản nghiệp vụ hoặc một lát chức năng có kết quả dùng được.
- Một yêu cầu dữ liệu hoặc hợp đồng tích hợp có ranh giới rõ.
- Một hạng mục đủ chi tiết cho công việc tiếp theo.
- Một bộ thay đổi thuộc phạm vi bản phát hành cụ thể.

Không phải mọi “phần” đều là một increment sản phẩm dùng được. Một quy tắc có thể được chấp thuận làm căn cứ thiết kế trước khi có phần mềm. Cần dùng đúng loại đầu ra và mục đích của quyết định.

### 2.2. Phê duyệt một phần không phải phê duyệt mơ hồ

So sánh:

> “Đồng ý khoảng 80% yêu cầu.”

với:

> “Xác nhận bộ quy tắc phân cấp phiên bản R1 làm căn cứ thiết kế trong phạm vi phiếu hợp lệ và đủ chứng từ. Nguồn xác định chứng từ và cơ chế phân công thực tế còn cần làm rõ trước khi triển khai phần liên quan.”

Cách thứ hai cho biết được làm gì và còn thiếu gì. Tỷ lệ phần trăm đơn lẻ không cho nhóm biết một điều kiện cốt lõi có nằm trong phần chưa duyệt hay không.

### 2.3. Phân biệt hai chiều chia

| Cách chia | Có thể dùng để làm gì? | Điều cần giữ rõ |
|---|---|---|
| Theo nội dung | Chốt quy tắc, dữ liệu hoặc kịch bản đã đủ hiểu | Phụ thuộc với phần chưa được chốt |
| Theo mục đích sử dụng | Cho phép khảo sát, thiết kế, triển khai hoặc vận hành trong phạm vi xác định | Quyết định cho bước trước không tự mở rộng sang bước sau |

Đây là cách phân tích phạm vi, không yêu cầu tổ chức phải lập các cổng phê duyệt riêng cho mọi mục đích. Có bối cảnh một quyết định đủ bao quát nhiều hoạt động; có bối cảnh quyền và điều kiện khác nhau. BA cần xác định cơ chế thực tế và dùng đúng phạm vi đã có.

### 2.4. Bốn điều không được suy ra

- Nội dung nằm trong backlog không tự nghĩa đã được chấp thuận để vận hành.
- Đã làm rõ đủ để ước lượng không tự nghĩa đã chốt mọi điều kiện nghiệp vụ.
- Một phần được chấp thuận không tự kéo theo phần phụ thuộc chưa được xem xét.
- Chấp thuận yêu cầu không tự chứng minh phần mềm đã được triển khai hoặc giá trị đã đạt.

Các tình trạng có thể liên quan nhưng cần bằng chứng và nghĩa riêng.

## 3. Quản trị vừa đủ cho môi trường thích ứng

### 3.1. Thống nhất ai quyết định điều gì

Trước khi đưa nhiều hạng mục vào luồng, cần biết:

| Nội dung | Câu hỏi quản trị |
|---|---|
| Nguồn nhu cầu | Ai xác nhận vấn đề và kết quả cần đạt? |
| Quy tắc nghiệp vụ | Ai có quyền xác nhận hoặc thay đổi quy tắc trong phạm vi này? |
| Ưu tiên công việc | Ai quyết định thứ tự theo cơ chế của sản phẩm/dự án? |
| Khả năng thực hiện | Ai cung cấp bằng chứng về dữ liệu, kỹ thuật và vận hành? |
| Chấp nhận kết quả | Ai xác nhận tiêu chí hoặc kết quả theo trách nhiệm thực tế? |
| Điều kiện sử dụng | Có điều kiện hoặc thẩm quyền nào cần cho phạm vi đưa vào vận hành? |
| Xử lý khác biệt | Khi nguồn hoặc ý kiến mâu thuẫn, ai cần tham gia làm rõ? |

Không tự gán BA là người duyệt cuối vì BA quản lý tài liệu. Cũng không mặc định một chức danh sản phẩm có quyền thay đổi mọi quy tắc, hợp đồng hoặc điều kiện áp dụng của tổ chức.

Có thể một người đảm nhiệm nhiều trách nhiệm. Điều quan trọng là phạm vi quyền và bằng chứng, không phải số lượng vai trò.

### 3.2. Chọn hình thức phù hợp với tác động

Chấp thuận có thể được ghi trong công cụ quản lý công việc, biên bản quyết định hoặc một hình thức xác nhận được tổ chức công nhận. Một quyết định nhỏ không nhất thiết cần một tài liệu dài.

Hình thức nhẹ vẫn cần làm rõ:

- Nội dung và phiên bản.
- Người/vai trò quyết định.
- Mục đích và phạm vi.
- Điều kiện hoặc giới hạn.
- Bằng chứng xác nhận.
- Cách tìm lại và xử lý thay đổi.

Không tự tạo quy ước “im lặng là đồng ý”. Nếu một cơ chế phản hồi được tổ chức xác định, phải hiểu đúng căn cứ và phạm vi; nó cũng không tự chứng minh người nhận có cùng cách hiểu.

### 3.3. Điều chỉnh mức kiểm tra theo tác động

Hạng mục chỉ thay cách diễn đạt và không đổi nghĩa khác với hạng mục đổi thứ tự kiểm soát hoặc dữ liệu tích hợp. Cần tập trung bằng chứng vào rủi ro và phụ thuộc có thể làm sai kết quả.

Không cần xin lại toàn bộ lịch sử khi một thay đổi hẹp đã được xác minh không ảnh hưởng phần khác. Ngược lại, sửa một dòng ngưỡng có thể ảnh hưởng nhiều quy trình, quyết định, kiểm thử và báo cáo; số dòng sửa ít không đồng nghĩa tác động nhỏ.

### 3.4. Giữ khả năng học và thay đổi

Một phần đã chấp thuận có thể được thay đổi sau khi có phản hồi. Quyết định cũ vẫn là căn cứ lịch sử của phạm vi và thời điểm tương ứng; thay đổi mới cần được đánh giá theo tác động.

Quản lý phiên bản không có nghĩa đóng băng mọi ý tưởng tương lai. Nó cho phép nhóm biết đang xây theo nội dung nào và vì sao nội dung đó đổi.

## 4. Chọn lát phê duyệt có thể sử dụng được

### 4.1. Đi theo kết quả và phụ thuộc

Một lát phù hợp cần trả lời:

- Nó giải quyết nhu cầu hoặc câu hỏi gì?
- Kết quả nào được người nhận sử dụng?
- Điều kiện nào phải có để kết quả đúng?
- Nó phụ thuộc phần nào chưa được làm rõ?
- Có thể kiểm chứng độc lập đến mức nào?
- Nếu chưa có các phần khác, công việc này có tạo trạng thái không nhất quán không?

Chia “màn hình”, “API” và “báo cáo” có thể hữu ích để phân công kỹ thuật, nhưng chưa tự tạo các lát nghiệp vụ đủ để đưa vào sử dụng.

### 4.2. Không tách bỏ điều kiện cốt lõi

Nếu quy tắc yêu cầu kiểm tra tiền và chứng từ trước chọn cấp, không thể đưa chọn cấp vào vận hành trước rồi nói kiểm tra chứng từ sẽ tới ở vòng sau. Đó là hành vi thiếu điều kiện, không chỉ là một phần chưa đầy đủ của giao diện.

Tương tự, xử lý hoàn tiền chưa nhận diện truyền lặp không thể được coi là đúng về nghiệp vụ chỉ vì phần chống trùng nằm ở hạng mục tương lai.

Có thể nghiên cứu hoặc mô phỏng một phần với giới hạn rõ. Việc đó khác với cho phép nó xử lý giao dịch thật ngoài điều kiện đã xác nhận.

### 4.3. Bảng phụ thuộc rút gọn

| Phần | Có thể xác nhận riêng điều gì? | Cần gì trước khi dùng ở phạm vi rộng hơn? |
|---|---|---|
| Quy tắc ngưỡng | Nội dung và miền áp dụng theo nguồn | Kiểm soát đầu vào, chứng từ và cách dùng kết quả |
| Bản mẫu trạng thái | Cách người dùng diễn giải thông tin | Dữ liệu, quyền, hành vi và điều kiện thực tế |
| Định nghĩa chỉ số | Mẫu số, tử số, mốc và cách xử lý chưa biết | Nguồn sự kiện đủ tin cậy |
| Hợp đồng tích hợp | Nghĩa đầu vào/đầu ra và trách nhiệm đã thống nhất | Bằng chứng thực thi, lỗi, chuyển tiếp phù hợp |

Bảng không đặt quy trình phê duyệt cố định. Nó giúp giới hạn đúng nội dung một quyết định có thể bao quát.

## 5. Hồ sơ tối thiểu cho một quyết định từng phần

### 5.1. Ghi đủ để người khác hành động đúng

| Trường | Nội dung cần thể hiện |
|---|---|
| Đối tượng | Mã và tên yêu cầu/nhóm yêu cầu/hạng mục |
| Phiên bản | Nội dung cụ thể đã được xem xét |
| Nhu cầu | Kết quả hoặc lý do nghiệp vụ liên quan |
| Phạm vi | Đối tượng, kịch bản, hệ thống và phần ngoài phạm vi |
| Mục đích | Căn cứ phân tích, thiết kế, thực hiện hoặc sử dụng nào được cho phép |
| Nguồn quyết định | Người/vai trò và bằng chứng theo cơ chế thực tế |
| Điều kiện | Điều phải hoàn tất trước hành động xác định |
| Phụ thuộc | Nội dung hoặc bên khác mà phần này dựa vào |
| Phần còn mở | Câu hỏi, tác động và người cần làm rõ |
| Cách kiểm chứng | Tình huống, tiêu chí hoặc bằng chứng cần có |
| Tình trạng | Nội dung thực sự được chấp thuận, hoãn, chưa xét hoặc không chọn |
| Thay đổi sau đó | Liên hệ tới phiên bản thay thế hoặc quyết định xem xét lại |

Không cần lặp mọi trường trong mỗi bình luận nếu công cụ đã quản lý được và có liên kết rõ. Tránh ghi “duyệt bản mới nhất”, vì sau lần sửa tiếp theo người đọc không biết quyết định trỏ vào nội dung nào.

### 5.2. Mẫu phát biểu quyết định

> Chấp thuận [đối tượng, phiên bản] cho [mục đích và phạm vi]. Các điều kiện [nội dung] phải được đáp ứng trước [hành động]. Phần [nội dung] chưa được chấp thuận hoặc còn chờ làm rõ. Căn cứ và bằng chứng quyết định nằm tại [nguồn thực tế].

Đây là mẫu, chưa phải quyết định được ban hành. Không tự điền người phê duyệt, ngày hiệu lực hoặc điều kiện doanh nghiệp nếu chưa có căn cứ.

### 5.3. Điều kiện phải có khả năng theo dõi

“Đồng ý nếu dữ liệu tốt” chưa chỉ ra phải kiểm chứng gì. Có thể mô tả cụ thể loại bằng chứng cần có:

> Trước khi công bố chỉ số sai cấp lần đầu, cần xác minh nguồn giữ được cấp giao đầu thực tế, tình trạng chứng từ và số tiền trong nhóm đo. Không dùng cấp cuối thay cho cấp đầu.

Trong công việc thực tế, còn cần xác định người phụ trách và bên có trách nhiệm xác nhận theo cơ chế đã có. Nếu chưa biết, ghi rõ câu hỏi thay vì gán tùy ý.

Điều kiện không được đặt như một ghi chú mà mọi người có thể bỏ qua. Tình trạng theo dõi phải thể hiện hành động nào còn chưa đủ căn cứ.

### 5.4. Ghi đúng phần chưa được quyết định

Một hạng mục có thể có:

- Quy tắc đã được xác nhận.
- Cách hiển thị đang được thẩm định.
- Nguồn dữ liệu còn chờ kiểm tra.
- Ưu tiên triển khai chưa được quyết định.
- Điều kiện sử dụng chưa đủ bằng chứng.

Không nên nén cả năm vào một trường “Approved” rồi hy vọng người đọc mở mọi bình luận. Có thể dùng các trường hoặc ghi nhận phạm vi phù hợp công cụ; tên trạng thái cụ thể không quan trọng bằng ý nghĩa.

## 6. Thông tin còn mở: phần nào cản việc gì?

### 6.1. Phân loại theo ảnh hưởng

| Loại khoảng trống | Ví dụ giả lập | Hệ quả cho phạm vi quyết định |
|---|---|---|
| Làm đổi kết quả nghiệp vụ | Chưa biết đúng ngưỡng thuộc cấp nào | Chưa đủ căn cứ chốt phần chọn cấp liên quan |
| Làm đổi điều kiện sử dụng | Chưa biết nguồn xác nhận chứng từ | Có thể xác nhận quy tắc được cho, nhưng chưa đủ cho triển khai đầy đủ phần kiểm tra |
| Phụ thuộc kỹ thuật/dữ liệu | Chưa biết có lịch sử phân công đầu | Chưa chứng minh được khả năng báo chỉ số sai cấp lần đầu |
| Chi tiết trình bày có thể làm sau | Cách sắp xếp cột chưa chốt, nghĩa dữ liệu đã rõ | Có thể không cản phần quy tắc, nhưng cần kiểm tra tác động thật |
| Ngoài phạm vi hiện tại | Một báo cáo tương lai chưa được làm rõ | Giữ như nội dung khác, không coi đã chấp thuận |

Không phải mọi câu hỏi đều phải được giải trước mọi hoạt động. Cần biết nó cản hoạt động nào. Cũng không được gọi một câu hỏi là “chi tiết” nếu nó quyết định trách nhiệm, kiểm soát hoặc kết quả.

### 6.2. Hoãn có điều kiện xem xét lại

Một ghi nhận hoãn nên cho biết:

- Phần nào đang hoãn.
- Lý do và thông tin còn thiếu.
- Hệ quả của việc chưa thực hiện trong phạm vi đã biết.
- Nguồn hoặc bên cần bổ sung.
- Điều kiện để đưa ra xem xét lại.

Không tự đặt hạn trả lời hoặc một thời gian chờ nếu chưa được thống nhất. Có thể ghi “xem xét lại sau khi có bằng chứng nguồn sự kiện”, thay vì tạo một ngày tùy ý.

### 6.3. Cho phép học thêm không phải cho phép vận hành

Có thể chấp thuận khảo sát, làm bản mẫu hoặc thử nghiệm trong phạm vi phù hợp để giảm bất định. Ghi rõ câu hỏi cần trả lời và giới hạn.

Một bản mẫu chọn cấp đúng với dữ liệu dựng sẵn chưa chứng minh tích hợp thật. Một thử nghiệm một nhóm dữ liệu chưa tự cho phép xử lý mọi giao dịch. Phạm vi và nguồn dữ liệu dùng cũng cần phù hợp cơ chế thực tế.

### 6.4. Điều kiện đã có căn cứ thì tiếp tục trong phạm vi đó

Khi đã có quyết định bao quát và bằng chứng phù hợp, nhóm có thể thực hiện những bước nằm trong phạm vi được cho phép. Không cần yêu cầu lặp lại cùng một xác nhận cho từng thao tác chỉ vì công việc được chia nhỏ.

Điểm cần xem lại là khi nội dung, mục đích, điều kiện hoặc tác động vượt phạm vi trước đó. Quản lý từng phần có ích khi giữ đúng ranh giới quyền và thông tin, không khi tăng số lần xin cùng một ý kiến.

## 7. Ví dụ xuyên suốt: phê duyệt yêu cầu của giải pháp phê duyệt chi phí

Có hai nghĩa của từ “phê duyệt” trong phần này:

- **Phê duyệt yêu cầu:** quyết định dùng một nội dung làm căn cứ cho công việc.
- **Phê duyệt phiếu chi phí:** hành vi nghiệp vụ mà giải pháp hỗ trợ.

Chấp thuận yêu cầu chọn giám đốc không có nghĩa một phiếu cụ thể đã được giám đốc phê duyệt.

### 7.1. Dữ kiện nghiệp vụ đã cho

Tình huống giả lập:

1. Kiểm tra số tiền là **số nguyên dương** trước tiên.
2. Nếu tiền hợp lệ nhưng phiếu thiếu chứng từ, **trả lại bổ sung trước khi chọn cấp duyệt**.
3. Phiếu hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng:** **trưởng bộ phận** duyệt.
   - Từ **20.000.000 đồng**, bao gồm đúng ngưỡng: **giám đốc** duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có dữ kiện về danh mục chứng từ, nguồn xác nhận đầy đủ, SLA, mục tiêu, thẩm quyền thay đổi hoặc ngày hiệu lực. Bài không tự bổ sung.

### 7.2. Phân nhóm để xem xét từng phần

| Gói minh họa | Nội dung | Có thể làm rõ/chốt điều gì từ dữ kiện? | Còn cần xác nhận |
|---|---|---|---|
| A — Quy tắc điều kiện | Tiền nguyên dương, chứng từ trước chọn cấp | Nội dung và thứ tự theo nguồn đã cho | Nguồn chứng từ, phản hồi đầu vào trong triển khai |
| B — Quy tắc phân cấp | Dưới/từ 20 triệu cho phiếu đủ điều kiện | Miền áp dụng, ranh giới và cấp | Ánh xạ cấp sang người nhận, hành động phân công |
| C — Quan sát và chỉ số | Sai cấp lần đầu và thời gian chờ | Định nghĩa phân nhóm và mốc cần dùng trong bài | Khả năng ghi dữ liệu, độ tin cậy, phạm vi lịch sử |
| D — Biểu diễn người dùng | Trạng thái và bước tiếp theo | Có thể tạo bản mẫu để thẩm định | Nhu cầu chi tiết, quyền xem, bằng chứng người dùng hiểu |

Đây là cách tổ chức nội dung để phân tích, không phải bốn gói bắt buộc hoặc bốn quyết định đã có. Chỉ dữ kiện nguồn chưa đủ để khẳng định một tổ chức đã chấp thuận triển khai chúng.

### 7.3. Mẫu ghi nhận theo phạm vi

**Ghi nhận giả lập, minh họa cách viết khi đã có người có thẩm quyền xác nhận:**

> Nội dung A-R1 và B-R1 được xác nhận làm căn cứ thiết kế cho luồng kiểm tra và chọn cấp trong phạm vi đã nêu. B chỉ áp dụng khi các điều kiện của A đã đạt. Các câu hỏi về nguồn chứng từ và ánh xạ người nhận vẫn mở; chưa dùng ghi nhận này làm bằng chứng rằng luồng vận hành đã sẵn sàng.

Một ví dụ khác:

> Định nghĩa chỉ số C-M1 được thống nhất để thiết kế dữ liệu và đối soát. Việc công bố kết quả trên dữ liệu vận hành còn phụ thuộc bằng chứng nguồn giữ được cấp giao đầu và các mốc thực tế.

Các ghi nhận giữ được tiến độ mà không giả vờ mọi phụ thuộc đã được giải. Tên phiên bản và người xác nhận trong dự án thật phải trỏ tới nội dung, bằng chứng thực tế.

### 7.4. Một cách chia không phù hợp

Giả sử nhóm đề xuất:

- Đợt một: chọn cấp chỉ theo tiền.
- Đợt hai: bổ sung kiểm tra tiền nguyên dương.
- Đợt ba: bổ sung chứng từ.

Nếu đợt một được dùng cho phiếu thực trong phạm vi quy tắc đã cho, nó có thể chọn cấp khi tiền không hợp lệ hoặc chứng từ thiếu. Hành vi này không đáp ứng nguồn nghiệp vụ.

Nhóm có thể tách công việc phát triển nội bộ theo kỹ thuật, nhưng phải phân biệt hoàn thành một thành phần với một phần được phép sử dụng để xử lý nghiệp vụ. Không gắn nhãn “đã phê duyệt từng phần” để bỏ điều kiện cốt lõi.

### 7.5. Cách chia giữ được kết quả đúng

Có thể mô tả một lát **từ tiếp nhận đến chọn cấp** bao gồm:

- Kiểm tra tiền trước.
- Xét tình trạng chứng từ có căn cứ.
- Nhánh thiếu trả bổ sung trước chọn cấp.
- Nhánh đủ chọn đúng ranh giới.
- Đầu ra được phân biệt với phân công và phê duyệt cuối.
- Các bằng chứng cần cho phần nghiệm thu trong phạm vi.

Nếu chưa có nguồn chứng từ hoặc cơ chế phân công thực tế, có thể thẩm định lát bằng bản mẫu với giới hạn rõ, đồng thời làm rõ phụ thuộc. Chưa thể tự kết luận nó đã sẵn sàng vận hành.

Việc đưa vào sử dụng một phạm vi hẹp hơn chỉ phù hợp khi phạm vi đó được xác nhận và vẫn giữ quy tắc cần thiết; không tự loại các trường hợp khó rồi gọi đó là đủ điều kiện.

### 7.6. Bộ ví dụ gắn với nội dung được chấp thuận

| Ca giả lập | Kết quả theo nguồn | Mối liên hệ |
|---|---|---|
| 19.999.999 đồng, đủ chứng từ | Trưởng bộ phận | B với điều kiện A |
| 20.000.000 đồng, đủ chứng từ | Giám đốc | B, đúng ranh giới |
| 20.000.001 đồng, đủ chứng từ | Giám đốc | B, trên ngưỡng |
| 20 triệu, thiếu chứng từ | Trả bổ sung trước chọn cấp | A không được bỏ trong B |
| 0 đồng | Không đạt kiểm tra đầu tiên | Điều kiện tiền |
| 1,5 đồng | Không phải số nguyên dương | Điều kiện nguyên |

Dữ kiện không cung cấp thông báo lỗi hay danh sách chứng từ. Các ca chỉ kiểm chứng kết quả ở mức đã biết. Tiêu chí triển khai chi tiết cần được xác nhận trước khi dùng làm căn cứ tương ứng.

## 8. Liên kết với cách làm thích ứng

### 8.1. Làm rõ dần nhưng giữ điều kiện hiện hành

Yêu cầu tương lai có thể còn ở mức khái quát; phần gần thực hiện được làm rõ hơn theo nhu cầu. Điều này không có nghĩa mọi khoảng trống đều được để tới sau khi triển khai.

Nhóm cần phân biệt:

- Thông tin có thể học sau mà không làm sai phần đang dùng.
- Điều kiện phải biết để hành vi hiện tại đúng.
- Quyết định về thứ tự và phạm vi công việc.
- Quyết định xác nhận quy tắc hoặc điều kiện áp dụng.

Một mục được ưu tiên cao vẫn có thể thiếu căn cứ quan trọng. Một quy tắc đã chốt vẫn có thể chưa được ưu tiên xây dựng. Hai trạng thái không thay thế nhau.

### 8.2. Nếu đội làm Scrum

Scrum Guide mô tả Product Backlog được làm rõ và chia nhỏ dần; công việc đạt Definition of Done mới trở thành phần của Increment. Sprint Review dùng để kiểm tra kết quả và thích ứng, không phải một cổng bắt buộc để phát hành giá trị. Vì vậy, không nên tự biến buổi review thành thủ tục ký duyệt cho mọi hạng mục. [Scrum Guide — Product Backlog, Increment và Definition of Done](https://scrumguides.org/scrum-guide.html)

Trong bối cảnh thực tế, cần xác định rõ “Done” có nghĩa gì và các điều kiện quản trị liên quan đã được đáp ứng trong phạm vi nào. Tên cột Done không tự chứng minh mọi loại quyết định của tổ chức đã có. Cũng không được gọi công việc chưa đạt Definition of Done là Increment hoàn tất chỉ vì đã được một người đồng ý.

Bài học không yêu cầu mọi môi trường thích ứng phải dùng Scrum hoặc có Product Owner. Nếu dùng cách làm khác, vẫn cần minh bạch nội dung, trách nhiệm, bằng chứng và giới hạn quyết định.

### 8.3. Review và phản hồi không tự là phê duyệt có thẩm quyền

Một người xem demo và nói “ổn” có thể chỉ xác nhận cảm nhận về một phần hiển thị. Muốn ghi thành quyết định, phải biết:

- Họ xác nhận điều gì.
- Phạm vi và phiên bản nào được xem.
- Họ có trách nhiệm quyết định nội dung đó không.
- Phần mô phỏng hoặc còn thiếu đã được hiểu chưa.
- Có điều kiện hoặc nội dung cần làm tiếp không.

Không cần ép mọi câu phản hồi thành văn bản dài. Cần tránh nâng nghĩa một ý kiến vượt điều người nói thực sự xác nhận.

### 8.4. Tiêu chí riêng và điều kiện chất lượng dùng chung

Một hạng mục có tiêu chí theo nhu cầu cụ thể, chẳng hạn đúng 20 triệu chọn giám đốc khi đủ điều kiện. Sản phẩm hoặc nhóm cũng có thể có điều kiện chất lượng dùng chung. Hai loại này hỗ trợ nhau, không nên lẫn thành một danh sách mơ hồ.

Đồng ý với tiêu chí của hạng mục chưa chứng minh nó đã được kiểm chứng. Đạt điều kiện chất lượng kỹ thuật chưa tự chứng minh quy tắc nghiệp vụ được xác nhận đúng nguồn. Cần quan hệ truy vết giữa nội dung, kiểm chứng và kết quả.

## 9. Thay đổi sau khi một phần đã được chấp thuận

### 9.1. Xác định phần chênh lệch

Mỗi thay đổi cần biết:

- Phiên bản đang làm căn cứ.
- Nội dung mới khác gì.
- Phạm vi và kết quả nào chịu ảnh hưởng.
- Quyết định cũ còn bao quát phần nào.
- Cần ai xác nhận phần thay đổi theo cơ chế thực tế.
- Công việc đang mở hoặc đã triển khai bị ảnh hưởng thế nào.

Không tự ghi đè nội dung đã được chấp thuận rồi giữ nguyên dấu Approved như thể chưa có thay đổi. Có thể công cụ lưu lịch sử, nhưng người dùng vẫn cần biết phiên bản nào mang quyết định nào.

### 9.2. Làm rõ khác với đổi nghĩa

| Thay đổi giả lập | Cần xem xét |
|---|---|
| Sửa lỗi chính tả, không đổi nghĩa | Kiểm soát phiên bản phù hợp, thường không cần xét lại toàn bộ |
| Đổi “từ 20 triệu” thành “trên 20 triệu” | Làm đổi trường hợp bằng ngưỡng; phải đánh giá tác động và nguồn |
| Thêm điều kiện mới vào mẫu số chỉ số | Cách diễn giải báo cáo trước/sau có thể đổi |
| Thay nguồn xác nhận chứng từ | Có thể đổi trách nhiệm, dữ liệu và độ tin cậy |
| Chỉ chuyển vị trí tài liệu | Cần giữ liên kết và khả năng truy cập, không tự làm đổi hiệu lực |
| Thay phạm vi người dùng hoặc đơn vị | Cần kiểm tra quy tắc có được áp ngoài phạm vi cũ không |

Bảng không tự quyết định hình thức phê duyệt lại. Nó chỉ ra vì sao cần dựa vào tác động và thẩm quyền, thay vì dựa vào độ dài phần sửa.

### 9.3. Không phê duyệt lại phần không đổi một cách máy móc

Nếu thay đổi chỉ ảnh hưởng một nhánh, có thể tập trung xem xét nhánh và phụ thuộc liên quan. Giữ liên hệ tới phần đã được chấp thuận trước đó để người đọc hiểu tổng thể.

Tuy nhiên, thay đổi một đầu vào dùng chung có thể ảnh hưởng nhiều nhánh. Cần kiểm tra quan hệ thực tế trước khi kết luận phạm vi hẹp.

Mục tiêu là quyết định đủ căn cứ với ít công việc lặp không cần thiết, đồng thời không che ảnh hưởng lan rộng.

### 9.4. Giữ lịch sử quyết định và dữ liệu quá khứ

Một phiên bản mới không tự thay cách giải thích mọi giao dịch cũ. Cần biết điều kiện áp dụng cho nhóm hồ sơ mới và đang xử lý nếu có chuyển đổi.

Bài chưa cho biết chọn phiên bản theo ngày nộp, ngày tiếp nhận hay điều kiện khác. Không tự chọn. Khi cần, làm rõ nguồn và ghi phương án chuyển tiếp.

Không sửa ngược nhật ký để làm hồ sơ cũ trông như đã đi theo quyết định mới. Thông tin điều chỉnh phải giữ được ý nghĩa và dấu vết theo cơ chế quản lý thực tế.

## 10. Chấp thuận từng phần của định nghĩa đo lường

### 10.1. Tỷ lệ sai cấp lần đầu

Định nghĩa cụ thể dùng trong bài:

- **Mẫu số:** phiếu tiền nguyên dương, chứng từ đã xác nhận đầy đủ và cấp thực tế giao lần đầu đã xác minh.
- **Tử số:** các phiếu trong mẫu số có cấp giao lần đầu khác cấp đúng theo quy tắc.
- Giữ lỗi lần đầu dù sau đó chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng đã chọn cấp là vi phạm điều kiện định tuyến, báo riêng.
- Mẫu số bằng 0 không phải 0% sai.

Nhóm có thể thống nhất định nghĩa trước khi nguồn dữ liệu được kiểm chứng. Ghi rõ đây là căn cứ thiết kế/đối soát, chưa phải bằng chứng báo cáo vận hành đã tính được.

Nếu chỉ có cấp cuối, cần xác minh nguồn khác hoặc cách bổ sung dữ liệu. Không thay định nghĩa thành cấp cuối để tuyên bố công việc hoàn tất mà không đánh giá sự thay đổi ý nghĩa.

### 10.2. Thời gian chờ

Trong bài:

**Chờ hoàn tất = lúc người nhận lần đầu bắt đầu xử lý − lúc phân công lần đầu.**

Phân loại:

| Bằng chứng | Cách báo |
|---|---|
| Có đủ hai mốc đã xác minh | Khoảng chờ hoàn tất |
| Xác nhận chưa bắt đầu tại thời điểm chốt, có mốc giao | Tuổi chờ đang mở |
| Chưa xác minh được tình trạng bắt đầu | Chưa xác định, không gán 0 và không tự coi đang mở |

Người nhận sai cấp bắt đầu xử lý vẫn là mốc của người nhận đầu tiên. Mốc đúng cấp bắt đầu sau chuyển lại trả lời câu hỏi khác.

Ví dụ giả lập: giao đầu 09:00, người nhận sai cấp bắt đầu 09:04, giao lại 09:10, đúng cấp bắt đầu 09:18. Chờ người nhận đầu là **4 phút**. Từ giao đầu tới đúng cấp bắt đầu là **18 phút**; từ giao lại tới đúng cấp bắt đầu là **8 phút**. Không đổi các mốc cho nhau.

Bài không cho SLA, mục tiêu hoặc bằng chứng phê duyệt cuối; không suy ra đạt SLA hay đã duyệt xong.

### 10.3. Phê duyệt định nghĩa không chứng minh giá trị

Một báo cáo tính đúng định nghĩa chưa tự chứng minh thay đổi giảm chờ. Cần dữ liệu vận hành phù hợp và cách so sánh có cùng nghĩa.

Nếu thành phần hồ sơ, cách ghi sự kiện hoặc phiên bản quy tắc thay đổi, phải nêu giới hạn. Không dùng nhãn “đã phê duyệt chỉ số” làm bảo đảm mọi kết luận trên báo cáo đều đúng.

## 11. Các tình huống độc lập về phụ thuộc không thể bỏ

### 11.1. Hoàn tiền

Dữ kiện giả lập riêng: đơn hàng **900.000 đồng**, hai khoản hoàn **300.000** và **200.000 đồng**, yêu cầu thứ hai gửi trùng.

Tổng hoàn duy nhất là **500.000 đồng**, còn **400.000 đồng**. Truyền lặp không tạo khoản thứ ba.

Có thể xác nhận sớm quy tắc không tính trùng và các ví dụ số liệu. Nếu chưa biết cơ chế nhận diện khoản nghiệp vụ với lần truyền, phần triển khai còn phụ thuộc đó. Không chia “cộng tiền trước, chống trùng sau” rồi đưa phần đầu xử lý nghiệp vụ thật như thể đã đúng.

Dữ kiện chưa cho tên khóa kỹ thuật hoặc cách nhận diện trùng. Phải làm rõ, không tự lấy khóa của giao hàng điền vào.

### 11.2. API giao hàng

Dữ kiện giả lập riêng: sự kiện có thể sai thứ tự, gửi trùng hoặc thất lạc; đối soát theo **mã vận đơn + mã sự kiện**.

Có thể làm rõ và ghi nhận riêng nghĩa của cặp mã, nhưng phần xác định trạng thái cần quy tắc và dữ liệu phù hợp. Cặp mã không tự chứng minh chuỗi đầy đủ hoặc cho phép suy trạng thái cuối từ sự kiện nhận cuối.

Nếu phần tiếp nhận hoàn tất nhưng đối soát thiếu và sai thứ tự còn chưa được xử lý, phải phản ánh giới hạn của kết quả. Không gọi toàn bộ tích hợp đã được chấp thuận sử dụng chỉ từ việc nhận API thành công.

Chưa có dữ kiện về thứ tự trạng thái, nguồn xác minh thiếu hoặc thời hạn chờ. Những nội dung đó phải được xác nhận khi cần.

### 11.3. Fit-Gap và nhà cung cấp

Hai bài độc lập:

- Fit-Gap so sánh **hai phương án CRM**.
- Lựa chọn nhà cung cấp dùng **ba hồ sơ riêng**, loại bên **chưa chứng minh đủ điều kiện trước chấm điểm**.

Có thể xác nhận một nhóm nhu cầu CRM trong khi nhóm khác còn được làm rõ, nhưng kết luận lựa chọn phải phản ánh phạm vi đánh giá và Gap còn mở. Không coi phần đã đánh giá là toàn bộ nhu cầu.

Với nhà cung cấp, “chấp thuận từng phần hồ sơ” không cho phép một bên chưa chứng minh đủ điều kiện bắt buộc vào vòng chấm. Nếu được bổ sung, cần hoàn tất xác minh trước khi chấm theo nguyên tắc của bài. Điểm tốt không bù điều kiện.

Không trộn số lượng, bằng chứng hoặc kết quả giữa CRM và nhà cung cấp, cũng không áp quy tắc tiền từ ca phê duyệt sang các bài lựa chọn.

## 12. Theo dõi tình trạng để tránh hiểu nhầm tiến độ

### 12.1. Báo cáo nội dung thay vì chỉ đếm dấu duyệt

Một báo cáo có thể thể hiện:

| Phần | Nội dung đã có căn cứ | Công việc được tiếp tục trong phạm vi | Phần còn mở |
|---|---|---|---|
| Quy tắc | Điều kiện và ngưỡng đã xác nhận theo nguồn | Phân tích/thiết kế phù hợp quyết định thực tế | Nguồn dữ liệu và phân công |
| Dữ liệu | Nghĩa trường đã thống nhất | Thiết kế và kiểm chứng nguồn | Chưa xác minh lịch sử |
| Bản mẫu | Hiểu đúng các tình huống đã kiểm tra | Cập nhật thiết kế trong phạm vi | Chưa có bằng chứng tích hợp |
| Chỉ số | Định nghĩa được thống nhất | Chuẩn bị đối soát | Chưa đủ nguồn cho báo cáo thật |

Đây là mẫu giả lập. Trong dự án, cột “được tiếp tục” phải theo quyết định hoặc quyền đã có, không tự sinh quyền từ tình trạng tài liệu.

Tỷ lệ “80% đã duyệt” có thể che việc 20% còn lại là điều kiện chặn toàn bộ luồng. Nếu dùng tỷ lệ, phải giải thích đơn vị đếm và phụ thuộc quan trọng.

### 12.2. Phân biệt chờ quyết định với chờ bằng chứng

- **Chờ làm rõ:** chưa hiểu nội dung hoặc nguồn.
- **Chờ kiểm chứng:** hiểu nội dung nhưng thiếu bằng chứng khả thi/kết quả.
- **Chờ quyết định:** hồ sơ đủ cho câu hỏi đang trình nhưng cần người có trách nhiệm quyết định.
- **Chờ thực hiện điều kiện:** đã có quyết định có phạm vi, điều kiện cụ thể chưa hoàn tất.
- **Chưa ưu tiên:** nội dung có thể đủ rõ nhưng chưa được chọn thực hiện.

Tên trạng thái trong công cụ có thể khác. Bản chất cần rõ để nhóm biết việc tiếp theo là gì và ai tham gia.

### 12.3. Rút ngắn chờ bằng thông tin tốt

Có thể giảm công việc vòng lại bằng cách:

- Trình đúng người, đúng câu hỏi trong phạm vi quyền.
- Gửi nội dung đủ cụ thể để xem xét.
- Gộp các quyết định có cùng nguồn khi hợp lý.
- Tách phần đã đủ căn cứ khỏi câu hỏi độc lập còn mở.
- Làm rõ sớm phụ thuộc có thể gây thay đổi lớn.
- Giữ nguồn và phiên bản để không hỏi lại cùng nội dung.
- Thực hiện tiếp trong phạm vi quyền đã có khi điều kiện đã đáp ứng.

Không nên rút ngắn chờ bằng cách gán im lặng thành đồng ý, bỏ điều kiện hoặc coi phản hồi tích cực là quyền triển khai.

### 12.4. Xem xét chất lượng cơ chế phê duyệt

Nếu nhiều hạng mục lặp lại cùng câu hỏi, có thể cần làm rõ quyền, tiêu chí hoặc nguồn quy tắc dùng chung. Nếu nhiều quyết định bị hiểu khác nhau, có thể hồ sơ thiếu phạm vi hoặc hành động được cho phép.

Số lượng phê duyệt không tự đo giá trị. Cơ chế có ích khi giúp nhóm hành động đúng với ít suy đoán, đồng thời phản ánh rõ phần chưa đủ căn cứ.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Ghi “đã duyệt” mà không có phiên bản | Không biết nội dung được quyết định | Trỏ đúng mã, phiên bản và bằng chứng |
| Chấp thuận phân tích bị hiểu thành cho vận hành | Làm vượt mục đích quyết định | Ghi mục đích và phạm vi sử dụng |
| Chia phần bằng cách bỏ điều kiện | Hành vi nghiệp vụ sai | Giữ phụ thuộc cốt lõi trong phần dùng được |
| Mọi câu hỏi mở đều khóa mọi việc | Chậm công việc độc lập đã đủ căn cứ | Phân loại câu hỏi cản việc gì |
| Câu hỏi quan trọng bị gọi là chi tiết | Triển khai trên giả định không có căn cứ | Nêu tác động tới kết quả và trách nhiệm |
| Phê duyệt có điều kiện nhưng không theo dõi | Điều kiện bị quên | Ghi hành động, bằng chứng và tình trạng |
| Có trong backlog là coi đã duyệt | Lẫn ý tưởng, ưu tiên và quyền dùng | Theo dõi đúng loại trạng thái |
| Review được coi là cổng duyệt mặc định | Tạo cơ chế không có căn cứ | Dùng đúng mục đích và cơ chế thực tế |
| Done bị hiểu là mọi quyết định đã có | Vượt phạm vi bằng chứng | Biết nghĩa của Done và điều kiện liên quan |
| Sửa nội dung mà giữ dấu duyệt cũ | Không thấy quyết định đã mất phạm vi | Đánh giá chênh lệch và giữ lịch sử |
| Xin lại cùng quyền cho từng thao tác | Tăng chờ không cần thiết | Dùng phạm vi quyền đã có khi còn phù hợp |
| Dùng phần trăm duyệt che phụ thuộc | Báo tiến độ đẹp nhưng không dùng được | Báo nội dung, giới hạn và phần cản |
| Demo tốt bù điều kiện bắt buộc | Chọn phương án chưa đủ điều kiện | Sàng lọc trước so sánh điểm |

## 14. Bài tập tự thực hành

Tất cả tình huống dưới đây là giả lập. Không tự đặt thẩm quyền, SLA, danh mục chứng từ hoặc lịch hiệu lực.

### Bài 1. Viết lại phạm vi phê duyệt

Một ghi nhận viết:

> Đồng ý 80% yêu cầu phê duyệt chi phí. Nhóm cứ làm trước, các phần còn thiếu bổ sung sau.

Dữ kiện nguồn:

- Kiểm tra tiền nguyên dương đầu tiên.
- Tiền hợp lệ nhưng thiếu chứng từ phải trả bổ sung trước chọn cấp.
- Phiếu hợp lệ, đủ chứng từ dưới 20 triệu tới trưởng bộ phận; từ 20 triệu tới giám đốc.
- Chưa xác minh nguồn chứng từ và cơ chế tạo phân công.

Hãy nêu vấn đề của ghi nhận, rồi viết một mẫu nội dung có phạm vi rõ để trình người có thẩm quyền xác nhận. Mẫu phải chỉ ra phiên bản giả lập, mục đích, điều kiện, phần còn mở và giới hạn; không tự coi quyết định đã tồn tại.

### Bài 2. Chọn phần có thể tiếp tục

Có ba khoảng trống:

1. Màu biểu đồ chưa chốt, nghĩa dữ liệu và tiêu chí đã rõ trong phạm vi đang xét.
2. Chưa biết nguồn xác nhận đủ chứng từ.
3. Chưa biết hệ thống có giữ cấp giao đầu tiên hay chỉ cấp cuối.

Với mỗi khoảng trống, nêu phần việc có thể không bị cản và phần nào chưa đủ căn cứ. Giải thích vì sao không nên coi cả ba cùng mức tác động.

### Bài 3. Đánh giá cách chia

Nhóm dự định đưa chọn cấp chỉ theo tiền vào dùng đợt đầu, rồi đợt sau thêm kiểm tra tiền nguyên dương và chứng từ.

Hãy phân tích với quy tắc nguồn ở Bài 1. Nêu khác biệt giữa chia công việc nội bộ, dùng bản mẫu và đưa một phần vào xử lý nghiệp vụ thật. Đề xuất một phạm vi lát có điều kiện đầy đủ hơn, đồng thời nêu thông tin còn cần xác nhận.

### Bài 4. Thay đổi sau chấp thuận

B-R1 ghi giám đốc “từ 20 triệu”. Một người sửa thành “trên 20 triệu” và giữ nhãn Approved vì chỉ đổi một từ.

Yêu cầu:

- Nêu tình huống bị ảnh hưởng.
- Nêu tài sản cần đối chiếu theo phụ thuộc.
- Giải thích vì sao không nên dựa vào số từ sửa để quyết định phạm vi xem xét.
- Nêu cách giữ lịch sử và trạng thái trong lúc làm rõ.

### Bài 5. Chấp thuận định nghĩa chỉ số

Một nhóm thống nhất đo sai cấp lần đầu và thời gian chờ theo bài. Dữ liệu giả lập:

- Có 5 phiếu tiền nguyên dương, đủ chứng từ đã xác nhận và cấp giao đầu thực tế đã xác minh.
- Một trong 5 phiếu sai lần đầu rồi được chuyển đúng.
- Một phiếu khác thiếu chứng từ nhưng đã chọn cấp.
- Trong nhóm 5 phiếu: 3 phiếu có chờ hoàn tất 3, 6 và 9 phút; một phiếu xác nhận chưa bắt đầu, tuổi chờ 20 phút tại mốc chốt; một phiếu chưa xác minh tình trạng bắt đầu.

Hãy tính kết quả và viết ghi chú giới hạn. Nêu vì sao thống nhất định nghĩa chưa tự chứng minh nguồn dữ liệu vận hành có đủ hoặc giá trị đã cải thiện.

### Bài 6. Các ca độc lập

**Hoàn tiền:** đơn 900.000 đồng, hai khoản hoàn 300.000 và 200.000 đồng, yêu cầu thứ hai gửi trùng. Nhóm muốn đưa phần cộng tiền vào dùng trước, xử lý trùng sau.

**Giao hàng:** có sự kiện sai thứ tự, trùng hoặc thiếu; đối soát theo mã vận đơn + mã sự kiện. Nhóm mới hoàn thành tiếp nhận API nhưng ghi cả tích hợp “đã duyệt”.

**Lựa chọn:** Fit-Gap có hai CRM; nhà cung cấp có ba hồ sơ độc lập. Một hồ sơ chưa chứng minh đủ điều kiện nhưng được cho chấm điểm “tạm thời”.

Nêu vấn đề về phạm vi, quy tắc phải giữ và việc còn cần làm rõ cho từng ca. Không dùng dữ kiện của ca này để điền cho ca kia.

## 15. Gợi ý tự đối chiếu

### Bài 1

“80%” không xác định nội dung, phiên bản, mục đích hoặc phụ thuộc. “Cứ làm trước” có thể bị hiểu là được triển khai hoặc vận hành mọi phần. Chưa biết 20% còn lại có phải điều kiện cốt lõi không.

Mẫu để trình xác nhận có thể là:

> Đề nghị xác nhận A-R1 và B-R1 về thứ tự kiểm tra và quy tắc ngưỡng làm căn cứ thiết kế trong phạm vi từ tiếp nhận đến chọn cấp. B-R1 chỉ áp dụng khi tiền nguyên dương và chứng từ đã xác nhận đầy đủ. Nguồn chứng từ và tạo phân công thực tế còn mở; mẫu này chưa là bằng chứng cho phép dùng một luồng chưa đủ điều kiện vào vận hành. Nội dung quyết định và người xác nhận cần được ghi theo cơ chế thực tế.

Có thể viết khác nhưng phải giữ rõ đây là mẫu trình, không bịa ra quyết định đã có.

### Bài 2

1. Màu biểu đồ có thể không cản phần quy tắc và dữ liệu nếu đã xác minh không làm đổi nghĩa; thiết kế trình bày vẫn cần hoàn thiện theo phạm vi.
2. Nguồn chứng từ ảnh hưởng điều kiện chọn cấp. Có thể làm rõ quy tắc theo nguồn, nhưng chưa đủ căn cứ triển khai đầy đủ việc xác nhận.
3. Lịch sử cấp đầu ảnh hưởng khả năng tính sai cấp lần đầu. Có thể thống nhất định nghĩa, nhưng chưa công bố báo cáo thật nếu chưa đủ bằng chứng.

Không mặc định mọi chi tiết trình bày đều vô hại hoặc mọi câu hỏi dữ liệu đều chặn toàn bộ sản phẩm. Cần kết luận theo quan hệ thực tế.

### Bài 3

Đưa phân cấp chỉ theo tiền vào xử lý phiếu thật sẽ vi phạm các điều kiện được cho. Không thể dùng nhãn từng phần để hợp thức hóa việc đó.

Chia công việc nội bộ chỉ mô tả cách làm. Bản mẫu có thể mô phỏng một phần để học, với giới hạn. Phạm vi dùng nghiệp vụ cần có hành vi đúng và điều kiện thực tế phù hợp.

Lát có ý nghĩa hơn bao gồm kiểm tra tiền trước, kiểm tra chứng từ, nhánh trả bổ sung và chọn đúng ngưỡng cho phiếu đủ điều kiện. Còn cần nguồn chứng từ, phản hồi đầu vào, ranh giới hệ thống và bằng chứng phân công nếu muốn bao phủ phần thực tế tương ứng.

### Bài 4

Đúng 20.000.000 đồng đủ chứng từ bị đổi từ giám đốc sang không được dòng “trên” bao phủ. Một từ làm đổi kết quả nên có tác động nghiệp vụ.

Cần lần theo quy trình, bảng quyết định, dữ liệu/biểu thức, giao diện, kiểm thử ranh giới và báo cáo dùng cấp đúng. Phạm vi phụ thuộc cụ thể quyết định tài sản cần xem lại, không phải mọi tệp bất kỳ.

Giữ B-R1 và bằng chứng cũ; nội dung sửa cần được nhận diện là phiên bản/đề xuất mới hoặc sai lệch cần xử lý theo nguồn. Không giữ dấu chấp thuận như thể bao quát thay đổi chưa được xem xét. Nếu chỉ là sửa sai không được cho phép, khôi phục theo căn cứ và cập nhật đúng phạm vi bằng chứng.

### Bài 5

- Sai cấp lần đầu: **1/5 × 100% = 20%**.
- Việc chuyển đúng sau đó không xóa lỗi đầu.
- Phiếu thiếu chứng từ đã chọn cấp báo riêng là vi phạm điều kiện định tuyến.
- Trung bình chờ hoàn tất: **(3 + 6 + 9)/3 = 6 phút**.
- Báo riêng một phiếu đang mở tuổi chờ 20 phút và một phiếu chưa xác định.
- Không gán 0 hoặc tự coi hồ sơ chưa xác minh là đang mở.

Trung bình 6 phút chỉ mô tả 3 hồ sơ hoàn tất khoảng chờ. Không có SLA, mục tiêu hoặc kết quả phê duyệt cuối để kết luận các nội dung đó.

Dữ liệu bài tập được cho đủ ở một số nhóm. Điều này không chứng minh hệ thống thật giữ đủ sự kiện; thống nhất định nghĩa cũng chưa chứng minh kết quả tốt hơn sau thay đổi.

### Bài 6

**Hoàn tiền:** tổng duy nhất phải 500.000 đồng, còn 400.000 đồng. Nếu cộng lần nhận lặp, phần đưa vào dùng chưa giữ tính đúng nghiệp vụ. Cần làm rõ nhận diện trùng; chưa có khóa kỹ thuật cụ thể trong dữ kiện.

**Giao hàng:** hoàn thành tiếp nhận không bao quát đối soát, xử lý sai thứ tự/trùng/thiếu và kết quả trạng thái. Cần ghi đúng phạm vi hoàn thành, giữ cặp mã vận đơn + mã sự kiện và làm rõ nguồn/quy tắc còn thiếu; không tự đặt thứ tự hay thời hạn.

**Lựa chọn:** giữ hai CRM và ba hồ sơ nhà cung cấp riêng. Bên chưa chứng minh đủ điều kiện phải loại trước chấm; nhãn tạm thời không thay nguyên tắc. Nếu được bổ sung thì hoàn tất xác minh trước khi vào vòng chấm.

## 16. Bảng kiểm phê duyệt từng phần

- Đơn vị được xem xét có mục đích và kết quả rõ.
- Nội dung, phiên bản và phạm vi có thể tìm lại.
- Người/vai trò quyết định đúng phạm vi trách nhiệm thực tế.
- Mục đích của quyết định không bị hiểu rộng hơn.
- Phần phụ thuộc và điều kiện tiên quyết được giữ nguyên.
- Câu hỏi còn mở được gắn với công việc chịu ảnh hưởng.
- Điều kiện có bằng chứng theo dõi, không chỉ là ghi chú.
- Bản mẫu, ý kiến review và kết quả hoàn thành được phân biệt.
- Công việc tiếp tục trong phạm vi quyền và điều kiện đã có.
- Thay đổi sau chấp thuận có đánh giá tác động và lịch sử.
- Phần không đổi không bị yêu cầu xem lại một cách máy móc.
- Phần dùng nghiệp vụ không thiếu kiểm soát chỉ vì được chia nhỏ.
- Báo cáo tiến độ thể hiện nội dung và giới hạn, không chỉ tỷ lệ.
- Nghiệm thu hành vi khác với đánh giá giá trị sau thay đổi.

Phê duyệt từng phần có ích khi làm rõ phần đã đủ căn cứ và giữ những điều chưa biết ở đúng vị trí. Nhóm có thể tiến lên, học tiếp và điều chỉnh mà vẫn giải thích được mình đang làm theo nội dung nào, trong phạm vi quyền nào và dựa trên bằng chứng nào.

## Tài liệu tham khảo

- [IIBA — The Business Analysis Standard, Approve Requirements and Designs](https://www.iiba.org/globalassets/business-analysis-resources/the-business-analysis-standard/files/the-business-analysis-standard.pdf#page=41): cơ sở về chấp thuận nội dung để tiếp tục các hoạt động phù hợp.
- [Scrum Guide — Product Backlog, Sprint Review, Increment và Definition of Done](https://scrumguides.org/scrum-guide.html): tham chiếu khi bối cảnh thực tế sử dụng Scrum.

Các mẫu quyết định, gói nội dung và tình huống trong bài là giả lập. Trước khi dùng trong công việc, cần điền bằng nguồn, trách nhiệm và cơ chế quản trị của bối cảnh thực tế.
