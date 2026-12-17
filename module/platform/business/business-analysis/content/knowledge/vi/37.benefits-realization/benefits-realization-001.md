# Lập benefits map liên kết thay đổi với kết quả và giá trị

Một bảng quyết định đã hoàn thành, một chức năng đã triển khai hoặc một buổi đào tạo đã tổ chức là những đầu ra có thể kiểm tra. Chúng chưa tự chứng minh phiếu đã tới đúng cấp, người dùng bớt chờ hay tổ chức nhận được giá trị mong muốn. **Benefits map — bản đồ lợi ích — diễn đạt vì sao các thay đổi được kỳ vọng tạo ra kết quả có ích, cho ai, trong điều kiện nào.**

Trong Business Analysis, bản đồ giúp nối nhu cầu với quy trình To-Be, quy tắc, dữ liệu, trách nhiệm và bằng chứng sau thay đổi. Nó giúp hỏi: nếu cắt một hạng mục, lợi ích nào có thể bị ảnh hưởng; nếu lợi ích chưa xuất hiện, mắt xích nào cần kiểm tra; nếu có tác dụng phụ, ai đang chịu thêm việc?

Các mã, đầu ra đề xuất, mục tiêu định hướng và kết quả bổ sung trong bài đều là **giả lập để học**. Dữ kiện chưa cung cấp mục tiêu số, đường cơ sở đo thật, SLA, thẩm quyền phê duyệt, danh mục chứng từ, lịch hiện thực hóa hoặc đơn giá tài chính. Không tự thêm chúng thành chính sách hoặc cam kết của tổ chức.

## 1. Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt hoạt động, đầu ra, năng lực, thay đổi cách làm, kết quả và lợi ích.
- Lập benefits map theo hai chiều: từ nhu cầu đi ngược tới thay đổi cần có và từ đầu ra đi xuôi để kiểm tra logic.
- Viết mỗi liên kết như một giả thuyết có điều kiện và cách kiểm chứng.
- Thể hiện phụ thuộc nhiều điều kiện, nhiều đường đóng góp và tác dụng bất lợi.
- Gắn lợi ích với người hưởng lợi, trách nhiệm, chỉ số và nguồn.
- Phân biệt lợi ích kỳ vọng với lợi ích đã có bằng chứng.
- Tránh cộng trùng lợi ích trung gian và lợi ích cuối, hoặc quy thời gian chờ thành tiền thiếu căn cứ.
- Dùng bản đồ để xem xét phạm vi, xử lý khoảng thiếu và theo dõi sau triển khai.

## 2. Benefits map dùng để trả lời câu hỏi gì?

### 2.1. Thay đổi này đáng làm vì điều gì?

Một bản đồ có ích nối được:

```text
Nhu cầu / vấn đề
      |
      v
Thay đổi và điều kiện tạo khả năng
      |
      v
Cách làm việc thực tế thay đổi
      |
      v
Kết quả quan sát được
      |
      v
Cải thiện có ích cho nhóm cụ thể
      |
      v
Đóng góp vào mục tiêu / giá trị cần đạt
```

Không bắt buộc mọi bản đồ phải có cùng số cột hoặc dùng cùng tên. Điều quan trọng là không nhảy từ “có hệ thống” thẳng sang “tăng giá trị” mà bỏ cơ chế sử dụng, công việc và kết quả.

GOV.UK hướng dẫn lập bản đồ từ mục tiêu, lợi ích cuối/trung gian tới các thay đổi tạo điều kiện và đầu ra. Bài tham khảo cách nối này, không áp các mục tiêu hay quy trình dịch vụ công của Anh cho tình huống học tập. [GOV.UK Service Manual — Measuring the benefits of your service](https://www.gov.uk/service-manual/measuring-success/measuring-service-benefits).

### 2.2. Bản đồ là mô hình giải thích, không phải chứng minh nhân quả

Mũi tên A → B thường có nghĩa **A được kỳ vọng đóng góp vào B**. Nó không tự có nghĩa:

- Chỉ cần A là B chắc chắn xuất hiện.
- A là nguyên nhân duy nhất của B.
- B đã xảy ra vì A đã hoàn thành.
- Mức đóng góp đã được ước lượng.
- Mọi nhóm đều nhận cùng một lợi ích.

Cần ghi cơ chế, điều kiện, bằng chứng hiện có và phần chưa biết. Bản đồ có thể bắt đầu bằng giả thuyết hợp lý, rồi được cập nhật khi thu được dữ liệu.

Một sơ đồ đẹp nhưng mọi mũi tên đều chỉ là “sẽ giúp” chưa đủ để quản lý lợi ích.

### 2.3. Phân biệt với các mô hình khác

| Mô hình/hồ sơ | Câu hỏi chính | Liên hệ với benefits map |
|---|---|---|
| BPMN/To-Be | Công việc đi qua bước, vai trò và nhánh nào? | Giúp xác định thay đổi cách làm và điểm giao nhận cần cho lợi ích |
| DMN/bảng quy tắc | Với dữ kiện nào phải quyết định gì? | Căn cứ cho năng lực và kết quả đúng; không tự chứng minh lợi ích đã hiện thực hóa |
| Kế hoạch dự án | Ai làm gì, khi nào, phụ thuộc công việc nào? | Thực hiện đầu ra/thay đổi cần có trên bản đồ |
| Ma trận truy vết yêu cầu | Yêu cầu liên quan thiết kế, thực hiện và kiểm chứng nào? | Nối hạng mục tới nút/đường lợi ích có căn cứ |
| Benefits register/hồ sơ lợi ích | Mỗi lợi ích được định nghĩa, đo và theo dõi thế nào? | Làm rõ chi tiết các nút lợi ích trên bản đồ |
| Đánh giá giải pháp | Kết quả thực tế và giá trị tới đâu, vì sao? | Kiểm tra các giả thuyết và cập nhật bản đồ |

Benefits map không cần lặp toàn bộ bước quy trình hay mọi yêu cầu. Nó giữ mức đủ để giải thích giá trị và phụ thuộc; liên kết tới mô hình chi tiết khi cần.

## 3. Gọi đúng từng loại nút

### 3.1. Hoạt động và đầu ra

- **Hoạt động:** việc thực hiện, ví dụ phân tích quy tắc hoặc hướng dẫn người dùng.
- **Đầu ra:** sản phẩm được tạo, ví dụ bảng quyết định có phiên bản, chức năng đã triển khai hoặc hướng dẫn được cung cấp.

Đếm số buổi hướng dẫn hoặc số tính năng hoàn tất cho biết tiến độ thực hiện. Nó chưa cho biết người dùng áp dụng đúng hoặc kết quả công việc tốt hơn.

Đầu ra cần có tiêu chí kiểm chứng phù hợp, nhưng “đạt nghiệm thu đầu ra” và “đạt lợi ích” vẫn là hai kết luận khác nhau.

### 3.2. Năng lực và thay đổi cách làm

- **Năng lực:** điều có thể làm được, ví dụ áp dụng quy tắc chọn cấp nhất quán trên các đường thuộc phạm vi.
- **Thay đổi cách làm:** điều con người/hệ thống thực sự làm khác trong vận hành, ví dụ dùng đúng luồng có kiểm tra tiền/chứng từ trước phân công.

Có chức năng chưa chắc nhóm đích tiếp cận được. Có tiếp cận chưa chắc thực hiện đúng. Cần dữ liệu, quyền, điểm nối, trách nhiệm và hỗ trợ phù hợp với thiết kế thực tế.

Không để một nút “đào tạo” thay cho mọi điều kiện thay đổi hành vi. Hướng dẫn đúng mà quyền chưa có, dữ liệu chưa đủ hoặc công việc chưa tới đúng nơi thì chuỗi vẫn có thể đứt.

### 3.3. Kết quả, lợi ích và giá trị

| Loại | Định nghĩa thực hành trong bài | Ví dụ |
|---|---|---|
| Kết quả | Trạng thái/hành vi quan sát được khi cách làm thay đổi | Phiếu đủ điều kiện được giao đúng cấp lần đầu |
| Lợi ích | Cải thiện có ý nghĩa với nhóm cụ thể, có cách đánh giá | Giảm công việc chuyển lại do sai cấp, nếu có bằng chứng |
| Giá trị/đóng góp mục tiêu | Ý nghĩa của các cải thiện đối với nhu cầu rộng hơn, xét bối cảnh và nguồn lực | Công việc phê duyệt đáng tin cậy hơn và ít chờ không cần thiết hơn |

Thuật ngữ kết quả/lợi ích có thể chồng lấn giữa các phương pháp. Không cần tạo hai nút gần như đồng nghĩa chỉ để đủ cột. Có thể coi “giảm sai cấp đầu” là một lợi ích nếu đã rõ nhóm, đường cơ sở và ý nghĩa; khi đó giữ các bước tạo ra nó thay vì sao chép nó thành nhiều lợi ích.

Giá trị không chỉ là tiền. Đúng quy tắc, trải nghiệm tiếp tục công việc hoặc khả năng truy vết có thể có ý nghĩa mà chưa quy đổi tài chính. Nhưng không gọi mọi đầu ra là lợi ích phi tài chính để tránh kiểm chứng.

### 3.4. Vấn đề, mục tiêu, chỉ số và mục tiêu số

- Vấn đề: điều chưa phù hợp hoặc cơ hội cần xem xét.
- Mục tiêu: trạng thái muốn đạt trong phạm vi.
- Chỉ số: cách quan sát/đo một phần kết quả.
- Mục tiêu số: mức mong muốn có phạm vi, mốc và nguồn quyết định.

“Đo tỷ lệ sai cấp” là yêu cầu đo, chưa phải mục tiêu phải giảm bao nhiêu. “Có dashboard” là đầu ra, chưa phải cải thiện hiệu quả.

Tình huống chưa có mục tiêu số hoặc đường cơ sở thật, nên bản đồ mẫu phải ghi những phần đó chưa xác lập.

### 3.5. Chi phí, tác động bất lợi và rủi ro

| Khái niệm | Cách ghi |
|---|---|
| Chi phí thực hiện/vận hành | Nguồn lực phải dùng để tạo và duy trì thay đổi, có căn cứ nếu định lượng |
| Tác động bất lợi | Hệ quả tiêu cực đã có bằng chứng hoặc được dự kiến như một kết quả cần tính tới |
| Rủi ro | Sự kiện/điều kiện chưa chắc xảy ra, có thể ảnh hưởng chuỗi lợi ích |
| Phụ thuộc | Điều kiện/thay đổi khác cần cho một mắt xích |
| Giả định | Điều đang tạm coi là đúng để giải thích đường lợi ích, cần kiểm tra |

Ví dụ “có thể tăng tải đội nhận” là nguy cơ cần kiểm tra. Khi đã có dữ liệu phù hợp xác minh tăng thao tác ở đội đó, có thể ghi phát hiện bất lợi cụ thể. Không gộp hai trạng thái như thể đã chắc chắn ngay từ đầu.

Giảm chờ ở người gửi mà tăng nhập lại ở đội sau phải được nhìn cả hai phía. Không tự bù một vi phạm quy tắc bằng một lợi ích tốc độ.

## 4. Mỗi mũi tên cần một câu giải thích

### 4.1. Mẫu mô tả liên kết

Có thể dùng cấu trúc:

> Khi thay đổi A được thực hiện và các điều kiện C có mặt, nhóm G có thể làm B theo cách này; điều đó được kỳ vọng góp phần tạo kết quả D. Bằng chứng cần xem là E; nếu không thấy E hoặc có phản chứng F, phải xem lại liên kết.

Mẫu giúp tránh “có tính năng → tăng hiệu quả” quá rộng. Không cần viết câu dài lên sơ đồ; ghi mã liên kết để mở bảng chi tiết.

### 4.2. Phân biệt cần thiết, đủ và góp phần

Giả sử “phân công đúng” cần:
- Kết quả chọn cấp đúng.
- Ánh xạ đầu ra sang cấp giao đúng.
- Đường thực hiện thật dùng đúng các phần đó.
- Dữ kiện đầu và tiền đề phù hợp.

Nếu thiếu một phần cần thiết, kết quả có thể sai. Trong bản đồ có thể dùng nút **“cùng cần có”** hoặc bảng điều kiện; nhiều mũi tên thường không tự diễn đạt AND hay OR.

Nếu có nhiều kênh thay thế hợp lệ để tiếp tục công việc, cần nói lợi ích yêu cầu một trong các đường hay phối hợp chúng. Không tự coi mọi đường độc lập hoặc đủ thay thế nhau.

### 4.3. Một đầu ra có thể góp vào nhiều lợi ích, một lợi ích cần nhiều thay đổi

Định danh và lịch sử đầy đủ có thể giúp đối soát, hỗ trợ và đo lường. Nhưng đó chưa phải ba lần tiết kiệm từ cùng một công việc.

Ngược lại, chức năng, dữ liệu, quyền và thay đổi trách nhiệm có thể cùng cần cho một lợi ích. Nếu chỉ tài trợ chức năng rồi cắt toàn bộ chuyển đổi vận hành, chuỗi có thể không còn khả thi.

Cần giữ các mối nối có ý nghĩa, tránh vẽ mọi nút nối mọi nút. Một mối nối không giải thích được là câu hỏi cần làm rõ, không phải trang trí.

### 4.4. Giả định về thời gian và phạm vi cũng là một phần liên kết

Đầu ra có thể sẵn trước khi người dùng chuyển cách làm. Kết quả có thể cần một chu kỳ công việc mới được quan sát. Phạm vi thí điểm khác phạm vi mở rộng.

Không ghi “lợi ích bắt đầu ngay khi triển khai” nếu chưa có cơ chế. Cũng không tự chọn số ngày hoặc thời gian duy trì. Ghi điều kiện thời điểm và dữ kiện cần xác nhận theo thực tế.

## 5. Quy trình lập bản đồ từ mục tiêu và kiểm tra lại từ đầu ra

### 5.1. Chuẩn bị đúng người và đúng câu hỏi

Cần người hiểu nhu cầu, người làm công việc, người nhận kết quả, bên thực hiện/giữ dữ liệu và người có trách nhiệm lợi ích theo cơ chế thực tế. Không chỉ mời người xây phần mềm.

Có thể chuẩn bị:
- Nhu cầu và phạm vi đã được xác nhận.
- Quy trình hiện tại/đích, quy tắc và các điểm còn chưa rõ.
- Đầu ra đã cam kết hoặc đang đề xuất.
- Kết quả đo, phản hồi và vấn đề thực tế nếu có.
- Những gì là dữ kiện, những gì là giả định.
- Câu hỏi bản đồ cần hỗ trợ: lựa chọn phạm vi, kiểm tra thiếu mắt xích hay theo dõi lợi ích.

Đầu vào của bài chỉ có quy tắc và một số tình huống giả lập. Không gọi các vấn đề dự kiến là đường cơ sở đã quan sát.

### 5.2. Bước 1 — nêu nhu cầu và nhóm hưởng lợi

Viết mục tiêu bằng trạng thái/công việc mong muốn, không bằng tên giải pháp. Ví dụ đề xuất học tập: “phiếu được xử lý theo đúng điều kiện và cấp duyệt; giảm phần chờ và xử lý lại không cần thiết”.

Cần làm rõ nhóm nào thấy cải thiện:
- Người gửi cần tiếp tục được công việc.
- Người nhận cần nhận đúng việc, đủ điều kiện.
- Hỗ trợ/đối soát cần dữ kiện truy được.
- Người quản lý cần số đo có nghĩa để quyết định.

Đây là nhóm theo công việc, không tự thêm đặc điểm cá nhân hoặc suy quyền phê duyệt.

### 5.3. Bước 2 — đi ngược từ giá trị tới kết quả cần có

Hỏi:
- Muốn có lợi ích này, điều gì trong thực tế phải khác?
- Kết quả đó có thật sự hữu ích với nhóm đã nêu?
- Nó có thể xuất hiện mà không có đầu ra đang đề xuất không?
- Có lợi ích hoặc gánh nặng ở bước khác bị bỏ sót không?

Ví dụ muốn giảm việc chuyển lại do sai cấp thì cần giảm phân công sai cấp thật, không chỉ sửa nhãn hiển thị. Muốn giảm chờ thì phải xác định chờ nào; giao đúng cấp có thể giúp một phần nhưng chưa tự giải quyết khả năng tiếp nhận.

Không nhảy thẳng tới “mua công cụ” trước khi hiểu kết quả phải thay đổi.

### 5.4. Bước 3 — tìm thay đổi cách làm và điều kiện tạo khả năng

Với từng kết quả, hỏi ai/hệ nào phải làm khác, dữ liệu/quyền/điểm nối nào cần có, công việc cũ nào dừng hoặc được thay thế.

Một đầu ra công nghệ có thể cần đi cùng:
- Quy tắc được xác nhận và dùng nhất quán.
- Ánh xạ, dữ liệu và lịch sử phù hợp.
- Người nhận biết đường xử lý và có quyền thực tế.
- Trách nhiệm tiếp nhận ngoại lệ.
- Việc theo dõi và xử lý điểm sai.

Không mặc định cần tất cả loại đầu ra trong mọi bài toán. Mỗi phần phải có mối nối được giải thích.

### 5.5. Bước 4 — đi xuôi để kiểm tra đường lợi ích

Từ mỗi đầu ra, hỏi:
- Ai sẽ sử dụng, trong công việc nào?
- Nó giúp làm được điều gì trước đây chưa làm hoặc làm chưa phù hợp?
- Điều kiện nào khiến nó có thể không được sử dụng hoặc không tạo kết quả?
- Kết quả có cách quan sát độc lập không?
- Đã có lợi ích nào bị gán hai lần không?

Đầu ra không nối được nhu cầu có thể cần xem lại phạm vi. Nhưng chưa được tự cắt chỉ vì không đo trực tiếp thành tiền: nó có thể là điều kiện bắt buộc, kiểm soát hoặc phụ thuộc của một đường giá trị khác.

### 5.6. Bước 5 — ghi giả định, trách nhiệm và bằng chứng

Mỗi nút lợi ích cần người nhận trách nhiệm, cách đo/đánh giá, đường cơ sở và mục tiêu hoặc trạng thái chưa xác lập. Mỗi liên kết quan trọng cần giả thuyết và cách kiểm chứng.

Scottish Government Service Manual nhấn mạnh việc nối điều kiện tạo khả năng, thay đổi, lợi ích và mục tiêu; đồng thời cảnh báo cộng trùng và khuyến nghị giữ trách nhiệm sau khi dự án kết thúc. Bài tham khảo nguyên tắc đó, không áp chức danh hay quy trình quyết định riêng của hướng dẫn. [Scottish Government Service Manual — Benefits management](https://servicemanual.gov.scot/benefits-management).

### 5.7. Bước 6 — thống nhất mô hình làm việc, chưa tuyên bố lợi ích đã có

Khi các bên chấp nhận bản đồ, họ thống nhất một cách giải thích để thực hiện và kiểm tra. Chữ ký hoặc cuộc họp không thay bằng chứng lợi ích.

Ghi phiên bản, giả định chưa kiểm tra và việc cần làm rõ. Bản đồ sẽ thay đổi khi phát hiện mối nối không được ủng hộ, tác dụng phụ hoặc lợi ích mới.

## 6. Benefits map mẫu cho quy trình phê duyệt

### 6.1. Quy tắc nguồn và phần chưa biết

Dữ kiện học tập:

1. **Kiểm tra tiền là số nguyên dương trước tiên.**
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, **trả lại để bổ sung trước chọn cấp duyệt**.
3. Với phiếu hợp lệ, đủ chứng từ:
   - Dưới **20.000.000 VND**: trưởng bộ phận duyệt.
   - Từ **20.000.000 VND**, gồm bằng ngưỡng: giám đốc duyệt.
4. Đo **thời gian chờ** và **tỷ lệ sai cấp**.

Chưa có danh mục chứng từ, nguồn xác nhận đầy đủ, ánh xạ cá nhân, mục tiêu số, SLA hoặc lịch sử quy tắc khác. Không tự thêm để hoàn tất bản đồ.

Không có dữ liệu chứng minh mức sai/chờ hiện tại. Vì vậy, “giảm sai”, “giảm chuyển lại” và “giảm chờ” trong bản đồ là **lợi ích kỳ vọng cần lập đường cơ sở và kiểm chứng**, chưa phải điều đã xảy ra.

### 6.2. Các nút đề xuất để học

**Phạm vi giả lập:** nhóm đang cân nhắc cải thiện cách áp dụng quy tắc và phân công; mọi hạng mục P/C/R/B dưới đây là đề xuất minh họa, không phải phần mềm hoặc quy trình được xác nhận đã tồn tại.

| Mã | Loại | Nội dung |
|---|---|---|
| V1 | Giá trị/mục tiêu định hướng đề xuất | Công việc phê duyệt đáng tin cậy hơn, ít chờ và xử lý lại không cần thiết |
| B1 | Lợi ích kỳ vọng | Giảm công việc chuyển lại do phân công sai cấp |
| B2 | Lợi ích kỳ vọng | Giảm phần chờ tới bắt đầu trong phạm vi đã định nghĩa |
| R1 | Kết quả cần quan sát | Phiếu đủ điều kiện được giao đúng cấp ngay lần đầu |
| R2 | Kết quả cần quan sát | Công việc được tiếp nhận và bắt đầu theo cơ chế vận hành phù hợp |
| R3 | Kết quả cần giữ | Tiền không hợp lệ không đi tiếp; tiền hợp lệ thiếu chứng từ trả bổ sung trước chọn cấp |
| C1 | Thay đổi cách làm đề xuất | Các đường thuộc phạm vi thực sự dùng đúng thứ tự kiểm tra và quy tắc |
| C2 | Thay đổi cách làm đề xuất | Đầu ra chọn cấp được chuyển thành phân công thật đúng nghĩa |
| C3 | Thay đổi cách làm đề xuất | Người nhận có thể tiếp cận việc và ngoại lệ có người tiếp nhận |
| P1 | Đầu ra/năng lực hỗ trợ đề xuất | Quy tắc có nguồn, phiên bản và phần thực hiện được kiểm chứng |
| P2 | Đầu ra/năng lực hỗ trợ đề xuất | Ánh xạ/phân công, quyền và đường công việc được xác minh theo phạm vi |
| P3 | Đầu ra hỗ trợ đo đề xuất | Lịch sử cấp đầu, mốc giao/bắt đầu và phép đối soát có định nghĩa |

R3 là điều kiện nghiệp vụ cần bảo vệ, không phải thứ được đánh đổi lấy B2. P3 giúp biết kết quả và xử lý sai; bản thân báo cáo không tự làm R1/R2 tốt hơn nếu không có hành động tương ứng.

### 6.3. Sơ đồ mẫu

```mermaid
flowchart LR
    P1["P1: Quy tắc và phần thực hiện có nguồn"] --> C1["C1: Dùng đúng tiền đề và quy tắc"]
    P2["P2: Ánh xạ, quyền và đường công việc phù hợp"] --> C2["C2: Chuyển đầu ra thành phân công đúng"]
    P2 --> C3["C3: Tiếp cận việc và tiếp nhận ngoại lệ"]
    C1 --> R3["R3: Giữ điều kiện tiền và chứng từ"]
    C1 --> J1["Cùng cần có cho R1"]
    C2 --> J1
    J1 --> R1["R1: Giao đúng cấp lần đầu"]
    C3 --> R2["R2: Công việc được tiếp nhận và bắt đầu"]
    R1 --> B1["B1: Giảm chuyển lại do sai cấp"]
    R1 -. "có thể góp phần; cần kiểm tra" .-> B2["B2: Giảm phần chờ được định nghĩa"]
    R2 --> B2
    B1 --> V1["V1: Công việc đáng tin cậy, ít chờ và xử lý lại"]
    B2 --> V1
    P3["P3: Lịch sử và phép đo có căn cứ"] -. "cung cấp bằng chứng" .-> R1
    P3 -. "cung cấp bằng chứng" .-> R2
```

**Chú giải:** mũi tên liền là liên kết đóng góp kỳ vọng cần kiểm chứng, không tự là quan hệ đã chứng minh. Mũi tên đứt được ghi nghĩa cụ thể: góp phần có điều kiện hoặc cung cấp bằng chứng. Nút “cùng cần có” thể hiện C1/C2 là các phần cần phối hợp trong mô hình này; còn dữ kiện đầu vào và phạm vi cũng phải phù hợp.

Bản đồ giản lược để đọc. Nó không khẳng định C1/C2 là toàn bộ điều kiện đủ của mọi hệ thống thật. Cần bảng liên kết để giữ các giả định còn lại.

### 6.4. Giải thích các liên kết quan trọng

| Liên kết | Cơ chế kỳ vọng | Điều kiện và bằng chứng cần có |
|---|---|---|
| P1 → C1 | Quy tắc rõ và phần thực hiện phù hợp giúp đường xử lý áp dụng đúng | Đường thật dùng đúng phiên bản; quan sát tiền/chứng từ và dưới/bằng/trên ngưỡng |
| P2 → C2 | Ánh xạ đúng giữ nguyên nghĩa cấp được chọn khi giao thật | Đầu ra và cấp giao thật nối được cùng phiếu/bộ; không chỉ nhìn nhãn màn hình |
| C1/C2 → R1 | Quyết định đúng và chuyển đúng có thể tạo giao đầu đúng khi đủ tiền đề | Đầu vào xác minh, lịch sử đầu và các đường liên quan được kiểm tra |
| R1 → B1 | Ít giao sai có thể giảm việc chuyển lại vì lý do đó | Có công việc chuyển lại do sai trong đường cơ sở; nguồn phân biệt lý do và thao tác |
| C3 → R2 | Tiếp cận được việc và trách nhiệm rõ giúp có khả năng bắt đầu | Quyền, khả năng tiếp nhận, tải và phụ thuộc thực tế phù hợp |
| R1/R2 → B2 | Giảm đường vòng và tiếp nhận phù hợp có thể giảm một phần chờ | Định nghĩa chờ đúng câu hỏi, có mốc và mức bao phủ; không coi mọi chờ do sai cấp |
| P3 → bằng chứng | Lịch sử/mốc/định nghĩa cho phép nhìn kết quả và chỗ cần hành động | Nguồn có nghĩa, khóa nối, mức xác minh và người sử dụng kết quả |

Ở R1 → B1, nếu trước đó không có việc chuyển lại vì sai, chưa có căn cứ dự báo một lượng giảm cụ thể. Có thể vẫn có giá trị giữ đúng quy tắc, nhưng không tự tạo một khoản tiết kiệm không tồn tại.

### 6.5. Hai chỗ chuỗi có thể đứt

**Tình huống mô phỏng A:** phần chọn cấp trả giám đốc tại đúng 20 triệu, nhưng ánh xạ sang phân công thật là trưởng bộ phận. P1/C1 có thể phù hợp trong ca, C2/R1 không đáp ứng. Không tuyên bố B1 đã có chỉ vì bảng quyết định đúng.

**Tình huống mô phỏng B:** mọi phiếu trong mẫu được giao đúng nhưng người nhận chưa có điều kiện tiếp nhận phù hợp. R1 đạt trong mẫu chưa tự làm R2/B2 xuất hiện.

Hai tình huống giúp kiểm tra bản đồ, không phải kết quả kiểm thử hệ thật. Cần xác minh nguồn trước mọi kết luận nguyên nhân.

### 6.6. Đưa tác dụng phụ vào mô hình

| Đường mong muốn | Nguy cơ hoặc hệ quả cần theo dõi |
|---|---|
| Giảm chờ | Bỏ kiểm tra tiền/chứng từ hoặc giao sai để tạo mốc nhanh |
| Giảm chuyển lại | Không ghi/không nhận lỗi chuyển lại, làm số thấp giả |
| Chuẩn hóa luồng | Một nhóm không có quyền/dữ liệu để tiếp tục |
| Tăng kiểm soát | Thêm thao tác hoặc chuyển gánh nặng sang người gửi/hỗ trợ |
| Thu lịch sử/đo lường | Chi phí ghi nhận và chất lượng dữ liệu không đáp ứng mục đích |

Đây là nguy cơ cần kiểm tra. Nếu có bằng chứng tác động bất lợi, ghi nút/phát hiện riêng cùng nhóm chịu ảnh hưởng; không xóa nó khỏi bản đồ để đường lợi ích chỉ còn tích cực.

## 7. Gắn mỗi nút lợi ích với bằng chứng

### 7.1. Đầu ra được nghiệm thu không thay phép đo kết quả

Có thể cần ba lớp bằng chứng:

| Lớp | Ví dụ | Giới hạn |
|---|---|---|
| Đầu ra/năng lực | Có bảng quy tắc, bản cấu hình, quyền và hướng dẫn được kiểm chứng | Chưa chứng minh công việc thật đã đổi |
| Cách làm/kết quả | Đường xử lý giữ tiền đề, giao đầu đúng, người nhận bắt đầu | Chưa tự chứng minh mức cải thiện so trước hoặc toàn giá trị |
| Lợi ích/giá trị | Mức xử lý lại/chờ thay đổi trong tập so sánh phù hợp, tác dụng phụ được xem | Cần giới hạn về bối cảnh và quy nguyên nhân |

Một ca UAT đạt có thể hỗ trợ bằng chứng hành vi trong ca/bộ đó. Nó không thay dữ liệu vận hành để ước lượng lợi ích theo thời gian hoặc số lượng toàn phạm vi.

### 7.2. Thẻ lợi ích rút gọn

Ví dụ thẻ cho **B2 — giảm phần chờ**, vẫn là hồ sơ đề xuất học tập:

| Mục | Nội dung |
|---|---|
| Nhóm hưởng lợi | Người có công việc cần được tiếp nhận; xác nhận nhóm/phạm vi thực tế |
| Cải thiện kỳ vọng | Giảm khoảng chờ được định nghĩa, đồng thời giữ điều kiện và cấp đúng |
| Chỉ số | Chờ từ phân công lần đầu tới người nhận đầu bắt đầu, đọc cùng phần mở/chưa biết |
| Đường cơ sở | Chưa có dữ liệu thật; cần thu theo cùng định nghĩa |
| Mục tiêu/mốc | Chưa xác lập; không có SLA trong đầu vào |
| Liên kết | R1/R2; R1 chỉ góp phần có điều kiện, chưa chắc quyết định mọi chờ |
| Điều kiện | Quyền, tiếp cận việc, khả năng tiếp nhận, dữ liệu và trách nhiệm có căn cứ |
| Tác dụng phụ | Sai cấp, bỏ tiền đề, việc chuyển/sửa lại hoặc gánh nặng ở nhóm khác |
| Chủ lợi ích | Cần được chỉ định/xác nhận theo cơ chế tổ chức |
| Nguồn đo/người cung cấp | Cần nguồn mốc và người giữ dữ liệu thực tế |
| Trạng thái | Kỳ vọng, chưa xác minh hiện thực hóa |

Nếu mục tiêu thực sự là tới **đúng cấp bắt đầu**, phải sửa thẻ ngay từ định nghĩa và thu dữ kiện tương ứng, giữ phiên bản. Không dùng tên “giảm chờ” rộng để đổi phép đo sau khi biết kết quả.

### 7.3. Định nghĩa hai chỉ số của tình huống

**Tỷ lệ sai cấp lần đầu:**
- Mẫu số là phiếu tiền nguyên dương, đã xác nhận đủ chứng từ và có cấp giao đầu thực tế đã xác minh.
- Tử số là phiếu trong mẫu số có cấp giao đầu khác cấp đúng theo nguồn.
- Giữ sai cấp đầu dù sau đó chuyển đúng.
- Tiền không hợp lệ hoặc thiếu chứng từ nhưng vẫn chọn/giao cấp báo riêng.
- Phiếu đủ điều kiện nhưng chưa biết cấp đầu báo cùng mức xác minh.
- Mẫu số 0 không tự là 0% sai.

**Chờ hoàn tất:**

```text
Chờ hoàn tất = Mốc người nhận đầu bắt đầu − Mốc phân công lần đầu
```

Phạm vi minh họa là phiếu đã xác nhận tiền nguyên dương và đủ chứng từ:
- Hai mốc phù hợp: khoảng chờ đã hoàn tất.
- Xác nhận chưa bắt đầu tại mốc chốt: tuổi chờ mở báo riêng.
- Chưa xác minh bắt đầu hay chưa: chưa xác định.
- Thiếu mốc giao: chưa đủ dữ kiện.
- Không dùng giờ sao chép thay giờ nghiệp vụ.

Khoảng chờ hoàn tất chưa có nghĩa phiếu đã được duyệt xong. B1 về giảm việc chuyển lại còn cần dữ kiện chuyển lại và lý do/công việc, chưa suy ra toàn bộ từ tỷ lệ sai cấp.

### 7.4. Dữ liệu giả lập để kiểm tra cách đọc bản đồ

Cùng ngày/cùng quy ước, mốc chốt **10:00**. Mỗi dòng là một phiếu duy nhất. Bảng này chỉ là **một tập quan sát mẫu**, chưa có đường cơ sở trước/sau và không phải kết quả chạy phần mềm thật.

| Phiếu | Tiền VND | Chứng từ | Cấp giao đầu | Giao đầu | Người nhận đầu bắt đầu |
|---|---:|---|---|---|---|
| M01 | 19.999.999 | Đủ | Trưởng bộ phận, đã xác minh | 09:00 | 09:06 |
| M02 | 20.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:10 | 09:14 |
| M03 | 30.000.000 | Đủ | Giám đốc, đã xác minh | 09:20 | Xác nhận chưa bắt đầu tại 10:00 |
| M04 | 5.000.000 | Đủ | Trưởng bộ phận, đã xác minh | 09:30 | Chưa xác minh |
| M05 | 25.000.000 | Thiếu | Giám đốc, đã xác minh | 09:15 | 09:18 |
| M06 | 0 | Đủ | Trưởng bộ phận, đã xác minh | 09:05 | 09:09 |
| M07 | 18.000.000 | Đủ | Chưa xác minh | Chưa xác minh | Chưa xác minh |

Đủ điều kiện nghiệp vụ: M01–M04/M07, **5 phiếu**. Trong đó:
- Cấp giao đầu xác minh M01–M04: **4/5 = 80%**.
- M02 sai cấp đầu: **1/4 = 25%** trên phần đủ bằng chứng.
- M07 chưa biết, không tự coi đúng.
- Chờ hoàn tất M01 **6 phút**, M02 **4 phút**: trung bình **5 phút trên 2 phiếu**.
- M03 mở **40 phút**; M04/M07 chưa đủ dữ kiện chờ.
- M05 vi phạm chứng từ; M06 vi phạm tiền, báo riêng.

### 7.5. Tập này kiểm chứng được nút nào?

| Nút/đường bản đồ | Có thể nói | Chưa thể nói |
|---|---|---|
| R1 | Trong phần xác minh có một ca sai cấp đầu | Toàn nguồn đúng, hoặc tỷ lệ sai đã giảm |
| R3 | Có vi phạm tiền/chứng từ trong mẫu | Các đường thực hiện khác đều sai hoặc cùng nguyên nhân |
| R2/B2 | Có hai khoảng hoàn tất, một mở và phần chưa biết | Chờ đã giảm hoặc đạt mục tiêu |
| B1 | Cần xem hậu quả chuyển lại của ca sai | Đã giảm công việc chuyển lại, hoặc có bao nhiêu phút lao động được giải phóng |
| P3 | Tập cho thấy mức bao phủ cần được báo | Nguồn dữ liệu thật đã được triển khai đủ |

Bản đồ giúp đặt câu hỏi khi thiếu bằng chứng. Nó không tự lấp chỗ trống bằng việc mũi tên đã được thống nhất.

Một đoạn báo cáo phù hợp:

> Tập giả lập có bằng chứng R1/R3 chưa đáp ứng ở một số ca và phần dữ liệu còn chưa xác minh. Chưa có đường cơ sở, mục tiêu hoặc tập so sánh để kết luận B1/B2 đã hiện thực hóa. Cần giữ các vi phạm, bổ sung nguồn và kiểm tra các liên kết liên quan trước khi đánh giá lợi ích.

### 7.6. Giữ các mốc khác nhau khi chuyển lại

Giả sử riêng M02 được giao lại đúng lúc **09:20**, người đúng cấp bắt đầu **09:27**:
- Giao đầu tới người nhận đầu bắt đầu: **4 phút**.
- Giao đầu tới đúng cấp bắt đầu: **17 phút**.
- Giao lại tới đúng cấp bắt đầu: **7 phút**.

Sai cấp đầu vẫn nằm trong tử số. Không thay lịch sử bằng trạng thái đã sửa. Ba khoảng có thể phục vụ ba câu hỏi; nếu bản đồ hứa giảm thời gian tới đúng cấp thì chỉ số 4 phút chưa bao phủ kết quả đó.

Đây là ví dụ vì sao lợi ích phải được định nghĩa đúng công việc, không chỉ gắn tên “thời gian chờ” lên một biểu đồ.

## 8. Trách nhiệm hiện thực hóa lợi ích

### 8.1. Chủ đầu ra không tự là chủ lợi ích

| Phần việc | Trách nhiệm cần xác định |
|---|---|
| Tạo/kiểm chứng đầu ra | Bàn giao phần thực hiện phù hợp yêu cầu và phạm vi |
| Thay đổi cách làm | Đảm bảo nhóm thực sự có điều kiện chuyển công việc |
| Chủ lợi ích | Giữ kết quả cần đạt, điều phối phụ thuộc và theo dõi tới lúc có bằng chứng |
| Giữ chỉ số/dữ liệu | Định nghĩa, nguồn, chất lượng, phiên bản và phát hành kết quả |
| Xác nhận nghiệp vụ | Làm rõ ý nghĩa, quy tắc và tác động |
| Quyết định | Chấp thuận phạm vi/đánh đổi/hành động theo quyền thực tế |

Một người có thể làm nhiều phần nếu tổ chức phân công phù hợp. Không tự gán BA, trưởng bộ phận hoặc giám đốc duyệt phiếu là người phê duyệt benefits map; cấp duyệt giao dịch và quyền quyết định lợi ích là hai trách nhiệm khác nhau.

BA thường giúp xây mô hình, làm rõ giả định, nối hồ sơ và thu bằng chứng. Người tạo sơ đồ không tự nhận quyền sửa quy tắc hoặc quyết định mọi hành động.

### 8.2. Lợi ích tiếp tục sau bàn giao dự án

Có thể cần:
- Đầu mối nhận số liệu/khoảng thiếu sau triển khai.
- Trách nhiệm giữ thay đổi cách làm và xử lý ngoại lệ.
- Nguồn lực thu/xác minh dữ liệu.
- Cách cập nhật thẻ lợi ích và bản đồ.
- Điều kiện xem lại nếu người dùng, tải hoặc phạm vi đổi.

Không cho rằng lợi ích “tự chạy” khi đội dự án kết thúc. Trách nhiệm phải được người nhận xác nhận, có quyền/năng lực phù hợp và liên kết tới phần việc còn mở.

### 8.3. Bản đồ giúp phát hiện trách nhiệm bị bỏ trống

Nếu P1/P2 có người thực hiện nhưng C3 chưa có người giữ, chuỗi R2/B2 có thể thiếu điều kiện. Nếu P3 có người xuất báo cáo nhưng không ai dùng nó để xử lý sai, đường phản hồi tới kết quả chưa rõ.

Ghi đúng khoảng trống. Không điền tên nhóm bất kỳ để sơ đồ hoàn chỉnh; cần xác nhận theo cơ chế tổ chức.

## 9. Dùng bản đồ để xem xét phạm vi và giá trị

### 9.1. Khi một hạng mục bị đề xuất cắt

Lần theo:
1. Hạng mục tạo đầu ra/năng lực nào?
2. Nút thay đổi nào phụ thuộc vào nó?
3. Có đường thay thế hợp lệ không, cần điều kiện gì?
4. Lợi ích nào còn khả thi, lợi ích nào cần sửa dự báo?
5. Tác dụng phụ/rủi ro và dữ liệu đo có bị ảnh hưởng?
6. Ai cần xem xét quyết định theo cơ chế thực tế?

Ví dụ cắt lịch sử cấp đầu có thể không làm màn hình chọn cấp dừng ngay, nhưng làm khó việc đo sai cấp đầu và xử lý lịch sử. Không gọi P3 vô ích chỉ vì nó không trực tiếp phân công.

Bản đồ cung cấp căn cứ xem xét, không tự chứng minh mọi hạng mục phải được giữ hoặc cho phép cắt. Nếu nguồn lực có hạn, cần phân tích phương án và quyết định cụ thể.

### 9.2. Tránh cộng trùng giữa lợi ích trung gian và cuối

Một đường có thể là:

```text
Giảm sai cấp đầu
      -> giảm chuyển lại do sai
      -> giảm thao tác sửa lại
      -> có thể tăng năng lực cho công việc khác
```

Đó có thể là các kết quả/cách quan sát cùng chuỗi, chưa phải bốn khoản độc lập để cộng tiền.

Nếu một lần sửa lại tiết kiệm thời gian đã được tính ở lợi ích thao tác, không tính lại chính phút đó dưới “năng suất” mà không chứng minh phần khác. Có thể báo nhiều chỉ số để hiểu chuỗi, nhưng phải kiểm soát tổng hợp giá trị.

Nếu nhiều đầu ra cùng góp vào một lợi ích, cũng không gán 100% khoản lợi ích cho từng đầu ra rồi cộng lại. Bản đồ không tự cung cấp tỷ lệ phân bổ đóng góp.

### 9.3. Không quy thời gian chờ thành tiết kiệm tiền tùy ý

Giảm chờ có thể có giá trị với người dùng nhưng không tự là giảm thời gian lao động. Muốn quy tiền cần biết:
- Thời gian hoạt động thật hay chỉ khoảng chờ.
- Nhóm nào nhận giá trị.
- Khối lượng và nguồn đơn giá.
- Khả năng hiện thực hóa thành tiền/năng lực.
- Chi phí duy trì, công việc chuyển sang nơi khác.
- Nguy cơ đếm hai lần.

Dữ kiện bài chưa có các yếu tố này, nên không tính ROI hay lợi ích tài chính. Không ghi “phi tài chính” như một cách né định nghĩa và bằng chứng: cải thiện vẫn cần được mô tả đủ cụ thể để đánh giá.

### 9.4. Khi lợi ích chưa xuất hiện

Dùng bản đồ để hỏi:
- Đầu ra đã có đúng bộ/phạm vi chưa?
- Thay đổi cách làm có thật sự diễn ra không?
- Điều kiện cần nào còn thiếu?
- Kết quả quan sát có đúng phép đo không?
- Giả thuyết nối kết quả với lợi ích có được ủng hộ?
- Bối cảnh/tác dụng phụ nào đang hạn chế giá trị?

Không tự hạ mục tiêu hoặc thêm tính năng để xử lý mọi khoảng thiếu. Nếu chưa có mục tiêu/đường cơ sở thật, trước hết cần làm rõ phần đó để tránh gọi sai mức đạt.

### 9.5. Cập nhật mô hình khi có bằng chứng mới

Giữ phiên bản:
- Mối nối được thêm/bỏ hoặc đổi phạm vi.
- Giả định được ủng hộ, phản bác hoặc còn chưa biết.
- Lợi ích kỳ vọng, quan sát sơ bộ và phần đã đủ bằng chứng theo tiêu chí thực tế.
- Nguồn đo/mức bao phủ thay đổi.
- Tác động bất lợi hoặc lợi ích mới.
- Trách nhiệm và việc tiếp theo.

Không đổi lịch sử dự báo để giống kết quả rồi nói dự báo đúng. Cũng không coi bản đồ ban đầu sai hoàn toàn chỉ vì một liên kết cần sửa; đó là mô hình cần được học và kiểm chứng.

## 10. Các benefits map nhỏ cho tình huống độc lập

Không ghép các ca sau thành một quy trình hoặc một dự án. Chúng giúp thực hành cùng cách hỏi với đối tượng và căn cứ khác nhau.

### 10.1. Hoàn tiền: kiểm soát tác động duy nhất trước khi nói lợi ích

Dữ kiện riêng:
- Đơn hàng **900.000 đồng**.
- Hai yêu cầu hoàn nghiệp vụ riêng **300.000** và **200.000 đồng**.
- Yêu cầu thứ hai truyền hai lần.

Kết quả đúng là tổng hoàn duy nhất **500.000 đồng**, còn **400.000 đồng**. Lần truyền lại không tạo yêu cầu hoàn thứ ba.

Một chuỗi **đề xuất giả lập**:

```text
Nhận diện yêu cầu mới/lặp có căn cứ + trạng thái tác động có thể đối soát
    -> cùng ý định truyền lại không tạo tác động mới
       và yêu cầu mới hợp lệ vẫn được xử lý riêng
    -> kết quả hoàn và số dư nghiệp vụ phù hợp
    -> có thể giảm sai lệch/việc xử lý lại do trùng
    -> đóng góp vào xử lý hoàn đáng tin cậy
```

Điều kiện:
- Khóa kỹ thuật/hợp đồng thử lại chưa được cung cấp; phải làm rõ.
- Nguồn tiếp nhận, trạng thái và tác động thật cần được phân biệt.
- Màn hình tổng đúng chưa tự chứng minh mọi tác động bên ngoài đúng.
- Ba dòng truyền không tự là ba khoản hoàn.
- Yêu cầu đang dở không được tự coi thất bại rồi phát lại.

**Tác dụng phụ cần kiểm tra:** cơ chế khử trùng gộp nhầm yêu cầu mới. Không dùng số tiền làm khóa duy nhất; hai yêu cầu mới có thể cùng giá trị. SUM(DISTINCT số tiền) có thể cho 500.000 trong mẫu nhưng không chứng minh nhận diện đúng.

Giữ đúng 500.000/400.000 là bằng chứng kết quả của đơn mẫu nếu đã đối soát tác động. Chưa có đường cơ sở, tần suất trùng hoặc công việc sửa lại để định lượng lợi ích giảm sai lệch. Không lấy 200.000 của lần truyền lại làm khoản tiết kiệm đã hiện thực hóa khi chưa biết hệ từng tạo tác động trùng hay chưa.

### 10.2. Giao hàng: từ khả năng đối soát tới giá trị cần chứng minh

Dữ kiện riêng: sự kiện API có thể **sai thứ tự, gửi trùng hoặc thất lạc**; đối soát theo **mã vận đơn + mã sự kiện**.

Chuỗi đề xuất học tập:

```text
Giữ khóa ghép, lịch sử và mức bao phủ có nghĩa
    -> phân biệt lần nhận, sự kiện duy nhất và khóa chưa khớp
    -> phát hiện/tiếp nhận sai lệch đúng đối tượng
    -> có thể giảm thời gian tìm kiếm và xử lý lại do đối soát sai
    -> đóng góp vào thông tin vận chuyển đáng tin cậy
```

Khả năng phát hiện chưa tự làm sai lệch được xử lý. Cần người nhận, nguồn xác minh và hành động theo quyền. Bản đồ phải giữ mắt xích đó nếu muốn hứa lợi ích xử lý nhanh hơn.

**Ví dụ giả lập độc lập:** nguồn xác nhận ba khóa (VA, E1), (VA, E2), (VB, E1). Đích có hai bản cùng nội dung của (VA, E1) và một bản (VB, E1); phạm vi chuyển phải bao phủ cả ba.

Đích có **2 khóa duy nhất**, thiếu **(VA, E2)**. Ba lần nhận không phải ba sự kiện duy nhất. Không gộp hai vận đơn vì cùng E1.

Chưa có nghĩa thứ tự E1/E2 hoặc quy tắc trạng thái, nên không tự nối “đối soát khóa” thẳng tới “trạng thái cuối chắc chắn đúng”. Không lấy bản nhận sau làm đúng chỉ vì tới sau. Chưa thấy ở đích không phủ nhận sự kiện đã có ở nguồn.

Bài chưa có dãy trạng thái, SLA hoặc cơ chế phát lại. Chưa có số thao tác/đường cơ sở để tuyên bố giảm chi phí tìm sự kiện. Giữ các khoảng thiếu đó trên thẻ lợi ích.

### 10.3. Hai phương án CRM: so phương án qua đường giá trị tương đương

Fit-Gap so sánh **hai phương án CRM**. Chưa có hồ sơ, kết quả lựa chọn hoặc dữ liệu vận hành trong đầu vào; không tự chọn phương án thắng.

Có thể lập cùng một khung câu hỏi cho từng phương án:

```text
Đầu ra/năng lực của phương án
    + dữ liệu, quyền và thay đổi công việc cần có
    -> công việc người dùng thay đổi thế nào
    -> kết quả nào có thể quan sát
    -> lợi ích nào, cho nhóm nào, với điều kiện và chi phí gì
```

Điểm Fit-Gap cao là thông tin mức đáp ứng theo tiêu chí có nguồn; chưa tự là lợi ích đã có. Một phương án có tính năng nhưng cần nhiều việc hợp nhất dữ liệu hoặc thay mô hình vận hành phải giữ phụ thuộc đó.

Không lấy “có CRM” làm nút lợi ích cuối. Không lấy số tài khoản/đăng nhập làm bằng chứng đủ của giá trị công việc. Nếu một liên kết chưa có bằng chứng, ghi giả định thay vì điền tỷ lệ tiết kiệm tự chọn.

Hai sơ đồ phương án có thể cùng góp vào một mục tiêu nhưng khác đường, điều kiện và chi phí. Không cộng lợi ích của hai phương án thay thế nhau như thể cả hai đều được triển khai.

### 10.4. Ba hồ sơ nhà cung cấp: sàng lọc là điều kiện cần giữ

Bài lựa chọn nhà cung cấp có **ba hồ sơ độc lập với hai CRM**. Bên **chưa chứng minh đủ điều kiện phải bị loại trước chấm điểm** trong phạm vi đang xét.

Chuỗi đề xuất:

```text
Nguồn điều kiện + hồ sơ/phiên bản + bước xác minh có trách nhiệm
    -> chỉ hồ sơ đã chứng minh đủ mới vào chấm
    -> so điểm trên tập đủ điều kiện theo tiêu chí có nguồn
    -> quyết định có căn cứ hơn trong phạm vi đánh giá
```

Không nối “chấm được cả ba” tới “quyết định tốt hơn” khi một hồ sơ chưa đủ điều kiện. Điểm cao không bù điều kiện bắt buộc.

Trạng thái chưa chứng minh không tự là đã đạt. Nếu có cơ chế bổ sung, phải xác minh hoàn tất trước chấm theo phạm vi thực tế; không tự thêm một danh mục tài liệu hoặc thời hạn.

Bản đồ giúp thấy vì sao một đầu ra “bảng điểm” không đủ: thiếu nguồn điều kiện hoặc bỏ bước sàng lọc có thể làm kết quả bảng điểm không phù hợp. Tuy nhiên, không tự tuyên bố phương án được chọn sẽ tạo giá trị vận hành nếu chưa có bằng chứng tiếp theo.

Ba hồ sơ không phải ba CRM; không tạo mẫu số chung năm lựa chọn.

## 11. Những lỗi làm benefits map mất tác dụng

| Lỗi | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Đổi tên tính năng thành lợi ích | Không biết công việc thực tế phải đổi gì | Nối qua cách dùng, kết quả và nhóm hưởng lợi |
| “Có hệ thống → tăng giá trị” | Bỏ quyền, dữ liệu, hành vi và phụ thuộc | Giải thích từng liên kết quan trọng |
| Mọi mũi tên đều được coi là chắc chắn | Che giả định | Ghi cơ chế, điều kiện và bằng chứng |
| Có nhiều mũi tên nhưng không rõ cùng cần hay thay thế | Hiểu sai tính khả thi | Dùng nút điều kiện hoặc bảng liên kết |
| Bản đồ chỉ có kỹ thuật | Thay đổi vận hành bị bỏ trống | Thêm cách làm, trách nhiệm, chuyển đổi và tiếp nhận |
| Báo cáo được gọi là lợi ích tự động | Đo được nhưng không ai hành động | Nêu người dùng kết quả và vòng phản hồi |
| Dùng chỉ số dễ lấy thay kết quả | Số hoạt động đẹp nhưng chưa có giá trị | Thiết kế phép đo gần lợi ích, giữ giới hạn |
| Giữ mỗi nhóm được lợi | Che gánh nặng chuyển nơi khác | Ghi nhóm chịu ảnh hưởng và tác dụng phụ |
| Cộng lợi ích trung gian/cuối của cùng phút thao tác | Phóng đại tổng | Theo dõi chuỗi, kiểm tra trùng khi tổng hợp |
| Quy chờ giảm thành tiền không có nguồn | Nhầm trải nghiệm với lao động tiết kiệm | Phân tích giá trị riêng khi đủ dữ kiện |
| Đầu ra xong thì đóng lợi ích | Chưa quan sát kết quả sau sử dụng | Giữ chủ lợi ích và kế hoạch bằng chứng |
| Cắt hạng mục đo vì không tạo giao dịch | Mất khả năng biết lợi ích | Lần theo phụ thuộc và yêu cầu bằng chứng |
| Sửa mục tiêu/bản đồ để khớp số sau | Mất bài học về giả thuyết ban đầu | Giữ phiên bản và lý do cập nhật |
| Gộp mọi tình huống học tập thành một dự án | Tạo quan hệ không có căn cứ | Giữ ca độc lập, chỉ nối khi có bằng chứng thật |

## 12. Bài tập thực hành

Các bài là giả lập. Hãy làm trước khi xem mục 13. Không cộng dồn các tập độc lập.

### Bài 1. Phân loại nút và sửa một chuỗi nhảy cóc

Nhóm đề xuất:

> “Hoàn thành bảng DMN → giảm chờ → tiết kiệm tiền.”

Danh sách thông tin họ đang có:
- Quy tắc tiền/chứng từ và ngưỡng như mục 6.1.
- Chưa có đường cơ sở chờ hoặc sai cấp.
- Chưa xác minh đường thực hiện có dùng bảng hay không.
- Chưa biết đầu ra chọn cấp có chuyển thành phân công thật đúng không.
- Chưa có dữ liệu thao tác, đơn giá hoặc quyền hiện thực hóa tiết kiệm.

Hãy:
1. Phân loại “hoàn thành bảng DMN”, “giảm chờ”, “tiết kiệm tiền”.
2. Viết chuỗi đầy đủ hơn tới một lợi ích có nghĩa, không hứa con số.
3. Nêu ít nhất bốn giả định/điều kiện cần kiểm tra.
4. Giải thích vì sao chưa được quy tiền.
5. Nêu một chỉ số kết quả và một tác dụng phụ phải đọc cùng.

### Bài 2. Làm rõ điều kiện “cùng cần có”

Trong mô hình giả lập:
- Phần chọn cấp trả giám đốc cho phiếu đủ điều kiện đúng 20 triệu.
- Ánh xạ ở bước phân công đưa đầu ra đó sang trưởng bộ phận.
- Có dashboard hiển thị tỷ lệ, nhưng chưa rõ nguồn cấp đầu.
- Nhóm muốn đánh dấu lợi ích “giảm chuyển lại” đã hiện thực hóa vì quy tắc đã đúng.

Hãy:
1. Nêu mắt xích nào có bằng chứng phù hợp và mắt xích nào không đáp ứng/chưa xác minh.
2. Vẽ bằng chữ hoặc bảng các điều kiện cần phối hợp để R1 giao đầu đúng.
3. Viết lại trạng thái B1.
4. Nêu bằng chứng cần có để đánh giá giảm chuyển lại.
5. Giải thích vì sao bảng dashboard không tự tạo lợi ích đó.

### Bài 3. Đọc dữ liệu và giới hạn của map

Dùng M01–M07 ở mục 7.4, không có thêm dữ kiện:
1. Tính sai cấp đầu trên phần đủ bằng chứng và mức xác minh.
2. Tính chờ hoàn tất, phần mở và chưa biết.
3. Báo M05/M06.
4. Nêu nút R1/R3 được dữ kiện nói gì.
5. Có được kết luận B1/B2 giảm so trước hoặc đạt mục tiêu không?
6. Dùng các mốc bổ sung M02 ở mục 7.6 để nêu ba khoảng và liên hệ định nghĩa B2.

### Bài 4. Trách nhiệm và cộng trùng

Nhóm có:
- Người thực hiện tính năng P1/P2.
- Người xuất báo cáo P3.
- Chưa có ai nhận trách nhiệm C3 hoặc theo dõi B2 sau dự án.
- Dự kiến cùng một việc chuyển lại giảm tạo 30 phút thao tác tiết kiệm trong một tập giả lập đã xác minh.
- Họ muốn cộng “30 phút giảm sửa lại” với “30 phút tăng năng suất” và “30 phút giảm chuyển việc”, dù cả ba đều chỉ cùng 30 phút ban đầu.

Hãy:
1. Nêu khoảng trống trách nhiệm và rủi ro đối với bản đồ.
2. Phân biệt chủ đầu ra, chủ thay đổi cách làm và chủ lợi ích.
3. Giải thích lỗi cộng 90 phút.
4. Nêu cách giữ nhiều chỉ số mà không cộng trùng giá trị.
5. Nếu cắt P3, cần hỏi gì trước quyết định?

Số 30 phút ở đây là **thao tác chủ động giả lập đã được xác minh**, độc lập với bảng chờ M; không quy ra tiền.

### Bài 5. Lập một đường lợi ích cho mỗi ca độc lập

**a. Hoàn tiền:** đơn 900.000, hai yêu cầu riêng 300.000/200.000, yêu cầu thứ hai truyền hai lần. Viết chuỗi năng lực → cách xử lý → kết quả → lợi ích kỳ vọng. Giữ kết quả tổng/còn, điều chưa biết về nhận diện và một tác dụng phụ.

**b. Giao hàng:** sự kiện sai thứ tự, trùng, thiếu; khóa mã vận đơn + mã sự kiện. Viết chuỗi đối soát tới giá trị và chỉ ra mắt xích xử lý sai lệch. Có được nối thẳng “khớp số dòng” tới “trạng thái cuối đúng” không?

**c. CRM:** hai phương án Fit-Gap, chưa chọn. Nêu cách dùng benefits map để so mà không cộng lợi ích của hai phương án thay thế.

**d. Nhà cung cấp:** ba hồ sơ riêng, một hồ sơ chưa chứng minh đủ điều kiện. Nhóm đặt nút kết quả “cả ba đều được chấm”. Hãy sửa nút và giải thích điều kiện không được bù bằng điểm.

## 13. Gợi ý tự đối chiếu

### Bài 1

- “Hoàn thành bảng DMN”: đầu ra.
- “Giảm chờ”: lợi ích kỳ vọng nếu định nghĩa đúng phạm vi, nhóm và cách đánh giá; chưa có bằng chứng đã giảm.
- “Tiết kiệm tiền”: lợi ích tài chính đang được khẳng định khi chưa đủ căn cứ.

Chuỗi có thể sửa:

```text
Quy tắc có nguồn và phần thực hiện phù hợp
    + đường thật dùng đúng phiên bản, dữ kiện và tiền đề
    + ánh xạ/phân công đúng
    -> giao đầu đúng cấp khi đủ điều kiện
    -> có thể giảm việc chuyển lại do sai cấp
    -> đóng góp vào công việc đáng tin cậy và ít xử lý lại
```

Đường giảm chờ cần thêm giả thuyết về việc tiếp nhận/bắt đầu và khả năng tiếp cận công việc. Giao đúng không tự giải quyết mọi nguyên nhân chờ.

Các điều kiện cần kiểm tra gồm: đúng quy tắc/phiên bản; đúng đầu vào ở thời điểm giao; đường thực tế sử dụng phần đó; giữ thứ tự tiền/chứng từ; ánh xạ đúng; người nhận tiếp cận được; có nguồn hành vi đầu và mốc; có đường cơ sở công việc chuyển lại/chờ.

Chưa có dữ liệu thao tác, đơn giá, khối lượng hoặc khả năng hiện thực hóa tài chính nên không quy tiền. Thời gian chờ không tự là lao động tiết kiệm.

Chỉ số có thể là sai cấp đầu hoặc chờ theo định nghĩa của bài. Đọc cùng vi phạm tiền/chứng từ, việc mở/chưa biết và tác dụng phụ ở hỗ trợ. Không hứa tốc độ đổi được một mức vi phạm.

### Bài 2

Phần chọn cấp đúng giám đốc trong ca đủ điều kiện được bằng chứng ủng hộ. Ánh xạ/phân công trái kết quả đó nên R1 giao đầu đúng chưa đáp ứng trong ca. Nguồn cấp đầu của dashboard chưa xác minh, nên nó chưa đủ chứng minh kết quả hoặc lợi ích.

Các phần cần phối hợp theo mô hình:
- Đầu vào và tiền đề có căn cứ.
- Chọn cấp phù hợp quy tắc.
- Đường xử lý thật dùng đúng phần đó.
- Ánh xạ/tác động phân công giữ đúng nghĩa.
- Bằng chứng cấp giao đầu để xác minh.

B1 cần ghi **lợi ích kỳ vọng, chưa có bằng chứng giảm chuyển lại**. Có thể ghi riêng phát hiện phân công sai đã biết; không lấy bảng quy tắc đúng làm trạng thái đã hiện thực hóa B1.

Cần dữ liệu đường cơ sở và sau thay đổi về công việc chuyển lại do sai cấp, cùng phạm vi, lý do, đơn vị đếm và mức bao phủ. Nếu muốn đo thao tác, cần nguồn thao tác thật. Phải xử lý các khác biệt bối cảnh trước khi quy nguyên nhân cho thay đổi.

Dashboard chỉ hỗ trợ quan sát. Không có nguồn đáng tin và hành động khi phát hiện vấn đề thì chưa hình thành đủ vòng tạo cải thiện.

### Bài 3

- Đủ điều kiện nghiệp vụ: M01–M04/M07 → **5**.
- Cấp đầu xác minh: M01–M04 → **4/5 = 80%**.
- M02 sai → **1/4 = 25%** trên phần đủ bằng chứng.
- M07 chưa biết cấp đầu, không tự coi đúng.
- Chờ hoàn tất: M01 **6 phút**, M02 **4 phút**; trung bình **5 phút trên 2 phiếu**.
- M03 mở **40 phút** tại 10:00.
- M04/M07 chưa đủ dữ kiện chờ.
- M05 vi phạm chứng từ; M06 vi phạm tiền, báo riêng.

R1 chưa đáp ứng ở M02 trong phần đã xác minh; chưa kết luận mọi phiếu khác đúng. R3 có các vi phạm quan sát ở M05/M06. Bảng không xác định cơ chế nguyên nhân từng phiếu.

Chưa có đường cơ sở hoặc mục tiêu nên không kết luận B1/B2 đã giảm hoặc đạt mức mong muốn. Có thể dùng tập để kiểm tra định nghĩa, phát hiện hành vi trái nguồn và xác định việc cần bổ sung.

Ba khoảng M02:
- Giao đầu tới người nhận đầu bắt đầu: **09:14 − 09:10 = 4 phút**.
- Giao đầu tới đúng cấp bắt đầu: **09:27 − 09:10 = 17 phút**.
- Giao lại tới đúng cấp bắt đầu: **09:27 − 09:20 = 7 phút**.

Nếu B2 dùng chờ người nhận đầu, số là 4. Nếu lợi ích hướng tới tới đúng cấp, phải thiết kế phép đo 17 hoặc 7 theo câu hỏi, không thay ngầm công thức.

### Bài 4

C3 chưa có người giữ nên các điều kiện tiếp cận/tiếp nhận việc có thể không được thực hiện hoặc duy trì. B2 chưa có chủ theo dõi sau dự án nên đầu ra hoàn tất có thể không dẫn tới thu bằng chứng và xử lý khoảng thiếu.

- Chủ đầu ra giữ phần bàn giao/thực hiện theo phạm vi.
- Chủ thay đổi cách làm giữ điều kiện chuyển công việc thực tế.
- Chủ lợi ích giữ kết quả có ý nghĩa và điều phối việc tiếp tục để đánh giá lợi ích theo trách nhiệm thực tế.

Không tự suy tên người hoặc chức danh nào phải nhận; cần xác nhận trong tổ chức.

Cộng ba nhãn thành 90 phút đã đếm cùng **30 phút** ba lần. Có thể dùng số chuyển lại, thao tác sửa và năng lực cho việc khác để hiểu chuỗi, nhưng tổng hợp giá trị phải giữ cùng đơn vị công việc và chỉ cộng các phần độc lập có căn cứ.

Trước cắt P3 cần biết lợi ích/điều kiện nào cần dữ liệu của nó, có nguồn thay thế đủ nghĩa không, chi phí/công việc thay thế, khả năng thấy sai cấp đầu và phần mở/chưa biết, cùng người xem xét quyết định. Không tự kết luận giữ hoặc cắt chỉ từ sơ đồ.

### Bài 5

**a. Hoàn tiền**

Chuỗi đề xuất:

```text
Nhận diện yêu cầu/ý định có căn cứ và biết trạng thái tác động
    -> thử lại cùng ý định không tạo tác động mới,
       yêu cầu mới riêng vẫn được xử lý
    -> tổng hoàn duy nhất 500.000, còn 400.000 trong đơn mẫu
    -> có thể giảm sai lệch và công việc xử lý lại do trùng
```

Khóa kỹ thuật/hợp đồng thử lại chưa được cho; cần làm rõ. Kiểm tra tác dụng phụ gộp nhầm yêu cầu mới, kể cả hai yêu cầu có cùng số tiền, và bỏ bước đang dở. Không gọi 200.000 truyền lại là tiền đã tiết kiệm khi chưa xác minh từng có tác động trùng.

**b. Giao hàng**

Chuỗi có thể là giữ khóa ghép/lịch sử/mức bao phủ → đối soát sự kiện duy nhất đúng phạm vi → người có trách nhiệm tiếp nhận và xử lý sai lệch → có thể giảm tìm kiếm/xử lý lại do đối soát sai → thông tin đáng tin cậy hơn.

Mắt xích tiếp nhận/xử lý cần trách nhiệm và căn cứ, không tự xảy ra từ một bảng khóa. “Khớp số dòng” không đủ vì trùng có thể bù thiếu. Trạng thái cuối cần quy tắc thứ tự và trạng thái, chưa được cung cấp; không nối thẳng như một kết luận chắc chắn.

**c. CRM**

Với mỗi phương án, dùng cùng câu hỏi về nhu cầu, kết quả, nhóm hưởng lợi, thay đổi cách làm, dữ liệu/quyền/phụ thuộc, chi phí và bằng chứng. Ghi các giả định khác nhau, chưa tự chọn phương án.

Nếu hai phương án là lựa chọn thay thế, lập kịch bản giá trị riêng; không cộng lợi ích hai phương án như đã dùng cả hai. Điểm Fit-Gap chưa là lợi ích vận hành đã hiện thực hóa.

**d. Nhà cung cấp**

Sửa nút kết quả thành **chỉ hồ sơ đã chứng minh đủ điều kiện được đưa vào chấm, theo tiêu chí/phiên bản có nguồn**. Hồ sơ chưa chứng minh đủ phải bị loại trước chấm trong phạm vi này.

Số bảng điểm hoàn tất không phải kết quả cần tối ưu bằng cách bỏ sàng lọc. Điểm cao không bù điều kiện; nếu có cơ chế bổ sung thì xác minh hoàn tất trước chấm theo thực tế. Ba hồ sơ độc lập với hai CRM.

## 14. Checklist trước khi sử dụng benefits map

- [ ] Nhu cầu và mục tiêu định hướng có nguồn, hoặc ghi rõ là đề xuất cần xác nhận?
- [ ] Nhóm hưởng lợi và nhóm có thể chịu thêm việc được nhận diện?
- [ ] Hoạt động, đầu ra, năng lực/cách làm, kết quả và lợi ích không bị nhầm?
- [ ] Không có đầu ra được tự gọi là lợi ích đã có?
- [ ] Đã kiểm tra logic đi ngược từ nhu cầu và đi xuôi từ đầu ra?
- [ ] Mỗi mũi tên quan trọng có cơ chế, điều kiện và cách kiểm chứng?
- [ ] Phần cùng cần có/thay thế/phối hợp được diễn đạt rõ?
- [ ] Phụ thuộc dữ liệu, quyền, trách nhiệm và vận hành không bị bỏ vì chỉ tập trung công nghệ?
- [ ] Đúng 20 triệu thuộc nhánh giám đốc khi đủ điều kiện?
- [ ] Tiền nguyên dương kiểm tra trước, thiếu chứng từ trả bổ sung trước chọn cấp được giữ?
- [ ] Kết quả tính và cấp phân công thật được tách?
- [ ] Chỉ số gần lợi ích có định nghĩa, nguồn và đơn vị?
- [ ] Đường cơ sở/mục tiêu chưa có được ghi đúng là chưa xác lập?
- [ ] Mức xác minh, mẫu số 0, phần mở và chưa biết được xử lý rõ?
- [ ] Lịch sử cấp đầu không bị ghi đè sau chuyển đúng?
- [ ] Chủ đầu ra, chủ thay đổi cách làm và chủ lợi ích có trách nhiệm được xác nhận?
- [ ] Trách nhiệm theo dõi tiếp sau bàn giao được giữ?
- [ ] Tác dụng bất lợi, rủi ro và chi phí được phân biệt?
- [ ] Lợi ích trung gian/cuối hoặc nhiều đầu ra góp một lợi ích không bị cộng trùng?
- [ ] Chờ không bị tự quy thành thao tác hoặc tiền?
- [ ] Bản đồ không được coi là bằng chứng nhân quả hoặc tỷ lệ phân bổ đóng góp?
- [ ] Việc xem xét cắt phạm vi lần theo cả đường lợi ích và yêu cầu bằng chứng?
- [ ] Phần giả thuyết được ủng hộ, chưa biết hoặc bị phản bác có trạng thái rõ?
- [ ] Cập nhật bản đồ/thẻ lợi ích giữ phiên bản và lý do?
- [ ] Các ca hoàn tiền, CRM, nhà cung cấp và giao hàng không bị nối thành một dự án thiếu căn cứ?
- [ ] Bản đồ không tự trao quyền triển khai, sửa dữ liệu hoặc thay quy tắc thật?

Checklist là công cụ chuẩn bị mô hình và hồ sơ; không thay quyết định lợi ích, mục tiêu hay tiêu chí nghiệm thu của tổ chức.

## Tài liệu tham khảo

- [GOV.UK Service Manual — Measuring the benefits of your service](https://www.gov.uk/service-manual/measuring-success/measuring-service-benefits): tham khảo cách nối mục tiêu, lợi ích, thay đổi và đầu ra trong benefits map.
- [Scottish Government Service Manual — Benefits management](https://servicemanual.gov.scot/benefits-management): tham khảo quan hệ giữa điều kiện tạo khả năng, thay đổi, lợi ích và trách nhiệm tiếp tục theo dõi; lưu ý tránh cộng trùng.
- Quy tắc tiền/chứng từ, dữ kiện hoàn tiền, hai CRM, ba hồ sơ nhà cung cấp và khóa đối soát giao hàng là dữ kiện học tập được cung cấp cho module. Các nút, đầu ra, chuỗi lợi ích, mã và tập số bổ sung trong bài là giả lập; không phải cam kết lợi ích, chính sách, mục tiêu hoặc bằng chứng vận hành thật.
