# Kiểm chứng nhu cầu bằng landing page và đăng ký quan tâm

> **Trọng tâm bài học:** Thiết kế landing page để quan sát một hành động đăng ký có ý nghĩa ở phân khúc cụ thể, rồi dùng kết quả cho một quyết định khám phá đã định trước. **Nguyên tắc cốt lõi:** Giữ lời hứa trung thực, đếm nhất quán và chỉ kết luận trong phạm vi hành vi đã quan sát; đăng ký quan tâm chưa chứng minh việc sử dụng hay trả tiền.

## Mục tiêu học tập

- Phân biệt tín hiệu quan tâm, đăng ký đúng đối tượng và bằng chứng về sẵn sàng trả tiền.
- Thiết kế thẻ thử nghiệm có phân khúc, lời đề nghị, chỉ số chính, ngưỡng quyết định và điều kiện dừng rõ ràng.
- Xây dựng luồng đăng ký minh bạch cùng định nghĩa sự kiện, quy tắc loại trùng và cửa sổ xác nhận.
- Tính tỷ lệ đăng ký đúng đối tượng và chi phí cho mỗi lead từ cùng một tập dữ liệu hợp lệ.
- Chẩn đoán điểm rơi trong phễu và lựa chọn bước kiểm chứng tiếp theo mà không suy diễn vượt bằng chứng.

Một nhóm sản phẩm có thể làm ra giao diện rất đẹp mà vẫn chưa biết ai thực sự cần sản phẩm. Landing page, tức trang giới thiệu tập trung vào một lời đề nghị, giúp đưa giả thuyết nhu cầu ra trước người dùng trước khi đầu tư xây dựng giải pháp đầy đủ. Hành vi đăng ký quan tâm tạo ra bằng chứng cụ thể hơn một lời khen trong phỏng vấn, nhưng chưa tương đương với sử dụng hoặc trả tiền.

Trong quản lý sản phẩm, mục đích của thử nghiệm này không phải là thu được một con số chuyển đổi đẹp. Mục đích là giảm bất định đủ để quyết định: tiếp tục kiểm chứng, thay đổi phân khúc hoặc lời đề nghị, hay dừng đầu tư vào hướng hiện tại. Bài học này trình bày cách thiết kế, triển khai và đọc một thử nghiệm landing page theo đúng giới hạn của bằng chứng mà nó tạo ra.

## 1. Landing page kiểm chứng điều gì?

### Tách nhu cầu khỏi sự thích thú

Một giả thuyết nhu cầu có ít nhất bốn thành phần:

- **Ai:** một nhóm người hoặc tổ chức có đặc điểm và hoàn cảnh cụ thể.
- **Vấn đề:** tình huống khó khăn đủ thường xuyên hoặc đủ nghiêm trọng để họ muốn thay đổi.
- **Giá trị được hứa hẹn:** kết quả mà giải pháp dự kiến mang lại.
- **Mức đánh đổi:** tiền, thời gian, dữ liệu hoặc công sức mà họ sẵn sàng bỏ ra để tiến gần đến kết quả đó.

Trang giới thiệu chỉ đưa người xem qua một số bước trong chuỗi bằng chứng:

> Nhìn thấy lời đề nghị → hiểu và thấy liên quan → thực hiện một hành động → tham gia trải nghiệm → tiếp tục sử dụng → chấp nhận đánh đổi lâu dài.

Đăng ký danh sách chờ thường dừng ở bước thực hiện một hành động ban đầu. Nó có thể phản ánh mong muốn được biết thêm, sự tò mò hoặc kỳ vọng vào một ưu đãi. Không được tự diễn giải thành bằng chứng rằng người đó chắc chắn sẽ mua.

| Câu hỏi sản phẩm | Landing page có thể giúp quan sát | Điều chưa thể kết luận chỉ từ đăng ký |
|---|---|---|
| Thông điệp có chạm đúng người không? | Người từ một nguồn cụ thể có nhấp, đọc và đăng ký hay không | Toàn bộ thị trường đều có nhu cầu tương tự |
| Lời đề nghị có đủ hấp dẫn không? | Tỷ lệ thực hiện CTA dưới điều kiện đã công bố | Giải pháp sẽ thực sự tạo ra kết quả được hứa hẹn |
| Có tiếp cận được khách hàng mục tiêu không? | Số và chi phí người quan tâm đúng tiêu chí trong một kênh | Kênh có thể mở rộng mà vẫn giữ nguyên chi phí |
| Mức giá nêu trên trang có cản trở quan tâm không? | Có người đăng ký sau khi nhìn thấy mức giá dự kiến | Họ sẵn sàng thanh toán mức giá đó |
| Nên học gì tiếp theo? | Nhóm đăng ký, câu hỏi và điểm rơi trong phễu | Tính năng nào sẽ tạo giữ chân hay lợi nhuận |

Kết luận tốt luôn có phạm vi: “Có tín hiệu quan tâm ở nhóm X, qua kênh Y, với lời đề nghị Z và mức cam kết C”. Tránh kết luận rộng như “đã xác nhận nhu cầu thị trường”.

### Khi nào nên và không nên dùng?

Thử nghiệm phù hợp khi nhóm có thể diễn đạt một lời đề nghị đủ cụ thể, tiếp cận được người dùng mục tiêu và có một hành động tiếp theo thực sự để phục vụ người đăng ký. Nó đặc biệt hữu ích để sàng lọc hướng giải pháp hoặc so sánh phản ứng của các phân khúc trước khi xây dựng.

Nếu nhóm còn chưa hiểu người dùng gặp vấn đề gì, một trang chung chung thường chỉ kiểm chứng năng lực viết quảng cáo. Khi đó, nên tìm hiểu bối cảnh, công việc hiện tại và cách họ đang giải quyết vấn đề trước. Nếu rủi ro lớn nhất là khả năng sử dụng hoặc tính khả thi kỹ thuật, đăng ký quan tâm không trực tiếp giải quyết được rủi ro ấy; cần nguyên mẫu có tương tác hoặc thử nghiệm kỹ thuật phù hợp.

## 2. Bắt đầu bằng quyết định, không bắt đầu bằng thiết kế trang

Trước khi tạo trang, viết một thẻ thử nghiệm. Mọi người tham gia cần thống nhất điều gì sẽ thay đổi sau khi có kết quả.

[Test Card của Strategyzer](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card) yêu cầu làm rõ giả thuyết, cách thử, phép đo và ngưỡng thành công. Bài học áp dụng cấu trúc đó cho thử nghiệm đăng ký, không lấy bất kỳ ngưỡng minh họa nào làm chuẩn chung.

```text
Quyết định cần hỗ trợ:
Có nên dành một vòng khám phá tiếp theo cho phân khúc này không?

Giả thuyết:
Trong [phân khúc], những người đang gặp [vấn đề trong bối cảnh cụ thể]
sẽ thực hiện [hành động] khi thấy [lời đề nghị] qua [nguồn tiếp cận].

Điều kiện:
Nội dung trang, trạng thái sản phẩm, giá hoặc chi phí dự kiến,
thời gian quan sát, ngân sách và cách xác định một lượt truy cập hợp lệ.

Thước đo chính:
Một hành vi gắn với quyết định, có tử số và mẫu số rõ ràng.

Ngưỡng quyết định:
Tiếp tục, chưa đủ bằng chứng, hoặc dừng/đổi hướng.

Giới hạn:
Những điều thử nghiệm này không kiểm chứng.
```

### Sơ đồ từ giả thuyết đến quyết định

```mermaid
flowchart TD
    A["Chốt giả thuyết và quyết định cần hỗ trợ"] --> B["Định nghĩa phân khúc, nguồn và ngưỡng"]
    B --> C["Viết lời đề nghị và công bố trạng thái sản phẩm"]
    C --> D["Kiểm thử trang, biểu mẫu và sự kiện"]
    D --> E{"Luồng hoạt động và đo đúng?"}
    E -- "Chưa" --> D
    E -- "Có" --> F["Chạy trong giới hạn thời gian và ngân sách"]
    F --> G["Đóng thu hút, chờ hết cửa sổ xác nhận"]
    G --> H{"Dữ liệu hợp lệ và đủ quan sát?"}
    H -- "Không" --> I["Ghi chưa đủ bằng chứng và sửa kế hoạch"]
    H -- "Có" --> J["Đối chiếu chỉ số với ngưỡng đã chốt"]
    J --> K["Chọn thử bước nhỏ hơn, điều chỉnh hoặc dừng"]
    I --> A
```

Nhánh kiểm tra dữ liệu đứng trước đối chiếu ngưỡng: một tỷ lệ cao do lỗi đếm không đủ cơ sở để tiếp tục. Khi có sự cố nghiêm trọng với người tham gia, tạm dừng ngay theo điều kiện bảo vệ, không chờ tới bước chốt số liệu.

Một giả thuyết như “mọi người cần quản lý ca làm tốt hơn” quá rộng. Nó không cho biết cần tiếp cận ai, hứa điều gì hay quan sát hành động nào. Giả thuyết cụ thể hơn là:

> Với chủ hoặc quản lý chuỗi quán cà phê nhỏ đang tổng hợp bàn giao ca thủ công, lời đề nghị xem việc tồn đọng của các cửa hàng trên một màn hình sẽ tạo ra đủ lượt đăng ký đúng đối tượng để nhóm tuyển người cho một thử nghiệm phục vụ thủ công.

Ngưỡng không phải một “chuẩn ngành” tùy ý. Nó phải gắn với nhu cầu của bước kế tiếp, khả năng tiếp cận người dùng, chi phí và mức rủi ro của khoản đầu tư tiếp theo. Một vòng khám phá nhỏ không cần bằng chứng mạnh như quyết định tuyển thêm cả đội phát triển.

## 3. Chọn đúng người và đúng nguồn truy cập

### Định nghĩa tiêu chí trước khi thu lead

“Lead” là người để lại thông tin quan tâm. Không phải mọi lead đều có giá trị như nhau đối với giả thuyết đang kiểm chứng.

Có thể xác định một đăng ký đúng đối tượng bằng các tiêu chí như:

- Người đăng ký trực tiếp trải qua hoặc chịu trách nhiệm cho vấn đề.
- Họ đang ở hoàn cảnh mà lời đề nghị hướng tới.
- Vấn đề đã xuất hiện trong một khoảng thời gian liên quan đến quyết định hiện tại.
- Có cách liên hệ hợp lệ và họ đồng ý với bước tiếp theo đã được thông báo.

Không thêm tiêu chí sau khi nhìn kết quả chỉ để làm số liệu đẹp hơn. Nếu cần thay tiêu chí vì phát hiện ban đầu bị sai, ghi rõ thay đổi và phân tích phần dữ liệu trước, sau thay đổi riêng biệt.

### Nguồn truy cập là một phần của thử nghiệm

Một danh sách người quen, cộng đồng chuyên môn và quảng cáo tiếp cận người chưa biết sản phẩm tạo ra các mẫu người khác nhau. Người quen có thể đăng ký để ủng hộ; cộng đồng chuyên môn có thể tập trung người thích thử công cụ; một thông điệp quảng cáo quá rộng có thể kéo nhiều lượt nhấp không đúng nhu cầu.

Vì vậy:

1. Chọn nguồn có lý do hợp lý để chứa phân khúc cần học.
2. Giữ lời hứa trên quảng cáo hoặc bài giới thiệu nhất quán với trang đích.
3. Gắn nhãn nguồn bằng mã chiến dịch không chứa thông tin cá nhân.
4. Tách kết quả theo nguồn đủ quan trọng; không gộp người quen vào lưu lượng tiếp cận lạnh rồi gọi đó là nhu cầu tự nhiên.
5. Ghi nhận ngày chạy, nội dung tiếp cận và mọi thay đổi đáng kể.

Nhắm mục tiêu không đảm bảo tất cả người truy cập đúng tiêu chí. Nếu chỉ biết vai trò của những người điền biểu mẫu, mẫu số vẫn là toàn bộ người truy cập hợp lệ từ nguồn đó, không được gọi là “toàn bộ khách hàng mục tiêu đã thấy trang”.

Không đăng quảng bá ở nơi không cho phép hoặc tự ý thu thập danh sách liên hệ để tiếp cận. Hoạt động tuyển người phải tuân theo quyền sử dụng kênh và các cam kết với người tham gia.

## 4. Viết một lời đề nghị có thể kiểm chứng

### Cấu trúc tối thiểu của trang

Một landing page không cần dài, nhưng cần trả lời những câu hỏi mà người dùng có lý do để hỏi trước khi hành động.

| Phần của trang | Người đọc cần hiểu | Sai lầm thường gặp |
|---|---|---|
| Tiêu đề và mô tả ngắn | Dành cho ai, giúp đạt kết quả gì | Chỉ viết “nâng tầm hiệu suất bằng công nghệ” |
| Tình huống sử dụng | Sản phẩm liên quan đến vấn đề nào của họ | Kể danh sách tính năng không gắn với công việc |
| Cách hoạt động dự kiến | Điều gì sẽ xảy ra và họ cần làm gì | Hứa kết quả mà nhóm chưa có cách tạo ra |
| Phạm vi và giới hạn | Có gì, chưa có gì, đang ở giai đoạn nào | Làm người xem tưởng đã có sản phẩm hoàn chỉnh |
| Giá hoặc mức đánh đổi | Chi phí dự kiến, thời gian tham gia, điều kiện | Để người xem tin là miễn phí rồi báo giá sau |
| Bằng chứng và minh họa | Cơ sở nào giúp hiểu lời đề nghị | Dùng đánh giá khách hàng, số người dùng giả |
| CTA và biểu mẫu | Hành động cụ thể cùng bước tiếp theo | Nút “Bắt đầu ngay” nhưng chỉ thu email chờ |
| Thông tin dữ liệu và liên hệ | Dữ liệu dùng làm gì, liên hệ hoặc rút đăng ký ở đâu | Gộp đồng ý tiếp thị không liên quan vào đăng ký thử nghiệm |

CTA là lời kêu gọi hành động, chẳng hạn “Đăng ký nhận lời mời thử”. Nên có một hành động chính phù hợp với mức sẵn sàng của sản phẩm. Nhiều nút phụ như tải tài liệu, theo dõi mạng xã hội và đăng ký ưu đãi có thể làm khó phân biệt người thực sự quan tâm giải pháp với người chỉ muốn nhận quà.

### Ví dụ lời giới thiệu minh bạch

Ví dụ sau là tình huống giả định dùng xuyên suốt bài, không phải một sản phẩm hay kết quả có thật.

**Sản phẩm dự kiến:** Gọn Ca, hỗ trợ chủ hoặc quản lý chuỗi quán cà phê nhỏ theo dõi công việc bàn giao giữa các ca.

> **Biết việc nào còn dang dở trước khi ca sau bắt đầu.**
>
> Gọn Ca đang khám phá cách gom ghi chú bàn giao và việc chưa xử lý của các cửa hàng vào một nơi, thay cho việc tìm lại nhiều đoạn chat.
>
> Nhóm đang tuyển chủ hoặc quản lý chuỗi 2–5 cửa hàng để tìm hiểu quy trình và cân nhắc thử một bản phục vụ thủ công. Sản phẩm tự phục vụ chưa mở. Buổi trao đổi ban đầu kéo dài khoảng 20 phút; chỉ sắp xếp sau khi bạn đồng ý nhận lời mời.
>
> Giá dự kiến nếu phát hành: 149.000 đồng/cửa hàng/tháng. Đây chưa phải giá bán chính thức. Đăng ký này không yêu cầu thanh toán và không cam kết mua.
>
> **Đăng ký nhận lời mời thử**
>
> Để lại email công việc, vai trò và số cửa hàng bạn quản lý. Nhóm dùng thông tin này để xác nhận đăng ký và gửi lời mời liên quan đến Gọn Ca. Bạn có thể yêu cầu xóa thông tin hoặc rút đăng ký theo hướng dẫn trong email.

Con số về giá chỉ có ý nghĩa nếu người đăng ký có cơ hội nhìn thấy nó trước khi hành động. Dù vậy, việc điền form sau khi thấy giá vẫn không thay thế cho quyết định trả tiền.

Nếu dùng ảnh giao diện dự kiến, ghi rõ “minh họa ý tưởng” hoặc “nguyên mẫu”. Nếu chưa có bằng chứng về tiết kiệm thời gian, hãy diễn đạt đó là mục tiêu cần kiểm chứng, không phải kết quả đã đạt được.

### Đừng vô tình thay đổi thứ đang đo

Một ưu đãi như “nhận phiếu quà tặng khi để lại email” có thể khiến đăng ký tăng nhưng làm yếu ý nghĩa của tín hiệu nhu cầu. Nếu cần hỗ trợ chi phí cho người phỏng vấn, tách rõ khoản hỗ trợ tham gia nghiên cứu khỏi giá trị của sản phẩm và kiểm tra họ có thực sự đúng đối tượng hay không.

Tương tự, đổi cùng lúc tiêu đề, giá, nguồn truy cập và biểu mẫu có thể tạo một kết quả mới nhưng không cho biết yếu tố nào đã gây ra thay đổi. Nếu mục tiêu là so sánh một thông điệp, giữ những yếu tố còn lại ổn định trong khả năng thực tế.

## 5. Thiết kế đăng ký với mức cam kết phù hợp

### Hành động càng gần quyết định thật, tín hiệu thường càng cụ thể

Có thể sắp các hành động từ nhẹ đến nặng như sau:

1. Nhấp xem thông tin.
2. Để lại email.
3. Xác nhận email và trả lời vài câu về hoàn cảnh sử dụng.
4. Chọn thời gian trao đổi hoặc nhận lời mời thử.
5. Tham gia buổi trao đổi, cung cấp dữ liệu mẫu được phép chia sẻ hoặc hoàn thành một tác vụ thử.
6. Dùng thử trong công việc thật hoặc thực hiện một cam kết thương mại rõ ràng.

Đây không phải thang điểm tuyệt đối. Một quản lý bận rộn có thể quan tâm nhưng chưa đặt lịch ngay; một người săn quà có thể hoàn thành nhiều bước. Ý nghĩa của hành vi phụ thuộc bối cảnh và động cơ.

Không nhất thiết thêm nhiều bước ngay từ đầu. Hãy chọn mức cam kết nhỏ nhất nhưng đủ phân biệt sự tò mò với điều cần biết cho quyết định kế tiếp. Theo dõi từng bước để không nhầm lỗi xác nhận email với thiếu nhu cầu.

### Biểu mẫu ngắn nhưng có mục đích

Với Gọn Ca, nhóm có thể hỏi:

- Email để nhận xác nhận và lời mời.
- Vai trò: chủ, quản lý, nhân viên hoặc vai trò khác.
- Số cửa hàng đang quản lý.
- Trong hai tuần vừa qua, có lần nào việc bàn giao ca bị sót hoặc phải tìm lại thông tin không?

Câu hỏi cuối đo bối cảnh gần đây tốt hơn câu “Bạn có muốn quản lý hiệu quả hơn không?”. Không yêu cầu tên khách hàng, nội dung trao đổi nội bộ hay dữ liệu vận hành nhạy cảm chỉ để được vào danh sách chờ.

Cần báo rõ bước tiếp theo và thời gian phản hồi mà nhóm thực sự đáp ứng được. Trang cảm ơn có thể xác nhận đã nhận thông tin, giải thích việc kiểm tra email và nhắc lại đây chưa phải tài khoản sử dụng sản phẩm.

### Ranh giới của thử nghiệm cửa giả

“Cửa giả” là điểm vào gợi ý một chức năng chưa được xây dựng để quan sát người dùng có muốn tiếp cận hay không. Việc dùng hình thức này đòi hỏi cẩn trọng hơn trang danh sách chờ đã công bố rõ giai đoạn sản phẩm.

Không để người dùng mất thời gian nhập dữ liệu dài, cung cấp thông tin nhạy cảm hoặc thực hiện công việc quan trọng rồi mới biết chức năng không tồn tại. Không giả thông báo hết chỗ, giả đơn hàng thành công hay tạo khan hiếm không có thật. Nếu sản phẩm chưa có, cho biết điều đó trước khi họ đưa ra cam kết đáng kể và đưa lựa chọn rời đi hoặc đăng ký tự nguyện.

Nếu mục tiêu chuyển sang nhận tiền đặt cọc, đây là một thử nghiệm có trách nhiệm vận hành khác: cần nêu rõ điều kiện, khả năng giao hàng, cách hoàn tiền và thực hiện đúng cam kết. Không lén thêm thanh toán vào một thử nghiệm đã thông báo chỉ là đăng ký quan tâm.

## 6. Định nghĩa sự kiện và phễu trước khi chạy

Một tỷ lệ chuyển đổi chỉ đáng tin khi các bước được ghi nhận nhất quán. Tối thiểu nên phân biệt:

| Sự kiện | Thời điểm ghi nhận | Lưu ý |
|---|---|---|
| `landing_view` | Trang giới thiệu tải đủ để người dùng nhìn thấy nội dung chính | Tách lượt kiểm thử, bot đã nhận diện và lỗi tải theo quy tắc đặt trước |
| `primary_cta_click` | Người xem nhấn CTA chính | Chỉ là ý định tiếp tục, chưa phải đăng ký |
| `signup_submitted` | Hệ thống đã nhận và lưu biểu mẫu thành công | Không ghi chỉ vì người dùng nhấn nút gửi |
| `email_confirmed` | Người đăng ký hoàn tất bước xác nhận email nếu thử nghiệm có bước này | Theo dõi chậm trễ hoặc email không tới được |
| `qualified_signup` | Đăng ký đáp ứng bộ tiêu chí đã chốt | Dựa trên dữ liệu và quy tắc rõ ràng |
| `interview_booked` | Người đăng ký đồng ý một lịch trao đổi cụ thể | Không tính việc chỉ mở trang lịch |
| `interview_attended` | Người đăng ký thực sự tham gia | Là tín hiệu tiếp theo, không thay thế metric chính giữa chừng |

Việc tách gửi biểu mẫu khỏi xác nhận liên hệ có thể tham khảo quy trình hai bước trong [tài liệu double opt-in của Mailchimp](https://mailchimp.com/help/about-double-opt-in/). Xác nhận email là một bước của thiết kế thử nghiệm này, không tự chứng minh người đó đúng phân khúc hay chấp nhận mua.

Không nhất thiết công cụ phân tích phải lưu toàn bộ thông tin biểu mẫu. Có thể lưu dữ liệu liên hệ ở hệ thống giới hạn quyền truy cập và chỉ chuyển mã định danh nội bộ không trực tiếp nhận diện người sang báo cáo phù hợp. Không đưa email hoặc số điện thoại vào địa chỉ URL, mã chiến dịch hay tên sự kiện.

### Đếm người, phiên hay lượt xem?

Một người có thể mở lại trang nhiều lần. Nếu tử số là số người đăng ký duy nhất nhưng mẫu số là số lượt xem, kết quả không còn là tỷ lệ chuyển đổi theo người.

```text
Tỷ lệ đăng ký theo người
= số người đăng ký duy nhất / số người truy cập duy nhất hợp lệ

Tỷ lệ đăng ký đúng đối tượng
= số người đăng ký duy nhất đạt tiêu chí / số người truy cập duy nhất hợp lệ

Tỷ lệ đúng đối tượng trong lead đã xác nhận
= số người đăng ký đạt tiêu chí / số người xác nhận email

Chi phí cho một đăng ký đúng đối tượng
= chi phí tiếp cận được quy định / số đăng ký đúng đối tượng
```

Nếu chưa thể nhận diện một người xuyên thiết bị một cách đáng tin cậy, ghi rõ rằng “duy nhất” dựa trên định danh trình duyệt hoặc quy tắc kỹ thuật đang dùng, không phải số cá nhân chính xác tuyệt đối. Không cố ghép danh tính vượt quá nhu cầu và sự đồng ý của người tham gia.

[GOV.UK hướng dẫn đo completion rate](https://www.gov.uk/service-manual/measuring-success/measuring-completion-rate) bằng việc xác định điểm bắt đầu, kết thúc và loại người nội bộ, người kiểm thử, bot. Khi vận dụng ở đây, phải ghi rõ đơn vị đo riêng của landing page: tỷ lệ lead đúng đối tượng theo người truy cập không đồng nhất với tỷ lệ hoàn thành giao dịch của một dịch vụ công.

Quy tắc gán nguồn cũng phải rõ: chẳng hạn gán theo lần truy cập hợp lệ đầu tiên trong kỳ thử nghiệm. Tránh cộng số người duy nhất của các nguồn nếu cùng một người có thể xuất hiện ở nhiều nguồn. Báo cáo tổng cần loại trùng theo cùng một quy tắc.

### Kiểm tra đường đi trước khi mua lưu lượng

Chạy thử bằng các tài khoản kiểm thử được đánh dấu riêng: mở trang, nhấn CTA, gửi form, kiểm tra bản ghi, xác nhận email và mở trang cảm ơn. Kiểm tra cả trường hợp nhập sai, gửi lặp, mất mạng hoặc gửi lại trang. Xác nhận rằng bản ghi chỉ xuất hiện một lần theo quy tắc đã định.

Kiểm tra trang trên kích thước màn hình mà nguồn truy cập thường dùng. Một biểu mẫu không hoạt động trên điện thoại có thể tạo tỷ lệ đăng ký thấp dù thông điệp đúng. Sau đó loại dữ liệu kiểm thử khỏi báo cáo bằng quy tắc đã công bố trong thẻ thử nghiệm.

## 7. Chọn thước đo, ngưỡng và điều kiện dừng

### Một chỉ số chính và vài chỉ số chẩn đoán

Chỉ số chính phải trả lời câu hỏi quyết định. Nếu mục tiêu là tuyển người dùng phù hợp cho thử nghiệm tiếp theo, tỷ lệ đăng ký đúng đối tượng có thể hữu ích hơn tỷ lệ nhấp CTA.

Các chỉ số chẩn đoán giúp tìm nguyên nhân: tỷ lệ nhấp, hoàn thành form, xác nhận email, phù hợp phân khúc và tham dự buổi trao đổi. Không chuyển chỉ số chính sang một chỉ số đang đẹp hơn sau khi kết quả xuất hiện.

Cần có chỉ số bảo vệ, tức điều kiện không được đánh đổi để tăng đăng ký. Ví dụ: không có sự cố lộ dữ liệu, không có lời phàn nàn cho thấy người đăng ký bị hiểu nhầm về trạng thái sản phẩm, và số người nhận lời mời không vượt quá năng lực hỗ trợ. Những sự cố nghiêm trọng có thể yêu cầu tạm dừng ngay, không chờ đủ mẫu.

### Đặt trước ranh giới của lần chạy

Ghi rõ:

- Thời gian chạy và thời hạn chờ các hành vi xảy ra sau đăng ký.
- Mức ngân sách tối đa.
- Quy mô quan sát tối thiểu để đưa ra quyết định trong vòng khám phá này.
- Tình huống phải tạm dừng vì lỗi hoặc vấn đề với người tham gia.
- Các vùng kết quả: đủ tín hiệu để làm bước nhỏ tiếp theo, chưa rõ, hoặc chưa ủng hộ giả thuyết.

Không có một tỷ lệ chuyển đổi hay cỡ mẫu tối thiểu đúng cho mọi sản phẩm. Nếu muốn kết luận hai biến thể khác nhau một cách đáng tin cậy, cần kế hoạch thống kê gắn với mức nền, độ chênh có ý nghĩa và thiết kế phân bổ. Một vài chục lượt xem mỗi trang thường không đủ cơ sở để khẳng định thông điệp nào thắng chỉ vì chênh một vài đăng ký.

Với mẫu nhỏ, vẫn có thể học định tính, phát hiện lỗi và quyết định thử thêm. Hãy nói “chưa đủ bằng chứng” thay vì ép mọi kết quả vào thành công hoặc thất bại.

## 8. Sản phẩm mẫu: từ giả thuyết đến quyết định

### Thẻ thử nghiệm giả định của Gọn Ca

| Mục | Quy định trước khi chạy |
|---|---|
| Quyết định | Có dành vòng khám phá tiếp theo để chuẩn bị một thử nghiệm phục vụ thủ công không? |
| Đối tượng muốn tiếp cận | Chủ hoặc quản lý chuỗi quán cà phê 2–5 cửa hàng |
| Lời đề nghị | Theo dõi ghi chú bàn giao và việc còn dang dở ở một nơi |
| Mức đánh đổi công bố | Đăng ký tự nguyện, chưa thanh toán; có thể nhận lời mời trao đổi 20 phút; thấy giá dự kiến 149.000 đồng/cửa hàng/tháng |
| Nguồn | Một chiến dịch tiếp cận mới; không gộp người quen của nhóm |
| Kỳ chạy | Bảy ngày, ngân sách tiếp cận tối đa 1.200.000 đồng; nếu hết ngân sách trước thì dừng thu hút lượt mới và ghi rõ kỳ chạy thực tế |
| Thời hạn xác nhận | Chờ thêm 72 giờ sau khi dừng thu hút lượt mới rồi chốt số xác nhận |
| Mẫu số | Người truy cập duy nhất theo định danh trình duyệt của chiến dịch; bỏ lượt kiểm thử và bot theo quy tắc trước khi chạy |
| Lead đúng đối tượng | Email đã xác nhận, vai trò chủ/quản lý, quản lý 2–5 cửa hàng và tự báo có vấn đề bàn giao trong hai tuần qua |
| Chỉ số chính | Số lead đúng đối tượng chia cho số người truy cập hợp lệ |
| Vùng tiếp tục | Có ít nhất 200 người truy cập hợp lệ, ít nhất 15 lead đúng đối tượng và tỷ lệ đúng đối tượng trên lượt truy cập từ 6% trở lên |
| Vùng cần sửa hoặc tìm hiểu thêm | Đủ 200 người truy cập nhưng tỷ lệ từ 3% đến dưới 6%, hoặc chưa đạt 15 lead dù tỷ lệ đạt 6% |
| Vùng chưa ủng hộ | Đủ 200 người truy cập nhưng tỷ lệ dưới 3%, sau khi xác nhận không có lỗi đo hay lỗi luồng đăng ký nghiêm trọng |
| Chưa đủ bằng chứng | Dưới 200 người truy cập hợp lệ, hoặc lỗi khiến dữ liệu không còn diễn giải được |

Các ngưỡng trên là quy ước minh họa cho một bước khám phá nhỏ. Mốc 15 lead nhằm có nguồn mời phỏng vấn, có dự phòng khi một số người không phản hồi. Các ngưỡng này không phải kiểm định thống kê, chuẩn ngành hay bằng chứng đủ để xây dựng sản phẩm hoàn chỉnh.

### Kết quả minh họa

Giả sử sau kỳ chạy và cửa sổ xác nhận, nhóm ghi nhận:

| Bước | Số người duy nhất | Cách đọc |
|---|---:|---|
| Truy cập hợp lệ | 240 | Mẫu số của tỷ lệ chính |
| Nhấn CTA chính | 38 | Quan tâm đủ để mở bước đăng ký |
| Gửi form thành công | 30 | Hệ thống đã nhận đăng ký |
| Xác nhận email | 24 | Có thể tiếp tục liên hệ theo nội dung đã thông báo |
| Đạt tiêu chí | 18 | Tử số của chỉ số chính |

Các phép tính:

- Tỷ lệ gửi form: `30 / 240 = 12,5%`.
- Tỷ lệ xác nhận trong số gửi form: `24 / 30 = 80%`.
- Tỷ lệ lead đúng đối tượng trong số đã xác nhận: `18 / 24 = 75%`.
- Tỷ lệ đăng ký đúng đối tượng trên lượt truy cập: `18 / 240 = 7,5%`.
- Nếu chi phí tiếp cận thực tế là 1.080.000 đồng, chi phí cho một lead đúng đối tượng là `1.080.000 / 18 = 60.000 đồng`.

Chi phí 60.000 đồng là chi phí tiếp cận cho một lead đạt tiêu chí, không phải chi phí có một khách hàng trả tiền. Nó chưa bao gồm công nghiên cứu, vận hành và xây dựng trang nếu các khoản đó chưa nằm trong định nghĩa chi phí.

Kết quả đạt cả ba điều kiện của vùng tiếp tục: 240 người truy cập, 18 lead và tỷ lệ 7,5%. Quyết định tương xứng là chuyển sang một vòng khám phá nhỏ, ví dụ mời người phù hợp tham gia trao đổi và kiểm tra quy trình phục vụ thủ công. Không phải quyết định xây toàn bộ nền tảng quản lý ca.

Nếu sau đó 12 người nhận lịch và 9 người tham dự, hãy ghi đây là dữ liệu của bước tiếp theo với thời gian quan sát riêng. Không thay 18 bằng 9 rồi gọi đó là thất bại của metric đăng ký, cũng không lấy 12/18 làm bằng chứng về ý định trả tiền.

### Mẫu kết luận đúng phạm vi

> Trong bảy ngày, chiến dịch tạo 18 đăng ký đúng tiêu chí trên 240 người truy cập hợp lệ, đạt ngưỡng đã đặt cho việc tuyển người ở vòng khám phá tiếp theo. Có tín hiệu quan tâm đến lời đề nghị ở nhóm tiếp cận này. Chưa xác nhận khả năng trả tiền, hiệu quả bàn giao hoặc nhu cầu của các chuỗi lớn hơn. Bước tiếp theo là kiểm tra vấn đề thực tế và mức sẵn sàng tham gia thử nghiệm của các lead này.

### Bộ tiêu chí nghiệm thu đầu ra của Gọn Ca

Sản phẩm đầu ra của vòng này là bộ hồ sơ có thể bàn giao: lời giới thiệu ở mục 4, biểu mẫu ở mục 5, sự kiện ở mục 6, thẻ thử nghiệm và báo cáo kết quả ở mục 8. Các tiêu chí dưới đây giúp nhóm vận hành cùng một quy tắc từ lúc người dùng thấy trang đến khi ra quyết định.

| Mã | Given: điều kiện đầu vào | When: hành động hoặc thời điểm | Then: đầu ra phải đạt |
|---|---|---|---|
| AC1 | Người truy cập thấy phiên bản trang đã chốt | Người đó xem CTA chính | Thấy rõ chưa mở sản phẩm tự phục vụ, giá chỉ dự kiến và đăng ký không thu tiền trước khi gửi form |
| AC2 | Form có email, vai trò, số cửa hàng và câu trả lời về vấn đề gần đây | Hệ thống lưu thành công | Tạo một đăng ký có mã nội bộ và nguồn; ghi `signup_submitted`, chưa ghi `qualified_signup` chỉ vì nhấn gửi |
| AC3 | Một đăng ký đã lưu, không thuộc dữ liệu kiểm thử | Email được xác nhận trong cửa sổ theo dõi đã chốt | Chỉ ghi đạt tiêu chí nếu đồng thời đúng vai trò, quản lý 2–5 cửa hàng và có vấn đề bàn giao trong hai tuần qua |
| AC4 | Cùng mã đăng ký đã được xử lý | Người đó gửi lại form hoặc mở lại liên kết xác nhận | Không cộng thêm một lead; lượt thao tác lặp không làm tăng số người trong báo cáo |
| AC5 | Đã đóng thu hút và chờ đủ 72 giờ, không có lỗi làm mất khả năng diễn giải | Nhóm chốt số liệu 240 người truy cập hợp lệ và 18 lead | Báo cáo 7,5%, chi phí tiếp cận 60.000 đồng/lead và quyết định khám phá tiếp; không gọi đây là CAC khách hàng trả tiền |
| AC6 | Người đăng ký yêu cầu rút hoặc báo bị hiểu nhầm | Nhóm tiếp nhận yêu cầu | Dừng liên hệ theo yêu cầu, xử lý dữ liệu theo cam kết; nếu là hiểu nhầm nghiêm trọng, tạm dừng và sửa thông điệp trước khi tiếp tục |

**Ba lựa chọn thiết kế và lý do:**

1. **Chọn lead đúng tiêu chí làm chỉ số chính:** nhóm cần tuyển người cho bước học tiếp, không cần tối đa hóa lượt bấm. Điều kiện về vai trò, số cửa hàng và vấn đề gần đây giảm nguy cơ dùng danh sách tò mò để ra quyết định đầu tư.
2. **Đặt đồng thời số quan sát, số lead và tỷ lệ:** tỷ lệ phản ánh hiệu quả tiếp cận; số lead đáp ứng nhu cầu tuyển người; số quan sát đặt ranh giới của vòng khám phá. Ba điều kiện là quy tắc vận hành của ca giả định, không bảo đảm ý nghĩa thống kê.
3. **Tách sự kiện và chốt cửa sổ xác nhận:** việc gửi form, xác nhận và đạt tiêu chí trả lời ba câu hỏi khác nhau. Chờ đủ 72 giờ sau đóng thu hút để những đăng ký cuối kỳ có thời gian phản hồi tối thiểu, thay vì chốt vội khi người dùng chưa kịp xác nhận. Các nhóm đăng ký sớm và muộn vẫn có thời gian quan sát khác nhau; không mặc định đây là thiết kế so sánh hai nhóm.

**Nhánh biên và ngoại lệ:**

- Nếu chỉ có 180 người truy cập và 18 lead, tỷ lệ 10% vẫn thuộc vùng chưa đủ bằng chứng do thiếu 200 người truy cập. Ghi nhận tín hiệu để lập lần thử mới, không hạ ngưỡng của lần chạy đã kết thúc.
- Nếu đạt 240 người nhưng phát hiện lỗi gửi form trên điện thoại, ưu tiên đánh giá ảnh hưởng dữ liệu trước ngưỡng hiệu quả. Ghi phiên bản, thời đoạn và thiết bị lỗi; chỉ phân tích phần còn diễn giải được nếu quy tắc cho phép, nếu không thì báo chưa đủ bằng chứng và chạy lại sau khi sửa.
- Email xác nhận sau hạn chốt được ghi riêng là đến muộn, không âm thầm cộng vào báo cáo đã đóng. Nhóm chỉ mời liên hệ trong phạm vi người đó đã đồng ý; số cập nhật về sau phải có kỳ quan sát và phiên bản báo cáo riêng.

Thứ tự quyết định là kiểm tra sự cố và độ tin cậy dữ liệu, kiểm tra đủ quan sát, rồi mới áp dụng các vùng hiệu quả trong thẻ. Thứ tự này xử lý trường hợp số liệu trông tốt nhưng điều kiện nền không đạt.

## 9. Chẩn đoán phễu mà không vội kết luận

Một kết quả thấp không tự động có nghĩa “không ai cần”. Có ít nhất ba nhóm nguyên nhân cần phân biệt: không tiếp cận đúng người, lời đề nghị chưa đúng hoặc chưa rõ, và trở ngại trên đường đăng ký.

| Quan sát | Giả thuyết nguyên nhân | Cách kiểm tra tiếp theo |
|---|---|---|
| Có lượt nhấp quảng cáo nhưng trang ít tải thành công | Liên kết, tốc độ hoặc đo lường có lỗi | Kiểm tra đường dẫn, thiết bị và bản ghi tải trang |
| Trang được xem nhưng ít nhấn CTA | Sai người, giá trị khó hiểu hoặc mức đánh đổi chưa phù hợp | Cho người đúng phân khúc diễn giải lại lời đề nghị; xem sự nhất quán với nguồn tiếp cận |
| Nhấn CTA nhiều nhưng gửi form ít | Biểu mẫu dài, lỗi nhập hoặc thông tin yêu cầu gây ngại | Kiểm tra lỗi gửi, quan sát vài lần điền form có sự đồng ý |
| Gửi form nhiều nhưng xác nhận ít | Email không tới, bước xác nhận khó hiểu hoặc động cơ yếu | Kiểm tra luồng xác nhận và tách vấn đề phân phối email khỏi hành vi người dùng |
| Xác nhận nhiều nhưng ít người đúng đối tượng | Nhắm mục tiêu quá rộng hoặc lời hứa thu hút nhóm khác | Xem tiêu chí phân khúc, nguồn và câu hỏi sàng lọc |
| Lead phù hợp nhưng ít người chịu trao đổi | Thời điểm, quy trình đặt lịch hoặc mức cấp thiết thấp | Hỏi ngắn về trở ngại, kiểm tra lời mời và thử mức cam kết phù hợp hơn |

Bảng này gợi ý giả thuyết chẩn đoán, không cung cấp lời giải chắc chắn. Tỷ lệ rơi ở một bước không cho biết động cơ trong đầu người dùng. Dùng trao đổi ngắn và quan sát hành vi để phân biệt các khả năng.

Cũng cần tránh giải thích mọi kết quả xấu bằng “trang chưa đủ đẹp”. Nếu đã tiếp cận đúng người, trang dễ hiểu, luồng đăng ký ổn và nhiều lần thử vẫn không tạo cam kết phù hợp, đó là bằng chứng cần cân nhắc đổi lời đề nghị hoặc dừng hướng hiện tại.

## 10. Nếu so sánh hai phiên bản trang

So sánh có ích khi nhóm có một câu hỏi hẹp, chẳng hạn “đặt trọng tâm vào việc không bỏ sót việc bàn giao hay tiết kiệm thời gian tổng hợp hấp dẫn hơn với cùng phân khúc?”.

Một thiết kế dễ diễn giải cần:

- Cùng phân khúc, nguồn và thời gian chạy, nếu có thể.
- Phân bổ người đủ nhất quán; một người không tùy tiện đổi phiên bản mỗi lần tải lại.
- Chỉ thay phần gắn với giả thuyết so sánh.
- Cùng cách đo, tiêu chí đúng đối tượng và cửa sổ theo dõi.
- Chốt trước thời gian quan sát, thước đo chính và mức chênh đáng quan tâm.

Nếu trang A chạy trong cộng đồng người quen còn trang B chạy quảng cáo cho người lạ, chênh lệch không thể quy riêng cho nội dung trang. Nếu số liệu ít, nên xem đó là vòng học định hướng thay vì tuyên bố một phương án đã thắng chắc chắn.

Không dừng ngay sau lần kiểm tra đầu tiên có vẻ thuận lợi rồi chọn bản đang cao hơn. Việc nhìn kết quả liên tục và tùy ý chọn thời điểm dừng làm tăng nguy cơ chọn nhầm một dao động ngẫu nhiên. Nếu chưa có năng lực thiết kế so sánh phù hợp, chạy một lời đề nghị rõ ràng và học thêm về đúng phân khúc thường có ích hơn chia nhỏ lưu lượng quá sớm.

## 11. Bảo vệ người tham gia và chất lượng quyết định

Một thử nghiệm nhanh vẫn tạo ra nghĩa vụ thực tế với người đã tin vào lời đề nghị.

### Trong thời gian chạy

- Nói thật sản phẩm đang ở giai đoạn nào và người đăng ký sẽ nhận gì.
- Chỉ thu dữ liệu cần cho câu hỏi nghiên cứu và bước tiếp theo.
- Cho người tham gia biết ai sẽ liên hệ và mục đích liên hệ.
- Không tự động thêm người đăng ký vào hoạt động tiếp thị không liên quan.
- Giới hạn quyền truy cập danh sách; không chia sẻ email hay câu trả lời lên tài liệu công khai.
- Xử lý yêu cầu rút đăng ký, xóa dữ liệu hoặc phản hồi về hiểu nhầm.

### Khi đóng thử nghiệm

Dừng hoặc điều chỉnh chiến dịch khi không còn khả năng tiếp nhận. Nếu trang vẫn mở để nhận người quan tâm, cập nhật đúng trạng thái thay vì tiếp tục hứa một lịch phản hồi không thực hiện được. Thông báo kết quả tiếp theo trong phạm vi đã cam kết, kể cả khi dự án chưa tiến hành.

Ghi rõ khoảng lưu giữ dữ liệu cần thiết cho thử nghiệm và cách xử lý khi hết mục đích sử dụng. Không mặc định danh sách quan tâm trở thành tài sản có thể bán hoặc chia sẻ cho bên khác.

### Giữ một hồ sơ học tập ngắn

Hồ sơ cần đủ để người khác hiểu quyết định mà không phải suy đoán:

```text
Giả thuyết và quyết định ban đầu
Phiên bản lời đề nghị, mức giá/mức cam kết đã hiển thị
Đối tượng, nguồn, thời gian và ngân sách thực tế
Định nghĩa sự kiện, loại trừ và quy tắc loại trùng
Các số đếm thô, tỷ lệ và chi phí có cùng phạm vi
Lỗi, thay đổi và yếu tố có thể làm lệch mẫu
Kết luận trong giới hạn bằng chứng
Việc sẽ làm tiếp, người phụ trách và điều cần học tiếp
```

Không sửa ngược giả thuyết ban đầu để trông như nhóm đã dự đoán chính xác kết quả. Có thể học ra một phân khúc mới ngoài dự kiến, nhưng hãy gọi đó là phát hiện khám phá cần kiểm chứng tiếp.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Ghi “có 300 email nên đã có nhu cầu trả tiền” | Nhầm cam kết nhẹ với mua hàng; có thể đầu tư xây dựng trước khi kiểm tra giá trị thật | Đúng: báo số đăng ký cùng điều kiện tiếp cận, rồi thiết kế bước dùng thử hoặc cam kết thương mại riêng để kiểm chứng thanh toán |
| Lấy người đăng ký chia cho lượt tải trang, nhưng gọi là tỷ lệ theo người | Đơn vị tử số và mẫu số lệch nhau; người quay lại nhiều lần làm tỷ lệ bị diễn giải sai | Đúng: dùng cùng đơn vị và quy tắc loại trùng; nếu chỉ đếm theo trình duyệt thì ghi rõ giới hạn đó |
| Kết quả thấp nên bỏ bớt tiêu chí đúng đối tượng hoặc đổi chỉ số chính sang nhấp CTA | Chọn thước đo sau khi biết kết quả khiến quy tắc quyết định mất tác dụng | Đúng: giữ báo cáo theo định nghĩa gốc; ghi thay đổi thành giả thuyết và phiên bản thử nghiệm mới |
| Nút ghi “Dùng ngay”, gửi form xong mới báo chưa có sản phẩm | Tối ưu nhấp thay cho tính trung thực; người tham gia mất thời gian và tín hiệu quan tâm bị nhiễu bởi hiểu nhầm | Đúng: công bố giai đoạn sản phẩm, mức giá dự kiến và bước nhận lời mời trước CTA “Đăng ký nhận lời mời thử” |
| Trang A dành cho người quen, trang B dành cho người lạ nhưng kết luận A có thông điệp tốt hơn | Nguồn và quan hệ với nhóm thay đổi cùng thông điệp; không tách được nguyên nhân chênh lệch | Đúng: giữ nguồn, phân khúc, cửa sổ và phân bổ nhất quán khi so sánh; nếu chưa làm được, trình bày hai nhóm riêng và không tuyên bố thắng |
| Ghi nhận đăng ký ngay khi nhấn gửi hoặc cộng thêm mỗi lần gửi lại | Lẫn thao tác giao diện với bản ghi đã lưu; lỗi mạng và thử lại làm phình số lead | Đúng: chỉ ghi thành công sau khi lưu; dùng mã đăng ký ổn định và kiểm thử gửi lặp để mỗi lead chỉ được tính một lần |
| Gộp dữ liệu kiểm thử hoặc email xác nhận muộn vào báo cáo đã chốt | Phạm vi tử số và thời gian quan sát không nhất quán, có thể làm kết quả vượt ngưỡng giả | Đúng: loại dữ liệu kiểm thử ở mọi bước liên quan, chốt cửa sổ từ trước và báo riêng dữ liệu đến muộn |

## Bài thực hành

Các bài dưới đây là bốn ca giả định độc lập. Không cộng dồn số liệu giữa các ca.

### Bài 1. Tính chỉ số và đọc ngưỡng

Một nhóm đang thử lời đề nghị giúp người bán hàng độc lập tập hợp các đơn cần xử lý trong ngày. Trang ghi rõ đây là ý tưởng đang khám phá, chưa có tài khoản sử dụng và không thu tiền. Nhóm muốn tìm người để thử quy trình phục vụ thủ công, không phải dự đoán doanh thu.

Trước khi chạy, nhóm đặt ngưỡng cho vòng khám phá: cần ít nhất 150 người truy cập hợp lệ, ít nhất 10 lead đúng tiêu chí và tỷ lệ lead đúng tiêu chí trên lượt truy cập từ 5% trở lên. Lead đúng tiêu chí là người trực tiếp xử lý đơn hằng ngày, đã xác nhận email và báo có khó khăn tổng hợp đơn trong tuần gần nhất.

Kết quả giả định: 160 người truy cập hợp lệ, 32 lượt nhấn CTA theo người duy nhất, 20 người gửi form, 16 người xác nhận email và 8 người đạt tiêu chí. Chi phí tiếp cận là 640.000 đồng.

**Đầu ra:** một bảng tính ngắn và kết luận tối đa một đoạn, trả lời đủ bốn yêu cầu:

- Tính tỷ lệ đăng ký đúng tiêu chí và chi phí tiếp cận cho mỗi lead đúng tiêu chí.
- Đối chiếu từng điều kiện tiếp tục; nêu có thể kết luận người bán sẽ trả tiền hay chưa.
- Chọn một điểm rơi đáng tìm hiểu và dữ liệu bổ sung để phân biệt nguyên nhân.
- Nêu cách xử lý nếu sau đó phát hiện 20 người gửi form gồm cả nhân viên kiểm thử nhưng chưa biết bao nhiêu người.

### Bài 2. Loại trùng và đóng cửa sổ quan sát

Một trang thử công cụ đối soát kho có 220 mã trình duyệt duy nhất, trong đó 20 mã được đánh dấu kiểm thử. Tại hạn chốt 72 giờ sau khi đóng thu hút, báo cáo đã loại trùng ghi 24 lead đúng tiêu chí, trong đó có 2 lead kiểm thử. Nhật ký còn có 4 lần gửi lại của những lead đã được đếm; không phát sinh mã đăng ký mới. Ba người khác xác nhận sau hạn chốt, chưa nằm trong 24 lead nói trên. Mọi lead hợp lệ đều thuộc tập người truy cập hợp lệ, không có lỗi mất dữ liệu; chi phí tiếp cận thực tế là 1.100.000 đồng.

Ngưỡng đặt trước của ca này yêu cầu đồng thời ít nhất 200 người truy cập hợp lệ, ít nhất 20 lead đúng tiêu chí và tỷ lệ từ 10% trở lên.

**Đầu ra:** ghi số người truy cập và lead hợp lệ, tỷ lệ chính, chi phí mỗi lead, quyết định theo ngưỡng; giải thích xử lý 4 lần gửi lại và 3 xác nhận muộn.

### Bài 3. Sửa lời hứa và tiêu chí đăng ký

“Chốt Sổ” là ý tưởng giúp chủ cửa hàng trực tiếp đối soát đơn hằng ngày. Chưa có sản phẩm tự phục vụ, chưa thu tiền; giá dự kiến 199.000 đồng/cửa hàng/tháng. Bước tiếp theo là nhận lời mời trao đổi 15 phút sau khi xác nhận email. Nhóm chỉ cần email, vai trò và việc có gặp khó khăn đối soát trong 7 ngày qua; hướng dẫn rút đăng ký và xóa dữ liệu được cung cấp trong email. Không có hoạt động tiếp thị khác được phê duyệt.

Bản nháp sai đang ghi: “Dùng ngay phần mềm đã giúp hàng nghìn cửa hàng giảm 50% thời gian. Nhập email và doanh thu tháng để mở tài khoản miễn phí.” Không có bằng chứng cho tuyên bố về khách hàng hoặc hiệu quả đó.

**Đầu ra:** viết lại đoạn giới thiệu và CTA phù hợp dữ kiện; liệt kê trường form cùng mục đích từng trường; viết ba tiêu chí Given–When–Then để nghiệm thu tính minh bạch, điều kiện ghi nhận thành công và xử lý gửi lặp. Không bổ sung số liệu chứng minh, lịch phát hành hay cam kết liên hệ chưa được cho.

### Bài 4. Thiết kế một vòng khám phá có thể bàn giao

“Lịch Lớp” muốn kiểm chứng lời đề nghị tập hợp thay đổi lịch dạy vào một nơi cho quản lý trung tâm ngoại ngữ có 1–3 cơ sở, đã gặp khó khăn điều chỉnh lịch trong 7 ngày gần đây. Chỉ mới là ý tưởng, chưa thu tiền. Một nguồn tiếp cận được phép có thể mang về khoảng 120 người truy cập trong 7 ngày, nhưng không bảo đảm số thực tế. Ngân sách tối đa 900.000 đồng; chờ xác nhận email thêm 48 giờ. Nhóm chỉ phục vụ tối đa 6 buổi trao đổi, mỗi buổi 20 phút, trong vòng khám phá tiếp theo.

**Đầu ra:** một thẻ thử nghiệm gồm giả thuyết, chỉ số chính có tử số/mẫu số, điều kiện lead đúng tiêu chí, ngưỡng tiếp tục và vùng chưa đủ bằng chứng do người học đề xuất; các sự kiện chính và cách loại dữ liệu kiểm thử; một điều kiện dừng bảo vệ người tham gia; cách xử lý nếu có 10 lead đúng tiêu chí nhưng chỉ đủ sức trao đổi với 6 người. Nêu giới hạn của ngưỡng đề xuất, không gọi 120 người dự kiến là cỡ mẫu thống kê bảo đảm kết luận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.**

- Tỷ lệ chính là `8 / 160 = 5%`; chi phí là `640.000 / 8 = 80.000 đồng/lead đúng tiêu chí`.
- Đạt điều kiện người truy cập và tỷ lệ nhưng thiếu tối thiểu 10 lead, nên chưa đạt ngưỡng tiếp tục. Đây không phải bằng chứng nhu cầu không tồn tại; có thể chọn bước học nhỏ hơn hoặc lập lần chạy mới, không tự giảm ngưỡng sau khi xem số liệu. Cũng chưa có hành vi thanh toán hay cam kết thương mại để kết luận người bán sẽ trả tiền.
- Trong 16 người xác nhận, chỉ 8 người đạt tiêu chí. Xem vai trò, nguồn và hoàn cảnh của 8 người còn lại để biết trang đang thu hút ai. Có thể chọn điểm 12 trong 32 người nhấn CTA không gửi form, rồi kiểm tra lỗi và quan sát việc điền form có sự đồng ý. Số đếm cho biết nơi cần tìm hiểu, không tự giải thích động cơ.
- Nếu có lượt nội bộ, áp dụng quy tắc loại kiểm thử lên cả tử số, mẫu số và các bước liên quan rồi tính lại. Chưa biết số lượng thì không thể đưa tỷ lệ đã sửa; cần xác minh bản ghi trước, nếu không tách được phải ghi dữ liệu chưa đủ tin cậy. Không chọn riêng các bản ghi làm kết quả đẹp hơn.

**Bài 2.** Có `220 - 20 = 200` người truy cập và `24 - 2 = 22` lead hợp lệ; tỷ lệ `22 / 200 = 11%`; chi phí `1.100.000 / 22 = 50.000 đồng/lead`. Cả ba điều kiện đều đạt nên có thể chuyển sang bước khám phá đã định. Bốn lần gửi lại không thêm người vì báo cáo đã loại trùng; ba xác nhận muộn ghi riêng, không cộng vào tử số kỳ đã khóa. Lý do là phải giữ cùng đơn vị người và cùng cửa sổ quan sát khi đối chiếu với ngưỡng.

**Bài 3.** Một bản sửa phù hợp:

> Chốt Sổ đang khám phá cách giúp chủ cửa hàng tập hợp thông tin đối soát đơn hằng ngày. Chưa có sản phẩm tự phục vụ. Giá dự kiến nếu phát hành là 199.000 đồng/cửa hàng/tháng; đăng ký hiện tại không thu tiền và không cam kết mua. Xác nhận email để nhận lời mời trao đổi 15 phút về công việc đối soát. Thông tin được dùng cho đăng ký và trao đổi liên quan; bạn có thể rút đăng ký hoặc yêu cầu xóa theo hướng dẫn trong email. **Đăng ký nhận lời mời trao đổi.**

Form có email để xác nhận và gửi lời mời, vai trò để xác định chủ cửa hàng, câu hỏi về khó khăn trong 7 ngày qua để sàng lọc bối cảnh. Bỏ doanh thu vì không cần cho quyết định này; không gộp đồng ý tiếp thị. Ba tiêu chí nghiệm thu:

- Given người mới xem trang, When họ tiếp cận CTA, Then đã thấy giai đoạn ý tưởng, giá dự kiến, không thu tiền và bước tiếp theo; như vậy họ không đăng ký do hiểu nhầm đã có tài khoản dùng ngay.
- Given form hợp lệ và người dùng gửi, When hệ thống lưu thành công, Then mới ghi `signup_submitted` và hướng dẫn xác nhận; nhấn nút chưa đủ chứng minh bản ghi đã tồn tại.
- Given mã đăng ký đã tồn tại, When cùng người gửi lại theo quy tắc loại trùng, Then không tăng số lead duy nhất; nhờ đó lỗi gửi lại không làm phình kết quả.

**Bài 4.** Một phương án khả thi, không phải bộ ngưỡng duy nhất:

| Thành phần thẻ | Nội dung đề xuất |
|---|---|
| Giả thuyết | Quản lý trung tâm 1–3 cơ sở có khó khăn điều chỉnh lịch trong 7 ngày qua sẽ đăng ký nhận lời mời trao đổi khi thấy lời đề nghị gom thay đổi lịch vào một nơi |
| Chỉ số chính | Lead đúng tiêu chí, xác nhận email trong cửa sổ đã chốt, chia cho người truy cập duy nhất hợp lệ từ nguồn đã chọn; ghi rõ định danh dựa trên trình duyệt |
| Tiêu chí lead | Vai trò quản lý, trung tâm có 1–3 cơ sở, tự báo vấn đề gần đây và đã xác nhận email cho bước nhận lời mời |
| Ranh giới lần chạy | 7 ngày hoặc hết 900.000 đồng thì dừng thu hút mới; chờ thêm 48 giờ sau lúc đóng thu hút; không hứa mọi đăng ký đều có lịch |
| Vùng tiếp tục | Ít nhất 100 người truy cập, ít nhất 8 lead và tỷ lệ ít nhất 6%, dữ liệu hợp lệ, không vi phạm điều kiện bảo vệ |
| Vùng khác | Dưới 100 người hoặc lỗi đo nghiêm trọng: chưa đủ bằng chứng. Đủ quan sát nhưng thiếu số lead hoặc tỷ lệ: chưa đạt quy tắc tiếp tục, cần chẩn đoán lời đề nghị, nguồn và luồng trước quyết định mới |
| Sự kiện và loại trừ | Tách xem trang, nhấn CTA, lưu form, xác nhận email, đạt tiêu chí; mã kiểm thử đã đánh dấu bị loại nhất quán và thao tác lặp không tăng lead |
| Điều kiện bảo vệ | Tạm dừng thu hút nếu phát hiện thông tin làm người đăng ký tưởng sản phẩm đã có hoặc dữ liệu liên hệ bị lộ; sửa và đánh giá ảnh hưởng trước khi mở lại |

Mốc 8 lead tạo dự phòng cho tối đa 6 cuộc trao đổi nhưng không có nghĩa phải liên hệ vượt năng lực. Nếu có 10 lead, dùng quy tắc lựa chọn đã công bố, chẳng hạn 6 người đúng tiêu chí xác nhận sớm nhất; hỏi về lịch chỉ trong phạm vi đã đồng ý và báo rõ những người còn lại chưa được xếp. Không hứa phục vụ cả 10 hay làm sai trạng thái trang để giữ thêm đăng ký. Các ngưỡng 100, 8 và 6% là quyết định vận hành minh họa phù hợp bước học nhỏ, không phải kiểm định thống kê hay bằng chứng về trả tiền.

</details>

## Câu hỏi tự kiểm tra

1. Một người đăng ký sau khi thấy giá dự kiến khác với một khách hàng đã trả tiền ở điểm nào?
2. Vì sao phải giữ riêng các sự kiện gửi biểu mẫu, xác nhận email và đạt tiêu chí?
3. Khi nào có thể gọi một tỷ lệ là “theo người” và cần công bố giới hạn gì nếu chỉ nhận diện bằng trình duyệt?
4. Vì sao tỷ lệ chuyển đổi cao ở nguồn người quen chưa chứng minh cùng hiệu quả khi tiếp cận người lạ?
5. Điều gì sai nếu nhóm chọn chỉ số có kết quả đẹp nhất làm chỉ số chính sau khi thử nghiệm kết thúc?
6. Nếu vượt ngưỡng đăng ký nhưng người tham gia hiểu nhầm rằng sản phẩm đã sẵn sàng, nhóm nên làm gì trước khi đầu tư tiếp?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Đăng ký cho thấy hành động quan tâm trong điều kiện công bố, chưa có đánh đổi tiền. Thấy một mức giá rồi điền form không chứng minh sẽ mua ở giá đó.
2. Mỗi sự kiện biểu thị một trạng thái khác nhau: hệ thống đã nhận dữ liệu, người dùng đã xác nhận liên hệ, và người đó thỏa tiêu chí nghiên cứu. Gộp chúng che mất lỗi gửi hoặc xác nhận và làm nhầm người tò mò với người phù hợp.
3. Tử số và mẫu số phải cùng đếm người duy nhất theo quy tắc nhất quán trong cùng phạm vi. Định danh trình duyệt chỉ là đại diện: một cá nhân dùng nhiều thiết bị có thể bị đếm hơn một lần, nên không tuyên bố đó là số cá nhân chính xác.
4. Người quen có thể muốn ủng hộ và có mức tin tưởng khác. Hai nguồn tạo mẫu khác nhau, nên chênh lệch chưa quy được cho lời đề nghị hay khả năng mở rộng thị trường.
5. Đó là lựa chọn sau khi biết kết quả, làm mất ý nghĩa của ngưỡng đặt trước và dễ chọn dao động thuận lợi. Giữ chỉ số gốc để kết luận; dùng phát hiện mới để lập giả thuyết cho lần sau.
6. Tạm dừng, làm rõ hoặc sửa lời hứa, xử lý phản hồi và đánh giá dữ liệu bị ảnh hưởng. Đăng ký do hiểu nhầm không đo đúng phản ứng với lời đề nghị minh bạch, nên vượt ngưỡng chưa đủ cơ sở đầu tư tiếp.

</details>

## Checklist nghiệm thu

- [ ] Thẻ thử nghiệm nêu một quyết định cụ thể và những điều lần chạy không kiểm chứng.
- [ ] Phân khúc, tiêu chí lead và nguồn tiếp cận được chốt trước; người quen không bị gộp âm thầm vào nguồn lạnh.
- [ ] Trang và thông điệp tiếp cận có cùng lời hứa; giai đoạn sản phẩm, mức giá dự kiến và mức cam kết hiện rõ trước CTA.
- [ ] CTA diễn tả đúng bước tiếp theo; không tạo tài khoản, khan hiếm hay bằng chứng khách hàng giả.
- [ ] Từng trường form có mục đích nghiên cứu hoặc liên hệ cần thiết; không thu dữ liệu nhạy cảm không phục vụ quyết định.
- [ ] Các sự kiện xem trang, gửi thành công, xác nhận và đạt tiêu chí có điều kiện ghi nhận phân biệt được.
- [ ] Tử số, mẫu số, định danh duy nhất, quy tắc loại trùng, loại bot và dữ liệu kiểm thử được ghi rõ và áp dụng nhất quán.
- [ ] Luồng đã được thử trên thiết bị chính, gồm nhập sai, gửi lặp, mất mạng, xác nhận muộn và đường rút đăng ký.
- [ ] Chỉ số chính, ngưỡng đồng thời, thời gian chạy, ngân sách, hạn chốt và vùng chưa đủ bằng chứng đã được ghi trước khi có kết quả.
- [ ] Điều kiện dừng khi gây hiểu nhầm, sự cố dữ liệu hoặc vượt năng lực tiếp nhận có người phụ trách xử lý.
- [ ] Báo cáo giữ số đếm thô cùng kỳ quan sát, công thức và phạm vi chi phí; không gọi chi phí/lead là chi phí/khách hàng trả tiền.
- [ ] Kết luận chỉ phản ánh phân khúc và lời đề nghị đã thử; bước tiếp theo vừa sức, có giới hạn quyền liên hệ và xử lý dữ liệu khi đóng thử nghiệm.

## Kết luận

Landing page và đăng ký quan tâm là công cụ học nhanh về phản ứng của một nhóm người trước một lời đề nghị cụ thể. Giá trị của thử nghiệm nằm ở sự rõ ràng: đúng phân khúc, lời hứa trung thực, hành động có ý nghĩa, cách đếm nhất quán và quyết định đặt trước.

Một danh sách email không phải bằng chứng sản phẩm đã phù hợp thị trường. Hãy dùng nó để tạo bước kiểm chứng gần hành vi thật hơn: người dùng dành thời gian, thử quy trình, nhận giá trị và cuối cùng chấp nhận đánh đổi để tiếp tục sử dụng.

## Tài liệu tham khảo

- [Strategyzer — Validate Your Ideas with the Test Card](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card): Tra cứu cấu trúc giả thuyết, cách thử, phép đo và ngưỡng thành công để lập thẻ thử nghiệm trước khi chạy landing page.
- [GOV.UK Service Manual — Measuring completion rate](https://www.gov.uk/service-manual/measuring-success/measuring-completion-rate): Tra cứu cách xác định điểm bắt đầu/kết thúc, tử số/mẫu số và loại người nội bộ, kiểm thử, bot; vận dụng nguyên tắc đo, không đồng nhất chỉ số dịch vụ công với tỷ lệ lead.
- [Mailchimp — About Double Opt-in](https://mailchimp.com/help/about-double-opt-in/): Tra cứu quy trình gửi form rồi xác nhận liên hệ để tách đăng ký đã gửi khỏi đăng ký đã xác nhận trong phễu khám phá.
