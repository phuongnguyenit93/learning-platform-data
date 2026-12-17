# Đánh giá product-market fit bằng nhiều tín hiệu bổ sung cho nhau

> **Trọng tâm bài học:** Đánh giá PMF bằng cách đối chiếu kết quả công việc, duy trì, cam kết chi trả và điều kiện phục vụ trong một phân khúc xác định. **Nguyên tắc cốt lõi:** Không một tỷ lệ khảo sát, doanh thu hay số người dùng đơn lẻ nào thay thế được bằng chứng giá trị lặp lại; mọi kết luận phải giữ đúng mẫu số, tuổi cohort và các yếu tố gây nhiễu.

## Mục tiêu học tập

- Phân biệt giá trị ban đầu, PMF trong một phân khúc và khả năng mở rộng mô hình.
- Tính tỷ lệ kích hoạt, duy trì cùng kỳ và thanh toán với đúng tử số, mẫu số và đơn vị đo.
- Đối chiếu dữ liệu hành vi với khảo sát, phỏng vấn và điều kiện giá, hỗ trợ.
- Phát hiện cohort chưa đủ tuổi, thiên lệch phản hồi và các kết luận nhân quả chưa có căn cứ.
- Lập hồ sơ quyết định PMF gồm bằng chứng thuận, nghịch, ngoại lệ và phép kiểm tra tiếp theo.

Một MVP có người dùng, nhận phản hồi tích cực hoặc tạo được doanh thu chưa đủ để kết luận sản phẩm đã phù hợp với thị trường. Người dùng có thể chỉ tò mò, được khuyến mại hoặc được đội ngũ hỗ trợ nhiều đến mức trải nghiệm chưa thể lặp lại. Ngược lại, sản phẩm có thể giải quyết rất tốt một nhu cầu hẹp nhưng số liệu tổng hợp lại che khuất nhóm khách hàng đó.

Đánh giá product-market fit, viết tắt là PMF, là quá trình đối chiếu nhiều bằng chứng để trả lời: **một nhóm khách hàng xác định có nhận được giá trị đủ lớn, đủ lặp lại và đủ bền vững từ sản phẩm để tiếp tục lựa chọn nó hay không?** Trong quản lý sản phẩm, câu trả lời này ảnh hưởng trực tiếp đến việc ưu tiên tính năng, định vị, phân bổ nguồn lực và quyết định mở rộng. Mục tiêu không phải kiếm một con số để tuyên bố thành công, mà là giảm nguy cơ mở rộng một mô hình chưa thực sự tạo giá trị.

## 1. Xác định điều mình đang muốn chứng minh

### PMF luôn gắn với phân khúc và hoàn cảnh sử dụng

Không nên phát biểu chung chung rằng “ứng dụng đã có PMF”. Một nhận định có thể kiểm chứng cần nêu rõ:

- **Khách hàng:** ai có nhu cầu, ai sử dụng và ai quyết định chi trả?
- **Vấn đề:** họ cần giải quyết việc gì, trong tình huống nào, với mức độ thường xuyên ra sao?
- **Giá trị:** sản phẩm đem lại kết quả nào tốt hơn lựa chọn hiện tại?
- **Lựa chọn thay thế:** nếu không dùng sản phẩm, họ dùng công cụ khác, làm thủ công hay chấp nhận không giải quyết?
- **Điều kiện cung cấp:** giá, kênh tiếp cận, mức hỗ trợ và cách triển khai đang áp dụng là gì?

Ví dụ, một công cụ xếp lịch ca có thể phù hợp với quản lý chuỗi quán nhỏ nhưng chưa phù hợp với nhà hàng độc lập hoặc tập đoàn cần quy trình phê duyệt phức tạp. Không được lấy kết quả của nhóm đầu để suy rộng cho toàn bộ ngành dịch vụ.

Một cách viết giả thuyết:

> Với chủ chuỗi quán từ 2–10 cửa hàng có lịch làm việc thay đổi hằng tuần, công cụ xếp lịch giúp quản lý giảm việc chỉnh sửa và gửi lại lịch thủ công. Sau khi trải nghiệm giá trị ban đầu, họ sẽ tiếp tục dùng qua nhiều tuần và người mua chấp nhận trả mức giá đã công bố mà không cần hỗ trợ riêng kéo dài.

Đây là giả thuyết học tập, chưa phải kết luận. Mỗi thành phần trong đó cần một loại bằng chứng khác nhau.

### Phân biệt các tầng bằng chứng

| Tầng | Câu hỏi | Ví dụ bằng chứng | Chưa chứng minh được điều gì? |
|---|---|---|---|
| Có vấn đề đáng giải quyết | Khó khăn có thật và đủ quan trọng không? | Người mua mô tả một lần xếp lịch bị gián đoạn và hậu quả thực tế | Chưa biết giải pháp này có hiệu quả |
| Có giải pháp tạo giá trị ban đầu | Khách hàng có hoàn thành công việc tốt hơn không? | Công bố được lịch thật, giảm thời gian sửa và gửi lại | Chưa biết họ có tiếp tục dùng |
| Giá trị lặp lại trong một phân khúc | Họ có chủ động quay lại khi nhu cầu xuất hiện không? | Các nhóm khách hàng cùng thời điểm bắt đầu vẫn dùng qua nhiều chu kỳ | Chưa biết có thể tiếp cận nhiều khách hàng tương tự với chi phí phù hợp |
| Mô hình có khả năng mở rộng | Giá trị có thể được cung cấp và phân phối bền vững không? | Gia hạn, chi phí hỗ trợ kiểm soát được, kết quả lặp lại ở nhóm mới | Không bảo đảm PMF giữ nguyên khi đổi thị trường hoặc điều kiện |

PMF và khả năng mở rộng liên quan chặt chẽ nhưng không đồng nhất. Sản phẩm có giá trị mạnh trong một thị trường ngách vẫn có thể gặp khó ở kênh phân phối. Ngược lại, quảng cáo giỏi có thể tạo tăng trưởng ngắn hạn cho một sản phẩm mà khách hàng không muốn giữ lại.

## 2. Lập bản đồ các tín hiệu bổ sung cho nhau

Không có một chỉ số chung đủ sức xác nhận PMF cho mọi sản phẩm. Một bộ bằng chứng hữu ích thường bao phủ ba câu hỏi: **khách hàng có nhận được giá trị, có tiếp tục lựa chọn, và việc cung cấp giá trị có thể duy trì được không?**

| Nhóm tín hiệu | Cần quan sát | Vai trò trong đánh giá | Điểm dễ gây hiểu nhầm |
|---|---|---|---|
| Kết quả công việc | Thời gian, lỗi, công sức hoặc kết quả mà khách hàng quan tâm | Chứng minh giá trị, không chỉ hoạt động trong ứng dụng | Số lần bấm hoặc thời lượng dùng tăng có thể do thao tác khó |
| Kích hoạt | Tỷ lệ khách hàng mới đạt trải nghiệm giá trị đầu tiên | Phát hiện rào cản trước khi người dùng có cơ hội đánh giá | Hoàn tất đăng ký không nhất thiết là nhận giá trị |
| Duy trì theo nhóm | Quay lại qua các chu kỳ sử dụng có ý nghĩa | Kiểm tra giá trị có lặp lại hay chỉ là hiệu ứng ban đầu | Số người hoạt động tổng thể có thể tăng dù nhóm cũ rời đi |
| Mức độ lan rộng trong tài khoản | Bao nhiêu vai trò, cửa hàng hoặc nhóm thực sự sử dụng | Phát hiện giá trị có nằm ở một người dùng nhiệt tình duy nhất không | Một tài khoản hoạt động có thể che giấu phần lớn tổ chức đã bỏ dùng |
| Cam kết của khách hàng | Trả tiền, gia hạn, chuyển quy trình thật, tiếp tục tham gia | Phân biệt lời khen với lựa chọn có chi phí cơ hội | Trả trước hoặc hợp đồng còn hiệu lực không đồng nghĩa với dùng và muốn gia hạn |
| Khảo sát và phỏng vấn | Mức độ cần sản phẩm, lý do ở lại, lý do bỏ đi, lựa chọn thay thế | Giải thích cơ chế phía sau hành vi | Người trả lời có thể thiên lệch so với toàn bộ khách hàng |
| Sức kéo tự nhiên | Giới thiệu được ghi nhận, khách chủ động tìm đến, yêu cầu mở rộng | Cho thấy khách hàng có động lực đưa sản phẩm vào công việc | Thưởng giới thiệu và chiến dịch truyền thông có thể tạo sức kéo giả |
| Điều kiện kinh doanh và vận hành | Giá thực thu, chi phí phục vụ, thời gian triển khai, khả năng tiếp cận khách tương tự | Kiểm tra giá trị có được trao đổi và cung cấp bền vững không | Hiệu quả hiện tại có thể dựa vào lao động miễn phí của nhà sáng lập |

Các tín hiệu không có trọng số cố định. Với sản phẩm mua một lần, hoàn thành công việc và giới thiệu có thể quan trọng hơn quay lại hằng ngày. Với phần mềm thuê bao dùng hằng tuần, duy trì và gia hạn có vai trò lớn hơn. Với nền tảng hai phía, cần xem giá trị và khả năng ghép nối của từng phía; chỉ một phía tăng trưởng chưa đủ.

Không nên cộng tất cả thành một “điểm PMF” rồi bỏ qua tín hiệu yếu. Doanh thu cao không bù được việc khách hàng ngừng sử dụng trước kỳ gia hạn; lời khen không bù được việc không hoàn thành công việc cốt lõi.

### Sơ đồ đối chiếu bằng chứng trước quyết định

```mermaid
flowchart TD
    A["Chốt phân khúc và giả thuyết giá trị"] --> B["Kiểm tra sự kiện, mẫu số và tuổi cohort"]
    B --> C{"Dữ liệu đủ cho kỳ cần đánh giá?"}
    C -->|Chưa| D["Ghi khoảng trống và chờ đúng cửa sổ"]
    D --> B
    C -->|Đủ| E["Đọc kết quả công việc và duy trì theo phân khúc"]
    E --> F["Đối chiếu khảo sát, chi trả và hỗ trợ"]
    F --> G{"Tín hiệu đồng thuận trong cùng điều kiện?"}
    G -->|Chưa| H["Thiết kế phép kiểm tra giả thuyết cạnh tranh"]
    H --> B
    G -->|Có| I["Mở rộng có kiểm soát và theo dõi gia hạn"]
    I --> B
```

Nhánh “chưa đủ” không biến dữ liệu tương lai thành thất bại hiện tại. Nhánh “đồng thuận” cũng không cấp chứng nhận PMF vĩnh viễn: điều kiện phục vụ và chất lượng vẫn phải được kiểm tra sau khi mở rộng.

## 3. Đọc bằng chứng hành vi đúng cách

### 3.1. Chọn hành vi đại diện cho giá trị

Đầu tiên phải phân biệt **sự kiện dễ đo** với **sự kiện có ý nghĩa**.

Với công cụ xếp lịch ca:

- Đăng ký tài khoản chỉ cho biết một người bắt đầu tìm hiểu.
- Mở màn hình lịch cho biết có truy cập, chưa chắc có giá trị.
- Công bố lịch thật cho nhân viên là một đại diện gần giá trị hơn.
- Giảm thời gian xử lý lịch, giảm nhầm lẫn và nhân viên sử dụng được lịch mới là kết quả cần đối chiếu.

Một sự kiện vẫn chỉ là đại diện. Công bố lịch không tự chứng minh chất lượng lịch hay thời gian tiết kiệm. Cần kiểm tra bằng quan sát quy trình, phỏng vấn và dữ liệu kết quả phù hợp.

Phải định nghĩa trước đơn vị đo: cá nhân, cửa hàng, tổ chức hay người mua. Trong sản phẩm bán cho doanh nghiệp, số nhân viên dùng ứng dụng có thể rất lớn nhưng quyết định gia hạn lại nằm ở vài tổ chức. Không trộn các đơn vị này vào một tỷ lệ.

### 3.2. Duy trì theo cohort thay vì chỉ nhìn tổng người hoạt động

**Cohort** là một nhóm khách hàng có chung mốc bắt đầu và điều kiện được xác định rõ, chẳng hạn các tổ chức kích hoạt trong cùng một tuần. Theo dõi các nhóm ở cùng “tuổi sử dụng” giúp tránh so một khách hàng mới với một khách hàng đã có nhiều tháng trải nghiệm.

Với định nghĩa duy trì đúng tại chu kỳ thứ \(k\):

\[
R_k = \frac{\text{Số đơn vị trong cohort thực hiện hành vi giá trị ở chu kỳ }k}{\text{Số đơn vị ban đầu của cohort đã đủ thời gian quan sát đến chu kỳ }k}
\]

Trước khi tính, cần chốt:

1. Mốc bắt đầu là đăng ký, thanh toán hay kích hoạt?
2. Hành vi nào được tính là còn sử dụng?
3. Chu kỳ là ngày, tuần, tháng hay một lần phát sinh nhu cầu?
4. Tính đúng tại chu kỳ đó hay chỉ cần quay lại bất kỳ lúc nào từ đó về sau?
5. Có loại tài khoản thử nội bộ, trùng lặp và dữ liệu thiếu khỏi mẫu không? Theo quy tắc nào?

Duy trì đúng một tuần và duy trì “có quay lại bất kỳ lúc nào sau tuần đó” là hai định nghĩa khác nhau. Không nối chúng thành cùng một đường xu hướng.

Nếu cohort chưa đủ tuổi đến tuần 8, ô tuần 8 phải là **chưa đủ thời gian quan sát**, không phải 0% và cũng không được bỏ khỏi mẫu một cách không giải thích. Chỉ dùng các cửa sổ đã hoàn tất để so sánh kết quả cùng kỳ.

### 3.3. Đọc hình dạng và nguyên nhân, không chỉ một điểm cuối

Một đường duy trì chậm giảm hoặc tương đối ổn định sau nhiều chu kỳ có thể là tín hiệu đáng tìm hiểu: có một nhóm vẫn nhận giá trị lặp lại. Tuy nhiên:

- Chuỗi quan sát quá ngắn chưa cho thấy mức ổn định thật.
- Mẫu nhỏ có thể tạo đoạn bằng phẳng do ngẫu nhiên.
- Nhu cầu theo mùa, kỳ nghỉ hoặc lịch hợp đồng có thể làm thay đổi hình dạng.
- Khách hàng bị khóa trong hợp đồng có thể vẫn trả tiền dù đã muốn rời đi.
- Gộp nhiều phân khúc có thể che mất một nhóm tốt và một nhóm rất yếu.

Không có mức duy trì “đạt PMF” áp dụng cho mọi sản phẩm. Cần xét tần suất nhu cầu, lựa chọn thay thế, kinh tế phục vụ và lịch sử của chính sản phẩm.

### 3.4. Duy trì sau kích hoạt không thay thế việc xem toàn bộ hành trình

Nếu chỉ nhìn khách đã kích hoạt, đội ngũ có thể bỏ qua phần lớn người không vượt được rào cản ban đầu. Nên xem đồng thời:

- Từ đăng ký đến giá trị đầu tiên.
- Từ giá trị đầu tiên đến lặp lại.
- Từ lặp lại đến trả tiền hoặc cam kết phù hợp.
- Từ trả tiền đến tiếp tục sử dụng và gia hạn.

Hai sản phẩm cùng duy trì 60% sau kích hoạt có thể khác hẳn nhau nếu một sản phẩm kích hoạt được 80% người đăng ký còn sản phẩm kia chỉ được 10%. Cũng không được diễn giải tương quan thành nhân quả: nhóm dùng một tính năng nhiều hơn rồi duy trì tốt hơn có thể vốn đã có nhu cầu mạnh hơn. Cần một phép kiểm tra riêng nếu muốn kết luận tính năng đó làm tăng duy trì.

## 4. Bổ sung tiếng nói và cam kết của khách hàng

### Khảo sát mức độ cần sản phẩm

Có thể hỏi: “Nếu không thể tiếp tục sử dụng sản phẩm này, anh/chị sẽ cảm thấy thế nào?” Sau đó hỏi thêm công việc nào bị ảnh hưởng và họ sẽ chuyển sang phương án nào.

Giá trị của khảo sát nằm ở việc tìm **nhóm nào cần sản phẩm vì lý do gì**, không chỉ ở tỷ lệ chọn “rất thất vọng”. Để đọc kết quả có trách nhiệm:

- Chọn người đã có đủ cơ hội trải nghiệm giá trị; công bố rõ tiêu chí này.
- Nếu muốn khảo sát khách đã rời đi, cần bảo đảm họ cũng được mời khi đáp ứng tiêu chí trải nghiệm, không chỉ mời người đang hoạt động.
- Ghi số người được mời, số phản hồi, thời điểm, vai trò và phân khúc.
- Tách ý kiến người dùng trực tiếp với người mua nếu họ khác nhau.
- Đối chiếu câu trả lời với hành vi, thay vì suy ra người trả lời hài lòng chắc chắn sẽ gia hạn.

Ví dụ: có 50 tổ chức đủ điều kiện được mời, 30 phản hồi, 12 chọn “rất thất vọng”. Kết quả là **12/30 = 40% trong số người phản hồi**, không phải 40% của toàn bộ khách hàng. Hai mươi tổ chức không trả lời là phần chưa biết. Nhóm đủ trải nghiệm cũng không đại diện cho những người bỏ đi trước khi nhận giá trị.

Không dùng một mốc phần trăm được truyền miệng như giấy chứng nhận PMF. Mẫu, cách hỏi, thời điểm và đặc tính sản phẩm có thể làm kết quả khác nhau đáng kể.

### Phỏng vấn để giải thích, không chỉ xác nhận niềm tin

Nên chọn có chủ đích các nhóm đối lập: ở lại và rời đi; trả giá chuẩn và chỉ dùng khi giảm giá; tự triển khai và cần hỗ trợ; người dùng và người mua.

Những câu hỏi gắn với hành vi đã xảy ra thường hữu ích hơn lời hứa:

- “Lần gần nhất anh/chị xếp lịch mà không có công cụ này diễn ra thế nào?”
- “Tuần vừa rồi anh/chị vẫn làm phần nào bên ngoài sản phẩm?”
- “Ở thời điểm nào anh/chị đã cân nhắc quay về cách cũ?”
- “Khi nhận thông báo thu phí, ai đã quyết định và dựa trên điều gì?”
- “Nếu dừng dùng hôm nay, tuần tới anh/chị sẽ thay thế bằng cách nào?”

Không coi vài câu trích dẫn tích cực là tỷ lệ phổ biến trong thị trường. Phỏng vấn giúp hình thành và kiểm tra lời giải thích; số liệu hành vi giúp xem lời giải thích đó xuất hiện rộng đến đâu.

### Hành động cam kết mạnh hơn lời khen, nhưng vẫn cần bối cảnh

Trả tiền là một tín hiệu quan trọng khi mô hình sản phẩm yêu cầu người mua trả tiền. Tuy nhiên cần phân biệt:

- Trả giá chuẩn với dùng mã giảm sâu.
- Khoản thanh toán đầu với các lần gia hạn sau khi đã dùng thật.
- Doanh thu từ nhu cầu sản phẩm với doanh thu từ dịch vụ làm riêng.
- Người có quyền mua với người dùng thích sản phẩm nhưng không có ngân sách.

Với sản phẩm miễn phí cho người dùng cuối, không ép mọi người vào tiêu chí sẵn sàng trả tiền. Cần kiểm tra giá trị ở phía sử dụng và tính khả thi của bên thực sự tài trợ mô hình, chẳng hạn tổ chức mua dịch vụ. Còn với sản phẩm thuê bao, không có bằng chứng chi trả thì không nên tuyên bố giả thuyết giá đã được xác nhận.

## 5. Sản phẩm mẫu: hồ sơ quyết định PMF cho LịchCa

Tất cả dữ liệu dưới đây là **giả định phục vụ học tập**, không phải chuẩn ngành hay kết quả của một doanh nghiệp thật.

### Bối cảnh và quy ước

Sản phẩm **LịchCa** hỗ trợ lập và gửi lịch làm việc hằng tuần. Phân khúc giả thuyết là chuỗi quán từ 2–10 cửa hàng; người mua là chủ chuỗi, người dùng chính là quản lý cửa hàng.

- Đơn vị đo chính: tổ chức khách hàng, không phải từng nhân viên.
- Kích hoạt: tổ chức công bố lịch thật đầu tiên cho nhân viên trong 7 ngày sau đăng ký; lịch mẫu không được tính.
- Tuần 1 sau kích hoạt: 7 ngày kế tiếp sau thời điểm kích hoạt. Các tuần tiếp theo là các cửa sổ 7 ngày không chồng lấn.
- Còn sử dụng trong một tuần: tổ chức công bố ít nhất một lịch thật trong cửa sổ đó.
- Chỉ tính các cửa sổ đã kết thúc. Các cohort dưới đây được nhóm theo thời điểm kích hoạt; dữ liệu đã loại tài khoản nội bộ và trùng theo cùng một quy tắc.
- Có gói dùng thử 4 tuần. Hỗ trợ triển khai và ưu đãi chưa đồng đều giữa khách hàng; đây là hạn chế phải giữ trong diễn giải.

Hành vi công bố lịch là đại diện cho việc sử dụng, chưa chứng minh toàn bộ cửa hàng trong một tổ chức đều nhận giá trị. Vì vậy cần xem thêm độ phủ cửa hàng và kết quả công việc.

### Bảng cohort

| Cohort | Số tổ chức kích hoạt | Còn dùng tuần 1 | Còn dùng tuần 4 | Còn dùng tuần 8 |
|---|---:|---:|---:|---:|
| A | 70 | 49/70 = 70% | 35/70 = 50% | 28/70 = 40% |
| B | 80 | 60/80 = 75% | 44/80 = 55% | Chưa đủ thời gian |
| C | 100 | 80/100 = 80% | Chưa đủ thời gian | Chưa đủ thời gian |

Tỷ lệ tuần 1 tăng từ 70% lên 80% là tín hiệu tích cực về giai đoạn đầu. Nhưng chưa thể nói duy trì dài hơn đã cải thiện, vì B và C chưa đủ thời gian đến tuần 8. Nếu nguồn khách, phân khúc hoặc mức hỗ trợ thay đổi, ngay cả khác biệt tuần 1 cũng chưa thể quy hết cho thay đổi sản phẩm.

### Nhìn đủ mẫu số và phân khúc của cohort A

Cohort A xuất phát từ một nhóm gồm 100 tổ chức đăng ký đã hoàn tất cửa sổ kích hoạt. Trong đó 70 tổ chức kích hoạt, 28 còn dùng ở tuần 8.

\[
\text{Tỷ lệ kích hoạt} = 70/100 = 70\%
\]

\[
\text{Duy trì tuần 8 trong nhóm kích hoạt} = 28/70 = 40\%
\]

\[
\text{Từ đăng ký đến còn dùng tuần 8} = 28/100 = 28\%
\]

Ba con số trả lời ba câu hỏi khác nhau. Chỉ báo 40% mà bỏ mất 30 tổ chức không kích hoạt sẽ làm đội ngũ đánh giá quá cao toàn bộ hành trình.

Khi phân tách 70 tổ chức đã kích hoạt:

| Nhóm trong cohort A | Kích hoạt | Còn dùng tuần 8 | Duy trì tuần 8 |
|---|---:|---:|---:|
| Đúng phân khúc 2–10 cửa hàng | 40 | 24 | 60% |
| Ngoài phân khúc đó | 30 | 4 | Khoảng 13,3% |
| Tổng | 70 | 28 | 40% |

Đây là căn cứ để tập trung nghiên cứu nhóm 2–10 cửa hàng, không phải kết luận mọi khách hàng trong nhóm này đều phù hợp. Cỡ mẫu còn nhỏ; một vài tổ chức thay đổi hành vi đã có thể làm tỷ lệ đổi đáng kể. Cũng chưa có số đăng ký theo từng phân khúc, nên chưa tính được tỷ lệ kích hoạt riêng cho mỗi nhóm từ bảng này.

### Đối chiếu các tín hiệu còn lại

Trong 40 tổ chức đúng phân khúc đã kích hoạt:

- Có 24 tổ chức còn dùng ở tuần 8.
- Trong 24 tổ chức đó, 16 đã có thanh toán thực sau dùng thử; 10 trả giá chuẩn, 6 được giảm 50%.
- Mười tám trong 24 tổ chức còn dùng đã được nhà sáng lập trực tiếp hỗ trợ thiết lập lịch. Chưa có so sánh tương đương để biết mức hỗ trợ này tác động bao nhiêu.
- Chưa có đủ lịch sử cho nhiều lần gia hạn; chưa thể gọi đây là doanh thu bền vững.

Từ đó có thể báo cáo:

- 16/40 = 40% tổ chức đã kích hoạt đúng phân khúc vừa còn dùng vừa có thanh toán ở tuần 8.
- 16/24 ≈ 66,7% nếu chỉ xét các tổ chức đúng phân khúc còn dùng ở tuần 8.
- 10/40 = 25% tổ chức đã kích hoạt đúng phân khúc vừa còn dùng vừa đã trả giá chuẩn.

Tỷ lệ 66,7% không sai về số học, nhưng sai về diễn giải nếu trình bày như tỷ lệ chuyển đổi của toàn bộ nhóm đã kích hoạt. Cũng không được gộp 6 tổ chức giảm giá với 10 tổ chức trả giá chuẩn để khẳng định mức giá chuẩn đã được chấp nhận rộng rãi.

Đội ngũ còn ghi nhận ba loại bằng chứng:

| Bằng chứng | Quan sát giả định | Cách đọc thận trọng |
|---|---|---|
| Khảo sát | Trong cohort A, 50 tổ chức đã trải nghiệm ít nhất hai chu kỳ được mời, kể cả tổ chức hiện đã ngừng dùng; 30 phản hồi, 12 rất thất vọng nếu mất sản phẩm | Có tín hiệu cần sản phẩm ở người phản hồi; chưa rõ cơ cấu phân khúc của người phản hồi và chưa biết 20 tổ chức còn lại nghĩ gì |
| Phỏng vấn | Một số quản lý ở lại cho biết bớt gửi lại lịch; một số người bỏ dùng cho biết nhập dữ liệu ban đầu quá lâu | Hình thành hai giả thuyết về giá trị và rào cản; chưa đủ để ước lượng mức phổ biến hay số phút tiết kiệm |
| Giới thiệu | Có khách tự giới thiệu chuỗi khác, nhưng chưa theo dõi tổ chức được giới thiệu đến kích hoạt và duy trì | Là đầu mối tích cực, chưa chứng minh có kênh tăng trưởng lặp lại |

Không có dữ liệu về chi phí hỗ trợ và kết quả sử dụng của toàn bộ cửa hàng trong mỗi chuỗi. Đó là khoảng trống cần ghi lại, không phải mặc định bằng không hoặc mặc định tốt.

### Kết luận quản lý sản phẩm phù hợp với bằng chứng

> LịchCa có tín hiệu giá trị lặp lại trong nhóm chuỗi 2–10 cửa hàng: duy trì tuần 8 tốt hơn rõ rệt về mặt mô tả so với nhóm ngoài phân khúc và đã có khách trả giá chuẩn. Chưa đủ bằng chứng để mở rộng mạnh vì các cohort mới chưa đến tuần 8, phần lớn khách ở lại đã nhận hỗ trợ trực tiếp, và chưa quan sát đủ việc gia hạn. Hướng tiếp theo là kiểm chứng khả năng lặp lại trong đúng phân khúc với điều kiện giá và hỗ trợ được ghi rõ.

Kết luận này khác với cả hai cực đoan “đã đạt PMF vì có người trả tiền” và “chưa đạt PMF vì tổng duy trì chỉ 40%”. Nó xác định phần đã biết, phần chưa biết và phạm vi hành động.

Một quyết định hợp lý là ưu tiên giảm khó khăn thiết lập lịch, cải thiện đo lường kết quả công việc và theo dõi nhóm khách mục tiêu mới. Chưa có cơ sở ưu tiên một tính năng dành cho doanh nghiệp lớn chỉ vì một khách ngoài phân khúc yêu cầu. Cũng chưa có cơ sở tăng mạnh chi phí thu hút khách chỉ để làm đẹp số đăng ký.

### Sản phẩm đầu ra hoàn chỉnh: biên bản quyết định và quy tắc nghiệm thu

Bảng dưới là **biên bản mẫu đã điền từ dữ kiện LịchCa**, không phải kết quả kiểm chứng bổ sung. Các vai trò phụ trách là phân công đề xuất cho vòng kế tiếp, không phải tuyên bố một cuộc thử nghiệm đã diễn ra.

| Trường quyết định | Nội dung chốt trong hồ sơ |
|---|---|
| Phạm vi | Chuỗi 2–10 cửa hàng; đơn vị tổ chức; giá trị giả thuyết là giảm sửa và gửi lại lịch thật hằng tuần |
| Bằng chứng hành vi | Cohort A: kích hoạt 70/100; tuần 8 là 28/70 sau kích hoạt và 28/100 từ đăng ký. Trong phân khúc mục tiêu: 24/40 còn dùng tuần 8, so với 4/30 ngoài phân khúc |
| Bằng chứng cam kết | Trong 40 tổ chức mục tiêu đã kích hoạt: 16 vừa còn dùng vừa đã thanh toán; 10 vừa còn dùng vừa trả giá chuẩn. Chưa có chuỗi gia hạn đủ dài |
| Tiếng nói khách hàng | 12/30 phản hồi khảo sát rất thất vọng; 30/50 tổ chức được mời có phản hồi. Ý kiến về gửi lại lịch và nhập liệu tạo giả thuyết cần kiểm tra, không phải mức tiết kiệm đã đo |
| Bằng chứng ngược và khoảng trống | 18/24 tổ chức mục tiêu còn dùng được nhà sáng lập hỗ trợ; thiếu chi phí phục vụ, độ phủ cửa hàng, cơ cấu người trả lời khảo sát và số đăng ký từng phân khúc; B, C chưa đến tuần 8 |
| Quyết định hiện tại | Tiếp tục kiểm chứng ở phân khúc mục tiêu; chưa tăng mạnh thu hút hoặc đầu tư tính năng riêng cho doanh nghiệp lớn. Ưu tiên làm rõ rào cản thiết lập lịch |
| Công việc và người phụ trách đề xuất | Phân tích dữ liệu kiểm tra sự kiện và cửa sổ cohort; nghiên cứu người dùng đối chiếu người ở lại/rời đi và người mua; phụ trách sản phẩm chốt giá, giới hạn hỗ trợ và điều kiện ra quyết định trước vòng mới |
| Phép kiểm tra kế tiếp | Nhóm khách mục tiêu mới với giá và hỗ trợ được ghi trước; đo kích hoạt, tuần 4/8, thời gian hỗ trợ, độ phủ cửa hàng, kết quả công việc và thanh toán/gia hạn thực tế; ghi riêng mọi lần hỗ trợ ngoại lệ |
| Mốc xem lại và điều có thể đổi quyết định | Đọc hành vi khi nhóm mới hoàn tất tuần 8; đánh giá gia hạn riêng khi từng hợp đồng đến hạn. Nếu giá trị không lặp lại hoặc chỉ duy trì nhờ làm thay/giảm giá sâu, sửa cách cung cấp trước khi mở rộng; nếu lặp lại trong điều kiện phục vụ khả thi, mới cân nhắc mở rộng giới hạn |
| Giới hạn của hồ sơ | Chưa chốt được ngưỡng chi phí hay gia hạn vì thiếu dữ liệu nền. Quyết định được phê duyệt ở đây chỉ là tiếp tục học, không phải phê duyệt mở rộng; phải chốt tiêu chí kinh doanh trước vòng thử mới |

**Ba lựa chọn thiết kế và lý do:**

1. **Giữ ba mẫu số của hành trình cạnh nhau.** Người đọc thấy cả rào cản kích hoạt lẫn hành vi sau kích hoạt, thay vì chọn tỷ lệ đẹp nhất để báo cáo.
2. **Tách giá chuẩn, giảm giá và hỗ trợ thủ công.** Đây là các điều kiện có thể giải thích kết quả, nên phải gắn với từng tổ chức trước khi kiểm chứng khả năng lặp lại.
3. **Tách quyết định hiện tại khỏi điều kiện mở rộng tương lai.** Khoảng trống không bị lấp bằng số tự đặt; người phụ trách và mốc dữ liệu khiến quyết định có thể xem lại và không bị trì hoãn vô hạn.

**Quy tắc Given–When–Then xử lý ngoại lệ:**

| Mã | Given: điều kiện đầu vào | When: tình huống | Then: đầu ra bắt buộc |
|---|---|---|---|
| PMF-01 | Cohort B chỉ hoàn tất tuần 4 | Người đọc yêu cầu tỷ lệ tuần 8 | Hiển thị “chưa đủ thời gian”, không ghi 0% và không so với tuần 8 của A |
| PMF-02 | Chỉ biết 40 tổ chức mục tiêu đã kích hoạt, thiếu số đăng ký mục tiêu | Cần tỷ lệ kích hoạt riêng phân khúc | Ghi “chưa tính được”; yêu cầu bổ sung mẫu số, không dùng 100 đăng ký toàn bộ làm mẫu số thay thế |
| PMF-03 | Một tổ chức cần hỗ trợ khẩn để không gián đoạn lịch thật | Hỗ trợ vượt quy trình thử đã chốt | Vẫn bảo vệ công việc khách hàng; ghi thời gian, lý do và gắn cờ ngoại lệ, không xóa tổ chức khỏi cohort để làm đẹp kết quả |
| PMF-04 | Người mua chưa đến ngày gia hạn | Tổng hợp báo cáo cam kết | Ghi “chưa có cơ hội gia hạn”, không coi là gia hạn thành công hay từ chối; chỉ kết luận khi cửa sổ hợp lệ đã khép lại |

Như vậy hồ sơ đi từ giả thuyết, quy ước đo và dữ kiện đến kết luận, phân công và cách xử lý dữ liệu chưa sẵn sàng. Đây là quy tắc ra quyết định cho tình huống giả định này, không phải một thang điểm PMF chung cho mọi sản phẩm.

## 6. Khi các tín hiệu mâu thuẫn, biến mâu thuẫn thành câu hỏi kiểm chứng

| Tình huống | Những cách giải thích cần phân biệt | Việc kiểm tra tiếp theo |
|---|---|---|
| Khảo sát rất tích cực, duy trì thấp | Người hài lòng mới trả lời; nhu cầu ít xảy ra; hành vi đo sai; lời khen xã giao | So người phản hồi và không phản hồi; phỏng vấn người rời đi; kiểm tra chu kỳ nhu cầu và dữ liệu sự kiện |
| Duy trì cao, ít người trả tiền | Người dùng khác người mua; giá trị chưa đủ cho ngân sách; đang cung cấp miễn phí quá lâu | Trao đổi với người có quyền mua; kiểm tra quyết định mua thực tế ở điều kiện giá rõ ràng |
| Doanh thu tăng, sử dụng giảm | Trả trước; hợp đồng dài; doanh thu tập trung ở một khách; dịch vụ làm riêng chiếm phần lớn | Tách cohort doanh thu, sử dụng và gia hạn; xem mức tập trung khách hàng và cơ cấu nguồn thu |
| Người dùng tổng thể tăng, các cohort cũ rời đi | Thu hút mới đang bù cho mất khách | Vẽ riêng duy trì theo cohort; xem số khách cũ còn lại và nguồn tăng trưởng |
| Một phân khúc tốt, tổng thể yếu | Giá trị thực chỉ phù hợp nhóm hẹp; nhóm tốt được hỗ trợ hoặc chọn lọc khác biệt | Kiểm tra điều kiện của hai nhóm; lặp lại với nhóm mục tiêu mới trước khi đổi định vị rộng |
| Trả tiền và duy trì tốt, triển khai rất tốn công | Giá trị là có thật nhưng cách cung cấp còn dựa vào dịch vụ thủ công | Ghi thời gian hỗ trợ; xác định phần nào khách cần, phần nào có thể đơn giản hóa; thử điều kiện hỗ trợ có thể duy trì |
| Giới thiệu nhiều, người được giới thiệu ít ở lại | Phần thưởng tạo động lực giới thiệu nhưng không bảo đảm đúng khách | Theo dõi từ nguồn giới thiệu đến giá trị đầu tiên và duy trì, không chỉ đếm lời mời |

Không chọn cách giải thích thuận lợi nhất cho đội ngũ khi chưa kiểm tra. Mỗi mâu thuẫn là một cơ hội phân biệt hai hoặc nhiều giả thuyết cạnh tranh.

## 7. Tổ chức một vòng đánh giá có thể dẫn tới quyết định

### Bước 1: Chốt phạm vi trước khi xem kết quả

Viết một câu giả thuyết gồm phân khúc, vấn đề, giá trị và điều kiện cung cấp. Chọn khoảng quan sát đủ cho công việc lặp lại hoặc quyết định mua xảy ra. Sản phẩm giải quyết việc theo năm không thể bị đánh giá bằng yêu cầu quay lại hằng tuần.

### Bước 2: Chọn số ít tín hiệu chính và các điều kiện bảo vệ

Một bộ theo dõi cho LịchCa có thể gồm:

- Kích hoạt và duy trì tuần 4, tuần 8 ở đúng phân khúc.
- Kết quả công việc được kiểm chứng bằng một cách đo nhất quán.
- Thanh toán giá chuẩn và tiếp tục sử dụng sau thanh toán.
- Gia hạn khi đã đến hạn, kèm lý do không gia hạn.
- Thời gian hỗ trợ trên mỗi tổ chức và tỷ lệ cửa hàng thực sự dùng.

Điều kiện bảo vệ là các yếu tố không được đánh đổi để làm đẹp chỉ số chính, chẳng hạn chất lượng lịch, mức độ lỗi nghiêm trọng hoặc gánh nặng nhập liệu của quản lý. Không cải thiện tỷ lệ “công bố lịch” bằng cách khuyến khích công bố nhiều lịch không dùng được.

### Bước 3: Kiểm tra chất lượng đo lường và tính so sánh

Trước khi diễn giải, xác nhận không có sự kiện bị ghi hai lần, thay đổi định nghĩa âm thầm, cửa sổ quan sát chưa khép lại hoặc tài khoản thử lẫn vào mẫu. Khi đổi sự kiện đo, phải ghi thời điểm và không giả vờ hai chuỗi trước sau hoàn toàn tương đương.

Phân tách các yếu tố có thể làm lệch so sánh: nguồn khách, mức giảm giá, phiên bản sản phẩm, phân khúc, mùa vụ và mức hỗ trợ. Không chia nhỏ đến mức mỗi ô chỉ còn vài người rồi chọn riêng ô đẹp nhất để tuyên bố thành công.

### Bước 4: Thu thập lời giải thích từ cả người ở lại lẫn người rời đi

Kết hợp dữ liệu hành vi với một số cuộc phỏng vấn có chủ đích. Với mỗi phát hiện, ghi đó là dữ kiện quan sát được hay lời giải thích đang cần kiểm chứng. “Nhiều người bỏ sau nhập dữ liệu” là quan sát; “biểu mẫu dài là nguyên nhân duy nhất” là giả thuyết.

### Bước 5: Lập bảng quyết định thay vì chỉ trình bày biểu đồ

| Thành phần | Nội dung cần ghi |
|---|---|
| Nhận định | PMF đang có tín hiệu ở đâu, trong điều kiện nào? |
| Bằng chứng ủng hộ | Các tỷ lệ với tử số, mẫu số, tuổi cohort; hành vi và cam kết thực tế |
| Bằng chứng ngược | Khách bỏ đi, không trả tiền, phụ thuộc hỗ trợ, thiếu giá trị ở một số vai trò |
| Độ chắc chắn | Mẫu lớn hay nhỏ, dữ liệu đã đủ thời gian chưa, có yếu tố gây nhiễu gì? |
| Quyết định | Tiếp tục kiểm chứng, thu hẹp phân khúc, cải thiện giải pháp hay mở rộng có kiểm soát? |
| Điều có thể đổi quyết định | Kết quả nào ở vòng sau sẽ khiến đội ngũ dừng hoặc đổi hướng? |
| Người phụ trách và lần xem lại | Ai làm rõ khoảng trống nào; mốc nào có đủ dữ liệu mới? |

Không nên tạo cảm giác chính xác giả bằng một nhãn “độ tin cậy 87%” không có phương pháp tính. Có thể diễn đạt rõ: “chắc về hành vi tuần 1, chưa chắc về gia hạn vì phần lớn khách chưa đến hạn”.

### Bước 6: Chọn phép kiểm tra kế tiếp có giá trị thông tin cao

Với LịchCa, thử nghiệm hữu ích không nhất thiết là thêm nhiều tính năng. Có thể tuyển một nhóm mới đúng phân khúc, giữ rõ mức giá và một quy trình hỗ trợ có giới hạn, theo dõi đến tuần 8 và tới các cơ hội gia hạn thực tế.

Trước khi bắt đầu, đội ngũ cần ghi:

1. Bất định chính: khách có nhận và duy trì giá trị khi không có nhà sáng lập làm thay hay không?
2. Điều kiện thử: tiêu chí chọn khách, giá, phiên bản, hỗ trợ và cách ghi nhận phần trợ giúp ngoại lệ.
3. Kết quả chính: duy trì cùng kỳ, kết quả công việc, thanh toán và gia hạn, không chỉ đăng ký.
4. Tiêu chí tiếp tục hoặc dừng: ngưỡng nội bộ dựa trên điều kiện kinh doanh và mức rủi ro chấp nhận, không gọi là ngưỡng PMF phổ quát.
5. Thời điểm đọc kết quả: sau khi hoàn tất cửa sổ cần quan sát, không dừng sớm ngay khi thấy tỷ lệ đẹp.

Nếu muốn biết một thay đổi cụ thể gây ra cải thiện hay không, cần thiết kế so sánh phù hợp. Khi có đủ điều kiện, phân bổ ngẫu nhiên giúp giảm khác biệt sẵn có giữa các nhóm. Nếu chỉ chạy thử nghiệm trước–sau với mẫu nhỏ, vẫn có thể học nhưng phải ghi rõ hạn chế về suy luận nhân quả. Không rút bỏ hỗ trợ thiết yếu hoặc làm ảnh hưởng công việc thật chỉ để có một phép thử “sạch”.

### Bước 7: Mở rộng theo mức bằng chứng

- **Bằng chứng còn yếu:** ưu tiên kiểm chứng vấn đề, giá trị đầu tiên và nguyên nhân rời đi; hạn chế mở rộng thu hút.
- **Tín hiệu tốt ở nhóm hẹp:** tập trung định vị và giải pháp cho nhóm đó; kiểm tra lặp lại ở khách mới tương tự.
- **Nhiều tín hiệu đồng thuận qua đủ chu kỳ:** có cơ sở mở rộng có kiểm soát, tiếp tục theo dõi cohort, chất lượng và chi phí phục vụ.
- **Tín hiệu suy yếu sau khi mở rộng:** kiểm tra thay đổi cơ cấu khách, điều kiện cung cấp và chất lượng, không mặc định giải pháp là mua thêm lưu lượng.

PMF là một trạng thái cần duy trì. Thay đổi giá, đối thủ, nhu cầu hoặc phân khúc có thể khiến bằng chứng cũ không còn áp dụng nguyên vẹn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tuyên bố “PMF đạt 40%” chỉ từ khảo sát | Biến một chỉ báo thái độ trong mẫu phản hồi thành kết luận toàn thị trường; bỏ qua người rời đi và không phản hồi | Sai: “40% khách cần sản phẩm”. Đúng: “12/30 người phản hồi rất thất vọng; 30/50 người được mời phản hồi”; đối chiếu duy trì và lý do không trả lời |
| Báo 28/70 mà gọi là kết quả của toàn bộ người đăng ký | Chọn mẫu đã kích hoạt làm mất 30 tổ chức chưa nhận giá trị | Ghi rõ 40% sau kích hoạt và thêm 28/100 = 28% từ đăng ký; điều tra rào cản trước kích hoạt riêng |
| Ghi tuần 8 của cohort mới là 0% hoặc kết luận tốt hơn chỉ nhờ tuần 1 | Nhầm dữ liệu chưa xuất hiện với thất bại, hoặc so khác tuổi sử dụng | Đánh dấu “chưa đủ thời gian”; so tuần 1 với tuần 1 và chờ cùng cửa sổ tuần 8 trước khi kết luận dài hạn |
| Dùng doanh thu tăng làm bằng chứng khách muốn gia hạn | Trả trước, hợp đồng hoặc giảm giá có thể che việc không sử dụng | Tách giá chuẩn/giảm giá, thanh toán đầu/gia hạn và sử dụng; chỉ tính cơ hội gia hạn đã thực sự đến hạn |
| Kết luận một tính năng gây tăng duy trì vì người dùng tính năng đó ở lại lâu hơn | Nhóm này có thể vốn có nhu cầu mạnh hoặc được hỗ trợ nhiều hơn; đầu tư nhầm vào tương quan | Ghi rõ đây là giả thuyết; thiết kế so sánh tương đương, phân bổ ngẫu nhiên khi khả thi và không gây hại công việc khách |
| Chỉ giữ phân khúc có số đẹp, bỏ chi phí nhà sáng lập làm thay | Chọn lọc sau khi xem dữ liệu và giấu điều kiện cung cấp; mở rộng làm quá tải phục vụ | Công bố lý do chọn phân khúc, lưu cả bằng chứng ngược, ghi hỗ trợ trên từng tổ chức và kiểm chứng lại ở khách mục tiêu mới |
| Đếm số lịch công bố như kết quả công việc cuối cùng | Sự kiện đại diện có thể tăng dù lịch sai hoặc quản lý phải sửa nhiều hơn | Đối chiếu lịch thật được dùng, thời gian sửa và lỗi nghiêm trọng; đặt điều kiện chất lượng không được đánh đổi để tăng số sự kiện |

## Bài thực hành

Bốn bài dưới là các nhiệm vụ độc lập, dùng dữ liệu giả định của công cụ quản lý yêu cầu hỗ trợ cho cửa hàng. Không cộng dữ liệu giữa các bài. Trừ chỗ ghi “chưa đủ thời gian”, mọi cửa sổ quan sát nêu trong đề đã khép lại; đơn vị đo là tổ chức và dữ liệu đã loại tài khoản thử, trùng theo một quy tắc nhất quán.

### Bài 1. Tính đúng hành trình và phân khúc

**Đầu vào:** Cohort X có 120 tổ chức đăng ký, 90 kích hoạt và 45 còn dùng tuần 8. Trong 90 tổ chức kích hoạt, nhóm bán trực tuyến có 50 tổ chức với 35 còn dùng tuần 8; nhóm khác có 40 với 10 còn dùng. “Còn dùng” là xử lý ít nhất một yêu cầu hỗ trợ thật trong tuần; lịch sử nhóm đã kích hoạt đủ tuổi tuần 8, còn 120 tổ chức đều đã khép cửa sổ kích hoạt.

**Đầu ra:** Lập bảng năm tỷ lệ: kích hoạt, duy trì tuần 8 sau kích hoạt, từ đăng ký đến tuần 8, duy trì tuần 8 của từng phân khúc. Viết hai câu nêu vì sao số tổng chưa đủ và vì sao khác biệt phân khúc chưa chứng minh nhân quả.

### Bài 2. Xử lý cohort chưa đủ tuổi

**Đầu vào:** Cùng định nghĩa “xử lý ít nhất một yêu cầu hỗ trợ thật trong tuần”, cohort X có 90 tổ chức kích hoạt, 72 còn dùng tuần 1 và 45 còn dùng tuần 8. Cohort Y có 100 tổ chức kích hoạt, 85 còn dùng tuần 1 nhưng chưa đến tuần 8. Chưa có dữ liệu so sánh nguồn khách, phân khúc, phiên bản và hỗ trợ giữa hai cohort.

**Đầu ra:** Viết ba dòng báo cáo: phép so sánh cùng kỳ tính được, cách hiển thị tuần 8 của Y, và kết luận có thể/không thể rút ra về cải thiện PMF. Liệt kê ít nhất hai điều kiện cần kiểm tra trước khi quy kết thay đổi cho sản phẩm.

### Bài 3. Đọc khảo sát và thanh toán không đổi mẫu số

**Đầu vào:** Có 60 tổ chức đã đủ trải nghiệm được mời khảo sát, 30 phản hồi và 18 rất thất vọng nếu mất sản phẩm. Trong một nhóm bán trực tuyến riêng có 50 tổ chức đã kích hoạt, 35 còn dùng tuần 8; trong 35 tổ chức này, 20 đã trả tiền, gồm 12 trả giá chuẩn và 8 giảm một nửa. Chưa biết người trả lời khảo sát có thuộc nhóm trả tiền hay không; chưa có lịch sử nhiều lần gia hạn.

**Đầu ra:** Tính tỷ lệ “rất thất vọng” trong người phản hồi và tỷ lệ phản hồi; tính tỷ lệ vừa còn dùng vừa đã trả tiền trên nhóm kích hoạt và trên nhóm còn dùng; tính tỷ lệ vừa còn dùng vừa trả giá chuẩn trên nhóm kích hoạt. Viết ba điều chưa biết và giải thích vì sao không được nhân các tỷ lệ khảo sát, thanh toán để tạo “xác suất PMF”.

### Bài 4. Tổng hợp hồ sơ quyết định và hai phép kiểm tra

**Đầu vào:** Nhóm bán trực tuyến có 50 tổ chức kích hoạt, 35 còn dùng tuần 8; nhóm khác có 40 kích hoạt, 10 còn dùng tuần 8. Trong 35 tổ chức bán trực tuyến còn dùng, 20 đã trả tiền: 12 giá chuẩn, 8 giảm một nửa; 30 được nhà sáng lập hỗ trợ nhập dữ liệu. Chưa biết mức hỗ trợ ở nhóm còn lại, chưa có chi phí hỗ trợ hay nhiều lần gia hạn. Khảo sát đủ trải nghiệm mời 60 tổ chức, 30 phản hồi, 18 rất thất vọng; chưa rõ cơ cấu người phản hồi.

**Đầu ra:** Viết kết luận tối đa bốn câu gồm phân khúc có tín hiệu, bằng chứng ngược và quyết định tiếp theo. Thiết kế hai phiếu kiểm tra, mỗi phiếu nêu bất định, dữ liệu cần thu, điều kiện giá/hỗ trợ, mốc đọc và kết quả nào làm đổi quyết định. Không tự bịa số liệu chi phí hoặc tuyên bố sẵn một ngưỡng PMF chung.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.** Kích hoạt: 90/120 = 75%; duy trì tuần 8 sau kích hoạt: 45/90 = 50%; từ đăng ký đến tuần 8: 45/120 = 37,5%; nhóm bán trực tuyến: 35/50 = 70%; nhóm khác: 10/40 = 25%. Không gọi cả ba tỷ lệ đầu là “giữ chân” mà thiếu định nghĩa: mỗi tỷ lệ phản ánh một đoạn khác nhau của hành trình. Số tổng 50% che khác biệt phân khúc, nhưng chênh lệch 70% và 25% vẫn có thể gắn với nhu cầu, nguồn khách hoặc hỗ trợ khác nhau chứ chưa chứng minh đặc điểm phân khúc gây ra duy trì.

**Bài 2.** Tuần 1 của X là 72/90 = 80%, của Y là 85/100 = 85%: Y cao hơn 5 điểm phần trăm về mặt mô tả ở cùng kỳ đầu. Tuần 8 của Y phải ghi “chưa đủ thời gian”, không ghi 0% và không lấy 85% so với 45/90 = 50% tuần 8 của X. Có tín hiệu đầu hành trình tốt hơn, chưa đủ để nói PMF tốt hơn hay sản phẩm gây cải thiện; cần kiểm tra nguồn khách, cơ cấu phân khúc, phiên bản và mức hỗ trợ, đồng thời chờ tuổi quan sát tương đương.

**Bài 3.** Khảo sát: 18/30 = 60% người phản hồi rất thất vọng; tỷ lệ phản hồi 30/60 = 50%. Thanh toán trong số còn dùng: 20/35 ≈ 57,1%; vừa còn dùng vừa đã thanh toán trên nhóm kích hoạt: 20/50 = 40%; vừa còn dùng vừa trả giá chuẩn: 12/50 = 24%. Còn thiếu góc nhìn của người không phản hồi/người bỏ trước đủ trải nghiệm, vai trò và phân khúc người trả lời, khả năng gia hạn giá chuẩn sau sử dụng thật. Không được suy ra 60% toàn bộ người đăng ký rất cần sản phẩm; cũng không nhân các tỷ lệ vì các mẫu không được nối ở cấp tổ chức, không có giả thiết xác suất hợp lệ và không có mô hình định nghĩa “xác suất PMF”.

**Bài 4.** Một kết luận bốn câu: “Nhóm bán trực tuyến có tín hiệu giá trị lặp lại, với 35/50 tổ chức đã kích hoạt còn dùng tuần 8 và đã có khách trả giá chuẩn. Chưa đủ bằng chứng mở rộng vì 30/35 tổ chức còn dùng được hỗ trợ nhập dữ liệu và chưa quan sát nhiều lần gia hạn. Khảo sát ủng hộ việc tìm hiểu tiếp nhưng chưa đại diện toàn bộ khách hàng. Nên tập trung kiểm chứng triển khai có thể lặp lại và khả năng tiếp tục trả giá chuẩn trước khi tăng mạnh thu hút.”

| Phiếu kiểm tra | Bất định và điều kiện | Dữ liệu, mốc đọc | Điều làm đổi quyết định |
|---|---|---|---|
| 1. Lặp lại giá trị với hỗ trợ có thể duy trì | Khách mục tiêu mới có nhận giá trị khi không được nhà sáng lập làm thay không? Chốt trước giá, phiên bản, quy trình hỗ trợ; vẫn cung cấp trợ giúp thiết yếu và gắn cờ ngoại lệ | Theo dõi kích hoạt, duy trì cùng kỳ, thời gian hỗ trợ, chất lượng xử lý yêu cầu và kết quả công việc; chỉ đọc tuần 8 khi đủ tuổi | Nếu giá trị không lặp lại hoặc vượt giới hạn phục vụ đã duyệt, sửa cách cung cấp trước mở rộng. Khi chưa có dữ liệu chi phí để duyệt giới hạn, hoàn tất đo chi phí trước khi cho phép tăng thu hút |
| 2. Cam kết sau trả tiền | Khách tiếp tục vì giá trị hay chỉ vì ưu đãi? Ghi riêng khách trả giá chuẩn/giảm giá, mức hỗ trợ và quyền quyết định của người mua; không thay giá âm thầm để thử | Theo dõi đến kỳ thanh toán/gia hạn thực tế, mức giá thực thu, sử dụng sau thanh toán; phỏng vấn cả người gia hạn và không gia hạn, không coi người chưa đến hạn là thành công/thất bại | Nếu chỉ tiếp tục khi giảm sâu hoặc không dùng sau trả tiền, xem lại định vị, giá và giá trị. Chỉ cân nhắc mở rộng giới hạn khi cam kết và hành vi lặp lại đáp ứng tiêu chí kinh doanh đã chốt trước |

Hai phiếu tách bất định về cung cấp giá trị khỏi bất định về chi trả nên tránh giải thích mọi vấn đề bằng một tính năng mới. Mức hỗ trợ ở nhóm rời đi còn thiếu: phải bổ sung trước khi so sánh ảnh hưởng của hỗ trợ, không suy diễn từ 30/35 người ở lại.

</details>

## Câu hỏi tự kiểm tra

1. PMF trong một thị trường ngách khác khả năng mở rộng mô hình ở điểm nào?
2. Vì sao công bố lịch hoặc xử lý một yêu cầu chỉ là đại diện, chưa tự chứng minh kết quả công việc của khách hàng?
3. “Quay lại đúng tuần 8” khác “quay lại vào tuần 8 hoặc sau đó” như thế nào khi đọc đường duy trì?
4. Vì sao người mua và người dùng cần được tách khi đối chiếu phỏng vấn với gia hạn?
5. Nếu sản phẩm phục vụ công việc chỉ phát sinh mỗi năm, dùng tỷ lệ quay lại hằng tuần làm tiêu chuẩn PMF sẽ sai ở đâu?
6. Khi nhận hỗ trợ ngoài kế hoạch, vì sao không nên xóa tổ chức đó khỏi cohort hoặc rút hỗ trợ thiết yếu chỉ để giữ phép thử sạch?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

**Câu 1.** PMF ngách nói về giá trị phù hợp và lặp lại ở nhóm khách cụ thể; mở rộng còn cần phân phối và phục vụ khả thi. Một nhóm rất cần sản phẩm vẫn có thể quá tốn công triển khai để mở rộng theo cách hiện tại.

**Câu 2.** Một sự kiện đo được cho thấy hành động đã xảy ra, không cho biết lịch có đúng hoặc yêu cầu có được giải quyết tốt không. Cần đối chiếu thời gian, lỗi và kết quả thực mà khách quan tâm để tránh tối ưu thao tác thay vì giá trị.

**Câu 3.** Định nghĩa thứ nhất chỉ tính hành vi trong đúng cửa sổ tuần 8; định nghĩa thứ hai nhận cả người chỉ quay lại ở kỳ muộn hơn và cần chân trời quan sát rõ ràng. Trộn hai cách tính tạo xu hướng giả dù hành vi thực không đổi.

**Câu 4.** Người dùng đánh giá trải nghiệm công việc, còn người mua có thể quyết định theo ngân sách hoặc kết quả ở cấp tổ chức. Lời khen của người dùng không bảo đảm người có quyền mua sẽ gia hạn, nên phải đối chiếu cả hai vai trò.

**Câu 5.** Nhu cầu chưa xuất hiện thì không quay lại không đồng nghĩa mất giá trị. Cần xét hoàn thành công việc ở dịp phù hợp, lựa chọn ở chu kỳ nhu cầu kế tiếp và cam kết liên quan, không áp tần suất của sản phẩm dùng hằng tuần.

**Câu 6.** Xóa sau khi biết kết quả làm lệch mẫu; rút hỗ trợ thiết yếu có thể gây hại công việc khách. Giữ tổ chức trong cohort, ghi rõ trợ giúp ngoại lệ, báo giới hạn suy luận và kiểm tra khả năng phục vụ lặp lại bằng thiết kế an toàn hơn.

</details>

## Checklist nghiệm thu

- [ ] Nhận định nêu đúng phân khúc, vấn đề, giá trị và điều kiện giá/hỗ trợ, không suy rộng cho cả thị trường.
- [ ] Sự kiện kích hoạt và duy trì đại diện cho công việc thật, đã loại tài khoản thử và trùng theo quy tắc công bố.
- [ ] Mọi tỷ lệ ghi tử số, mẫu số và đơn vị tổ chức/cá nhân nhất quán; không tráo mẫu số giữa đăng ký và kích hoạt.
- [ ] Cohort được so ở cùng tuổi, cùng định nghĩa cửa sổ; ô chưa đủ tuổi được ghi rõ thay vì 0%.
- [ ] Có đối chiếu kết quả công việc hoặc chất lượng, không chỉ số lần thực hiện sự kiện trong sản phẩm.
- [ ] Khảo sát công bố tiêu chí mời, số mời/phản hồi và khoảng trống của người không trả lời; không tuyên bố mẫu đại diện khi chưa kiểm tra.
- [ ] Đã tách thanh toán đầu, gia hạn đến hạn, giá chuẩn và ưu đãi; khách chưa có cơ hội gia hạn không bị phân loại sai.
- [ ] Ghi được hỗ trợ thủ công, độ phủ trong tài khoản và chi phí chưa biết; không mặc định dữ liệu thiếu bằng không.
- [ ] Hồ sơ giữ cả bằng chứng thuận và nghịch, phân biệt mô tả/tương quan với kết luận nhân quả; ngoại lệ có dấu vết xử lý.
- [ ] Quyết định nêu người phụ trách, mốc đọc đúng cửa sổ, điều có thể đổi hướng và điều kiện chất lượng không được đánh đổi.

## 8. Những nguyên tắc cần giữ khi đưa PMF vào quyết định sản phẩm

1. **Luôn nói rõ “phù hợp với ai và trong điều kiện nào”.** PMF của một phân khúc không tự động mở rộng sang phân khúc khác.
2. **Đọc hành vi qua đủ chu kỳ và đúng mẫu số.** Không dùng tăng trưởng đăng ký để thay cho giá trị lặp lại.
3. **Dùng khảo sát để hiểu sự cần thiết, dùng phỏng vấn để giải thích và đối chiếu bằng hành động.** Không nguồn nào tự thay thế được các nguồn còn lại.
4. **Phân biệt giá trị sản phẩm với tác động của ưu đãi, hợp đồng và hỗ trợ thủ công.** Những điều kiện này phải xuất hiện trong kết luận.
5. **Giữ cả bằng chứng thuận lẫn nghịch.** Tín hiệu mâu thuẫn là câu hỏi cần kiểm chứng, không phải dữ liệu cần giấu đi.
6. **Kết thúc bằng một quyết định có thể xem lại.** Nêu điều đã biết, điều còn chưa biết và bằng chứng tiếp theo có khả năng làm thay đổi hướng phát triển.

Đánh giá PMF tốt không tạo ra một khẩu hiệu để ăn mừng. Nó giúp đội ngũ biết nên giải quyết vấn đề nào, phục vụ nhóm khách nào và chỉ mở rộng khi có đủ căn cứ rằng giá trị có thể tiếp tục được tạo ra.

## Tài liệu tham khảo

Ba nguồn dưới là tài liệu gốc của người thực hành và nhà cung cấp công cụ; chúng không ban hành một tiêu chuẩn chứng nhận PMF chung. Các bảng và biên bản LịchCa trong bài là tình huống học tập độc lập, không phải số liệu lấy từ các nguồn này.

1. [Y Combinator — The Real Product Market Fit, Michael Seibel](https://www.ycombinator.com/library/5z-the-real-product-market-fit). Tra cứu lập luận phân biệt sức kéo thực của thị trường với dấu hiệu thành công bề mặt trước khi mở rộng.
2. [First Round Review — How Superhuman Built an Engine to Find Product Market Fit, Rahul Vohra](https://review.firstround.com/how-superhuman-built-an-engine-to-find-product-market-fit/). Tra cứu cách dùng khảo sát và phân khúc để tìm nhóm nhận lợi ích mạnh; đọc các mốc phần trăm trong bối cảnh ca sản phẩm, không biến thành ngưỡng phổ quát.
3. [Amplitude Docs — Interpret your retention analysis](https://amplitude.com/docs/analytics/charts/retention-analysis/retention-analysis-interpret). Tra cứu sự kiện bắt đầu, cohort, cửa sổ thời gian và khác biệt giữa Return On với Return On or After để không trộn định nghĩa duy trì.
