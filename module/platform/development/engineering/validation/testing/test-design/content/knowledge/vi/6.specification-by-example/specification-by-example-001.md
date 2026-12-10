# Khám phá quy tắc nghiệp vụ qua ví dụ cụ thể

## Mục tiêu học tập

Sau bài học, bạn có thể dùng ví dụ cụ thể để khám phá, diễn đạt và xác nhận quy tắc nghiệp vụ; phối hợp với người làm nghiệp vụ, phát triển và kiểm thử để thống nhất cách hiểu; chuyển ví dụ đã được xác nhận thành đặc tả có thể kiểm thử; và duy trì liên kết từ quy tắc đến test case và kết quả thực thi.

## 1. Specification by Example là gì?

**Specification by Example (đặc tả bằng ví dụ)** là cách làm rõ yêu cầu bằng những ví dụ cụ thể thể hiện cách hệ thống phải hành xử trong các hoàn cảnh khác nhau. Thay vì chỉ mô tả quy tắc bằng câu chữ khái quát, nhóm cùng nhau đưa ra dữ liệu đầu vào, điều kiện và kết quả mong đợi để kiểm tra xem mọi người có đang hiểu cùng một quy tắc hay không.

Một câu như “đơn hàng đủ điều kiện được miễn phí giao hàng” nghe có vẻ rõ, nhưng vẫn còn nhiều câu hỏi: đủ điều kiện theo giá trị hàng hóa hay tổng tiền? Có áp dụng cho mọi khu vực không? Giá trị đúng bằng ngưỡng có được miễn không? Giá trị được tính trước hay sau giảm giá? Ví dụ cụ thể giúp đưa các câu hỏi đó ra thảo luận.

Chẳng hạn, nhóm có thể đưa ra tình huống: “Đơn hàng ở khu vực A có giá trị hàng hóa 500.000 đồng. Phí giao hàng tiêu chuẩn là bao nhiêu?” Khi người làm nghiệp vụ trả lời, nhóm có cơ sở kiểm tra xem quy tắc ngưỡng có bao gồm giá trị bằng 500.000 đồng hay không. Một ví dụ tiếp theo ở mức 499.999 đồng giúp làm rõ phía còn lại của ranh giới.

Ví dụ không chỉ minh họa một quy tắc đã biết. Chúng còn giúp phát hiện quy tắc còn thiếu, thuật ngữ mơ hồ, ngoại lệ, mâu thuẫn và các tổ hợp điều kiện mà mô tả tổng quát chưa thể hiện.

Trong thiết kế kiểm thử, các ví dụ đã được xác nhận có thể trở thành:

- Đặc tả nghiệp vụ dễ đọc và có thể đối chiếu.
- Bộ dữ liệu cùng kết quả mong đợi cho test case.
- Cơ sở để tạo bảng quyết định, scenario hoặc bộ kiểm thử tự động.
- Bằng chứng truy vết từ yêu cầu tới quy tắc và kết quả thực thi.

## 2. Vì sao ví dụ cụ thể giúp khám phá quy tắc?

Ngôn ngữ tự nhiên thường nén nhiều giả định vào một câu. Các bên có thể dùng cùng một từ nhưng hiểu khác nhau. Ví dụ buộc người tham gia phải nói rõ dữ liệu, điều kiện và kết quả, từ đó làm lộ ra khác biệt trong cách hiểu.

Có bốn lợi ích chính:

1. **Làm rõ thuật ngữ:** thay cụm “đơn hàng lớn” bằng một giá trị và ngưỡng có thể xác nhận.
2. **Phát hiện ranh giới:** so sánh trường hợp thấp hơn, đúng bằng và cao hơn giới hạn.
3. **Khám phá tương tác:** kết hợp nhiều điều kiện để xem quy tắc nào được áp dụng khi chúng cùng xuất hiện.
4. **Tạo tiêu chí có thể xác minh:** kết quả như “phí giao hàng bằng 0 đồng” rõ ràng hơn “được miễn phí”.

Ví dụ cũng giúp cuộc trao đổi giữa nghiệp vụ, phát triển và kiểm thử tập trung vào hành vi thực tế. Người làm nghiệp vụ xác nhận ý nghĩa và chính sách; người phát triển chỉ ra điều kiện và tác động kỹ thuật; người kiểm thử tìm trường hợp biên, ngoại lệ và cách chứng minh kết quả. Mỗi vai trò đóng góp một góc nhìn vào cùng một đặc tả.

## 3. Phân biệt ví dụ, quy tắc, scenario và test case

Các khái niệm này liên quan chặt chẽ nhưng phục vụ những mục đích khác nhau.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Quy tắc nghiệp vụ | Phát biểu nguyên tắc chi phối hành vi. | Đơn hàng khu vực A có giá trị hàng hóa từ 500.000 đồng được miễn phí giao hàng tiêu chuẩn. |
| Ví dụ cụ thể | Dữ liệu và kết quả minh họa hoặc kiểm tra quy tắc. | Khu vực A, giá trị hàng hóa 500.000 đồng, phí giao hàng mong đợi 0 đồng. |
| Test scenario | Hoàn cảnh nghiệp vụ ở mức khái quát cần kiểm tra. | Khách hàng đặt đơn tại khu vực A với giá trị hàng hóa đúng ngưỡng miễn phí. |
| Test case | Đặc tả có thể thực thi với tiền điều kiện, dữ liệu, hành động và kết quả mong đợi. | Đơn hàng đã có địa chỉ khu vực A, giá trị hàng hóa 500.000 đồng, chọn giao tiêu chuẩn; sau khi tính phí, phí giao hàng là 0 đồng. |
| Test procedure | Các chỉ dẫn theo thứ tự để thực hiện và thu thập bằng chứng. | Chuẩn bị giỏ hàng, chọn địa chỉ, chọn phương thức giao hàng, tính phí và ghi nhận kết quả. |

Một ví dụ đã được thống nhất có thể được dùng trực tiếp làm dữ liệu cho test case. Tuy nhiên, để trở thành ca kiểm thử có thể thực thi lặp lại, nhóm vẫn cần xác định tiền điều kiện, dữ liệu đầy đủ, cách thực hiện, kết quả mong đợi và liên kết truy vết.

## 4. Quy trình khám phá quy tắc bằng ví dụ

Có thể tổ chức một buổi làm việc ngắn theo các bước sau. Nhóm nên ghi lại quyết định ngay trong lúc trao đổi để tránh thất lạc cách hiểu đã thống nhất.

### Bước 1: Chọn một quy tắc hoặc quyết định cần làm rõ

Bắt đầu từ một yêu cầu, quy tắc nghiệp vụ hoặc hành vi đang gây tranh luận. Chọn phạm vi đủ nhỏ để nhóm có thể xác nhận bằng các ví dụ cụ thể.

Ví dụ: “Phí giao hàng tiêu chuẩn phụ thuộc vào khu vực nhận hàng và giá trị hàng hóa trong đơn.”

Đừng bắt đầu bằng toàn bộ quy trình đặt hàng nếu mục tiêu của buổi trao đổi chỉ là xác định cách tính phí giao hàng.

### Bước 2: Xác định các yếu tố ảnh hưởng

Liệt kê những dữ liệu hoặc điều kiện có thể làm thay đổi kết quả. Với quy tắc phí giao hàng, các yếu tố có thể gồm:

- Khu vực giao hàng.
- Giá trị hàng hóa dùng để tính ngưỡng.
- Phương thức giao hàng.
- Các khoản giảm giá có ảnh hưởng tới giá trị hàng hóa.
- Thời điểm hoặc trạng thái đơn hàng nếu quy tắc có liên quan.

Phân biệt dữ liệu thực sự tham gia vào quy tắc với dữ liệu chỉ xuất hiện trên màn hình. Nếu chưa biết một yếu tố có ảnh hưởng hay không, ghi thành câu hỏi để xác nhận.

### Bước 3: Đưa ra ví dụ bình thường trước

Bắt đầu với một tình huống phổ biến và dễ hiểu. Ví dụ bình thường giúp mọi người thống nhất cấu trúc dữ liệu và cách diễn đạt kết quả trước khi đi vào ngoại lệ.

Ví dụ: đơn hàng ở khu vực A có giá trị hàng hóa 600.000 đồng, chọn giao tiêu chuẩn. Nhóm hỏi mức phí cần áp dụng và lý do.

### Bước 4: Thay đổi từng yếu tố để khám phá quy tắc

Giữ các yếu tố khác cố định và thay đổi một yếu tố. Cách này giúp nhận biết yếu tố nào làm thay đổi kết quả.

Ví dụ, giữ khu vực A và phương thức giao tiêu chuẩn, lần lượt thay giá trị hàng hóa thành 400.000, 499.999, 500.000 và 500.001 đồng. Nếu kết quả thay đổi ở 500.000 đồng, nhóm cần xác nhận rõ điều kiện là lớn hơn hay lớn hơn hoặc bằng ngưỡng.

Sau đó giữ giá trị hàng hóa cố định và đổi khu vực để kiểm tra xem ngưỡng hoặc mức phí có phụ thuộc địa bàn hay không.

### Bước 5: Bổ sung ví dụ biên, ngoại lệ và tổ hợp

Khi ví dụ bình thường đã rõ, kiểm tra thêm:

- Giá trị ngay dưới, đúng bằng và ngay trên ngưỡng.
- Dữ liệu thiếu, không hợp lệ hoặc nằm ngoài phạm vi.
- Hai hoặc nhiều điều kiện cùng xảy ra.
- Trạng thái thay đổi giữa các bước.
- Thời điểm sát hạn hoặc tình huống có thể gửi lại yêu cầu.
- Các trường hợp có ảnh hưởng lớn nếu hệ thống xử lý sai.

Không cần tạo mọi tổ hợp có thể có. Hãy chọn các tổ hợp có khả năng làm thay đổi quy tắc hoặc có rủi ro đáng kể.

### Bước 6: Đối chiếu và giải quyết khác biệt

Đọc lại từng ví dụ cùng kết quả dự kiến. Nếu các bên đưa ra kết quả khác nhau, hãy xác định phần quy tắc gây khác biệt và đặt câu hỏi cụ thể. Không chọn một đáp án chỉ vì nó dễ triển khai hoặc dễ kiểm thử.

Nếu chưa có người có thẩm quyền quyết định, ghi ví dụ là chưa xác nhận, lưu câu hỏi và đánh dấu các test case phụ thuộc.

### Bước 7: Chốt đặc tả và truy vết

Sau khi quy tắc được xác nhận, ghi lại:

- Mã và phiên bản yêu cầu nguồn.
- Quy tắc nghiệp vụ đã thống nhất.
- Các ví dụ cùng kết quả mong đợi.
- Người xác nhận và thời điểm xác nhận.
- Test condition, scenario và test case liên quan.
- Những trường hợp chưa được bao phủ hoặc còn chờ quyết định.

Đặc tả cần được lưu ở nơi nhóm có thể tìm thấy và cập nhật khi quy tắc thay đổi.

## 5. Ví dụ xuyên suốt: khám phá quy tắc tính phí giao hàng

Giả sử nhóm đang làm rõ yêu cầu cho chức năng tính phí giao hàng tiêu chuẩn. Trong ví dụ học tập này, chủ sở hữu nghiệp vụ xác nhận các quy tắc sau:

1. Giá trị dùng để xét ngưỡng là tổng giá trị hàng hóa sau giảm giá ở cấp mặt hàng, trước phí giao hàng.
2. Khu vực A được miễn phí giao hàng tiêu chuẩn khi giá trị hàng hóa từ 500.000 đồng trở lên. Nếu thấp hơn, phí là 25.000 đồng.
3. Khu vực B được miễn phí giao hàng tiêu chuẩn khi giá trị hàng hóa từ 700.000 đồng trở lên. Nếu thấp hơn, phí là 40.000 đồng.
4. Phí giao hàng không được cộng vào giá trị hàng hóa để xét ngưỡng.
5. Ví dụ chỉ xét phương thức giao hàng tiêu chuẩn.

Đây là các quy tắc giả định đã được xác nhận trong tình huống minh họa, không phải chính sách mặc định cho mọi hệ thống.

### 5.1. Viết quy tắc thành câu có thể kiểm tra

Có thể diễn đạt lại:

- Với khu vực A, nếu giá trị hàng hóa nhỏ hơn 500.000 đồng thì phí giao hàng là 25.000 đồng; nếu giá trị hàng hóa lớn hơn hoặc bằng 500.000 đồng thì phí là 0 đồng.
- Với khu vực B, nếu giá trị hàng hóa nhỏ hơn 700.000 đồng thì phí giao hàng là 40.000 đồng; nếu giá trị hàng hóa lớn hơn hoặc bằng 700.000 đồng thì phí là 0 đồng.
- Giá trị hàng hóa được tính sau giảm giá ở cấp mặt hàng và không bao gồm phí giao hàng.

Cách diễn đạt này làm rõ toán tử so sánh, ngưỡng, mức phí và cơ sở tính toán.

### 5.2. Tạo ví dụ để kiểm tra từng quy tắc

| Mã ví dụ | Khu vực | Giá trị hàng hóa | Phí giao hàng mong đợi | Mục đích |
|---|---|---:|---:|---|
| EX-01 | A | 400.000 đồng | 25.000 đồng | Giá trị dưới ngưỡng A |
| EX-02 | A | 499.999 đồng | 25.000 đồng | Ngay dưới ngưỡng A |
| EX-03 | A | 500.000 đồng | 0 đồng | Đúng ngưỡng A |
| EX-04 | A | 500.001 đồng | 0 đồng | Ngay trên ngưỡng A |
| EX-05 | B | 699.999 đồng | 40.000 đồng | Ngay dưới ngưỡng B |
| EX-06 | B | 700.000 đồng | 0 đồng | Đúng ngưỡng B |
| EX-07 | B | 700.001 đồng | 0 đồng | Ngay trên ngưỡng B |

Mỗi ví dụ có một mục đích rõ ràng. EX-02 và EX-03 giúp xác nhận ranh giới của khu vực A; EX-05 và EX-06 làm tương tự cho khu vực B. EX-01 bổ sung một giá trị đại diện thấp hơn ngưỡng để kiểm tra mức phí thông thường.

### 5.3. Dùng ví dụ để kiểm tra cơ sở tính toán

Giả sử đơn hàng tại khu vực A có giá trị hàng hóa ban đầu 550.000 đồng và được giảm 60.000 đồng ở cấp mặt hàng. Giá trị hàng hóa sau giảm là 490.000 đồng. Phí giao hàng tiêu chuẩn mong đợi là 25.000 đồng vì giá trị xét ngưỡng là 490.000 đồng.

Nếu hệ thống xét giá trị trước giảm, nó có thể miễn phí giao hàng. Ví dụ này giúp nhóm phát hiện rằng cụm “giá trị đơn hàng” chưa đủ chính xác nếu không nói rõ thời điểm tính và loại khoản tiền được đưa vào phép tính.

Một ví dụ khác: giá trị hàng hóa là 480.000 đồng, phí giao hàng dự kiến là 25.000 đồng. Tổng cộng là 505.000 đồng, nhưng phí giao hàng vẫn là 25.000 đồng vì phí giao hàng không được cộng ngược vào giá trị dùng để xét ngưỡng. Ví dụ này giúp phát hiện lỗi tính vòng lặp hoặc dùng sai trường tổng tiền.

### 5.4. Tạo bảng quyết định

Các điều kiện quan trọng có thể được thể hiện trong bảng quyết định:

| Khu vực | Điều kiện giá trị hàng hóa | Phí giao hàng tiêu chuẩn |
|---|---|---:|
| A | Nhỏ hơn 500.000 đồng | 25.000 đồng |
| A | Từ 500.000 đồng trở lên | 0 đồng |
| B | Nhỏ hơn 700.000 đồng | 40.000 đồng |
| B | Từ 700.000 đồng trở lên | 0 đồng |

Bảng quyết định giúp nhóm rà soát xem mọi tổ hợp khu vực và lớp giá trị liên quan đã có quy tắc chưa. Nếu xuất hiện khu vực C, bảng sẽ làm lộ khoảng trống vì chưa có quy tắc tương ứng. Nhóm cần hỏi chủ sở hữu nghiệp vụ trước khi thiết kế expected result cho khu vực đó.

### 5.5. Chuyển ví dụ thành scenario và test case

Một scenario có thể được viết như sau:

**SCN-SHIPPING-THRESHOLD-A:** Khách hàng đặt đơn giao tiêu chuẩn tới khu vực A và giá trị hàng hóa nằm tại ranh giới miễn phí giao hàng.

Từ scenario này, tạo hai test case:

| Thành phần | TC-SHIP-A-499999 | TC-SHIP-A-500000 |
|---|---|---|
| Tiền điều kiện | Địa chỉ giao hàng thuộc khu vực A; phương thức tiêu chuẩn khả dụng. | Như ca bên trái. |
| Dữ liệu đầu vào | Giá trị hàng hóa sau giảm: 499.999 đồng. | Giá trị hàng hóa sau giảm: 500.000 đồng. |
| Hành động | Yêu cầu hệ thống tính phí giao hàng. | Yêu cầu hệ thống tính phí giao hàng. |
| Kết quả mong đợi | Phí giao hàng là 25.000 đồng. | Phí giao hàng là 0 đồng. |
| Truy vết | Quy tắc ngưỡng khu vực A; EX-02. | Quy tắc ngưỡng khu vực A; EX-03. |

Test procedure dùng chung có thể hướng dẫn chuẩn bị giỏ hàng với giá trị đã cho, chọn địa chỉ thuộc khu vực A, chọn giao tiêu chuẩn, yêu cầu tính phí và ghi lại phí được trả về. Khi chạy mỗi test case, người kiểm thử nạp bộ dữ liệu tương ứng và so sánh kết quả thực tế với expected result.

## 6. Dùng Given–When–Then để diễn đạt ví dụ

Một cách phổ biến để ghi ví dụ là cấu trúc **Given–When–Then**:

- **Given (Cho trước):** bối cảnh và điều kiện ban đầu.
- **When (Khi):** hành động hoặc sự kiện kích hoạt.
- **Then (Thì):** kết quả có thể quan sát được.

Ví dụ:

**Scenario: Miễn phí giao hàng tại đúng ngưỡng khu vực A**

- **Given:** Địa chỉ nhận hàng thuộc khu vực A; giá trị hàng hóa sau giảm là 500.000 đồng; phương thức giao tiêu chuẩn được chọn.
- **When:** Hệ thống tính phí giao hàng cho đơn.
- **Then:** Phí giao hàng được trả về là 0 đồng.

Ví dụ này tập trung vào quy tắc nghiệp vụ. Nó không cần mô tả người dùng nhấn nút nào, mở tab nào hoặc thao tác chuột ra sao. Những chi tiết đó thuộc thủ tục thực thi và có thể thay đổi theo giao diện.

### 6.1. Scenario Outline và bảng ví dụ

Khi nhiều ví dụ dùng chung cấu trúc nhưng khác dữ liệu, có thể mô tả một mẫu scenario và bảng ví dụ:

**Scenario Outline: Tính phí giao hàng tiêu chuẩn theo khu vực và giá trị hàng hóa**

- **Given:** Đơn hàng có khu vực giao là <khu vực> và giá trị hàng hóa sau giảm là <giá trị>.
- **When:** Hệ thống tính phí giao hàng tiêu chuẩn.
- **Then:** Phí giao hàng là <phí mong đợi>.

| khu vực | giá trị | phí mong đợi |
|---|---:|---:|
| A | 499.999 đồng | 25.000 đồng |
| A | 500.000 đồng | 0 đồng |
| B | 699.999 đồng | 40.000 đồng |
| B | 700.000 đồng | 0 đồng |

Bảng ví dụ có thể được dùng để sinh nhiều lần chạy với cùng một cấu trúc. Mỗi dòng cần có dữ liệu đủ rõ và kết quả mong đợi đã được xác nhận. Không nên thêm quá nhiều cột không liên quan khiến bảng khó đọc hoặc khó nhận biết quy tắc.

## 7. Chọn ví dụ có giá trị kiểm thử

Một bộ ví dụ tốt không nhất thiết phải lớn. Giá trị của nó nằm ở khả năng làm rõ quy tắc và phân biệt hành vi đúng với hành vi sai.

### 7.1. Ví dụ bình thường

Đại diện cho luồng phổ biến và một lớp dữ liệu thường gặp. Ví dụ bình thường giúp kiểm tra quy tắc cơ bản đã được hiểu đúng chưa.

### 7.2. Ví dụ biên

Tập trung vào giá trị sát giới hạn, thời điểm chuyển trạng thái hoặc điều kiện tối thiểu/tối đa. Với ngưỡng 500.000 đồng, các giá trị 499.999, 500.000 và 500.001 đồng thường có ích hơn ba giá trị cách xa ngưỡng.

### 7.3. Ví dụ không hợp lệ hoặc bị từ chối

Dùng dữ liệu hoặc trạng thái không thỏa mãn điều kiện để làm rõ hành vi khi không đủ điều kiện. Ví dụ khu vực giao hàng chưa được hỗ trợ hoặc giá trị đầu vào bị thiếu. Kết quả mong đợi phải dựa trên quy tắc đã xác nhận.

### 7.4. Ví dụ kết hợp điều kiện

Khi nhiều điều kiện cùng ảnh hưởng, hãy chọn ví dụ giúp xác định thứ tự ưu tiên hoặc tương tác giữa chúng. Ví dụ, giá trị hàng hóa trước giảm đạt ngưỡng nhưng sau giảm thấp hơn ngưỡng sẽ giúp xác định hệ thống dùng cơ sở tính nào.

### 7.5. Ví dụ chuyển trạng thái

Nếu quy tắc thay đổi theo trạng thái, hãy ghi trạng thái ban đầu, sự kiện và trạng thái mong đợi. Ví dụ, đơn hàng đổi từ “chưa thanh toán” sang “đã thanh toán” có thể làm phát sinh hành vi xác nhận hoặc khóa một ưu đãi, nếu nghiệp vụ quy định như vậy.

### 7.6. Ví dụ rủi ro cao

Ưu tiên các ví dụ có thể làm phát sinh sai tiền, cấp sai quyền, mất dữ liệu hoặc ảnh hưởng diện rộng. Một ví dụ về việc tính phí sai ở ranh giới có thể quan trọng hơn nhiều ví dụ giao diện ít tác động.

## 8. Từ ví dụ đến kỹ thuật thiết kế test

Specification by Example hỗ trợ các kỹ thuật thiết kế kiểm thử khác. Ví dụ đã được xác nhận cung cấp dữ liệu và quy tắc đầu vào để lựa chọn trường hợp kiểm tra.

### Phân lớp tương đương

Từ quy tắc khu vực A, có thể xác định hai lớp giá trị:

- Nhỏ hơn 500.000 đồng: áp dụng phí 25.000 đồng.
- Lớn hơn hoặc bằng 500.000 đồng: áp dụng phí 0 đồng.

Chọn một hoặc nhiều giá trị đại diện trong mỗi lớp, sau đó dùng giá trị biên để kiểm tra ranh giới. Nếu cùng một lớp có thêm quy tắc khác, cần chia lớp tiếp để các giá trị trong lớp thực sự có cùng hành vi mong đợi.

### Phân tích giá trị biên

Dùng ví dụ ngay dưới, đúng bằng và ngay trên ngưỡng. Với số nguyên đồng, bộ dữ liệu 499.999, 500.000 và 500.001 giúp kiểm tra toán tử so sánh. Với dữ liệu thập phân, ngày giờ hoặc số lượng, cần xác định độ chính xác và đơn vị trước khi chọn giá trị sát biên.

### Bảng quyết định

Khi kết quả phụ thuộc nhiều điều kiện, bảng quyết định thể hiện các tổ hợp điều kiện và hành động. Ví dụ khu vực A/B kết hợp với giá trị dưới ngưỡng/từ ngưỡng trở lên. Mỗi quy tắc trong bảng cần có ít nhất một ví dụ hoặc test case đại diện.

### Kiểm thử chuyển trạng thái

Khi hành vi phụ thuộc vòng đời của đối tượng, ví dụ cần cho biết trạng thái ban đầu, sự kiện và trạng thái sau sự kiện. Không chỉ kiểm tra từng trạng thái riêng lẻ; cần kiểm tra các chuyển tiếp được phép và chuyển tiếp bị cấm theo quy tắc.

### Kiểm thử theo rủi ro

Dùng ví dụ để kiểm tra các tình huống có xác suất lỗi hoặc hậu quả lớn. Ưu tiên các phép tính tiền, quyền truy cập, dữ liệu nhạy cảm, giao dịch lặp và thay đổi trạng thái quan trọng. Ghi lại lý do ưu tiên để kế hoạch kiểm thử có căn cứ.

## 9. Tự động hóa đặc tả bằng ví dụ

Khi các ví dụ đã ổn định và có thể diễn đạt bằng dữ liệu rõ ràng, nhóm có thể tự động hóa chúng thành kiểm thử chấp nhận hoặc kiểm thử quy tắc.

Một số cách phổ biến:

- Viết scenario theo Given–When–Then và liên kết với step definition trong framework BDD.
- Dùng bảng dữ liệu để chạy cùng một quy tắc với nhiều bộ đầu vào.
- Dùng unit test hoặc API test để kiểm tra trực tiếp quy tắc nghiệp vụ.
- Dùng kiểm thử chấp nhận để xác minh hành vi từ góc nhìn người dùng hoặc quy trình nghiệp vụ.
- Tạo báo cáo cho biết ví dụ nào đã được tự động hóa, ví dụ nào vẫn cần kiểm tra thủ công.

Tự động hóa chỉ hữu ích khi ví dụ và expected result đã được xác nhận. Một bài kiểm thử tự động chạy ổn định nhưng dựa trên giả định sai vẫn có thể củng cố một đặc tả sai.

### 9.1. Giữ ví dụ độc lập với chi tiết giao diện khi có thể

Đặc tả nên mô tả hành vi nghiệp vụ, chẳng hạn “hệ thống tính phí giao hàng là 0 đồng”. Step definition có thể thao tác giao diện, gọi API hoặc chuẩn bị dữ liệu theo cách phù hợp. Khi giao diện thay đổi, quy tắc nghiệp vụ vẫn có thể giữ nguyên.

### 9.2. Tránh kiểm thử chỉ dựa trên chính dữ liệu triển khai

Nếu cùng một bảng cấu hình vừa được dùng làm nguồn tính toán vừa được dùng để xác định expected result, một lỗi cấu hình có thể khiến kiểm thử tự xác nhận chính kết quả sai. Nên có nguồn expected result độc lập đã được xác nhận, hoặc kiểm tra cấu hình với quy tắc nguồn có thẩm quyền.

### 9.3. Duy trì khả năng đọc của đặc tả

Người làm nghiệp vụ cần hiểu ví dụ mà không phải đọc mã tự động hóa. Tên scenario, dữ liệu và kết quả nên dùng ngôn ngữ rõ ràng. Chi tiết kỹ thuật nên được đặt ở phần triển khai kiểm thử và liên kết tới đặc tả.

## 10. Các lỗi thường gặp khi dùng ví dụ

- **Chỉ có ví dụ thành công:** nhóm bỏ qua biên, ngoại lệ và trường hợp bị từ chối. Hãy bổ sung ví dụ có mục đích rõ ràng cho các lớp và rủi ro quan trọng.
- **Ví dụ thiếu kết quả mong đợi:** người đọc biết dữ liệu nhưng không biết hành vi cần xác nhận. Hãy ghi kết quả cụ thể và có căn cứ.
- **Ví dụ chứa giả định ẩn:** một giá trị hoặc trạng thái được chọn nhưng không nói rõ vì sao. Hãy ghi nguồn và xác nhận mọi quy tắc ảnh hưởng.
- **Thay đổi nhiều yếu tố cùng lúc:** kết quả thay đổi nhưng nhóm không biết yếu tố nào gây ra. Hãy bắt đầu bằng ví dụ thay đổi một yếu tố, sau đó mới kiểm tra tương tác.
- **Bảng ví dụ quá lớn:** quá nhiều tổ hợp khiến người đọc khó nhận ra quy tắc. Hãy chia theo quy tắc hoặc nhóm điều kiện, rồi chọn bộ đại diện theo rủi ro.
- **Trộn quy tắc nghiệp vụ với thao tác giao diện:** đặc tả nhanh chóng lỗi thời khi giao diện thay đổi. Hãy mô tả hành vi và để procedure chỉ rõ thao tác.
- **Coi ví dụ chưa xác nhận là tiêu chí chính thức:** nhóm có thể tạo test sai và tranh luận về kết quả không có căn cứ. Hãy đánh dấu câu hỏi mở và chờ quyết định.
- **Không cập nhật ví dụ khi yêu cầu thay đổi:** tài liệu và kiểm thử tự động có thể lệch nhau. Hãy truy vết tác động và cập nhật các ví dụ, test case cùng kết quả liên quan.

## 11. Truy vết và quản lý thay đổi

Mỗi ví dụ nên có mã định danh và liên kết tới nguồn yêu cầu hoặc quy tắc. Có thể dùng chuỗi:

**Requirement → Business rule → Example → Test condition / Scenario → Test case → Automated check or execution result**

Ví dụ, quy tắc ngưỡng khu vực A liên kết tới EX-02 và EX-03; các ví dụ đó liên kết tới scenario kiểm tra ranh giới và hai test case tương ứng. Kết quả thực thi ghi nhận phiên bản ứng dụng, môi trường, dữ liệu, trạng thái đạt/không đạt và bằng chứng.

Khi quy tắc thay đổi, nhóm cần xác định:

- Ví dụ nào bị ảnh hưởng bởi thay đổi?
- Expected result nào cần cập nhật?
- Test case hoặc bộ kiểm thử tự động nào cần sửa?
- Có cần chạy lại các ca hồi quy liên quan không?
- Ai xác nhận quy tắc mới và từ thời điểm nào có hiệu lực?

Không sửa một ví dụ đã được xác nhận mà không lưu dấu vết quyết định. Lịch sử thay đổi giúp giải thích vì sao kết quả mong đợi khác giữa các phiên bản.

## 12. Checklist đánh giá một đặc tả bằng ví dụ

Trước khi bàn giao đặc tả hoặc đưa ví dụ vào bộ kiểm thử, hãy rà soát:

- Quy tắc và nguồn yêu cầu được xác định rõ.
- Thuật ngữ, dữ liệu, đơn vị, phạm vi và điều kiện áp dụng đã được định nghĩa.
- Mỗi ví dụ có dữ liệu đầu vào và kết quả mong đợi cụ thể.
- Các ví dụ bình thường, biên, ngoại lệ và tổ hợp quan trọng đã được cân nhắc.
- Những giả định và câu hỏi chưa được xác nhận được đánh dấu riêng.
- Các bên liên quan đã thống nhất kết quả và người có thẩm quyền đã xác nhận quy tắc.
- Ví dụ có thể chuyển thành test case và thực thi lặp lại.
- Dữ liệu dùng để xác định expected result có căn cứ độc lập, tránh tự xác nhận kết quả sai.
- Mỗi ví dụ có ID và liên kết truy vết.
- Thay đổi yêu cầu có thể xác định được các ví dụ và test case chịu ảnh hưởng.

## 13. Nguyên tắc thực hành

Hãy dùng ví dụ để biến những câu mô tả chung thành các tình huống cụ thể mà mọi người có thể cùng xem xét. Bắt đầu từ quy tắc nhỏ, chọn dữ liệu đại diện, kiểm tra ranh giới và ngoại lệ, rồi xác nhận kết quả với người có thẩm quyền. Khi các ví dụ đã thống nhất, tổ chức chúng thành đặc tả dễ đọc, liên kết với test case và tự động hóa khi phù hợp.

Một đặc tả bằng ví dụ tốt giúp nghiệp vụ, phát triển và kiểm thử cùng hiểu một hành vi theo cùng một cách. Nó làm rõ điều hệ thống phải làm, cung cấp căn cứ cho expected result và giúp độ bao phủ phản ánh những quy tắc thực sự quan trọng.
