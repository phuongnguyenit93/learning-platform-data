# Tổ chức nhóm sản phẩm theo hành trình, miền nghiệp vụ hoặc kết quả

> **Trọng tâm bài học:** Chọn ranh giới nhóm theo công việc người dùng, quy tắc nghiệp vụ và kết quả cần cải thiện, thay vì chỉ đổi tên phòng ban. **Nguyên tắc cốt lõi:** Trách nhiệm về kết quả phải đi cùng phạm vi tác động, năng lực thực thi, quyền quyết định và trách nhiệm sau ra mắt tương xứng.

## Mục tiêu học tập

- Phân biệt trục hành trình, miền nghiệp vụ và kết quả qua đối tượng sở hữu và loại quyết định của từng trục.
- Lựa chọn ranh giới nhóm phù hợp từ bằng chứng về điểm đứt gãy, quy tắc dùng chung và phụ thuộc.
- Thiết kế bản giao nhiệm vụ có người dùng, phạm vi, quyền quyết định, nguồn lực và trách nhiệm vận hành rõ ràng.
- Tính chỉ số kết quả với nhóm quan sát hợp lệ và xác định chỉ số bảo vệ để tránh tối ưu cục bộ.
- Xử lý xung đột liên nhóm và lập điều kiện đánh giá lại cơ cấu mà không suy diễn quan hệ nhân quả từ một chỉ số tăng.

Một sản phẩm có thể được chia thành nhóm phát triển giao diện, nhóm máy chủ, nhóm kiểm thử và nhóm phân tích dữ liệu. Cách chia này giúp tập trung chuyên môn, nhưng một cải tiến nhỏ của người dùng cũng có thể phải đi qua nhiều hàng chờ. Người dùng cần hoàn tất một công việc; họ không trải nghiệm sản phẩm theo sơ đồ phòng ban.

Vấn đề tổ chức nhóm sản phẩm vì thế không chỉ là “ai báo cáo cho ai”. Câu hỏi quan trọng hơn là: **một nhóm có thể tự hiểu vấn đề, kiểm chứng giải pháp, đưa thay đổi đến người dùng và chịu trách nhiệm về tác động đến mức nào?**

Bài học này phân biệt ba trục tổ chức phổ biến: hành trình người dùng, miền nghiệp vụ và kết quả cần đạt. Product Manager cần hiểu chúng để lựa chọn ranh giới phù hợp, ưu tiên theo giá trị, xây dựng lộ trình có thể thực hiện và tránh biến nhóm thành nơi tiếp nhận yêu cầu tính năng.

## 1. Nhóm sản phẩm là một đơn vị chịu trách nhiệm, không chỉ là một danh sách người

Một nhóm sản phẩm thường có năng lực phối hợp giữa quản lý sản phẩm, thiết kế, kỹ thuật và những chuyên môn cần thiết khác. Nhóm cần đủ khả năng làm việc qua một vòng lặp:

**Hiểu vấn đề → hình thành giả thuyết → kiểm chứng → xây dựng → ra mắt → đo lường → điều chỉnh.**

Không phải nhóm nào cũng có đầy đủ một người chuyên trách cho từng vai trò. Một sản phẩm nhỏ có thể dùng chung nhà nghiên cứu hoặc chuyên gia dữ liệu. Điều quan trọng là nhóm có quyền tiếp cận năng lực đó và không phải chờ nhiều tuần cho mọi quyết định thông thường.

Để gọi một nhóm là đơn vị chịu trách nhiệm về sản phẩm, cần làm rõ ít nhất năm yếu tố:

1. **Đối tượng phục vụ:** nhóm người dùng hoặc khách hàng nội bộ nào được hưởng lợi?
2. **Vấn đề và phạm vi:** nhóm có thể can thiệp vào phần nào của sản phẩm?
3. **Kết quả:** thay đổi nào trong hành vi người dùng hoặc hiệu quả kinh doanh cần xảy ra?
4. **Quyền quyết định:** nhóm được tự lựa chọn giải pháp, ưu tiên và phát hành trong giới hạn nào?
5. **Trách nhiệm vận hành:** ai theo dõi chất lượng, xử lý sự cố và tiếp tục học sau khi ra mắt?

Nếu thiếu những yếu tố này, một nhóm mang tên “Tăng trưởng” vẫn có thể chỉ là nhóm làm các yêu cầu do bên khác giao. Ngược lại, một nhóm có tên theo miền nghiệp vụ vẫn có thể làm việc rất hướng kết quả.

**Product Manager không phải cấp trên mặc định của mọi thành viên.** PM giúp làm rõ vấn đề, giá trị, giả thuyết và lựa chọn ưu tiên. Thiết kế chịu trách nhiệm về chất lượng trải nghiệm; kỹ thuật chịu trách nhiệm về tính khả thi, kiến trúc và chất lượng kỹ thuật; các chuyên môn khác đóng góp quyết định trong phạm vi của mình. Quyền quyết định cụ thể phải được thỏa thuận, không suy ra từ chức danh.

## 2. Ba trục tổ chức trả lời ba câu hỏi khác nhau

| Trục tổ chức | Câu hỏi dùng để vạch ranh giới | Ví dụ tên nhóm | Trọng tâm dễ nhận thấy |
|---|---|---|---|
| Theo hành trình | Người dùng đang cố hoàn tất công việc nào, từ đâu đến đâu? | Bắt đầu sử dụng, Mua lại, Xử lý đổi trả | Tính liền mạch của trải nghiệm |
| Theo miền nghiệp vụ | Nhóm sở hữu năng lực và quy tắc nghiệp vụ nào? | Danh mục, Đơn hàng, Thanh toán | Tính nhất quán và chiều sâu nghiệp vụ |
| Theo kết quả | Nhóm cần tạo ra thay đổi đo được nào? | Kích hoạt người dùng mới, Tăng độ tin cậy giao hàng | Tác động cần đạt thay vì danh sách đầu ra |

Ba trục này không loại trừ lẫn nhau. Một nhóm có thể sở hữu **hành trình bắt đầu sử dụng**, làm việc chủ yếu trong **miền tài khoản**, và theo đuổi **kết quả tăng tỷ lệ đạt giá trị đầu tiên**.

Tuy nhiên, cần phân biệt:

- **Ranh giới trách nhiệm tương đối ổn định:** nhóm sở hữu trải nghiệm hoặc năng lực nào trong thời gian đủ dài để học và cải tiến?
- **Nhiệm vụ theo giai đoạn:** trong quý này, kết quả nào quan trọng nhất?
- **Cách quản lý con người:** ai hỗ trợ phát triển nghề nghiệp, tuyển dụng và đánh giá năng lực?

Một mục tiêu quý không tự động tạo thành một miền sở hữu mới. Một nhóm chuyên môn dùng chung cũng không mặc nhiên là nơi phê duyệt mọi quyết định của các nhóm sản phẩm.

## 3. Tổ chức theo hành trình người dùng

### 3.1. Bắt đầu và kết thúc bằng trạng thái của người dùng

Hành trình là một chuỗi hoạt động mà người dùng thực hiện để đạt một mục đích. Ví dụ, với phần mềm quản lý bán hàng cho cửa hàng nhỏ, hành trình bắt đầu sử dụng có thể gồm:

**Nhận thấy nhu cầu → tạo tài khoản → đưa dữ liệu ban đầu vào → thiết lập cửa hàng → xử lý giao dịch đầu tiên → hiểu giá trị nhận được.**

Nhóm phụ trách hành trình này không chỉ sở hữu màn hình đăng ký. Nếu người dùng đăng ký dễ nhưng không đưa dữ liệu vào được, hành trình vẫn thất bại.

Một ranh giới tốt cần chỉ rõ:

- Điểm bắt đầu: ví dụ, người dùng mục tiêu đã tạo tài khoản dùng thử hợp lệ.
- Điểm kết thúc: ví dụ, cửa hàng xử lý giao dịch thực đầu tiên và xem được báo cáo tương ứng.
- Những kênh liên quan: web, ứng dụng di động, email hướng dẫn hoặc hỗ trợ của nhân viên, tùy phạm vi được giao.
- Những phần nằm ngoài trách nhiệm: ví dụ, thu hút khách hàng trước khi đăng ký hoặc gia hạn hợp đồng sau này.

Không nên cố nhét toàn bộ vòng đời khách hàng vào một nhóm nếu nhóm không đủ năng lực hoặc quyền quyết định để cải tiến nó.

### 3.2. Khi nào cách tổ chức này phù hợp?

Tổ chức theo hành trình thường hữu ích khi:

- Người dùng gặp vấn đề tại các điểm chuyển tiếp giữa nhiều màn hình, kênh hoặc bộ phận.
- Có thể nhận diện một công việc đủ trọn vẹn, lặp lại và có giá trị rõ ràng.
- Một nhóm có thể kiểm chứng và cải tiến phần lớn hành trình mà không cần điều phối quá nhiều nhóm khác.
- Những hiểu biết về người dùng quan trọng hơn việc tối ưu riêng từng thành phần kỹ thuật.

PM dùng nghiên cứu định tính, dữ liệu hành vi và phản hồi hỗ trợ để xác định điểm đứt gãy. Sau đó, nhóm ưu tiên vấn đề ảnh hưởng đến việc hoàn tất công việc, không mặc định ưu tiên màn hình có nhiều yêu cầu chỉnh sửa nhất.

### 3.3. Rủi ro cần kiểm soát

**Tối ưu cục bộ:** nhóm đăng ký làm tăng số tài khoản mới bằng cách bỏ bước xác nhận cần thiết, nhưng tạo ra nhiều tài khoản không phù hợp hoặc gây gánh nặng cho hỗ trợ. Cần đo chất lượng chuyển tiếp và kết quả phía sau, không chỉ tỷ lệ hoàn tất một bước.

**Nhân bản năng lực:** nhiều nhóm hành trình cùng xây hệ thống thông báo, hồ sơ khách hàng hoặc tính phí. Có thể giữ trải nghiệm theo hành trình nhưng thống nhất năng lực dùng chung với nhóm sở hữu miền hoặc nền tảng.

**Vùng trống giữa hai hành trình:** nhóm “Bắt đầu sử dụng” cho rằng công việc đã xong sau khi thiết lập; nhóm “Sử dụng thường xuyên” chỉ nhận khách hàng đã giao dịch. Người dùng mắc kẹt giữa hai trạng thái. Cần quy định rõ điều kiện chuyển tiếp và ai xử lý trường hợp chưa đạt điều kiện đó.

**Quá tải phạm vi:** một nhóm được giao “toàn bộ trải nghiệm khách hàng” nhưng không đủ người, dữ liệu hoặc quyền phát hành. Cần thu hẹp ranh giới theo công việc có ý nghĩa, không chỉ đổi tên nhóm.

## 4. Tổ chức theo miền nghiệp vụ

### 4.1. Miền nghiệp vụ là một vùng quy tắc có ý nghĩa

Miền nghiệp vụ là tập hợp các khái niệm, quy tắc và năng lực phục vụ một phần hoạt động kinh doanh. Trong sản phẩm bán hàng:

- **Danh mục:** sản phẩm, biến thể, thông tin hàng hóa và trạng thái kinh doanh.
- **Đơn hàng:** tạo đơn, cập nhật trạng thái, hủy, hoàn trả theo quy tắc được xác định.
- **Thanh toán:** ghi nhận yêu cầu thanh toán, kết quả xử lý và đối soát trong phạm vi hệ thống.

Ranh giới miền không nhất thiết trùng một cơ sở dữ liệu, một dịch vụ phần mềm hay một màn hình. Một màn hình quản lý đơn hàng có thể dùng năng lực từ nhiều miền; một miền cũng có thể phục vụ nhiều hành trình.

Điểm mạnh của cách tổ chức này là duy trì sự hiểu biết sâu về nghiệp vụ và trách nhiệm lâu dài với những quy tắc quan trọng. Khi nhiều luồng sử dụng cùng khái niệm “đơn hàng đã hoàn tất”, cần có một nơi chịu trách nhiệm về định nghĩa và tính đúng đắn của khái niệm đó.

### 4.2. Sở hữu miền cần đi kèm phục vụ người dùng

Nhóm miền không nên trở thành một hàng chờ nhận yêu cầu xây API. PM của nhóm vẫn cần biết:

- Ai sử dụng trực tiếp hoặc gián tiếp năng lực này?
- Vấn đề nghiệp vụ nào đang gây mất thời gian, sai sót hoặc mất doanh thu?
- Khách hàng cần cải thiện gì, và bằng chứng nào cho thấy điều đó?
- Cần đánh đổi gì giữa tính linh hoạt, tốc độ, độ tin cậy và chi phí?

Ví dụ, “thêm chức năng sửa đơn” là yêu cầu đầu ra. Vấn đề có thể là nhân viên phải hủy và tạo lại đơn khi nhập nhầm địa chỉ, khiến khách hàng phải chờ và dữ liệu báo cáo khó đối chiếu. Nhóm cần kiểm chứng tình huống, xác định trạng thái nào được sửa và đánh giá tác động trước khi quyết định giải pháp.

### 4.3. Làm rõ giao tiếp giữa các miền

Một thỏa thuận giữa hai nhóm miền cần bao gồm cả ý nghĩa nghiệp vụ lẫn cách vận hành:

| Nội dung cần thống nhất | Ví dụ câu hỏi |
|---|---|
| Quyền sở hữu dữ liệu và quy tắc | Nhóm nào định nghĩa trạng thái thanh toán? Nhóm nào được thay đổi trạng thái đơn hàng? |
| Đầu vào, đầu ra | Khi nhận một kết quả thanh toán, hệ thống cung cấp thông tin gì cho miền đơn hàng? |
| Tình huống lỗi | Nếu thông tin đến chậm hoặc bị lặp, bên nào phát hiện và xử lý? |
| Mức dịch vụ | Độ trễ và độ sẵn sàng nào thực sự cần cho hành trình này? |
| Thay đổi và tương thích | Khi đổi định nghĩa hoặc giao diện tích hợp, ai được thông báo và chuyển đổi ra sao? |
| Hỗ trợ vận hành | Khi khách hàng thấy trạng thái không khớp, ai điều phối xử lý? |

PM không cần tự thiết kế mọi chi tiết kỹ thuật. PM phải bảo đảm ý nghĩa kinh doanh, mức ưu tiên và trách nhiệm với người dùng không bị mất đi trong quá trình thiết kế giao tiếp.

### 4.4. Rủi ro đặc trưng

- **Tư duy lãnh địa:** nhóm bảo vệ miền của mình nhưng không quan tâm người dùng có hoàn tất công việc hay không.
- **Tối ưu kỹ thuật thay cho giá trị:** lộ trình chỉ có cải tổ cấu trúc nội bộ, không giải thích rủi ro hoặc lợi ích sản phẩm được giải quyết.
- **Phụ thuộc dây chuyền:** một thử nghiệm đơn giản phải chờ ba miền cùng thay đổi, dù việc chia miền nhìn có vẻ hợp lý trên sơ đồ.
- **Nhầm sở hữu với độc quyền sửa mã:** có thể có cơ chế đóng góp thay đổi xuyên nhóm, nhưng cần quy tắc rà soát, chất lượng và trách nhiệm vận hành rõ ràng.

Nếu phần lớn công việc của một nhóm miền luôn cần những nhóm khác cùng tham gia sâu, cần xem lại ranh giới, năng lực hoặc cách tích hợp. Không nên mặc định thêm họp là giải pháp duy nhất.

## 5. Tổ chức theo kết quả

### 5.1. Giao vấn đề cần cải thiện, không giao sẵn toàn bộ giải pháp

Một nhóm theo kết quả được trao nhiệm vụ tạo ra thay đổi có thể quan sát và đo lường, chẳng hạn:

> Tăng tỷ lệ cửa hàng mới đạt giá trị đầu tiên trong bảy ngày, đồng thời không làm tăng sai sót dữ liệu hoặc nhu cầu hỗ trợ trên mỗi cửa hàng.

Nhiệm vụ này khác với “xây trình hướng dẫn năm bước”. Trình hướng dẫn chỉ là một giả thuyết giải pháp. Nhóm có thể phát hiện rằng vấn đề chính nằm ở việc nhập dữ liệu, thuật ngữ khó hiểu hoặc thiếu mẫu thiết lập, rồi chọn cách can thiệp khác.

Một nhiệm vụ hướng kết quả cần có:

- Đối tượng và vấn đề cụ thể.
- Định nghĩa chỉ số, mốc ban đầu và thời gian quan sát.
- Phạm vi mà nhóm có quyền can thiệp.
- Ràng buộc về chất lượng, an toàn, chi phí và định vị sản phẩm.
- Cách quyết định tiếp tục, điều chỉnh hoặc dừng giả thuyết.

Một câu như “tăng doanh thu” thường quá rộng để một nhóm tự chịu trách nhiệm. Doanh thu còn chịu ảnh hưởng của giá, bán hàng, thị trường và nhiều nhóm khác. Cần thu hẹp đến tác động mà nhóm có thể ảnh hưởng đáng kể, đồng thời vẫn liên kết với mục tiêu kinh doanh lớn hơn.

### 5.2. Kết quả không thay thế ranh giới sở hữu

Nếu hai nhóm cùng được giao “tăng chuyển đổi” và đều được tự thay đổi mọi nơi, xung đột ưu tiên và thử nghiệm sẽ dễ xảy ra. Cần chỉ rõ phân khúc, đoạn hành trình hoặc nhóm hành vi mà mỗi nhóm chịu trách nhiệm.

Ngược lại, một mục tiêu xuyên nhiều miền không nhất thiết đòi hỏi thành lập ngay một nhóm mới. Có thể sử dụng một chương trình phối hợp:

- Một người điều phối kết quả chung và báo cáo tiến triển.
- Mỗi nhóm giữ quyền sở hữu phần sản phẩm đã xác định.
- Những thay đổi cần phối hợp được đưa vào kế hoạch năng lực của các nhóm.
- Có cơ chế quyết định khi ưu tiên chung xung đột với ưu tiên riêng.

Chương trình như vậy không phải một nhóm sản phẩm độc lập nếu nó không có năng lực và quyền thực thi riêng. Cách gọi phải phản ánh thực tế, tránh giao trách nhiệm kết quả cho một nhóm chỉ có quyền nhắc việc.

### 5.3. Tránh chạy theo số đo

Một chỉ số tăng chưa chắc là sản phẩm tốt hơn. Chẳng hạn, số người hoàn tất thiết lập tăng vì hệ thống tự đánh dấu hoàn tất, nhưng họ chưa xử lý được công việc thật.

Cần phối hợp ba lớp đo lường:

1. **Kết quả chính:** người dùng hoặc hoạt động kinh doanh có thay đổi đúng hướng không?
2. **Tín hiệu chẩn đoán:** thay đổi xảy ra ở bước nào, với phân khúc nào, và có phù hợp với giả thuyết không?
3. **Chỉ số bảo vệ:** có gây tác hại cho chất lượng, chi phí, niềm tin hoặc phần khác của sản phẩm không?

Không dùng chỉ số của một nhóm làm căn cứ duy nhất đánh giá từng cá nhân. Kết quả chịu tác động của bối cảnh, phụ thuộc và độ bất định; cách đánh giá thiếu cân nhắc có thể khuyến khích chọn việc dễ hoặc làm đẹp số liệu.

## 6. Chọn trục tổ chức chính bằng bản chất công việc

Không có mô hình nào tốt nhất trong mọi hoàn cảnh. Có thể dùng bảng sau như điểm khởi đầu để thảo luận, không phải công thức tự động:

| Dấu hiệu nổi bật | Hướng tổ chức đáng xem xét | Điều cần kiểm tra trước |
|---|---|---|
| Người dùng rơi rụng ở các bước chuyển tiếp; không ai chịu trách nhiệm trọn công việc | Theo hành trình | Nhóm có quyền thay đổi đủ các điểm chạm không? |
| Nhiều luồng cùng dùng quy tắc nghiệp vụ phức tạp và thường xuyên mâu thuẫn | Theo miền | Có xác định được khái niệm, quy tắc và giao tiếp giữa các miền không? |
| Một cơ hội chiến lược cần nhiều vòng thử nghiệm, giải pháp chưa rõ | Theo kết quả | Nhóm có phạm vi tác động đủ rõ và dữ liệu để học không? |
| Nhiều nhóm lặp lại một năng lực kỹ thuật dùng chung, tạo chi phí và rủi ro | Nền tảng hoặc năng lực dùng chung | Có nhu cầu đủ lặp lại và cách tự phục vụ tốt hơn việc xếp hàng yêu cầu không? |
| Doanh nghiệp mới có một nhóm nhỏ và một sản phẩm hẹp | Một nhóm liên chức năng trước | Việc chia thêm nhóm có tạo nhiều chi phí phối hợp hơn lợi ích không? |

Sơ đồ sau thể hiện cách đi từ bằng chứng đến một ranh giới có thể thử nghiệm. Các nhánh là trục chính đáng xem xét, không phải ba cơ cấu bắt buộc tách rời; một nhóm có thể kết hợp chúng.

```mermaid
flowchart TD
    A["Quan sát công việc và thời gian chờ"] --> B{"Bằng chứng nổi bật là gì?"}
    B -->|Đứt gãy trải nghiệm| C["Xem xét ranh giới hành trình"]
    B -->|Quy tắc dùng chung mâu thuẫn| D["Xem xét ranh giới miền nghiệp vụ"]
    B -->|Cơ hội rõ nhưng giải pháp chưa rõ| E["Giao nhiệm vụ hướng kết quả"]
    C --> F["Chốt phạm vi, quyền, năng lực và giao tiếp"]
    D --> F
    E --> F
    F --> G["Thử ranh giới với trách nhiệm vận hành rõ"]
    G --> H["Đo kết quả, chất lượng và phụ thuộc"]
    H --> I{"Trách nhiệm và khả năng thực thi có khớp?"}
    I -->|Có| J["Giữ ranh giới và cập nhật ưu tiên"]
    I -->|Không| K["Điều chỉnh phạm vi hoặc năng lực"]
    K --> F
    J --> A
```

Nhóm nền tảng là một lựa chọn hỗ trợ, không phải nơi gom tất cả việc khó. Khách hàng của nhóm thường là các nhóm phát triển khác. Cần đo khả năng phục vụ họ, ví dụ thời gian tích hợp hoặc khả năng tự triển khai, đồng thời liên hệ với lợi ích sản phẩm cuối cùng.

Trước khi chốt ranh giới, PM và các đối tác nên trả lời:

1. Vấn đề hoặc quyết định nào lặp lại đủ nhiều để nhóm tích lũy hiểu biết?
2. Nhóm có thể hoàn thành một lát cắt có giá trị mà không phải chờ nhiều nhóm không?
3. Những phụ thuộc còn lại có thể biến thành giao tiếp ổn định không?
4. Phạm vi có quá rộng so với năng lực nhận thức và nguồn lực của nhóm không?
5. Kết quả có thể đo được trong thời gian phù hợp, hay cần tín hiệu sớm bổ trợ?
6. Ranh giới có phù hợp với phân khúc khách hàng và định vị sản phẩm không?
7. Nếu một sự cố xảy ra tại điểm giao nhau, có xác định được ngay ai điều phối không?

Định vị sản phẩm là một ràng buộc thực chất. Một sản phẩm chọn phục vụ cửa hàng nhỏ, dễ tự sử dụng không nên để từng nhóm độc lập ưu tiên hàng loạt tùy biến phức tạp cho khách hàng lớn chỉ vì mỗi thay đổi có vẻ làm tăng chỉ số ngắn hạn.

## 7. Sản phẩm mẫu: tổ chức nhóm cho phần mềm quản lý bán hàng

Đây là **tình huống giả định để học**, không phải số liệu của một doanh nghiệp cụ thể.

Một sản phẩm giúp cửa hàng nhỏ nhập danh mục, tạo đơn và theo dõi thanh toán. Định vị là dễ bắt đầu sử dụng, không cần đội triển khai riêng. Tổ chức hiện chia theo giao diện, máy chủ và kiểm thử. Mỗi yêu cầu cải tiến phải đi qua ba hàng chờ.

Trong một nhóm 100 cửa hàng đủ điều kiện quan sát, có 42 cửa hàng đạt giá trị đầu tiên trong bảy ngày kể từ khi tạo tài khoản. Ở đây, “đạt giá trị đầu tiên” được định nghĩa là xử lý thành công ít nhất một giao dịch thực và xem báo cáo tương ứng. Tài khoản thử nghiệm nội bộ và dữ liệu mẫu không được tính là giao dịch thực.

Những phản hồi ban đầu gợi ý hai vấn đề khác nhau:

- Cửa hàng khó chuẩn bị và nhập dữ liệu ban đầu.
- Quy tắc trạng thái đơn và trạng thái thanh toán không rõ, gây nhầm lẫn sau giao dịch đầu tiên.

Các phản hồi này là tín hiệu cần kiểm chứng thêm, không phải bằng chứng đủ để kết luận ngay nguyên nhân rơi rụng.

### 7.1. Ba cách thiết kế và đánh đổi

**Phương án A: chia hoàn toàn theo hành trình.**

Các nhóm có thể là Bắt đầu sử dụng, Vận hành bán hàng và Giữ chân. Lợi thế là bám sát công việc của cửa hàng. Điểm cần xử lý là các nhóm có thể cùng đụng tới dữ liệu đơn hàng và thanh toán; nếu mỗi nhóm tự đặt quy tắc riêng, trải nghiệm sẽ không nhất quán.

**Phương án B: chia hoàn toàn theo miền.**

Các nhóm có thể là Danh mục, Đơn hàng và Thanh toán. Lợi thế là rõ nơi sở hữu quy tắc. Điểm cần xử lý là hành trình đạt giá trị đầu tiên đi qua cả ba miền; nếu không có kế hoạch chung, mỗi nhóm có thể hoàn thành phần mình nhưng không ai cải thiện được toàn bộ hành trình.

**Phương án C: dùng ranh giới lai, nhưng trách nhiệm rõ.**

Có thể giữ một nhóm Bắt đầu sử dụng để sở hữu trải nghiệm thiết lập và nhập dữ liệu; các nhóm miền sở hữu quy tắc cốt lõi và vận hành lâu dài. Nhóm Bắt đầu sử dụng được tự thay đổi luồng hướng dẫn và cấu hình trải nghiệm trong phạm vi đã thống nhất. Thay đổi ảnh hưởng đến quy tắc đơn hàng phải phối hợp với nhóm Đơn hàng.

Phương án C chỉ tốt hơn khi có đủ nguồn lực và cơ chế phối hợp thực tế. Nếu nhóm mới chỉ có PM và thiết kế, còn mọi việc kỹ thuật đều chờ các nhóm miền, việc đặt tên mới không tạo ra quyền tự chủ.

### 7.2. Một bản giao nhiệm vụ minh họa

Giả sử tổ chức chọn thử một nhóm liên chức năng phụ trách Bắt đầu sử dụng, với bản giao nhiệm vụ sau:

| Thành phần | Nội dung minh họa |
|---|---|
| Người dùng | Cửa hàng nhỏ tự đăng ký dùng thử, thuộc phân khúc mục tiêu |
| Phạm vi trải nghiệm | Từ tài khoản dùng thử hợp lệ đến giao dịch thực đầu tiên và báo cáo tương ứng |
| Kết quả ưu tiên | Tăng tỷ lệ đạt giá trị đầu tiên trong bảy ngày; mốc tham chiếu hiện tại là 42% ở nhóm 100 cửa hàng đã quan sát |
| Mốc mong muốn | 55% là mục tiêu minh họa để thảo luận, chưa phải dự báo chắc chắn hoặc kết quả đã được kiểm chứng |
| Phần được tự quyết | Ưu tiên giả thuyết, luồng hướng dẫn, trợ giúp trong sản phẩm, trải nghiệm nhập dữ liệu trong giao tiếp đã thống nhất |
| Phần cần phối hợp | Quy tắc danh mục, đơn hàng, thanh toán và thay đổi giao tiếp dùng chung |
| Giới hạn | Không đổi định nghĩa giao dịch thực để làm tăng số đo; không tự thay đổi chính sách giá hoặc quy tắc nghiệp vụ của miền khác |
| Chỉ số bảo vệ | Tỷ lệ nhập dữ liệu lỗi; yêu cầu hỗ trợ trên mỗi cửa hàng; khả năng tiếp tục sử dụng sau khi đạt giá trị đầu tiên |
| Vận hành | Nhóm theo dõi luồng nhập dữ liệu và hướng dẫn; sự cố miền được chuyển cho nhóm sở hữu với người điều phối rõ ràng |

Nhóm có thể bắt đầu bằng giả thuyết “cửa hàng dừng lại vì không hiểu cách chuyển dữ liệu hiện có sang định dạng nhập”. Kiểm chứng có thể gồm quan sát người dùng làm tác vụ, phân tích lỗi theo bước và thử hỗ trợ chuyển đổi với phạm vi nhỏ. Nếu bằng chứng không ủng hộ, nhóm phải đổi hướng thay vì tiếp tục xây theo kế hoạch cũ.

### 7.3. Không nhầm thay đổi chỉ số với tác động của cơ cấu mới

Công thức đo trong ví dụ là:

**Tỷ lệ đạt giá trị đầu tiên trong bảy ngày = số cửa hàng đủ điều kiện đạt định nghĩa giá trị trong bảy ngày / tổng số cửa hàng đủ điều kiện có đủ bảy ngày quan sát.**

Cần giữ nhất quán quy tắc xác định nhóm khách hàng, loại trừ và cửa sổ thời gian. Không đưa tài khoản vừa đăng ký hôm qua vào mẫu số rồi đánh giá họ chưa đạt kết quả bảy ngày. Những chỉ số sau 30 ngày cần chờ đủ thời gian quan sát hoặc báo rõ dữ liệu còn chưa hoàn chỉnh.

Nếu giai đoạn sau có tỷ lệ 55%, chưa thể chỉ từ đó kết luận cơ cấu nhóm mới tạo ra toàn bộ mức tăng. Nguồn khách hàng, mùa vụ, cách hỗ trợ hoặc thay đổi cách ghi nhận dữ liệu cũng có thể khác. Kiểm chứng một thay đổi sản phẩm bằng thử nghiệm phù hợp giúp đánh giá tác động của thay đổi đó; nó không tự chứng minh toàn bộ mô hình tổ chức là nguyên nhân.

Vì vậy, cần theo dõi cả tác động sản phẩm lẫn dấu hiệu vận hành của nhóm: thời gian chờ, số phụ thuộc quan trọng, chất lượng giao tiếp và khả năng học từ phản hồi.

### 7.4. Bản thỏa thuận thực thi và quyết định sau lượt thử

Đầu ra của ví dụ là **bản giao nhiệm vụ ở mục 7.2 kết hợp với thỏa thuận thực thi dưới đây**. Đây là một phương án hoàn chỉnh để thảo luận và nghiệm thu trước khi thử, không phải kết quả kinh doanh đã xảy ra. Điều kiện mở lượt thử là lãnh đạo xác nhận nhóm có năng lực thiết kế, kỹ thuật và đo lường thực tế; các nhóm miền xác nhận người chịu trách nhiệm ở giao điểm.

| Thời điểm | Quyết định và người chịu trách nhiệm | Đầu ra kiểm chứng được |
|---|---|---|
| Khám phá | PM cùng thiết kế và kỹ thuật quan sát tác vụ nhập dữ liệu, phân loại lỗi và kiểm tra sự kiện đo | Giả thuyết ưu tiên, bằng chứng ủng hộ/phản bác và danh sách điều chưa biết; chưa cam kết xây trình hướng dẫn |
| Chốt ranh giới | Nhóm Bắt đầu sử dụng sở hữu trải nghiệm nhập; Danh mục sở hữu quy tắc dữ liệu hàng hóa; Đơn hàng và Thanh toán giữ quy tắc giao dịch | Bản giao nhiệm vụ có đầu mối từng miền, quyền thay đổi trong phạm vi và những phụ thuộc đã được nhận vào kế hoạch |
| Kiểm chứng giải pháp | Nhóm Bắt đầu sử dụng thử hướng dẫn chuẩn bị tệp và thông báo lỗi với phạm vi nhỏ, dùng dữ liệu được phép sử dụng | Quan sát người dùng có tự sửa lỗi nhập được không; báo cáo riêng lỗi trải nghiệm và lỗi quy tắc, không coi sự hài lòng là giao dịch thực |
| Phát hành giới hạn | Người phụ trách kỹ thuật điều phối phát hành; PM theo dõi kết quả và hỗ trợ khách hàng biết đầu mối xử lý | Phạm vi cửa hàng tham gia, cách tắt thay đổi, cảnh báo chất lượng và người trực xử lý được ghi rõ trước khi mở |
| Đánh giá | Nhóm chờ đủ bảy ngày cho nhóm cửa hàng đang xét; so sánh kết quả, chỉ số bảo vệ và thời gian chờ | Quyết định tiếp tục, sửa giả thuyết hoặc dừng; ghi hạn chế so sánh để không quy toàn bộ thay đổi cho cơ cấu mới |

Quy tắc nghiệm thu dùng dạng **Given–When–Then** (điều kiện có sẵn – sự kiện – kết quả cần có):

| Mã | Given | When | Then |
|---|---|---|---|
| NT1 | Cửa hàng mục tiêu có tài khoản hợp lệ và tệp đúng quy tắc Danh mục | Người dùng nhập dữ liệu qua luồng hướng dẫn mới | Dữ liệu được xử lý theo quy tắc miền hiện hành; nhóm Bắt đầu sử dụng theo dõi việc hoàn tất tác vụ, chưa ghi nhận đạt giá trị đầu tiên chỉ vì nhập xong |
| NT2 | Tệp có bản ghi không hợp lệ theo quy tắc Danh mục | Hệ thống từ chối bản ghi | Người dùng thấy lỗi có thể sửa; nhóm hành trình chịu trách nhiệm phần giải thích, không tự bỏ kiểm tra nghiệp vụ để tăng tỷ lệ hoàn tất |
| NT3 | Đề xuất đụng tới định nghĩa giao dịch hoặc trạng thái thanh toán | Nhóm hành trình muốn đưa vào lượt thử | Nhóm sở hữu miền liên quan điều phối quyết định và xác nhận tương thích trước khi phát hành; nếu chưa xác nhận thì loại thay đổi đó khỏi phạm vi đã cam kết |
| NT4 | Có giao dịch bị ghi trùng hoặc trạng thái đơn và thanh toán sai do thay đổi mới | Cảnh báo hoặc hỗ trợ phát hiện lỗi | Tạm dừng phần thay đổi liên quan; kỹ thuật nhóm hành trình điều phối với miền sở hữu để xử lý, kiểm tra dữ liệu ảnh hưởng và chỉ mở lại sau xác minh, không sửa cách tính chỉ số để che lỗi |
| NT5 | Sự kiện giao dịch hoặc xem báo cáo đến chậm | Đến thời điểm đánh giá nhưng dữ liệu chưa đầy đủ | Đánh dấu kết quả chưa hoàn chỉnh và đối chiếu nguồn dữ liệu; không coi thiếu sự kiện là thất bại đã xác nhận hoặc tự tính cửa hàng đó là thành công |

**Ba điểm phân tích thiết kế:**

1. **Giữ trải nghiệm liền mạch nhưng không nhân bản quy tắc.** Nhóm hành trình có thể thử cách hướng dẫn nhanh; một đầu mối miền giữ định nghĩa dữ liệu và giao dịch để các kênh không tự diễn giải khác nhau.
2. **Khớp quyền với trách nhiệm.** Bản giao nhiệm vụ chỉ có hiệu lực như một nhóm tự chủ khi năng lực thực thi đã được xác nhận. Nếu chưa có kỹ sư hoặc phụ thuộc chưa được cam kết, tổ chức phải thu hẹp nhiệm vụ hoặc dùng chương trình điều phối, không giao nguyên chỉ số rồi quy lỗi cho nhóm.
3. **Tách học về sản phẩm khỏi học về tổ chức.** Kết quả bảy ngày kiểm tra giá trị người dùng; thời gian chờ và trách nhiệm sự cố kiểm tra cách làm việc. Đọc cùng nhau giúp tránh giữ một cơ cấu tốn kém chỉ vì một đợt khách hàng dễ kích hoạt hơn.

Nhánh bình thường đi từ kiểm chứng trở ngại nhập dữ liệu đến phát hành giới hạn và đánh giá trên nhóm quan sát đủ thời gian. Nếu bằng chứng bác bỏ trở ngại đó, nhóm quay lại khám phá, không tiếp tục xây chỉ để giữ kế hoạch. Nếu gặp NT4 hoặc NT5, xử lý chất lượng hoặc độ đầy đủ dữ liệu trước khi kết luận; mốc mong muốn 55% không cho phép bỏ qua hai ngoại lệ này.

## 8. Quyền quyết định và giao tiếp giúp mô hình vận hành được

Một sơ đồ tổ chức không thể thay thế những thỏa thuận hàng ngày. Mỗi nhóm nên có bản mô tả ngắn, dễ tìm, chứa:

- Sứ mệnh và người dùng phục vụ.
- Phạm vi sở hữu, phần không sở hữu và những giao điểm quan trọng.
- Kết quả đang theo đuổi, cách đo và các giới hạn không được đánh đổi.
- Quyền tự quyết; loại quyết định phải tham vấn hoặc cần phê duyệt.
- Năng lực trong nhóm và năng lực được hỗ trợ từ bên ngoài.
- Trách nhiệm sau phát hành, đầu mối sự cố và nhịp xem xét lại.

Một phân chia quyền minh họa có thể như sau. Đây không phải quy định chung cho mọi công ty:

| Quyết định | Cách phân công có thể áp dụng |
|---|---|
| Chọn phân khúc và định vị sản phẩm | Lãnh đạo sản phẩm cùng các bên liên quan quyết định; nhóm cung cấp bằng chứng từ thị trường |
| Chọn vấn đề ưu tiên trong nhiệm vụ được giao | PM tổng hợp bằng chứng và dẫn dắt lựa chọn cùng thiết kế, kỹ thuật và chuyên môn liên quan |
| Thiết kế giải pháp và phương án kỹ thuật | Các chuyên môn cùng quyết định trong phần trách nhiệm của mình, có đánh giá tác động lên mục tiêu |
| Thay đổi quy tắc của một miền dùng chung | Nhóm sở hữu miền điều phối quyết định với các nhóm bị ảnh hưởng |
| Xung đột nguồn lực giữa các nhóm | Người có quyền điều phối danh mục sản phẩm quyết định sau khi so sánh giá trị, rủi ro và chi phí cơ hội |
| Phát hành thay đổi rủi ro cao | Theo cơ chế kiểm soát đã thống nhất; không suy ra quyền phát hành chỉ từ quyền sở hữu backlog |

Nên ghi lại những quyết định quan trọng cùng lý do và điều kiện xem xét lại. Khi có nhân sự mới hoặc số liệu thay đổi, nhóm không phải tranh luận lại từ đầu mà không biết bối cảnh.

Đối với các phụ thuộc, phân biệt ba kiểu làm việc:

1. **Cộng tác trong thời gian giới hạn:** hai nhóm cùng khám phá một vấn đề mới và chốt cách phân chia sau đó.
2. **Dùng một năng lực như dịch vụ:** bên cung cấp có giao tiếp, tài liệu và mức dịch vụ rõ; bên sử dụng không cần họp cho mọi lần dùng.
3. **Hỗ trợ nâng năng lực:** chuyên gia giúp nhóm học cách tự làm, thay vì trở thành cổng phê duyệt thường trực.

Không phải mọi phụ thuộc đều xấu. Mục tiêu là giữ những phụ thuộc cần thiết có thể dự đoán và hạn chế hàng chờ không tạo giá trị.

## 9. Liên kết ranh giới nhóm với ưu tiên, lộ trình và ra mắt

### 9.1. Ưu tiên không thể chỉ tối ưu backlog của từng nhóm

Một nhóm hành trình có thể ưu tiên cải thiện chuyển đổi; nhóm miền có thể ưu tiên độ đúng đắn; nhóm nền tảng có thể ưu tiên khả năng tự phục vụ. Nếu không có mục tiêu chung, các lựa chọn đều hợp lý ở cấp nhóm nhưng xung đột ở cấp sản phẩm.

PM cần làm rõ:

- Giá trị kỳ vọng đối với người dùng và kinh doanh.
- Bằng chứng hiện có và điều chưa chắc chắn.
- Rủi ro nếu làm và nếu trì hoãn.
- Chi phí cơ hội, năng lực cần dùng và phụ thuộc liên nhóm.
- Sự phù hợp với định vị, thay vì chỉ so sánh số lượng người yêu cầu.

Phải dành năng lực cho độ tin cậy, bảo trì và nghĩa vụ bắt buộc. Những việc này có thể cần làm ngay cả khi không tạo ra mức tăng tức thì cho chỉ số của nhóm. Không nên buộc mọi công việc vào một giả thuyết tăng trưởng thiếu thuyết phục.

### 9.2. Lộ trình thể hiện cả kết quả và điều kiện thực hiện

Một lộ trình chỉ ghi “quý tới tăng kích hoạt” chưa đủ để các nhóm phối hợp. Lộ trình cần chỉ ra vấn đề ưu tiên, giả thuyết lớn, điểm học hỏi hoặc bàn giao, các phụ thuộc và mức chắc chắn của cam kết.

Ví dụ, nhóm Bắt đầu sử dụng có thể thử hướng dẫn nhập dữ liệu trước khi yêu cầu thay đổi sâu miền Danh mục. Nếu dữ liệu thử nghiệm cho thấy cách hướng dẫn đã giải quyết phần lớn trở ngại, tổ chức tránh được một khoản đầu tư lớn chưa cần thiết.

Với phụ thuộc chưa được nhóm khác nhận vào kế hoạch, phải ghi là rủi ro hoặc điều kiện, không trình bày như ngày hoàn thành đã chắc chắn. Một kế hoạch có thể thực hiện cần có xác nhận về năng lực, không chỉ đồng thuận trong buổi họp.

### 9.3. Ra mắt là trách nhiệm liên tục, không phải bàn giao kết thúc

Dù tổ chức theo trục nào, trước khi ra mắt cần biết:

- Ai quyết định phạm vi người dùng đầu tiên và điều kiện mở rộng?
- Nhóm nào theo dõi chỉ số sản phẩm và chất lượng?
- Hỗ trợ khách hàng cần biết điều gì, liên hệ ai khi phát sinh vấn đề?
- Nếu kết quả xấu hoặc có sự cố, ai quyết định tạm dừng hoặc quay lại phương án trước?
- Sau ra mắt, ai tổng hợp bài học và đưa chúng vào lần ưu tiên tiếp theo?

Không nên để nhóm xây dựng giải pháp giải tán ngay khi phát hành, trong khi kết quả còn chưa quan sát được và không có người tiếp tục chịu trách nhiệm.

## 10. Chuyển đổi cơ cấu theo từng bước, không chỉ đổi tên nhóm

Tái tổ chức có chi phí: mất ngữ cảnh, thay đổi quan hệ làm việc, gián đoạn vận hành và bất định về trách nhiệm. Trước khi thay đổi sơ đồ, cần kiểm tra xem vấn đề thực sự có phải nằm ở ranh giới nhóm hay không. Thiếu chiến lược rõ ràng, chất lượng kỹ thuật kém hoặc dữ liệu không đáng tin cũng có thể làm nhóm chậm, dù tổ chức theo trục nào.

Một trình tự thực tế:

1. **Quan sát luồng công việc hiện tại.** Theo một số cải tiến từ lúc xuất hiện vấn đề đến lúc có kết quả, ghi thời gian làm và thời gian chờ, nơi phải bàn giao, quyết định bị tắc và sự cố không rõ chủ sở hữu.
2. **Chọn một vấn đề tổ chức cụ thể.** Ví dụ, thử nghiệm ở hành trình bắt đầu sử dụng liên tục bị chặn bởi cách chia giao diện và máy chủ. Tránh tuyên bố chung rằng mọi nhóm cần đổi mô hình.
3. **Đề xuất ranh giới và bản giao nhiệm vụ.** Làm rõ phạm vi, nguồn lực, quyết định và các phụ thuộc sẽ giữ lại.
4. **Chuyển giao trách nhiệm có chủ đích.** Bao gồm hiểu biết người dùng, dữ liệu, tài liệu nghiệp vụ, cảnh báo vận hành, công việc dang dở và người trực xử lý sự cố.
5. **Vận hành thử trong thời gian đủ quan sát.** Chọn mốc phù hợp với chu kỳ sản phẩm; không coi một số tuần cố định là chuẩn cho mọi tổ chức.
6. **Đánh giá và chỉnh ranh giới.** Xem khả năng giao giá trị, chất lượng và mức độ rõ trách nhiệm; không chỉ đếm cuộc họp giảm được.

Có thể lập giả thuyết tổ chức: “Nếu nhóm có đủ thiết kế và kỹ thuật để tự cải tiến luồng nhập dữ liệu, thời gian chờ liên nhóm sẽ giảm mà chất lượng không giảm.” Sau đó kiểm tra cả hai vế. Đây là cách học có cấu trúc, không phải lời bảo đảm rằng thay đổi cơ cấu sẽ tự động làm tăng doanh thu.

Giữ nhóm đủ ổn định để tích lũy hiểu biết. Đổi mục tiêu không nhất thiết phải đổi người hoặc xóa toàn bộ ranh giới sở hữu. Khi thực sự kết thúc một nhiệm vụ, cần xác định nơi tiếp nhận sản phẩm và trách nhiệm vận hành trước khi giải thể nhóm.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chia theo màn hình rồi gọi là hành trình; mỗi nhóm chỉ đo hoàn tất bước của mình | Nhầm thành phần giao diện với công việc người dùng; các bước tốt lên nhưng người dùng vẫn không hoàn tất công việc | Vẽ điểm bắt đầu, kết thúc và chuyển tiếp; đổi từ “sở hữu màn đăng ký” sang “giúp cửa hàng đạt giao dịch thực đầu tiên và xem báo cáo”, trong phạm vi đủ năng lực |
| Giao kết quả nhưng không giao quyền; mọi thay đổi phải xếp hàng ở nơi khác | Chỉ giao chỉ số mà không giao năng lực thực thi; nhóm chịu trách nhiệm cho việc không thể tác động | Xác nhận quyền, thiết kế, kỹ thuật và cam kết phụ thuộc; nếu chưa cấp được thì thu hẹp nhiệm vụ hoặc gọi đúng là chương trình điều phối |
| Nhóm miền chỉ nhận yêu cầu, không gặp người dùng hoặc xem tác động của quy tắc | Đồng nhất sở hữu miền với xây API; lộ trình xa rời trở ngại thật và có thể ưu tiên sai | Với mỗi yêu cầu, ghi người dùng, vấn đề, bằng chứng và kết quả mong muốn; ví dụ đổi “thêm sửa đơn” thành kiểm chứng việc hủy/tạo lại do sai địa chỉ trước khi chọn giải pháp |
| Hai nhóm cùng tự định nghĩa một trạng thái hoặc cùng nghĩ nhóm kia xử lý sự cố | Thiếu đầu mối quyết định và giao tiếp miền; thử nghiệm xung đột, số liệu lệch và sự cố không được tiếp nhận | Chọn một nhóm sở hữu quy tắc, ghi người điều phối sự cố và cách tham vấn; nhóm khác đề xuất thay đổi nhưng không tự tạo định nghĩa cạnh tranh |
| Chưa đủ thời gian học đã đổi nhiệm vụ hoặc phân tán nhân sự | Nhầm thay ưu tiên với thay ranh giới sở hữu; mất ngữ cảnh và không ai theo dõi kết quả sau ra mắt | Ghi lý do thay mục tiêu, mốc xem xét và nơi tiếp nhận trách nhiệm; giữ nhóm ổn định khi chỉ thay giả thuyết, trừ khi có lý do chiến lược hoặc sự cố rõ ràng |
| Tỷ lệ kích hoạt tăng vì tự đánh dấu hoàn tất hoặc bỏ tài khoản khó khỏi mẫu số | Dùng chỉ số như đích cần làm đẹp; báo cáo tốt hơn nhưng công việc thật và niềm tin không cải thiện | Khóa định nghĩa giao dịch thực, nhóm đủ điều kiện và cửa sổ quan sát; công khai mọi thay đổi đo lường, đọc cùng lỗi dữ liệu và nhu cầu hỗ trợ |
| Đổi tên nhóm nhưng hàng chờ và điểm nghẽn vẫn còn | Coi tái tổ chức là giải pháp duy nhất; chi phí chuyển giao tăng mà không sửa được nguyên nhân về chiến lược, kỹ thuật hoặc dữ liệu | Theo một cải tiến từ phát hiện vấn đề đến kết quả, tách thời gian làm/chờ và quyết định bị tắc; sửa nguyên nhân quan sát được rồi mới thử ranh giới mới có điều kiện đánh giá |

## Bài thực hành

Các bài dưới đây là bốn tình huống giả định độc lập; không cộng số liệu giữa các bài hoặc với sản phẩm mẫu.

### Bài 1. Chọn trục chính từ dấu hiệu

**Đầu vào:** Ba sản phẩm đang gặp ba vấn đề khác nhau:

- A: Người mua đăng ký đổi trả thành công nhưng không biết làm gì tiếp theo ở ứng dụng và điểm nhận hàng; chưa có nhóm chịu trách nhiệm đến khi được xác nhận hoàn tất.
- B: Web, ứng dụng và tổng đài áp dụng ba cách tính điều kiện khuyến mãi khác nhau cho cùng một đơn hàng.
- C: Cơ hội chiến lược là giúp khách hàng mới tạo báo cáo hữu ích đầu tiên; nhóm chưa biết nên thay hướng dẫn, mẫu báo cáo hay cách kết nối dữ liệu.

**Đầu ra:** Lập bảng ba dòng, chọn trục chính đáng xem xét cho A/B/C, giải thích bằng dấu hiệu và nêu một điều kiện cần kiểm tra trước khi tổ chức theo trục đó. Không cần vẽ sơ đồ phòng ban hoặc giả định phải lập thêm nhóm.

### Bài 2. Đo kết quả khi cửa sổ quan sát chưa đủ

**Đầu vào:** Một đợt có 220 tài khoản, gồm ba tập không giao nhau: 20 tài khoản nội bộ, 40 cửa hàng mục tiêu chưa đủ bảy ngày theo dõi và 160 cửa hàng mục tiêu đã đủ bảy ngày. Trong 160 cửa hàng, có 60 cửa hàng giao dịch thực thành công và xem báo cáo tương ứng trong bảy ngày; 8 cửa hàng khác chỉ chạy dữ liệu mẫu. Trong nhóm 40 cửa hàng mới, có 10 cửa hàng đã đạt giá trị thật. Định nghĩa kết quả vẫn là giao dịch thực và xem báo cáo trong bảy ngày; báo cáo yêu cầu dùng nhóm đã đủ cửa sổ quan sát.

**Đầu ra:** Viết tử số, mẫu số, tỷ lệ và lý do xử lý từng nhóm. Nêu hai chỉ số bảo vệ phù hợp và giải thích vì sao một tỷ lệ tốt hơn chưa đủ để chứng minh cơ cấu nhóm mới có tác động.

### Bài 3. Xử lý ngoại lệ ở giao điểm hoàn trả

**Đầu vào:** Nhóm Hành trình hoàn trả sở hữu luồng yêu cầu và thông báo; miền Đơn hàng sở hữu điều kiện được trả; miền Thanh toán sở hữu trạng thái hoàn tiền. Có trường hợp thanh toán xác nhận hoàn tiền chậm và gửi lặp thông báo kết quả. Luồng hiện tại báo “Đã hoàn tiền” ngay khi yêu cầu được tiếp nhận. Chưa có thỏa thuận ai xử lý khi màn hình và trạng thái miền khác nhau.

**Đầu ra:** Viết bốn quy tắc Given–When–Then bao phủ yêu cầu hợp lệ, không đủ điều kiện trả, kết quả đến chậm và kết quả bị gửi lặp. Gán đầu mối điều phối sự cố, chỉ rõ quyết định nào nhóm hành trình tự làm được và quyết định nào phải do miền sở hữu điều phối. Thêm một điều kiện tạm dừng phần thay đổi mới để bảo vệ người dùng.

### Bài 4. Thiết kế lại nhiệm vụ nhóm đặt lịch

**Đầu vào:**

Một sản phẩm đặt lịch dịch vụ có ba nhóm: Giao diện, Máy chủ và Kiểm thử. Người dùng thường dừng ở bước chọn thời gian. Thông tin khảo sát gợi ý rằng có người không hiểu thời gian trống, có người thấy các kênh hiển thị khác nhau. Chưa có bằng chứng đủ để biết nguyên nhân nào phổ biến hơn.

Nhóm quản lý đề xuất lập nhóm “Tăng đặt lịch” với mục tiêu tăng số lịch được tạo. Tuy nhiên, nhóm này chưa được quyền thay đổi cách tính thời gian trống, không có kỹ sư chuyên trách và không chịu trách nhiệm theo dõi lịch bị hủy.

**Đầu ra:** Soạn bản giao nhiệm vụ ngắn và kế hoạch thu thập bằng chứng, trả lời đủ năm ý sau:

1. Vấn đề của đề xuất hiện tại nằm ở đâu, ngoài việc đặt tên nhóm?
2. Phần nào phù hợp với ranh giới hành trình, phần nào cần trách nhiệm miền nghiệp vụ?
3. Cần bổ sung điều gì để kết quả được giao tương xứng với quyền thực thi?
4. Nên dùng kết quả chính và chỉ số bảo vệ nào để tránh tăng số lịch không có giá trị?
5. Trước khi chốt giải pháp hoặc đổi cơ cấu, cần thu thập thêm bằng chứng gì?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự giải</summary>

**Bài 1.**

| Tình huống | Trục chính và lý do | Điều kiện cần kiểm tra |
|---|---|---|
| A | Hành trình, vì công việc đổi trả bị đứt ở điểm chuyển giữa kênh và bộ phận | Nhóm có quyền tác động cả thông tin trên ứng dụng lẫn phối hợp điểm nhận, với đầu mối chịu trách nhiệm đến trạng thái kết thúc hay không |
| B | Miền nghiệp vụ, vì cần một định nghĩa nhất quán cho điều kiện khuyến mãi dùng chung | Có xác định được nhóm sở hữu quy tắc và cách các kênh sử dụng/chuyển đổi quy tắc đó hay không |
| C | Nhiệm vụ hướng kết quả, vì cần kiểm chứng nhiều giải pháp để tạo giá trị đầu tiên | Nhóm có phạm vi can thiệp, năng lực thử nghiệm, định nghĩa báo cáo hữu ích và dữ liệu để học hay không |

Không nhất thiết lập ba nhóm mới: có thể giao lại phạm vi cho nhóm hiện có. Trục chính giúp làm rõ trách nhiệm, không thay thế việc kiểm tra nguồn lực và phụ thuộc.

**Bài 2.** Tử số là **60**, mẫu số là **160**, tỷ lệ là **60 / 160 × 100% = 37,5%**. Hai mươi tài khoản nội bộ không thuộc đối tượng; cả nhóm 40 cửa hàng chưa đủ bảy ngày bị loại khỏi báo cáo nhóm trưởng thành, kể cả 10 cửa hàng đã đạt sớm, để không chọn riêng các trường hợp thành công. Tám cửa hàng dùng dữ liệu mẫu vẫn nằm trong mẫu số 160 vì đủ điều kiện quan sát, nhưng không được cộng vào tử số vì chưa đạt định nghĩa giá trị thật.

Có thể dùng tỷ lệ nhập dữ liệu lỗi và số yêu cầu hỗ trợ trên mỗi cửa hàng làm chỉ số bảo vệ: tăng kết quả bằng cách làm sai dữ liệu hoặc chuyển công việc cho nhân viên hỗ trợ không phải cải thiện bền vững. So sánh trước/sau còn chịu ảnh hưởng nguồn khách hàng, mùa vụ, hỗ trợ và đo lường; cần kiểm tra tính tương đương, bằng chứng về thay đổi sản phẩm và dấu hiệu vận hành, thay vì quy toàn bộ chênh lệch cho cơ cấu.

**Bài 3.** Một bộ quy tắc có thể dùng:

| Given | When | Then |
|---|---|---|
| Đơn hàng đủ điều kiện theo miền Đơn hàng | Người dùng gửi yêu cầu trả hợp lệ | Luồng ghi nhận trạng thái tiếp nhận và hướng dẫn bước tiếp theo, chưa tuyên bố đã hoàn tiền |
| Đơn hàng không đủ điều kiện trả | Người dùng gửi yêu cầu | Hiển thị lý do theo quy tắc miền và kênh hỗ trợ; nhóm hành trình không tự bỏ điều kiện để tăng tỷ lệ hoàn tất |
| Yêu cầu đã tiếp nhận nhưng miền Thanh toán chưa xác nhận hoàn tiền | Kết quả đến chậm | Giữ trạng thái đang xử lý, cho biết cách tra cứu/hỗ trợ; không suy ra thành công chỉ vì quá một khoảng chờ |
| Miền Thanh toán đã xác nhận một kết quả cho cùng yêu cầu | Thông báo kết quả đó đến lần nữa | Không tạo lần hoàn tiền hoặc thông báo thành công trùng; giữ một trạng thái nhất quán và lưu dấu đối chiếu theo thỏa thuận của miền |

Nhóm Hành trình hoàn trả có thể sửa lời hướng dẫn và cách hiển thị trong giao tiếp đã thống nhất. Điều kiện trả do miền Đơn hàng điều phối; định nghĩa và xử lý trạng thái hoàn tiền do miền Thanh toán điều phối. Có thể giao kỹ thuật nhóm hành trình làm đầu mối tiếp nhận và điều phối sự cố trải nghiệm, cùng đầu mối hai miền xác minh nguồn sai; điều này không chuyển quyền sở hữu quy tắc sang nhóm hành trình. Tạm dừng phần thay đổi mới khi phát hiện hoàn tiền trùng hoặc hiển thị thành công trái trạng thái đã xác minh, rồi kiểm tra dữ liệu ảnh hưởng trước khi mở lại. Cách này giữ người dùng khỏi bị thông báo sai và giữ rõ nơi sửa lỗi gốc.

**Bài 4.**

1. Nhóm đang có trách nhiệm danh nghĩa nhưng thiếu năng lực thực thi và quyền tác động vào một nguyên nhân quan trọng. Chỉ đo số lịch được tạo còn có nguy cơ bỏ qua chất lượng lịch.
2. Hành trình có thể là từ lúc người dùng tìm thời gian phù hợp đến khi đặt lịch được xác nhận. Miền Lịch trống cần chịu trách nhiệm về quy tắc khả dụng và tính nhất quán của nguồn dữ liệu. Hai ranh giới cần thỏa thuận rõ, không cùng tự định nghĩa quy tắc.
3. Cần bảo đảm năng lực thiết kế và kỹ thuật, quyền thay đổi trong phạm vi, cam kết phối hợp với miền Lịch trống và trách nhiệm sau phát hành. Nếu chưa cấp được, phải thu hẹp nhiệm vụ hoặc ghi rõ đây là chương trình điều phối, không phải nhóm tự chủ.
4. Có thể xem tỷ lệ hoàn tất đặt lịch hợp lệ của người dùng đủ điều kiện là kết quả chính, với định nghĩa rõ về phiên hoặc người dùng và khoảng quan sát. Theo dõi lịch bị hủy do sai khả dụng, đặt trùng, khiếu nại và tỷ lệ thực sự sử dụng dịch vụ làm chỉ số bảo vệ hoặc kết quả phía sau. Không khẳng định nhóm kiểm soát hoàn toàn mọi nguyên nhân hủy lịch.
5. Quan sát người dùng chọn thời gian, đối chiếu dữ liệu giữa kênh, kiểm tra cách ghi nhận sự kiện và phân tích theo phân khúc. Đồng thời xem thời gian chờ liên nhóm để phân biệt vấn đề trải nghiệm, quy tắc, chất lượng dữ liệu và vấn đề tổ chức.

Một bản giao nhiệm vụ đạt yêu cầu cần gom các ý đó thành phạm vi từ tìm thời gian đến xác nhận lịch hợp lệ, kết quả chính kèm định nghĩa đo, quyền và năng lực đã xác nhận, giao tiếp với miền Lịch trống, chỉ số bảo vệ và đầu mối sau ra mắt. Nếu năng lực chưa được cấp, phương án đúng có thể là chương trình điều phối có cam kết của các nhóm hiện tại; không được giả định nhóm tự chủ chỉ vì có tên mới.

</details>

## Câu hỏi tự kiểm tra

1. Ranh giới sở hữu tương đối ổn định khác gì với mục tiêu của một quý?
2. Vì sao một miền nghiệp vụ không nhất thiết tương ứng với một màn hình, cơ sở dữ liệu hoặc dịch vụ phần mềm?
3. PM có mặc định là cấp trên quyết định mọi phương án thiết kế và kỹ thuật của nhóm không? Vai trò phù hợp là gì?
4. Khi nào một phụ thuộc liên nhóm có thể chấp nhận được, thay vì luôn phải xóa bỏ?
5. Tại sao tỷ lệ đạt giá trị đầu tiên tăng sau tái tổ chức chưa chứng minh cơ cấu mới là nguyên nhân?
6. Nếu sản phẩm hẹp chỉ có một nhóm nhỏ, tách ngay thành ba nhóm theo ba trục có rủi ro gì?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Ranh giới sở hữu nói nhóm chịu trách nhiệm lâu dài với trải nghiệm hoặc năng lực nào; mục tiêu quý nói điều cần cải thiện trong giai đoạn đó.** Một nhóm Đơn hàng có thể đổi ưu tiên từ giảm lỗi sang giảm thời gian xử lý mà vẫn giữ trách nhiệm với quy tắc và vận hành của miền, nhờ vậy không mất ngữ cảnh mỗi quý.
2. **Miền được xác định bằng ý nghĩa và quy tắc nghiệp vụ.** Một màn hình dùng nhiều miền, còn một miền phục vụ nhiều kênh và có thể nằm trong nhiều thành phần kỹ thuật; lấy cấu trúc triển khai làm ranh giới duy nhất dễ chia cắt một quyết định nghiệp vụ.
3. **Không.** PM dẫn dắt việc làm rõ vấn đề, giá trị, bằng chứng và ưu tiên cùng các đối tác; thiết kế và kỹ thuật chịu trách nhiệm chuyên môn tương ứng. Quyền quyết định phải được thỏa thuận để tránh PM trở thành cổng duyệt mọi việc hoặc nhóm thiếu người chịu trách nhiệm chuyên môn.
4. **Khi phụ thuộc cần thiết có thể dự đoán, có giao tiếp và chủ sở hữu rõ, không buộc các bên phối hợp sâu cho mọi thay đổi thông thường.** Ví dụ dùng dịch vụ miền với ý nghĩa đầu vào/đầu ra, xử lý lỗi và cơ chế thay đổi rõ giúp tránh nhân bản quy tắc mà vẫn giữ tốc độ của nhóm sử dụng.
5. **Vì còn những yếu tố thay đổi đồng thời.** Nguồn khách hàng, mùa vụ, hỗ trợ hoặc định nghĩa đo có thể làm tỷ lệ tăng; cần bằng chứng về can thiệp và theo dõi vận hành, không dùng một so sánh trước/sau để khẳng định nhân quả cho toàn bộ cơ cấu.
6. **Có thể chia nhỏ năng lực, tạo thêm bàn giao và làm mơ hồ quyền sở hữu.** Một nhóm liên chức năng có thể vừa sở hữu hành trình, vừa duy trì quy tắc miền và nhận nhiệm vụ kết quả; chỉ tách khi công việc và phụ thuộc cho thấy lợi ích đủ bù chi phí phối hợp.

</details>

## Checklist nghiệm thu

- [ ] Bản giao nhiệm vụ nêu phân khúc và công việc thật của người dùng, không chỉ tên nhóm hoặc danh sách tính năng.
- [ ] Điểm bắt đầu, kết thúc, kênh liên quan và phần ngoài phạm vi được ghi để phát hiện vùng trống giữa các nhóm.
- [ ] Kết quả chính có định nghĩa, tử số/mẫu số nếu dùng tỷ lệ, quy tắc đủ điều kiện và cửa sổ quan sát nhất quán.
- [ ] Có chỉ số bảo vệ cho chất lượng và chi phí phục vụ; không đổi định nghĩa thành công để làm đẹp số liệu.
- [ ] Năng lực thiết kế, kỹ thuật, dữ liệu cần thiết đã có người hoặc cam kết cụ thể, không chỉ ghi “sẽ phối hợp”.
- [ ] Quyền tự quyết, quyết định cần tham vấn và cấp xử lý xung đột ưu tiên được ghi riêng, khớp phạm vi trách nhiệm.
- [ ] Mỗi quy tắc nghiệp vụ dùng chung có một đầu mối sở hữu; các nhóm liên quan thống nhất ý nghĩa dữ liệu và cách đổi giao tiếp.
- [ ] Phụ thuộc quan trọng có bên tiếp nhận và cách vận hành; phụ thuộc chưa cam kết được thể hiện là điều kiện/rủi ro trên lộ trình.
- [ ] Trường hợp dữ liệu chậm, trạng thái mâu thuẫn hoặc sự cố có người điều phối, cách bảo vệ người dùng và điều kiện tạm dừng/mở lại.
- [ ] Có mốc đánh giá kết quả lẫn thời gian chờ, người tiếp tục theo dõi sau ra mắt và nơi tiếp nhận trách nhiệm nếu nhiệm vụ kết thúc.

## Kết luận

Tổ chức theo hành trình giúp giữ công việc của người dùng liền mạch. Tổ chức theo miền giúp duy trì năng lực và quy tắc nghiệp vụ nhất quán. Tổ chức theo kết quả giúp nhóm tập trung vào thay đổi có giá trị thay vì chỉ giao tính năng.

Vai trò của Product Manager không phải chọn một nhãn tổ chức thời thượng, mà là cùng các đối tác thiết kế **phạm vi, kết quả, quyền quyết định và cơ chế phối hợp phù hợp**. Mô hình tốt giúp nhóm hiểu đúng vấn đề, kiểm chứng giả thuyết nhanh hơn, ưu tiên theo giá trị và tiếp tục chịu trách nhiệm sau khi sản phẩm đến tay người dùng.

## Tài liệu tham khảo

1. [Team Topologies — Key concepts and practices](https://teamtopologies.com/key-concepts/). Tra cứu nhóm gắn với luồng giá trị, vai trò nhóm nền tảng và các kiểu tương tác; dùng để xem xét ranh giới cùng phụ thuộc, không chỉ đặt tên nhóm.
2. [Silicon Valley Product Group — Empowered Product Teams](https://www.svpg.com/empowered-product-teams/). Tra cứu sự khác biệt giữa giao vấn đề và giao sẵn giải pháp, quyền tìm phương án cùng bối cảnh chiến lược cần có để chịu trách nhiệm về kết quả.
3. [Ken Schwaber và Jeff Sutherland — The Scrum Guide, bản tháng 11/2020](https://scrumguides.org/scrum-guide.html). Tra cứu các mục Scrum Team và Product Goal để đối chiếu tính liên chức năng, tự quản và mục tiêu chung; không suy ra rằng PM trong mọi tổ chức đồng nhất với Product Owner.

Đây là các nguồn gốc về những khung và thực hành tổ chức liên quan. Ba trục phân tích và phương án kết hợp trong bài là cách tổng hợp để lựa chọn theo bối cảnh, không phải một cơ cấu bắt buộc do cả ba nguồn cùng quy định.
