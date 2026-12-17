# Đóng lớp sau khi hoàn tất điểm và nghĩa vụ đối soát

> **Trọng tâm bài học:** Xác lập điều kiện đóng một lớp học phần bằng danh sách đăng ký, kết quả chính thức và bằng chứng đối soát có phiên bản. **Nguyên tắc cốt lõi:** Chỉ đóng theo chính sách của cơ sở đào tạo áp dụng cho đúng khóa và kỳ học; hết lịch giảng dạy, có điểm số hoặc thu đủ tiền riêng lẻ đều không thay thế quyết định đóng có thẩm quyền.

## Mục tiêu học tập

- Phân biệt đóng lớp, khóa bảng điểm, kết thúc kỳ học và khóa sổ tài chính.
- Lập bộ điều kiện đóng lớp theo chương trình áp dụng cho từng khóa và chính sách của cơ sở đào tạo.
- Đối soát xuyên suốt từ lần đăng ký đến lần thi, điểm chính thức, tín chỉ và khoản phải thu.
- Phân loại hồ sơ chưa hoàn tất, chênh lệch cần chặn và công việc có thể tiếp tục sau khi đóng.
- Mô tả mở lại hoặc điều chỉnh sau đóng mà không làm mất dấu lịch sử.

## 1. Đích đến của nghiệp vụ đóng lớp học phần

Đóng một lớp học phần là xác nhận rằng cơ sở đào tạo đã hoàn tất các công việc thuộc phạm vi lớp, có kết quả học tập đủ căn cứ, đã xử lý chênh lệch cần xử lý và có thể bàn giao hồ sơ cho các nghiệp vụ tiếp theo. Việc hết buổi học cuối hoặc hết kỳ học chưa đủ để đưa ra xác nhận này.

Đối tượng được đóng trong bài là **lớp học phần**, tức một lần tổ chức giảng dạy học phần trong một kỳ học cụ thể. Đóng lớp cần tạo được một bộ bằng chứng trả lời bốn câu hỏi:

1. Ai thực sự thuộc danh sách học của lớp và mỗi người đang có lần đăng ký nào?
2. Kết quả nào được công nhận cho từng lần đăng ký, dựa trên lần thi và quyết định nào?
3. Điểm, danh sách, khoản phải thu và các nghĩa vụ vận hành đã được đối soát ra sao?
4. Ai có thẩm quyền xác nhận đóng, theo phiên bản chính sách nào, tại thời điểm nào?

Người phân tích nghiệp vụ cần xác định điều kiện đóng, các trường hợp phải chặn, trách nhiệm bàn giao và đường xử lý sau khi đóng. Bài này tập trung vào miền quản lý đào tạo, không lặp lại phương pháp BA cơ bản.

## 2. Phân biệt đúng đối tượng trước khi thiết kế điều kiện đóng

| Đối tượng | Ý nghĩa trong nghiệp vụ | Hệ quả khi đóng lớp |
|---|---|---|
| Học phần | Đơn vị kiến thức trong danh mục và chương trình, có mã, số tín chỉ và phiên bản nội dung | Đóng một lớp không ngừng sử dụng học phần trong các kỳ sau |
| Lớp học phần | Một đợt tổ chức học phần, gắn kỳ học, giảng viên, lịch, địa điểm và danh sách học | Đây là đối tượng mang trạng thái đóng |
| Kỳ học | Khoảng tổ chức đào tạo chứa nhiều lớp học phần | Một lớp đóng không kéo theo tất cả lớp khác hoặc cả kỳ học đóng |
| Lần đăng ký | Một hồ sơ sinh viên đăng ký một lớp, có lịch sử xác nhận, rút, hủy hoặc chuyển lớp | Là đầu mối nối danh sách học, kết quả và nghĩa vụ học phí |
| Lần thi | Một lần dự thi hoặc được bố trí đánh giá, có trạng thái và kết quả riêng | Nhiều lần thi có thể cùng thuộc một lần đăng ký nếu chính sách cho phép |
| Kết quả học phần | Kết luận chính thức cho lần đăng ký, được suy ra từ thành phần đánh giá và quyết định hợp lệ | Không suy trực tiếp từ một điểm thi rời rạc |
| Quyết định công nhận tín chỉ | Chấp nhận một kết quả hoặc học phần tương đương theo hồ sơ được duyệt | Không được dựng thành một lần học hoặc điểm thi giả của lớp |
| Hồ sơ công nợ | Khoản phải thu, điều chỉnh, thu tiền, hoàn tiền và số còn phải thu | Có vòng đời riêng, không đồng nhất với trạng thái học vụ |

Ví dụ, sinh viên không đạt học phần ở kỳ này rồi học lại ở kỳ sau phải có **lần đăng ký mới** vào một lớp học phần khác. Nếu được thi bổ sung trong chính lần đăng ký cũ, hệ thống tạo hoặc sử dụng **lần thi** tương ứng theo quy định, không tự tạo một lần đăng ký học lại.

Khóa bảng điểm chỉ giới hạn việc sửa điểm qua luồng thông thường. Lớp có bảng điểm đã khóa vẫn có thể chưa đủ điều kiện đóng vì còn hồ sơ phúc khảo, một lần thi hoãn chưa có kết quả hoặc chênh lệch danh sách. Ngược lại, khoản phải thu được quản lý tiếp sau khi lớp đóng không có nghĩa bảng điểm được phép sửa tự do.

## 3. Gắn mọi điều kiện với cơ sở đào tạo và phiên bản chính sách

Không có một bộ điều kiện đóng lớp mặc định dùng cho mọi trường. Các quy định về thang điểm, thi hoãn, thi lại, phúc khảo, nợ học phí, thời hạn lưu trữ và thẩm quyền điều chỉnh phải được xác nhận tại cơ sở đào tạo cụ thể.

Một hồ sơ đóng cần xác định ít nhất:

| Nhóm thông tin | Nội dung cần truy vết |
|---|---|
| Phạm vi tổ chức | Cơ sở đào tạo, đơn vị quản lý, cơ sở học, loại hình và trình độ đào tạo |
| Phạm vi thời gian | Kỳ học, khoảng áp dụng, múi giờ và cách tính thời hạn |
| Chương trình | Chương trình, phiên bản áp dụng cho từng khóa và các quyết định chuyển đổi đã được duyệt |
| Học vụ | Phiên bản quy chế đánh giá, phúc khảo, thi hoãn, thi lại, học lại và công nhận tín chỉ |
| Tài chính | Phiên bản biểu phí, miễn giảm, hoàn phí, cách xác định và bàn giao công nợ |
| Đóng lớp | Bộ tiêu chí đóng, người phê duyệt, điều kiện mở lại và cách lưu bằng chứng |

### 3.1. Phân biệt quy tắc lúc đăng ký và quy tắc lúc đóng

Khi đối soát cuối lớp, cần kiểm chứng những quyết định đã hình thành danh sách học theo **quy tắc có hiệu lực tại thời điểm ra quyết định**, không lấy chính sách mới nhất rồi tự loại sinh viên hồi tố.

Ví dụ, một sinh viên khóa K25 đăng ký theo chương trình K25-v2, trong khi sinh viên K26 học cùng lớp theo K26-v1. Điều kiện tiên quyết, cách quy đổi hoặc vị trí của học phần trong chương trình có thể khác nhau. Nếu trường đổi chương trình giữa kỳ, hồ sơ phải cho biết ai được chuyển sang bản mới và quyết định nào cho phép.

Khi phát hiện đăng ký từng được xác nhận dù thiếu tiên quyết, hệ thống tạo sai lệch để đơn vị có thẩm quyền xử lý. Không tự hủy kết quả đã học hoặc tự sửa thành “không đạt” chỉ để làm sạch báo cáo đóng lớp.

### 3.2. Chính sách minh họa sử dụng trong bài

Các ví dụ sau thuộc **Học viện Minh An giả định**, không phải quy định của một cơ sở thật hay quy định pháp luật:

| Mã minh họa | Phạm vi và quy tắc được dùng |
|---|---|
| HV-2027.1 | Áp dụng cho lớp hệ đại học trong HK1-2027. Mỗi lần đăng ký đang hiệu lực phải có kết quả cuối cùng được duyệt trước khi đóng |
| PK-2027.1 | Hạn nhận phúc khảo điểm công bố lần đầu là hết ngày lịch thứ năm, bắt đầu đếm từ ngày kế tiếp ngày công bố, theo UTC+07:00. Kết luận phúc khảo đã duyệt là kết luận cuối của quy trình này |
| TH-2027.1 | Thi hoãn được duyệt vẫn thuộc lần đăng ký cũ; khi chưa có kết quả cuối thì chặn đóng lớp. Điểm công bố lần đầu của kỳ thi hoãn cũng có thời hạn phúc khảo như trên |
| TC-2027.1 | Được đóng khi khoản phải thu của lớp đã khớp và công nợ hợp lệ đã bàn giao cho tài chính; không yêu cầu tất cả sinh viên trả hết tiền |
| DL-2027.1 | Cần xác nhận của đơn vị đào tạo có thẩm quyền; sửa kết quả chính thức sau đóng phải qua hồ sơ điều chỉnh có phê duyệt |
| CT-CNTT-K25-v2, CT-CNTT-K26-v1 | Là hai chương trình áp dụng cho hai khóa đang có sinh viên học chung lớp; việc kiểm tra điều kiện và ghi nhận tín chỉ phải theo đúng bản của từng người |

Nếu cơ sở thực tế cho phép đóng trong khi còn một số hồ sơ thi hoãn, phải định nghĩa rõ một trạng thái hoặc ngoại lệ có phê duyệt, chủ hồ sơ, thời hạn và tác động. Không đặt tên “đã hoàn tất điểm” cho một lớp vẫn chưa có kết luận của sinh viên mà không thể hiện phần chưa hoàn tất.

## 4. Bộ điều kiện đóng lớp theo từng miền đối soát

### 4.1. Chốt danh sách học có căn cứ

Nguồn đối soát là lịch sử các lần đăng ký, không chỉ là danh sách đang hiển thị ở màn hình lớp.

Cần kiểm tra:

- Mỗi dòng kết quả thuộc đúng sinh viên, lớp học phần và lần đăng ký.
- Không có hai lần đăng ký đang hiệu lực cho cùng sinh viên trong cùng lớp.
- Hồ sơ rút, hủy và chuyển lớp có thời điểm, lý do và quyết định rõ ràng.
- Sinh viên trong danh sách chờ chưa được xác nhận vào lớp không bị đưa vào mẫu số phải có điểm hoặc bị tính học phí như người đã học.
- Sinh viên đã lên lớp từ danh sách chờ có sự kiện xác nhận và được đưa vào danh sách học, đánh giá và học phí tương ứng.
- Chuyển lớp có cả căn cứ kết thúc ở lớp nguồn và bắt đầu ở lớp đích; không để hai nơi cùng ghi kết quả chính thức cho cùng lần học.
- Các ngoại lệ tiên quyết, trùng lịch và vượt sức chứa đã được xử lý hoặc có quyết định chấp nhận hợp lệ.

**Tranh suất cuối** cần được đối soát qua quyết định xác nhận chỗ học. Nếu hai người cùng nhận thông báo thành công cho một suất, không thể giải quyết cuối kỳ bằng cách xóa một người đã học khỏi danh sách. Phải xem lại giao dịch xác nhận, thực tế tham gia học và quyết định xử lý của đơn vị đào tạo.

**Trùng lịch** cũng không được đánh giá chỉ bằng lịch cuối kỳ. Cần biết lịch có hiệu lực khi đăng ký, lịch đã đổi, lịch học bù và ngoại lệ được duyệt. Một lớp đổi lịch sau đăng ký có thể tạo xung đột cần xử lý khác với việc sinh viên cố đăng ký hai lớp vốn đã trùng.

Kết quả đối soát danh sách phải chỉ ra tập nào cần có kết quả cuối, tập nào được loại có căn cứ, và tập nào đang chờ quyết định. Không sửa trạng thái sinh viên chỉ để tổng số khớp.

### 4.2. Hoàn tất kết quả đánh giá

Một ô điểm có số chưa chắc là kết quả cuối. Cần xác định:

1. Các thành phần đánh giá bắt buộc đã có hoặc có mã thay thế hợp lệ theo quy chế.
2. Trọng số, cách làm tròn, thang điểm và điều kiện điểm thành phần được áp dụng đúng bản quy định.
3. Vắng thi, miễn thi, hoãn thi, vi phạm quy chế và chưa đủ điều kiện thi có trạng thái riêng, không tự quy thành điểm 0.
4. Các lần thi đã được liên kết đúng; không chọn lần có điểm cao nhất nếu quy định không cho phép.
5. Kết quả cuối đã được người có thẩm quyền duyệt và công bố.
6. Không còn quy trình phúc khảo hoặc điều chỉnh kết quả đang mở mà chính sách yêu cầu hoàn tất trước khi đóng.
7. Thời hạn tiếp nhận hồ sơ còn hiệu lực đã hết hoặc cơ sở có cơ chế ngoại lệ được phê duyệt.

Tập kết quả cần đủ cả **đạt và không đạt**. Đóng lớp không đòi hỏi tất cả sinh viên đạt. Điều kiện cần là mỗi trường hợp được kết luận đúng và có căn cứ.

Hệ thống phải phân biệt “chưa nhập”, “đang chờ duyệt”, “đã duyệt”, “đã công bố” và “đã điều chỉnh”. Nếu giao diện chỉ dùng một cờ “đã có điểm”, người vận hành có thể đóng lớp khi điểm vẫn còn là bản nháp.

### 4.3. Đối soát tín chỉ và chương trình áp dụng

Sau khi chốt kết quả, kiểm tra việc chuyển kết quả vào hồ sơ học tập:

- Học phần có vị trí hoặc quy tắc thay thế hợp lệ trong chương trình áp dụng cho sinh viên.
- Số tín chỉ được ghi nhận lấy từ phiên bản học phần và quy tắc chương trình thích hợp.
- Một kết quả không được cộng hai lần do đồng thời xử lý học lại và công nhận tương đương.
- Kết quả học lại không xóa lịch sử lần không đạt; cách chọn kết quả để xét tích lũy theo chính sách đã gắn.
- Quyết định công nhận tín chỉ từ nguồn khác được lưu thành căn cứ riêng. Nếu quyết định đó dẫn đến rút sinh viên khỏi lớp đang học, cần hoàn tất cả học vụ lẫn điều chỉnh học phí tương ứng.
- Kết quả đủ điều kiện ghi nhận nhưng chưa chuyển được sang hồ sơ học tập phải có trạng thái bàn giao rõ ràng.

Điều kiện tiên quyết được kiểm chứng để giải thích tính hợp lệ của lần đăng ký. Điều kiện tích lũy dùng để xác định kết quả được tính vào chương trình. Hai phép kiểm tra này không được gộp thành một cờ.

Đóng lớp chỉ cung cấp đầu vào cho xét học vụ và xét tốt nghiệp. Nó không tự xác nhận sinh viên đã đủ toàn bộ điều kiện tốt nghiệp.

### 4.4. Đối soát học phí và nghĩa vụ tài chính

Cần tách ba câu hỏi:

| Câu hỏi | Nội dung được xác nhận |
|---|---|
| Tính phí có đúng không? | Đúng đối tượng, số tín chỉ hoặc đơn vị tính, biểu phí, miễn giảm, rút/hủy, học lại và quyết định điều chỉnh |
| Sổ theo dõi có khớp không? | Mỗi khoản có nguồn phát sinh, không trùng, không bỏ sót, tổng tiền khớp giữa hệ đào tạo và hệ tài chính |
| Sinh viên đã trả hết chưa? | Tiền thu và các khoản bù trừ đã xác nhận đủ để thanh toán khoản phải thu hay vẫn còn công nợ |

Chính sách TC-2027.1 chỉ yêu cầu hai câu hỏi đầu được giải quyết và công nợ còn lại có người chịu trách nhiệm quản lý. Cơ sở khác có thể quy định chặt hơn. Không mặc định nợ học phí cho phép hoặc cấm đóng lớp ở mọi nơi.

Một phép đối soát đơn giản cho khoản học phí, khi không có khoản khác:

```text
Phải thu thuần của lớp
  = Tổng khoản tính phí
  - Tổng khoản giảm hoặc đảo phí đã được duyệt

Công nợ còn lại
  = Phải thu thuần
  - Tổng tiền thanh toán được phân bổ ròng đã xác nhận
```

Phân bổ ròng phải xử lý cả hoàn trả, giao dịch bị đảo và bù trừ nếu có. Đây là phép đối chiếu khoản phải thu học phí, không phải quy tắc ghi nhận doanh thu kế toán.

Học phí có thể được thu theo gói kỳ học thay vì từng lớp. Khi đó, cần quy tắc phân bổ hoặc một xác nhận đối soát theo phạm vi gói; không bịa ra khoản thu theo lớp chỉ để áp công thức trên.

Bằng chứng tài chính nên lưu tổng kiểm soát, chênh lệch, quyết định điều chỉnh và mã xác nhận. Không sao chép toàn bộ thông tin ngân hàng hoặc dữ liệu thanh toán nhạy cảm vào biên bản đóng lớp.

### 4.5. Nghĩa vụ vận hành và hồ sơ

Ngoài điểm và học phí, cơ sở có thể yêu cầu xác nhận:

- Hoàn tất giờ giảng, giờ bù và các thay đổi lịch được duyệt.
- Đã xử lý danh sách thi, biên bản, hồ sơ vắng thi hoặc vi phạm.
- Hồ sơ điểm, đề nghị điều chỉnh và quyết định liên quan đã được nộp vào nơi lưu trữ có kiểm soát.
- Khối lượng giảng dạy hoặc nghĩa vụ phục vụ kỳ thi đã đối soát theo phạm vi được quy định.
- Các yêu cầu hỗ trợ ảnh hưởng trực tiếp đến kết quả hoặc nghĩa vụ của lớp đã có kết luận.
- Dữ liệu cần cho hồ sơ học tập và tài chính đã được bàn giao theo mức xác nhận mà chính sách đóng yêu cầu.

Không biến mọi công việc còn tồn tại thành điều kiện chặn. Một khảo sát nội bộ chưa trả lời chỉ chặn đóng nếu chính sách cơ sở thực sự quy định. Mỗi tiêu chí phải có chủ thể chịu trách nhiệm, căn cứ áp dụng và bằng chứng đạt.

## 5. Phân loại tồn đọng để không “đóng cho xong”

| Tồn đọng | Xử lý theo chính sách Minh An minh họa | Lý do |
|---|---|---|
| Một lần đăng ký đang hiệu lực chưa có kết quả cuối | Chặn | Chưa hoàn tất nghĩa vụ đánh giá |
| Thi hoãn đã duyệt nhưng chưa thi | Chặn | Phê duyệt hoãn chưa phải kết luận học phần |
| Phúc khảo còn mở | Chặn | Kết quả chính thức có thể thay đổi |
| Chưa hết thời hạn phúc khảo cần theo dõi | Chặn | Chưa hết cửa tiếp nhận theo chính sách |
| Có người đã học nhưng không có lần đăng ký được xử lý hợp lệ | Chặn | Chưa xác lập quyền học và căn cứ kết quả |
| Khoản phải thu bị ghi trùng | Chặn | Chênh lệch chưa được xử lý |
| Một sinh viên còn nợ nhưng khoản phải thu đúng và đã bàn giao | Không tự chặn | TC-2027.1 cho phép tài chính tiếp tục thu nợ |
| Có sinh viên không đạt, chưa đăng ký học lại | Không chặn | Lần đăng ký hiện tại đã có kết luận |
| Sinh viên vẫn trong danh sách chờ, chưa được nhận vào lớp | Không đưa vào tập bắt buộc có điểm | Không phát sinh quyền học chỉ từ trạng thái chờ |
| Thông báo đóng lớp chưa đến báo cáo thống kê phụ trợ | Theo cơ chế bàn giao đã xác định | Tách hoàn tất nghiệp vụ khỏi trạng thái đồng bộ phụ trợ |

Trường hợp ngoại lệ chỉ được coi là đã giải quyết khi có quyết định hợp lệ, không phải khi người vận hành nhập ghi chú “sẽ xử lý sau”. Quyết định phải xác định phần được miễn hoặc chuyển giao, người tiếp nhận, hạn xử lý và hệ quả với sinh viên.

Theo chính sách minh họa, không có ngoại lệ bỏ qua điểm cuối. Một trường hợp được cấp thẩm quyền cho phép khác chính sách phải có căn cứ bổ sung và được ghi nhận là áp dụng ngoại lệ, không lặng lẽ đổi ý nghĩa tiêu chí.

## 6. Luồng đóng lớp và phân công trách nhiệm

### 6.1. Luồng chính

```mermaid
flowchart TD
    A["Lớp kết thúc giảng dạy"] --> B["Đối soát danh sách và hồ sơ đăng ký"]
    B --> C["Hoàn tất điểm, lần thi và phúc khảo"]
    C --> D["Đối soát học phí và nghĩa vụ vận hành"]
    D --> E["Chụp bộ bằng chứng và đánh giá điều kiện đóng"]
    E --> F{"Còn điều kiện chặn?"}
    F -->|Có| G["Giao xử lý theo từng chênh lệch"]
    G --> E
    F -->|Không| H["Trình đơn vị có thẩm quyền"]
    H --> I{"Dữ liệu liên quan còn đúng phiên bản?"}
    I -->|Không| E
    I -->|Có| J["Xác nhận đóng và lưu biên bản"]
    J --> K["Bàn giao kết quả và theo dõi đồng bộ"]
```

“Đủ điều kiện” là kết quả kiểm tra, chưa phải quyết định đóng. Nếu người có thẩm quyền từ chối do hồ sơ không đủ căn cứ, lớp vẫn chưa đóng dù các tổng số đang khớp.

### 6.2. Vai trò và xác nhận

| Vai trò | Phạm vi chịu trách nhiệm |
|---|---|
| Giảng viên hoặc đầu mối đánh giá | Nộp điểm, giải trình thiếu điểm, xác nhận công việc đánh giá trong phạm vi được giao |
| Đơn vị khảo thí | Xác nhận lần thi, hồ sơ hoãn/vắng/vi phạm, phúc khảo theo phân quyền |
| Đơn vị đào tạo | Chốt danh sách, tính hợp lệ học vụ, chương trình áp dụng và hồ sơ kết quả |
| Tài chính | Xác nhận tính phí, điều chỉnh, chênh lệch và tiếp nhận công nợ |
| Đơn vị lưu trữ hoặc quản trị hồ sơ | Xác nhận nhận đủ hồ sơ theo danh mục của cơ sở |
| Người được ủy quyền đóng lớp | Phê duyệt bộ bằng chứng và quyết định đóng |
| Hệ thống | Kiểm tra dữ liệu, lưu lịch sử, kiểm soát thay đổi và theo dõi bàn giao |

Một người có thể giữ nhiều vai trò tại cơ sở nhỏ, nhưng thẩm quyền vẫn phải được định nghĩa. Không mặc định giảng viên nhập điểm có quyền tự phê duyệt mọi điều chỉnh hoặc tự xác nhận tài chính.

### 6.3. Các trạng thái nên tách

- **Đang tổ chức:** lớp đang diễn ra hoặc còn hoạt động giảng dạy.
- **Chờ hoàn tất:** đã kết thúc giảng dạy nhưng còn điểm, hồ sơ hoặc chênh lệch.
- **Chờ duyệt đóng:** có bộ bằng chứng đạt, đang chờ quyết định.
- **Đã đóng:** quyết định đóng đã được ghi nhận.
- **Đang điều chỉnh sau đóng:** có hồ sơ thay đổi được chấp thuận xử lý, chưa đồng nghĩa mọi quyền sửa đều được mở.

Đây là mô hình minh họa, không bắt buộc tên trạng thái phần mềm. Cờ “đủ điều kiện đóng”, trạng thái bàn giao dữ liệu và trạng thái công nợ nên được tách khỏi trạng thái lớp để tránh một trường duy nhất mang quá nhiều ý nghĩa.

## 7. Bộ bằng chứng đóng lớp và kiểm soát thay đổi đồng thời

Một hồ sơ đóng tối thiểu có thể gồm:

```text
closure_id
institution_id, campus_id
section_id, course_version_id, term_id
policy_refs
curriculum_refs_by_cohort

roster_version, gradebook_version
assessment_case_version
fee_assessment_version, finance_reconciliation_ref

roster_counts
final_result_counts
unresolved_blocker_count
reconciliation_totals
evidence_refs

requested_by, requested_at
approved_by, approved_at
closed_at, decision_ref
handover_status
```

Các trường là gợi ý nghiệp vụ, không phải hợp đồng API có sẵn. Tham chiếu chính sách cần đủ để mở lại được nội dung đã áp dụng, không chỉ lưu nhãn “mới nhất”.

### 7.1. Vì sao cần phiên bản bằng chứng?

Có thể xảy ra chuỗi sau:

1. Đơn vị đào tạo kiểm tra bảng điểm phiên bản 8 và thấy đủ.
2. Một kết quả phúc khảo được duyệt, tạo bảng điểm phiên bản 9.
3. Người phê duyệt vẫn nhìn màn hình cũ và bấm đóng theo phiên bản 8.

Hệ thống cần phát hiện bằng chứng liên quan đã thay đổi, yêu cầu đánh giá lại và trình duyệt lại phần bị ảnh hưởng. Chỉ lưu thời điểm kiểm tra mà không lưu phiên bản dữ liệu sẽ khó chứng minh người duyệt đã duyệt kết quả nào.

Việc khóa sửa cần giới hạn đúng phạm vi. Trong lúc chốt, thay đổi danh sách, điểm cuối hoặc khoản tính phí có thể làm mất hiệu lực bộ bằng chứng. Một khoản tiền được sinh viên trả sau đó không nhất thiết làm mất hiệu lực quyết định học vụ nếu chính sách cho phép công nợ tồn tại.

### 7.2. Không để đóng một nửa giữa các hệ thống

Nếu điểm, đào tạo và tài chính ở các hệ thống khác nhau, không được giả định rằng một nút bấm sẽ cập nhật mọi nơi cùng lúc.

Cần mô tả riêng:

- Các xác nhận bắt buộc phải có **trước** quyết định đóng.
- Bản ghi quyết định đóng và bộ bằng chứng làm căn cứ chính thức.
- Thông điệp hoặc tác vụ bàn giao được tạo sau quyết định.
- Cách nhận biết hệ nhận đã xử lý, tác vụ nào đang chờ và ai chịu trách nhiệm xử lý lỗi.
- Mã định danh quyết định để nhận lại cùng một thông điệp không tạo trùng kết quả, tín chỉ hoặc khoản tài chính.

Nếu hệ thống báo cáo phụ trợ tạm thời không nhận được thông báo, thực hiện lại bàn giao theo cùng mã quyết định. Không tự mở lớp, chạy lại toàn bộ học phí hay cộng thêm tín chỉ.

Nếu chính sách yêu cầu hồ sơ học tập xác nhận tiếp nhận thành công trước khi đóng, đó phải là một điều kiện chặn. Cần lựa chọn rõ mức hoàn tất, không vừa báo “đã hoàn tất mọi bàn giao” vừa còn một tác vụ bắt buộc chưa được xác nhận.

## 8. Sản phẩm mẫu: đóng lớp Cơ sở dữ liệu từ đối soát đến quyết định

### 8.1. Dữ kiện

Tại Học viện Minh An giả định:

| Dữ kiện | Giá trị |
|---|---|
| Học phần | DB201, Cơ sở dữ liệu, 3 tín chỉ |
| Lớp học phần | DB201-2027A-N01 |
| Kỳ học | HK1-2027 |
| Sinh viên | Có cả K25 theo CT-CNTT-K25-v2 và K26 theo CT-CNTT-K26-v1 |
| Lần đăng ký đã từng được xác nhận | 34 |
| Rút hợp lệ trước hạn, đã hoàn tất hồ sơ | 2 |
| Lần đăng ký còn hiệu lực cần kết quả cuối | 32 |
| Danh sách chờ chưa được nhận vào lớp | 3, tách riêng khỏi 34 lần xác nhận |
| Mức phí minh họa | 3.200.000 đồng cho mỗi lần đăng ký được tính phí, không có miễn giảm trong tình huống này |

Hai hồ sơ rút được đảo toàn bộ phí theo TC-2027.1 của ví dụ. Không áp mức hoàn này cho các cơ sở khác. Những hồ sơ đăng ký còn hiệu lực đã có căn cứ tiên quyết, lịch học và chỗ học hợp lệ theo đúng thời điểm xác nhận.

### 8.2. Ảnh chụp tại ngày 16/07/2027

Bảng điểm chính của 31 người được công bố lần đầu lúc 09:00 ngày 10/07/2027. Một người còn lại đã được duyệt thi hoãn.

| Nhóm | Số người | Tình trạng |
|---|---:|---|
| Đạt, đã chốt | 26 | Có kết quả cuối |
| Không đạt, đã chốt | 4 | Có kết quả cuối |
| Đang phúc khảo | 1 | Nộp hồ sơ ngày 14/07, chưa có kết luận |
| Thi hoãn | 1 | Chưa có kết quả cuối |
| Tổng cần kết quả | 32 | 30 đã hoàn tất, 2 chưa hoàn tất |

Theo cách đếm của PK-2027.1, thời hạn tiếp nhận phúc khảo của bảng điểm công bố ngày 10/07 là từ ngày 11/07 đến hết 23:59:59 ngày 15/07, UTC+07:00. Việc hết hạn nhận mới không tự kết thúc hồ sơ đã nộp ngày 14/07.

Tại thời điểm này, lớp **chưa được đóng**, dù đã hết giảng dạy và 30 người đã có kết luận. Phúc khảo còn mở và thi hoãn chưa hoàn tất là hai điều kiện chặn độc lập.

### 8.3. Đối soát tài chính

Số phải thu đúng sau xử lý rút lớp:

| Chỉ tiêu | Phép tính | Số tiền |
|---|---|---:|
| Tổng tính phí ban đầu | 34 × 3.200.000 | 108.800.000 đồng |
| Tổng đảo phí của hai hồ sơ rút | 2 × 3.200.000 | 6.400.000 đồng |
| Phải thu thuần kỳ vọng | 108.800.000 − 6.400.000 | 102.400.000 đồng |

Ban đầu hệ tài chính lại ghi phải thu thuần 105.600.000 đồng. Đối soát đến từng lần đăng ký phát hiện một khoản tính phí trùng 3.200.000 đồng. Sai lệch này chặn xác nhận tài chính dù tổng số người học đã đúng.

Sau khi tài chính lập điều chỉnh có phê duyệt:

- Phải thu thuần trên sổ: 102.400.000 đồng.
- Tiền đã thanh toán và được phân bổ xác nhận: 99.200.000 đồng.
- Công nợ còn lại: 3.200.000 đồng.
- Chênh lệch giữa phải thu kỳ vọng và sổ: 0 đồng.

Không được sửa trực tiếp tổng tiền thành 102.400.000 mà bỏ qua khoản trùng. Cần giữ được khoản gốc, quyết định đảo/điều chỉnh và liên kết đến lần đăng ký.

Khoản nợ 3.200.000 đồng có hồ sơ hợp lệ và đã được tài chính tiếp nhận theo TC-2027.1. Nó không còn là điều kiện chặn đóng lớp. Nghiệp vụ thu nợ vẫn tiếp tục sau đóng.

### 8.4. Hoàn tất phần còn lại

- Ngày 18/07: phúc khảo được duyệt, sinh viên được kết luận đạt. Hồ sơ phúc khảo kết thúc theo PK-2027.1 và bảng điểm tăng phiên bản.
- Ngày 20/07: sinh viên thi hoãn có kết quả cuối không đạt được duyệt và công bố lần đầu.
- Từ ngày 21/07 đến hết 23:59:59 ngày 25/07: còn thời hạn tiếp nhận phúc khảo đối với kết quả thi hoãn.
- Tại ngày 26/07: không phát sinh phúc khảo mới trong thời hạn, các hồ sơ liên quan đã hoàn tất, danh sách và tài chính không còn chênh lệch.

Tập kết quả cuối là:

```text
32 lần đăng ký hiệu lực
  = 27 đạt + 5 không đạt

34 lần đăng ký từng được xác nhận
  = 32 còn hiệu lực + 2 rút hợp lệ
```

Ba người chỉ có tên trong danh sách chờ không nằm trong hai phép đối chiếu này.

Lớp đủ điều kiện trình duyệt đóng vào ngày 26/07 theo các dữ kiện đã cho. Thời điểm đóng thực tế còn phụ thuộc quyết định của người có thẩm quyền và việc xác nhận bộ bằng chứng chưa thay đổi. Không ghi ngày 16/07 làm ngày đóng chỉ vì đó là ngày bắt đầu lập hồ sơ.

Sau đóng, năm kết quả không đạt được giữ nguyên trong lịch sử. Nếu sinh viên đăng ký học lại, tạo lần đăng ký mới theo chính sách tương ứng. Không mở lại lớp cũ chỉ để thay bằng điểm của lớp học lại.

### 8.5. Hồ sơ đóng hoàn chỉnh và tiêu chí nghiệm thu

Để hoàn tất kịch bản đầu-cuối, bổ sung **giả định minh họa**: ngày 26/07/2027, giờ giảng, hồ sơ lưu trữ và các bàn giao bắt buộc đều đã được xác nhận; người được ủy quyền theo DL-2027.1 phê duyệt sau khi kiểm tra phiên bản không thay đổi. Các mã dưới đây là định danh của sản phẩm mẫu, không phải hồ sơ thật. Không suy ra các xác nhận này chỉ từ phép cộng số người hoặc số tiền.

| Thành phần của biên bản đóng | Nội dung đã xác nhận |
|---|---|
| Quyết định | QD-DONG-DB201-01, có hiệu lực ngày 26/07/2027; người duyệt là đầu mối được ủy quyền theo DL-2027.1 |
| Đối tượng | Học viện Minh An; lớp DB201-2027A-N01; học phần DB201, 3 tín chỉ; HK1-2027 |
| Căn cứ | HV-2027.1, PK-2027.1, TH-2027.1, TC-2027.1, DL-2027.1; CT-CNTT-K25-v2 và CT-CNTT-K26-v1 theo từng sinh viên |
| Danh sách DS-26-01 | 34 lần đăng ký từng xác nhận = 32 hiệu lực + 2 rút; 3 người chờ chưa được nhận được theo dõi riêng |
| Kết quả KQ-26-01 | 32 kết quả cuối được duyệt = 27 đạt + 5 không đạt; tham chiếu lần thi của từng lần đăng ký được giữ trong bảng chi tiết |
| Hồ sơ đánh giá HS-26-01 | Phúc khảo ngày 14/07 đã kết thúc theo kết luận ngày 18/07; thi hoãn có kết quả ngày 20/07; hết hạn nhận phúc khảo ngày 25/07, không có hồ sơ mới |
| Đối soát TC-26-01 | Phải thu thuần 102.400.000 đồng; phân bổ thanh toán 99.200.000 đồng; còn nợ 3.200.000 đồng; chênh lệch 0 đồng; có quyết định xử lý khoản trùng và xác nhận tiếp nhận nợ |
| Vận hành, lưu trữ và bàn giao | Bộ xác nhận BG-26-01 ghi đủ nghĩa vụ bắt buộc và nơi nhận; không còn điều kiện chặn; quyền đọc hồ sơ chi tiết theo vai trò |
| Kiểm tra trước phê duyệt | DS-26-01, KQ-26-01, HS-26-01, TC-26-01 và BG-26-01 vẫn là các bản được duyệt; thời điểm duyệt thực tế được lưu trong nhật ký |
| Kết quả sau phê duyệt | Lớp chuyển sang Đã đóng; đóng băng bộ bằng chứng gắn QD-DONG-DB201-01; công nợ tiếp tục do tài chính quản lý, không mở quyền sửa điểm |

Mỗi mã phiên bản phải trỏ đến bản chi tiết lưu được lịch sử, không chỉ trỏ đến một màn hình luôn hiển thị dữ liệu mới nhất. Biên bản tổng hợp không thay cho danh sách từng lần đăng ký, kết quả từng người hoặc các quyết định điều chỉnh gốc.

**Bộ tiêu chí Given–When–Then dùng nghiệm thu sản phẩm:**

| Mã | Given: điều kiện đầu vào | When: hành động | Then: kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Bộ hồ sơ ngày 26/07 đầy đủ, các phiên bản khớp, không còn điều kiện chặn | Người có thẩm quyền phê duyệt | Ghi một quyết định đóng, người duyệt, thời điểm và bộ bằng chứng; lớp Đã đóng, nợ hợp lệ vẫn được theo dõi |
| AC-02 | Đang ở ngày 16/07 với một phúc khảo mở và một thi hoãn chưa có kết quả | Đề nghị đóng | Chưa cho đóng; trả hai lý do chặn riêng và đơn vị chịu trách nhiệm; không thay dữ liệu thiếu thành điểm 0 |
| AC-03 | Hồ sơ đề nghị dùng KQ-26-01 nhưng kết quả vừa được duyệt thành bản khác | Phê duyệt trên hồ sơ cũ | Từ chối phê duyệt bộ cũ, đánh giá lại phần bị ảnh hưởng; chưa hình thành quyết định đóng mới |
| AC-04 | QD-DONG-DB201-01 đã có hiệu lực | Gửi lại cùng yêu cầu hoặc thông điệp đóng | Trả hoặc tiếp tục xử lý theo quyết định đã có; không tạo thêm quyết định, cộng tín chỉ hay tính phí lần nữa |

**Ba lựa chọn thiết kế và lý do:**

1. **Chốt theo lần đăng ký, không theo số người trong màn hình:** 2 hồ sơ rút và 3 người chờ có hậu quả khác nhau; dùng sai tập sẽ làm thiếu điểm hoặc tính phí sai.
2. **Tách đủ điều kiện, phê duyệt và bàn giao:** ngày 26/07 chỉ là ngày sớm nhất đủ điều kiện theo dữ kiện; phải có xác nhận và quyết định thì mới Đã đóng. Đồng bộ phụ trợ lỗi không được làm biến mất quyết định gốc.
3. **Giữ phiên bản và tách công nợ khỏi học vụ:** bộ đã duyệt chứng minh kết quả tại thời điểm đóng; 3.200.000 đồng chưa thu không bị xóa, cũng không tự mở lại lớp theo TC-2027.1.

**Nhánh biên:** nếu khoản phải thu được điều chỉnh ngay trước lúc duyệt, thay TC-26-01 bằng bản đối soát mới, kiểm tra lại tổng tiền và xác nhận tiếp nhận nợ rồi trình lại phần bị ảnh hưởng. Nếu sau đóng chỉ có thanh toán khoản nợ hợp lệ, tài chính cập nhật thu tiền; giữ nguyên quyết định đóng và lịch sử điểm. Nếu thay đổi điểm chính thức, đi theo hồ sơ điều chỉnh trong mục 9, không dùng luồng thu nợ để mở quyền sửa điểm.

## 9. Điều chỉnh sau đóng và mở lại có kiểm soát

Một lỗi thật vẫn cần sửa dù lớp đã đóng. Đóng lớp phải hạn chế sửa tự do, không ngăn cơ sở thực hiện quyết định điều chỉnh hợp lệ.

### 9.1. Phân biệt ba loại thay đổi

| Thay đổi | Cách xử lý cần phân biệt |
|---|---|
| Sinh viên trả phần công nợ còn lại | Cập nhật thanh toán ở tài chính; không cần mở quyền sửa điểm hoặc khôi phục đăng ký |
| Sửa thông tin hiển thị không làm đổi quyết định học vụ | Luồng sửa thông tin theo phân quyền, có lịch sử; xác định rõ có cần lập lại bản hồ sơ công bố hay không |
| Điều chỉnh điểm, người được tính kết quả hoặc khoản phải thu | Hồ sơ nghiệp vụ có căn cứ và phê duyệt; đánh giá lại điều kiện và cập nhật các hệ thống chịu ảnh hưởng |

Điều chỉnh kết quả có thể cần mở lại có giới hạn hoặc phát hành một quyết định bổ sung mà vẫn giữ trạng thái lớp đã đóng. Cách nào đúng phụ thuộc DL-2027.1 hoặc chính sách thật của cơ sở. Không mặc định mọi điều chỉnh phải mở lại toàn bộ lớp.

### 9.2. Nội dung hồ sơ điều chỉnh

- Quyết định đóng gốc và đối tượng bị ảnh hưởng.
- Kết quả trước thay đổi, kết quả sau thay đổi và lý do.
- Căn cứ, người yêu cầu, người thẩm định, người phê duyệt.
- Phạm vi quyền sửa, thời hạn được thao tác và bước xác nhận lại.
- Danh sách bản ghi học vụ, tín chỉ, học phí và báo cáo cần cập nhật.
- Trạng thái xử lý ở từng nơi và bằng chứng hoàn tất.

Nếu điều chỉnh điểm làm thay đổi điều kiện tiên quyết của lớp học sau hoặc ảnh hưởng một hồ sơ xét tốt nghiệp đã lập, cần phát sinh công việc đánh giá tác động cho đơn vị phụ trách. Không tự hủy hàng loạt đăng ký sau hoặc thu hồi quyết định tốt nghiệp chỉ bằng phép tính lại của lớp nguồn.

Phiên bản cũ phải còn truy vết. Người kiểm tra cần trả lời được “tại thời điểm đóng lần đầu, cơ sở đã dựa vào kết quả nào?” và “sau đó kết quả đổi theo quyết định nào?”.

## 10. Các tình huống cần kiểm chứng khi nghiệm thu nghiệp vụ

| Tình huống | Kỳ vọng theo bối cảnh minh họa |
|---|---|
| 32/32 người có điểm số, nhưng một điểm chưa được duyệt | Chưa đủ điều kiện; chỉ có số không thay cho phê duyệt |
| 31 kết quả cuối, một thi hoãn được duyệt | Chặn đóng theo TH-2027.1 |
| Hạn nhận phúc khảo đã hết nhưng có hồ sơ nộp đúng hạn chưa giải quyết | Chặn đóng |
| Có một kết quả không đạt đã công bố và hết hạn phúc khảo | Không chặn chỉ vì không đạt |
| Người rút hợp lệ còn trong danh sách bắt buộc nhập điểm | Báo chênh lệch danh sách; không ép nhập điểm 0 |
| Ba người trong danh sách chờ chưa được nhận bị tính phí | Chặn đối soát tài chính; xác minh và điều chỉnh có căn cứ |
| Hai yêu cầu tranh suất cuối đều được xác nhận và đều đã học | Chặn đến khi có quyết định xử lý danh sách; không xóa tùy tiện một hồ sơ |
| Chương trình K26 yêu cầu tiên quyết khác K25 | Kiểm tra theo chương trình áp dụng cho từng người, không lấy một quy tắc chung |
| Công nhận tín chỉ khiến một sinh viên được rút khỏi lớp đang học | Kiểm tra quyết định, trạng thái đăng ký, không ghi điểm giả và đối soát phí |
| Phải thu khớp, còn nợ hợp lệ đã bàn giao | Có thể đạt tiêu chí tài chính theo TC-2027.1 |
| Bộ bằng chứng ghi bảng điểm bản 8, trước khi duyệt đã thành bản 9 | Không đóng dựa trên bản 8; đánh giá lại |
| Hai người cùng gửi yêu cầu đóng | Chỉ hình thành một quyết định có hiệu lực cho cùng đợt; yêu cầu còn lại nhận kết quả hiện có hoặc thông báo xung đột |
| Thông điệp đóng bị gửi lại | Không cộng tín chỉ, tạo khoản phí hoặc hồ sơ đóng trùng |
| Đồng bộ báo cáo phụ trợ lỗi sau khi đã có quyết định | Hiển thị việc bàn giao chưa xong, xử lý lại; không tự sửa trạng thái học vụ |
| Sinh viên học lại ở lớp kỳ sau | Tạo lần đăng ký mới, giữ lịch sử lớp cũ |
| Sinh viên trả nợ sau đóng | Cập nhật công nợ; không tự mở lại lớp |

Các trường hợp trên cần kiểm tra cả kết quả nhìn thấy và bằng chứng: phiên bản dữ liệu, người xử lý, quyết định gắn kèm và dấu vết thay đổi. Một màn hình báo thành công chưa chứng minh các nghĩa vụ đã được hoàn tất.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Hết lịch giảng dạy là tự chuyển Đã đóng | Đồng nhất lịch với quyết định; có thể bỏ sót thi hoãn hoặc phúc khảo | Sai: chốt theo ngày cuối buổi học → Đúng: kiểm tra từng tiêu chí, chụp bằng chứng rồi trình người có thẩm quyền |
| 32 ô có số là coi như đủ 32 kết quả cuối | Không phân biệt bản nháp và điểm chính thức; quyết định dựa trên kết quả chưa duyệt | Đối chiếu trạng thái duyệt, công bố, lần thi và hồ sơ mở của từng lần đăng ký, không chỉ đếm ô khác rỗng |
| Đưa người chờ hoặc người rút vào mẫu số phải có điểm | Chỉ lấy danh sách màn hình; phát sinh điểm 0 giả hoặc khoản phí sai | Dựng tập hiệu lực từ lịch sử xác nhận/rút, tách danh sách chờ; hồ sơ chưa hợp lệ phải chuyển xử lý, không xóa cho khớp tổng |
| Hết hạn nhận phúc khảo là tự kết thúc mọi hồ sơ | Nhầm cửa nhận mới với vòng đời hồ sơ; bỏ quyền xử lý hồ sơ nộp đúng hạn | Kiểm tra riêng hạn tiếp nhận và trạng thái từng hồ sơ; chỉ xác nhận hoàn tất khi có kết luận theo chính sách áp dụng |
| Nợ học phí luôn chặn, hoặc luôn bỏ qua | Không gắn phiên bản chính sách; có thể chặn sai hoặc đóng khi chưa được phép | Theo TC-2027.1 kiểm tra khoản phải thu đúng, chênh lệch 0 và bàn giao nợ; nếu chính sách khác yêu cầu trả hết thì thêm điều kiện thanh toán |
| Lấy quy tắc tiên quyết mới nhất cho cả K25 và K26 | Mất căn cứ quyết định lúc đăng ký; có thể hủy hồi tố kết quả hợp lệ | Dùng chương trình từng khóa và thời điểm quyết định; sai lệch được chuyển thẩm định, không tự sửa điểm hoặc loại người học |
| Duyệt bằng chứng cũ hoặc chạy lại toàn bộ khi đồng bộ lỗi | Thiếu kiểm tra phiên bản và mã quyết định; hồ sơ có thể sai thời điểm hoặc bị cộng trùng | So sánh các phiên bản ngay trước duyệt; khi bàn giao lại dùng cùng mã quyết định và chỉ xử lý tác vụ chưa xác nhận |

## Bài thực hành

Các bài độc lập, chỉ dùng dữ kiện và chính sách minh họa nêu trong từng đề. Không cộng số người, số tiền hoặc các ngoại lệ giữa các bài.

1. **Chốt tập cần kết quả, mức cơ bản.** Lớp A của Minh An có 20 lần đăng ký đã xác nhận, trong đó 2 rút hợp lệ; 3 người đang chờ chưa được nhận. Có 17 kết quả cuối đã duyệt và một lần đăng ký hiệu lực chưa có kết quả. HV-2027.1 yêu cầu mọi lần đăng ký hiệu lực có kết quả cuối; các tiêu chí khác đã đạt. Hãy lập bảng ba tập đối soát, tính số kết quả còn thiếu và kết luận có được đóng không.
2. **Đối soát khoản trùng và công nợ.** Lớp B có 34 lần đăng ký được tính phí ban đầu, 2 hồ sơ rút được đảo toàn bộ phí, đơn giá 3.200.000 đồng; không có miễn giảm hoặc khoản khác. Sổ phải thu thuần là 105.600.000 đồng; 99.200.000 đồng thanh toán đã phân bổ ròng. Điều tra xác nhận có một khoản tính phí trùng 3.200.000 đồng. Theo TC-2027.1, tài chính nhận nợ hợp lệ khi chênh lệch đã được xử lý. Hãy lập bảng số kỳ vọng, chênh lệch, số sau điều chỉnh được duyệt, nợ còn lại và bằng chứng cần giữ; kết luận riêng tiêu chí tài chính, không kết luận thay các tiêu chí học vụ.
3. **Thời hạn và thay phiên bản chính sách.** Lớp C đã đủ điểm khác; kết quả thi hoãn cuối cùng được duyệt và công bố lần đầu ngày 20/07/2027. PK-2027.1 đếm 5 ngày lịch từ ngày kế tiếp, hết lúc 23:59:59, UTC+07:00; không có phúc khảo phát sinh. Còn nợ 3.200.000 đồng, khoản phải thu đã khớp và nợ đã bàn giao. Các nghĩa vụ khác hoàn tất. Xét hai phương án độc lập: TC-2027.1 cho bàn giao nợ; TC-X giả định áp dụng cho chính lớp này yêu cầu trả hết và không có ngoại lệ. Hãy xác định cửa nhận phúc khảo, ngày sớm nhất đủ điều kiện trình đóng ở phương án thứ nhất và điều kiện còn chặn ở phương án thứ hai.
4. **Bằng chứng đổi khi chờ duyệt.** Lớp D có bộ đề nghị tham chiếu danh sách R3, bảng điểm G8 và xác nhận tài chính F4. Trước khi người có thẩm quyền duyệt, tài chính duyệt giảm phí, phát hành F5; R3 và G8 không đổi. Chính sách yêu cầu bộ tài chính đúng phiên bản. Sau khi hồ sơ đã được cập nhật và phê duyệt thành quyết định QD-D, thông điệp đóng bị gửi lại hai lần; báo cáo phụ trợ tạm lỗi, không phải điều kiện chặn. Hãy viết hai tiêu chí Given–When–Then: một cho lúc phê duyệt bộ cũ, một cho gửi lại sau quyết định; nêu phần phải xác nhận lại và phần không được tạo trùng.
5. **Thiết kế xử lý sau đóng.** Lớp E kỳ HK1 đã đóng theo QD-E; sinh viên S không đạt với lần đăng ký DK-E1, lần thi TH-E1. Sang HK2, S đăng ký học lại lớp E2; cùng lúc thanh toán hết nợ cũ. Quy chế học lại HL-E giả định yêu cầu giữ lịch sử và xét tích lũy từ kết quả học lại khi được duyệt. DL-2027.1 yêu cầu điều chỉnh điểm cũ có hồ sơ riêng. Hãy lập bảng đối tượng tạo mới/giữ nguyên/cập nhật, nêu cách xử lý nếu sau đó phát hiện lỗi điểm TH-E1 và liệt kê ít nhất 5 tham chiếu để kiểm toán QD-E sau một năm.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **Bài 1:** Tập từng xác nhận là 20; gồm 18 hiệu lực và 2 rút hợp lệ. Tập chờ là 3, nằm ngoài 20 lần xác nhận. Tập cần kết quả là 18, mới có 17 nên thiếu 1. Chặn đóng theo HV-2027.1; không nhập điểm 0 cho hồ sơ thiếu và không đưa 3 người chờ vào mẫu số, vì chờ chưa tạo quyền học được xác nhận.
2. **Bài 2:** Phí ban đầu 34 × 3.200.000 = 108.800.000 đồng; đảo phí rút 6.400.000 đồng; phải thu kỳ vọng 102.400.000 đồng. Sổ cao hơn 3.200.000 đồng. Sau điều chỉnh khoản trùng được duyệt, phải thu còn 102.400.000 đồng, chênh lệch 0; nợ 102.400.000 − 99.200.000 = 3.200.000 đồng. Giữ liên kết lần đăng ký, khoản gốc, khoản trùng, quyết định đảo/giảm, xác nhận phân bổ và biên bản bàn giao nợ. Tiêu chí tài chính chỉ đạt sau điều chỉnh và tiếp nhận nợ, vì tổng khớp không thay cho căn cứ của từng khoản.
3. **Bài 3:** Cửa nhận phúc khảo là từ 21/07 đến hết 23:59:59 ngày 25/07/2027 theo UTC+07:00; không được đóng ngày 20/07 chỉ vì điểm vừa công bố. Với TC-2027.1 và dữ kiện không có hồ sơ mới, sớm nhất ngày 26/07 đủ điều kiện trình duyệt, chưa tự động Đã đóng. Với TC-X, 3.200.000 đồng chưa thanh toán vẫn chặn sau mốc đó; chưa xác định ngày đủ điều kiện nếu không có ngày trả hết. Hai kết luận khác nhau do bản chính sách, không do cách tính nợ.
4. **Bài 4:** Tiêu chí thứ nhất: Given hồ sơ còn F4 nhưng nguồn chính thức đã là F5, When duyệt, Then chưa cho đóng, cập nhật đối soát và trình lại phần tài chính bị ảnh hưởng; xác nhận lại bộ bằng chứng cuối cùng, không bắt nhập lại R3/G8 nếu đã chứng minh không đổi. Tiêu chí thứ hai: Given QD-D đã có hiệu lực, When nhận lại thông điệp đóng, Then liên kết QD-D và tiếp tục bàn giao báo cáo còn lỗi, không tạo quyết định, kết quả, tín chỉ hoặc khoản phí trùng. Lý do là thay đổi trước quyết định làm mất hiệu lực bằng chứng cũ, còn lỗi nhận sau quyết định chỉ là công việc bàn giao.
5. **Bài 5:** Tạo lần đăng ký mới cho S vào E2 của HK2; tạo hoặc bố trí lần thi mới theo kế hoạch của lần đăng ký đó, không sửa TH-E1 thành lần thi HK2. Giữ DK-E1, TH-E1, kết quả không đạt đã ghi nhận, QD-E và bộ bằng chứng gốc. Cập nhật thanh toán/công nợ và trạng thái lần đăng ký mới; khi kết quả học lại được duyệt, xét tích lũy theo HL-E nhưng không xóa lịch sử. Nếu lỗi điểm TH-E1 được xác nhận, lập hồ sơ điều chỉnh theo DL-2027.1, lưu trước/sau, người duyệt và đánh giá ảnh hưởng học lại, tiên quyết, tích lũy hoặc tốt nghiệp; không mở lại toàn bộ lớp chỉ do thanh toán. Năm nhóm tham chiếu: QD-E; bộ tiêu chí/chính sách đúng bản; chương trình từng khóa; phiên bản danh sách, bảng điểm và lần thi; xác nhận đối soát/bàn giao tài chính. Cần truy được bản đã áp dụng, vì dữ liệu hiện tại có thể đã đổi sau một năm.

</details>

## Câu hỏi tự kiểm tra

1. Khóa bảng điểm khác quyết định đóng lớp ở điểm nào?
2. Vì sao một kết quả không đạt đã hoàn tất không tự chặn đóng lớp?
3. Vì sao không thể chỉ so tổng số người và tổng số tiền khi nghiệm thu đóng lớp?
4. Một lớp có người học K25 và K26: kiểm tra tiên quyết và ghi nhận tích lũy có được dùng chung một cờ hợp lệ không?
5. Quyết định công nhận tín chỉ làm sinh viên rút khỏi lớp đang học có nên được chuyển thành điểm thi giả để đủ bảng điểm không?
6. Nếu cả hai người tranh suất cuối đã được xác nhận và đã học, cuối kỳ có thể xóa một người để khớp sức chứa không?
7. Lịch đổi sau khi sinh viên đăng ký hợp lệ gây trùng lịch: vì sao không đánh giá bằng lịch cuối kỳ rồi tự hủy đăng ký?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Khóa bảng điểm giới hạn sửa qua luồng thông thường; đóng lớp là quyết định về toàn bộ nghĩa vụ theo chính sách, gồm danh sách, kết quả, hồ sơ, đối soát và bàn giao. Vì thế bảng điểm đã khóa vẫn có thể còn điều kiện chặn đóng.
2. Điều kiện là có kết luận đúng và đủ căn cứ, không phải tất cả đều đạt. Kết quả không đạt đã duyệt, công bố và hoàn tất quyền phúc khảo vẫn là kết quả cuối hợp lệ; nhu cầu học lại là vòng đời đăng ký khác.
3. Tổng bằng nhau có thể che một người bị thiếu và một người bị thêm, hoặc một khoản bị trùng bù một khoản bị sót. Cần đối soát đến lần đăng ký, lần thi, khoản phí và quyết định liên quan để bảo vệ quyền lợi từng sinh viên.
4. Không. Tiên quyết kiểm tra căn cứ được đăng ký tại thời điểm xác nhận; tích lũy xác định kết quả được tính vào chương trình từng người. Chương trình theo khóa, phiên bản và quyết định chuyển đổi có thể khác dù cùng học một lớp.
5. Không. Công nhận tín chỉ là quyết định riêng; nếu dẫn đến rút lớp thì phải hoàn tất trạng thái đăng ký và điều chỉnh học phí theo chính sách. Điểm giả làm sai bằng chứng đánh giá và có thể cộng trùng tín chỉ.
6. Không. Phải xác minh giao dịch xác nhận, việc tham gia học và chuyển người có thẩm quyền xử lý sai lệch. Xóa tùy tiện sẽ làm mất căn cứ kết quả và nghĩa vụ của người đã được cho học.
7. Lịch cuối kỳ không chứng minh điều kiện tại thời điểm đăng ký. Cần lịch từng phiên bản, thời điểm đổi và quyết định xử lý xung đột; nếu không sẽ biến lỗi đổi lịch của cơ sở thành lỗi đăng ký của sinh viên.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng lớp học phần, học phần phiên bản nào và kỳ học; không đóng nhầm học phần hoặc cả kỳ.
- [ ] Hồ sơ chỉ ra cơ sở đào tạo, bản chính sách, thời gian áp dụng, múi giờ và chương trình theo từng khóa.
- [ ] Tập lần đăng ký hiệu lực khớp lịch sử xác nhận/rút/chuyển; người chờ chưa được nhận được tách riêng khỏi tập phải có điểm và tập tính phí.
- [ ] Mọi ngoại lệ tiên quyết, trùng lịch hoặc tranh suất cuối có căn cứ xử lý; không xóa hồ sơ để làm khớp số tổng.
- [ ] Mỗi lần đăng ký cần kết quả có kết luận chính thức được duyệt, gắn đúng lần thi; không bỏ sót kết quả không đạt hoặc thi hoãn.
- [ ] Cửa nhận phúc khảo đã được kiểm tra theo từng đợt công bố và mọi hồ sơ nộp hợp lệ đã kết thúc theo chính sách áp dụng.
- [ ] Tích lũy và công nhận tín chỉ đúng chương trình từng người, không cộng trùng, không tạo điểm giả hoặc xóa lịch sử học lại.
- [ ] Khoản phải thu, điều chỉnh và thanh toán khớp đến từng căn cứ; công nợ còn lại được chặn hoặc bàn giao đúng bản chính sách.
- [ ] Giờ giảng, hồ sơ lưu trữ và mọi bàn giao bắt buộc có đơn vị xác nhận; hồ sơ đóng không chứa bản sao dữ liệu thanh toán nhạy cảm không cần thiết.
- [ ] Người duyệt đúng thẩm quyền và các phiên bản bằng chứng được kiểm tra lại ngay trước khi quyết định có hiệu lực.
- [ ] Gửi lại cùng quyết định không tạo trùng kết quả, tín chỉ hay phí; tác vụ nhận lỗi có chủ xử lý và trạng thái rõ ràng.
- [ ] Có luồng điều chỉnh sau đóng với phạm vi quyền, trước/sau và đánh giá tác động; trả nợ đơn thuần không mở lại quyền sửa điểm.

## Tóm tắt

Đóng lớp học phần là một quyết định có bằng chứng, không phải thao tác dọn danh sách khi kỳ học kết thúc. Muốn đóng đúng cần chốt đối tượng đăng ký, hoàn tất kết quả và hồ sơ liên quan, đối soát tài chính cùng nghĩa vụ vận hành, rồi phê duyệt trên bộ dữ liệu xác định.

Điểm cuối phải gắn lần đăng ký và các lần thi. Tín chỉ phải gắn chương trình của từng khóa. Công nợ phải gắn chính sách tài chính. Mọi ngoại lệ và điều chỉnh sau đóng cần có người chịu trách nhiệm và quyết định truy vết được. Nhờ vậy, lớp có thể kết thúc công việc của mình mà lịch sử học tập và các nghĩa vụ còn tiếp tục vẫn được quản lý chính xác.

## Tài liệu tham khảo

1. **Bộ Giáo dục và Đào tạo, Thông tư 08/2021/TT-BGDĐT, Quy chế đào tạo trình độ đại học.** Tra cứu khung tổ chức đào tạo, đánh giá kết quả và quản lý học vụ khi xây dựng tiêu chí đóng lớp; cần đối chiếu bản áp dụng và quy chế cụ thể của cơ sở, không coi các mã Minh An là nội dung của Thông tư. [Bản công bố trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?docid=203159&pageid=27160).
2. **1EdTech, Learning Information Services (LIS), Specification 2.0.1.** Tra cứu mô hình và dịch vụ trao đổi dữ liệu lớp học phần, thành viên và kết quả để xác định đối tượng bàn giao giữa hệ đào tạo và hệ học tập; chuẩn trao đổi không quy định thay trường về điều kiện được đóng lớp. [Đặc tả LIS 2.0.1](https://www.imsglobal.org/lis/lisv2p0p1/LISSpecificationv2p0p1.html).
3. **European Commission, ECTS Users’ Guide 2015.** Tra cứu cấp, tích lũy, công nhận tín chỉ và hồ sơ kết quả học tập khi thiết kế bàn giao kết quả sau đóng; dùng để tham khảo mô hình, không mặc định áp dụng cách tính ECTS cho chương trình tại Việt Nam. [ECTS Users’ Guide 2015](https://education.ec.europa.eu/document/ects-users-guide-2015).

