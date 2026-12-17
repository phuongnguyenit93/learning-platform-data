# Kiểm tra ảnh mờ, thiếu trang, sai kiện và dùng lại ảnh cũ

> **Trọng tâm bài học:** Đánh giá ảnh và chứng từ theo khả năng chứng minh đúng kiện, đúng lần giao và đúng phạm vi bàn giao, không theo số tệp đã tải lên. **Nguyên tắc cốt lõi:** Chỉ chấp nhận phần nội dung đủ rõ, đủ thành phần và đã xử lý mâu thuẫn; giữ riêng kết quả giao nhận, chất lượng bằng chứng và đối soát COD để không đóng nhầm hồ sơ.

## Mục tiêu học tập

- Phân biệt ảnh mờ, thiếu trang, sai kiện và nghi dùng lại ảnh cũ để chọn đúng yêu cầu bổ sung hoặc xác minh.
- Xác định tập kiện, lần giao và nội dung bắt buộc mà từng bằng chứng thực sự bao phủ.
- Thiết kế quy tắc xử lý gửi lại khi mất kết nối, quét trùng và dữ liệu đến sai thứ tự mà không tăng số kiện, số trang hoặc khoản thu.
- Lập quyết định chấp nhận có phạm vi cho giao một phần, đồng thời tách phần COD chưa đủ cơ sở xác minh.
- Viết tiêu chí nghiệm thu kiểm chứng được việc giữ tệp gốc, lịch sử quyết định và giới hạn truy cập bằng chứng.

## 1. Đúng đối tượng trước khi đánh giá chất lượng ảnh

Một ảnh đã tải lên không đồng nghĩa với một lần giao đã được chứng minh. Ảnh có thể rõ nhưng chụp nhầm kiện; đủ số tệp nhưng thiếu mặt có chữ ký; đúng kiện nhưng thuộc lần giao trước. Ngược lại, hai tệp giống nhau có thể chỉ là cùng một ảnh được gửi lại khi thiết bị mất kết nối, không phải hai lần giao khác nhau.

Trong nghiệp vụ logistics, kiểm tra bằng chứng giao nhận phải trả lời được ba câu hỏi riêng:

- **Đã bàn giao gì, cho lần giao nào?** Xác định đúng kiện, số lượng và phạm vi người nhận đã xác nhận.
- **Bằng chứng có đủ để kiểm tra hay không?** Nội dung cần thiết phải đọc được, đủ trang hoặc đủ mặt theo loại chứng từ.
- **Có đủ cơ sở sử dụng bằng chứng cho quyết định đang xét không?** Đóng lần giao, ghi nhận giao một phần, giải quyết khiếu nại và đối soát COD có thể cần những thành phần khác nhau.

Bài học này tập trung vào hàng hóa thông thường và bằng chứng được thu thập đúng thẩm quyền. Các mã, số tiền và tình huống dưới đây là dữ liệu minh họa, không phải quy định chung của mọi doanh nghiệp. Không tạo lại chữ ký, điền hộ nội dung xác nhận, sửa ảnh để che lỗi hoặc dùng ảnh của lần giao khác để làm cho hồ sơ trông đầy đủ.

### 1.1. Phân biệt bốn đối tượng dễ bị gộp

| Đối tượng | Ý nghĩa trong kiểm tra bằng chứng | Sai sót khi gộp đối tượng |
|---|---|---|
| Đơn hàng | Nhu cầu mua hoặc nhận hàng của khách; có thể được thực hiện qua nhiều vận đơn | Có một ảnh giao nhận rồi đánh dấu toàn bộ đơn đã giao |
| Vận đơn | Hồ sơ vận chuyển theo phạm vi vận đơn đó; có thể quản lý nhiều kiện theo thiết kế dịch vụ | Ảnh có mã vận đơn được coi là xác nhận tất cả kiện bên trong |
| Kiện hàng | Đơn vị vật lý được quét và bàn giao, có mã nhận diện riêng khi quy trình yêu cầu | Ảnh kiện A được gắn cho kiện B vì cùng người nhận |
| Lần giao | Một lần thực hiện giao cụ thể, có thời gian, kết quả và tập kiện thực tế | Dùng ảnh lần giao không thành công trước đó để xác nhận lần giao sau |

Không giả định quan hệ giữa đơn hàng và vận đơn luôn là một-một. Quy tắc phải dựa trên cấu trúc thực tế của dịch vụ. Khi kiện có nhiều nhãn cũ hoặc nhãn tham chiếu, cũng cần xác định nhãn vận chuyển đang có hiệu lực, thay vì lấy bất kỳ mã nào xuất hiện trong ảnh.

Một bằng chứng có thể bao phủ nhiều kiện nếu đó là chứng từ bàn giao chung hợp lệ. Điều kiện là đọc được danh sách hoặc tham chiếu xác định chính xác những kiện được xác nhận, đồng thời nội dung xác nhận áp dụng rõ cho danh sách đó. Không bắt buộc mỗi kiện phải có một ảnh riêng nếu dịch vụ chấp nhận bằng chứng chung; cũng không được suy ra bằng chứng chung chỉ từ việc các kiện đi cùng một chuyến.

### 1.2. Xác định hồ sơ mong đợi theo dịch vụ

Trước khi thiết kế kiểm tra, BA cần chốt với vận hành những thành phần bắt buộc cho từng loại giao nhận. Ví dụ một dịch vụ giả định yêu cầu:

| Thành phần | Nội dung cần nhìn thấy hoặc truy xuất được | Phạm vi xác nhận |
|---|---|---|
| Ảnh nhận diện kiện | Mã kiện hiện hành, đủ rõ để đối chiếu với nhật ký quét | Đúng kiện có mặt trong lần bàn giao |
| Chứng từ giao nhận | Các trang chứa danh sách kiện, kết quả, xác nhận và ngoại lệ bắt buộc | Người nhận xác nhận những kiện và số lượng nào |
| Bằng chứng COD, nếu có | Số tiền và tham chiếu khoản thu theo phương thức được cho phép | Khoản tiền nào đã được ghi nhận hoặc xác nhận |
| Ngữ cảnh sự kiện | Mã lần giao, nhân viên thực hiện, thời điểm ghi nhận, quan hệ với sự kiện quét | Hồ sơ thuộc đúng quá trình giao nhận |

Đây là một cấu hình minh họa, không phải yêu cầu phải chụp mọi loại ảnh ở mọi lần giao. Một ảnh thùng hàng không thay cho xác nhận nhận hàng. Một ảnh biên nhận tiền không tự chứng minh đã nhận đủ tất cả kiện. Ảnh chứng từ ghi số tiền dự kiến cũng không tự chứng minh tiền đã thực thu.

Với chứng từ nhiều trang, hồ sơ mong đợi nên mô tả **vai trò của trang**, không chỉ số lượng tệp: trang danh sách kiện, trang xác nhận, trang ngoại lệ nếu phát sinh. Hai tệp trùng trang đầu vẫn là thiếu trang xác nhận. Một ảnh chứa hai trang chỉ được chấp nhận nếu toàn bộ phần bắt buộc của cả hai trang đều đọc được và nhận diện được thứ tự.

## 2. Tiêu chuẩn kiểm tra theo khả năng sử dụng trong vận hành

### 2.1. Rõ để làm việc gì?

Không nên dùng tiêu chí duy nhất như “ảnh lớn hơn một dung lượng nhất định”. Ảnh dung lượng lớn vẫn có thể rung, phản sáng hoặc cắt mất mã kiện. Ngược lại, ảnh nhỏ hơn vẫn có thể đáp ứng đầy đủ yêu cầu đọc và đối chiếu.

Tiêu chuẩn nên gắn với nội dung cần kiểm chứng:

- **Nhận diện:** đọc được mã cần đối chiếu; không nhầm nhãn cũ với nhãn hiện hành.
- **Số lượng và phạm vi:** đọc được danh sách kiện, số lượng nhận, phần giao thiếu và ghi chú ngoại lệ cần thiết.
- **Xác nhận:** thấy đầy đủ phần xác nhận bắt buộc của phương thức giao đã chọn. Nếu cần chữ ký thì không bị cắt mất vùng ký; nếu dùng phương thức khác thì phải kiểm tra đúng bằng chứng tương ứng.
- **Tiền thu hộ:** đọc được số tiền, đơn vị tiền và tham chiếu khoản thu cần thiết. Không đoán chữ số bị mờ từ số tiền hệ thống đang mong đợi.
- **Tính toàn vẹn nội dung:** không mất dòng, mép hoặc mặt giấy làm thay đổi cách hiểu. Một tờ có dấu “1/2” cần được kiểm tra cùng trang còn lại theo hồ sơ yêu cầu.

Tự động nhận diện độ mờ hoặc trích xuất chữ chỉ là công cụ sàng lọc. Nội dung trích xuất không thay thế tệp gốc; kết quả có độ tin cậy thấp hoặc mâu thuẫn với dữ liệu giao nhận phải chuyển kiểm tra phù hợp. Không để hệ thống tự “hoàn thiện” con số, mã kiện hay chữ ký không nhìn thấy.

### 2.2. Phân loại kết quả để chọn đúng cách xử lý

| Nhóm vấn đề | Dấu hiệu nghiệp vụ | Xử lý ưu tiên | Không được suy diễn |
|---|---|---|---|
| Ảnh mờ hoặc bị che | Không đọc được trường bắt buộc, vùng ký bị lóa, mép giấy bị cắt | Yêu cầu chụp lại nếu còn điều kiện; nếu không, đưa vào xác minh | Không suy ra nội dung từ dữ liệu dự kiến |
| Thiếu trang hoặc thiếu mặt | Có trang “1/2” nhưng không có trang 2; hai tệp cùng một mặt; thiếu trang ngoại lệ | Bổ sung đúng phần còn thiếu của cùng chứng từ | Không coi đủ số tệp là đủ chứng từ |
| Sai kiện hoặc sai lần giao | Mã nhìn thấy không thuộc phạm vi giao; ảnh đúng kiện nhưng thuộc lần giao khác | Cách ly liên kết sai, kiểm tra nguồn và phạm vi bị ảnh hưởng | Không sửa mã trong ảnh để khớp hồ sơ |
| Nghi dùng lại ảnh cũ | Ảnh trùng hoặc gần trùng bằng chứng trước, ngữ cảnh không khớp | Loại trừ gửi lại kỹ thuật và dùng chung hợp lệ, rồi xác minh | Không coi một cờ nghi vấn là kết luận gian lận |

Một ảnh có thể có nhiều lỗi. Nếu ảnh vừa sai kiện vừa mờ, chỉ yêu cầu “chụp rõ hơn” là chưa đủ. Cần nêu cả phạm vi phải sửa: chụp đúng kiện thuộc lần giao đang xử lý và làm rõ phần cần đọc.

## 3. Cách xử lý từng loại lỗi

### 3.1. Ảnh mờ: kiểm tra trường bắt buộc, không kiểm tra cảm tính

Ví dụ ảnh phiếu giao nhìn được người nhận đã ký nhưng không đọc được dòng ghi nhận “nhận 2/3 kiện”. Ảnh đó chưa đủ để xác nhận giao đủ, dù chữ ký nhìn rõ. Nếu ảnh nhãn kiện bị mờ nhưng có một nguồn nhận diện khác được chính sách dịch vụ cho phép, người kiểm tra phải ghi rõ nguồn thay thế và phạm vi được chấp nhận; không tự bỏ yêu cầu nhận diện.

Quy trình nên phân biệt:

1. **Mờ không ảnh hưởng trường bắt buộc:** có thể chấp nhận nếu các nội dung cần cho quyết định vẫn rõ.
2. **Mờ làm mất nội dung bắt buộc:** yêu cầu bổ sung hoặc xác minh, nêu rõ dòng, trang hay vùng nào không đọc được.
3. **Tệp không mở được hoặc tải thiếu:** xử lý như lỗi nhận tệp, thử gửi lại chính tệp gốc; chưa kết luận chất lượng ảnh gốc.

Nếu nhân viên còn ở điểm giao, hệ thống nên cảnh báo sớm để chụp lại đúng tài liệu trong phạm vi được phép. Nếu đã rời điểm giao, không yêu cầu tái dựng cảnh bàn giao. Người phụ trách chọn một bước xác minh được doanh nghiệp cho phép, chẳng hạn kiểm tra chứng từ gốc hoặc đề nghị bổ sung xác nhận qua kênh đã được phê duyệt. Xác nhận bổ sung phải ghi đúng thời điểm và bản chất của nó, không giả làm ảnh chụp tại lần giao ban đầu.

### 3.2. Thiếu trang: kiểm tra đầy đủ về nội dung

Nguồn xác định số trang có thể là mẫu chứng từ, ký hiệu trên trang, danh sách tài liệu của giao dịch hoặc thông tin từ nguồn phát hành. Không được coi số ảnh do nhân viên chọn tải lên là số trang đúng.

Các trường hợp thường gặp:

- Có hai ảnh nhưng đều là trang 1; trang 2 có phần xác nhận vẫn thiếu.
- Có ảnh mặt trước, thiếu mặt sau chứa ghi chú giao thiếu.
- Có đủ trang đầu và cuối nhưng thiếu trang giữa liệt kê một số kiện.
- Có ảnh của các trang nhưng mép bị cắt làm mất số trang hoặc phần nối danh sách.
- Một trang trong hồ sơ là phiên bản khác, có tổng số kiện không khớp các trang còn lại.

Không phải mọi mặt giấy trống đều bắt buộc phải chụp. Cần chốt cách xử lý mặt trống hoặc trang không áp dụng trong quy tắc dịch vụ. Nếu chưa biết tổng số trang, hồ sơ nên được ghi nhận “chưa xác định đủ trang” để xác minh, không tự chọn “đủ” hoặc yêu cầu một số trang tùy ý.

Khi bổ sung, liên kết trang mới vào đúng chứng từ, đúng phiên bản và đúng lần giao. Không ghép trang ký của lần giao trước vào danh sách kiện hiện tại. Với chứng từ được lập lại hợp lệ, phải lưu quan hệ với bản cũ và lý do lập lại; người kiểm tra đánh giá cả bộ mới thay vì pha trộn các trang có nội dung khác nhau.

### 3.3. Sai kiện: kiểm tra liên kết trước khi kiểm tra chữ ký

Nhật ký quét mã cho biết mã nào đã được quét trong quá trình bàn giao; ảnh cho biết nội dung thực sự nhìn thấy. Hai nguồn này cần đối chiếu nhưng không nguồn nào tự thay thế nguồn còn lại.

Ví dụ nhật ký ghi quét `K-702-B`, trong khi ảnh nhìn rõ `K-702-C`. Cần xác minh đó là ảnh đính kèm nhầm, quét nhầm, dán nhãn nhầm hay một nhãn tham chiếu khác. Không tự sửa kết quả ảnh thành `K-702-B` vì nhật ký đã ghi mã đó. Cũng không tự đổi kiện giao thành `K-702-C` chỉ vì ảnh mang mã đó.

Cách xử lý an toàn:

- Đánh dấu ảnh chưa được chấp nhận cho liên kết đang xét.
- Xác định đơn hàng, vận đơn, kiện và lần giao bị ảnh hưởng.
- Giữ dấu vết liên kết ban đầu, người phát hiện và lý do nghi sai.
- Yêu cầu người có thẩm quyền sửa liên kết hoặc bổ sung bằng chứng đúng.
- Chỉ tính lại kết quả của các đối tượng thực sự được bằng chứng hợp lệ bao phủ.

Nếu nhân viên chọn nhầm tệp nhưng ảnh gốc thuộc đúng một lần giao khác mà họ được phép xử lý, việc sửa liên kết vẫn phải có dấu vết. Không chuyển ảnh giữa các hồ sơ mà không kiểm tra quyền truy cập, vì ảnh có thể chứa tên, địa chỉ hoặc thông tin của người nhận khác.

### 3.4. Dùng lại ảnh cũ: phát hiện nghi vấn không đồng nghĩa kết luận hành vi

Cần tách ít nhất bốn trường hợp:

| Trường hợp | Bản chất | Kết quả phù hợp |
|---|---|---|
| Gửi lại cùng một tệp cho cùng một bằng chứng sau mất mạng | Lặp truyền dữ liệu | Ghi nhận một bằng chứng, không tạo thêm một lần giao |
| Một chứng từ chung hợp lệ được tham chiếu cho nhiều kiện đã liệt kê | Dùng chung theo phạm vi xác nhận | Cho phép liên kết chung, không nhân bản thành nhiều xác nhận độc lập |
| Tệp xuất hiện ở lần giao khác nhưng chưa rõ lý do | Nghi vấn cần xác minh | Tạm giữ quyết định phụ thuộc vào tệp đó, chuyển người kiểm tra |
| Xác minh thấy ảnh thuộc sự kiện cũ và không chứng minh lần giao hiện tại | Bằng chứng không phù hợp với lần giao hiện tại | Không chấp nhận cho mục đích hiện tại; xử lý thiếu bằng chứng và hậu quả nghiệp vụ |

Dấu vân tay số của tệp có thể nhận biết các tệp giống hệt. So sánh hình ảnh có thể tìm các ảnh gần giống. Trong vận hành, đây là tín hiệu để tìm hồ sơ liên quan, không phải bằng chứng duy nhất để kết luận gian lận. Cùng loại thùng, nền kho hoặc mẫu phiếu in có thể tạo ra ảnh giống nhau; tệp đã bị thay đổi cũng có thể không còn giống hệt bản cũ. Không có cảnh báo trùng không chứng minh ảnh là mới.

Thời gian trong tệp ảnh, thời gian ghi trên thiết bị và vị trí nếu được phép thu thập chỉ là các dữ kiện hỗ trợ. Không dùng riêng một thuộc tính này để khẳng định ảnh chụp tại thời điểm bàn giao. Cần đối chiếu với thời điểm sự kiện, thứ tự quét, phiên giao của nhân viên và hồ sơ trước đó. Chỉ xem dữ liệu cần thiết trong phạm vi được phân quyền.

## 4. Mất kết nối, quét trùng và cập nhật sai thứ tự

### 4.1. Tách thời điểm xảy ra khỏi thời điểm nhận dữ liệu

Thiết bị có thể chụp ảnh và ghi nhận sự kiện khi chưa có mạng, rồi tải lên sau. Vì vậy cần phân biệt:

- Thời điểm sự kiện được ghi nhận tại thiết bị.
- Thời điểm chụp nếu ứng dụng có thể ghi nhận theo quy trình cho phép.
- Thời điểm máy chủ nhận tệp và nhận sự kiện.
- Thời điểm người kiểm tra ra quyết định.

Khoảng chậm tải lên không tự chứng minh ảnh cũ. Tuy nhiên, việc thiết bị khai báo một thời điểm sớm cũng chưa đủ để bỏ qua mâu thuẫn. Khi đồng hồ thiết bị hoặc trình tự sự kiện đáng ngờ, đưa hồ sơ vào xác minh thay vì tự sắp xếp theo trường thời gian thuận lợi nhất.

Ví dụ thiết bị ghi nhận giao lúc 10:12, tải trang 2 lúc 10:40 và tải trang 1 lúc 10:42. Thứ tự nhận tệp không làm trang 2 thành trang đầu, cũng không tạo một lần giao mới lúc 10:42. Các trang vẫn phải gắn vào cùng hồ sơ theo danh tính sự kiện và chứng từ.

### 4.2. Chống ghi nhận lặp mà không làm mất lịch sử

Quét cùng mã kiện hai lần trong cùng thao tác không phải nhận thêm một kiện. Gửi lại cùng tệp cho cùng bằng chứng không làm hồ sơ có thêm một trang hợp lệ. Hệ thống cần nhận diện được lần gửi lại kỹ thuật để không:

- Tăng số kiện đã giao.
- Tạo thêm khoản phải thu hoặc khoản thu COD.
- Đếm đủ trang bằng các ảnh trùng nhau.
- Tạo nhiều yêu cầu kiểm tra giống hệt nhau.

Tuy nhiên, một lần quét thực sự ở chặng sau vẫn là sự kiện mới, dù dùng cùng mã kiện. Khóa đối chiếu cần bao gồm ngữ cảnh như loại sự kiện và lần thực hiện, không chỉ mã kiện. Nhật ký gốc được giữ để giải thích điều gì đã đến trước, điều gì được gửi lại và điều gì bị loại khỏi phép tổng hợp.

### 4.3. Không để dữ liệu đến muộn xóa quyết định mới

Nếu một ảnh đã bị xác nhận sai kiện, việc thiết bị gửi lại ảnh đó sau không được tự đưa hồ sơ về “hợp lệ”. Nếu đã bổ sung trang rõ và được duyệt, tệp mờ cũ đến muộn không được trở thành bản đang sử dụng chỉ vì có thời điểm nhận mới hơn.

Cần thể hiện rõ:

- Bằng chứng nào là bản gốc, bản bổ sung hoặc bản thay thế.
- Quyết định nào áp dụng cho bằng chứng nào.
- Bản nào hiện được dùng để tổng hợp kết quả.
- Sự kiện đến muộn có làm thay đổi dữ kiện quan trọng hay chỉ là bản gửi lại.

Nếu dữ kiện đến muộn làm thay đổi phạm vi giao hoặc số tiền, mở quy trình rà soát lại có kiểm soát. Không âm thầm viết lại kết quả giao hàng, bảng kê COD hoặc hồ sơ khiếu nại đã phát hành.

## 5. Quy trình kiểm tra và trách nhiệm vận hành

### 5.1. Luồng xử lý đề xuất

```mermaid
flowchart TD
    A["Ghi nhận lần giao và bằng chứng tại thiết bị"] --> B["Đồng bộ tệp và sự kiện"]
    B --> C["Nhận diện bản gửi lại; giữ nhật ký nhận dữ liệu"]
    C --> D["Kiểm tra liên kết kiện, lần giao và thành phần hồ sơ"]
    D --> E["Đối chiếu nội dung đọc được và dấu hiệu ảnh cũ"]
    E --> F{"Hồ sơ đủ điều kiện sử dụng?"}
    F -->|Đủ và không còn mâu thuẫn trọng yếu| G["Chấp nhận đúng phạm vi kiện và lần giao"]
    F -->|Thiếu phần có thể bổ sung| H["Yêu cầu bổ sung đúng trang hoặc đúng tệp"]
    F -->|Sai liên kết hoặc nghi ảnh cũ| I["Xác minh bởi người có thẩm quyền"]
    H --> D
    I --> J["Lưu quyết định, nguồn và căn cứ xác minh"]
    J --> D
    G --> K["Tổng hợp kết quả từng kiện; giữ kiện chưa giao mở"]
    K --> L["Đối soát COD riêng; không tự suy ra đã thu đủ"]
```

Vòng xác minh chỉ quay về kiểm tra khi có kết quả hoặc căn cứ bổ sung; không tự lặp tác vụ vô hạn nếu chưa có dữ liệu mới. Nếu xác minh kết luận tệp không phù hợp, lưu quyết định từ chối tệp đó và giữ yêu cầu còn thiếu hoặc chuyển cấp theo thời hạn dịch vụ.

Không cần chờ hồ sơ hoàn chỉnh mới thông báo mọi lỗi. Nếu có thể phát hiện một vùng bắt buộc bị mờ ngay trên thiết bị thì nên cảnh báo khi nhân viên vẫn có điều kiện bổ sung. Kiểm tra sau đồng bộ vẫn cần thiết cho các đối chiếu chỉ có ở hệ thống trung tâm, chẳng hạn ảnh xuất hiện ở một hồ sơ trước đó.

### 5.2. Ai quyết định điều gì?

| Vai trò | Trách nhiệm chính | Giới hạn cần làm rõ |
|---|---|---|
| Nhân viên giao nhận | Gắn đúng sự kiện, thu thập bằng chứng được phép, bổ sung theo yêu cầu | Không tự xác nhận hết nghi vấn do chính mình tạo ra nếu quy trình yêu cầu kiểm tra độc lập |
| Điều phối hoặc bộ phận kiểm tra POD | Kiểm tra bộ hồ sơ, đối chiếu quét mã, xác định phạm vi được chấp nhận | Không tự sửa số tiền đã thu hoặc kết luận tranh chấp tiền ngoài thẩm quyền |
| Kho hoặc điểm bàn giao | Xác minh hàng thực tế và sự kiện bàn giao thuộc phạm vi kho | Không lấy việc hàng đã xuất kho thay cho bằng chứng người nhận cuối đã nhận |
| Bộ phận đối soát COD | Đối chiếu tiền phải thu, ghi nhận thu, nộp tiền và ngoại lệ | Không dùng ảnh hàng đã giao để mặc định tiền đã thu đủ |
| Người phê duyệt ngoại lệ | Chấp thuận phương án xử lý được quy định, ghi lý do và phạm vi | Không hợp thức hóa nội dung không có thật hoặc xóa dấu vết chứng cứ cũ |

Thời hạn bổ sung và cấp xử lý quá hạn phải được chốt theo dịch vụ. Quá hạn làm phát sinh cảnh báo, chuyển trách nhiệm hoặc mở xử lý ngoại lệ; không tự biến một ảnh sai thành hợp lệ và không tự chứng minh giao hàng thất bại.

### 5.3. Phản hồi lỗi phải đủ để hành động

Phản hồi “ảnh lỗi” không giúp nhân viên biết cần làm gì. Một yêu cầu tốt nêu:

- Hồ sơ, kiện và lần giao bị ảnh hưởng.
- Tệp hoặc trang cần bổ sung.
- Nội dung nào thiếu, không đọc được hoặc mâu thuẫn.
- Cách bổ sung được phép, người xử lý và thời hạn.
- Phạm vi nào đang chờ kiểm tra; phần nào đã được xác nhận và không bị ảnh hưởng.

Ví dụ: “Hồ sơ BG-418, lần giao LG-418-01: thiếu trang 2 có phần xác nhận cho danh sách K-418-01 và K-418-02. Hai ảnh hiện tại đều là trang 1. Bổ sung trang 2 của cùng bộ chứng từ; không gửi lại trang 1. Chưa đủ điều kiện đóng xác nhận giao hai kiện theo quy tắc dịch vụ này.”

## 6. Quy tắc trạng thái và dữ liệu cần giữ

### 6.1. Không gộp chất lượng bằng chứng với kết quả vận chuyển

Nên quản lý riêng ba trục:

| Trục | Ví dụ giá trị nghiệp vụ | Ý nghĩa |
|---|---|---|
| Kết quả lần giao hoặc từng kiện | Chưa có kết quả, ghi nhận đã giao, giao một phần, không giao được | Điều đã được báo cáo hoặc xác nhận trong vận hành |
| Tình trạng hồ sơ bằng chứng | Chờ đồng bộ, chờ kiểm tra, cần bổ sung, chờ xác minh, được chấp nhận, không được chấp nhận | Mức đáp ứng của hồ sơ cho mục đích được xét |
| Tình trạng COD | Chưa đến hạn thu, chờ xác minh thu, đã ghi nhận thu, lệch đối soát, đã đối soát | Trạng thái nghĩa vụ và dòng tiền trong phạm vi xác định |

Các tên trạng thái phải được điều chỉnh theo hệ thống thực tế. Điều quan trọng là không biến “ảnh không hợp lệ” thành “chắc chắn chưa giao”, hoặc “đã giao” thành “đã thu đủ và nộp đủ tiền”.

Ví dụ có thể hiển thị “nhân viên đã báo giao, hồ sơ đang chờ bổ sung”, trong khi trạng thái giao được xác nhận cuối cùng vẫn bị chặn theo chính sách dịch vụ. Nếu hệ thống dùng một nhãn “đã giao” cho cả báo cáo ban đầu lẫn xác nhận cuối cùng, BA cần làm rõ nhãn đó áp dụng cho ai, có tác dụng gì và còn điều kiện nào chưa hoàn tất.

### 6.2. Những quy tắc cần ghi cụ thể

1. **Phạm vi xác nhận:** mỗi quyết định chấp nhận phải chỉ ra tập kiện và lần giao được bao phủ. Không tự mở rộng từ một kiện sang toàn vận đơn hoặc toàn đơn hàng.
2. **Điều kiện đầy đủ:** hồ sơ chỉ đủ khi có tất cả thành phần bắt buộc hoặc có ngoại lệ được phê duyệt đúng thẩm quyền. Số lượng tệp không thay cho số trang có nội dung cần thiết.
3. **Điều kiện sử dụng:** bằng chứng phải đọc được nội dung bắt buộc, đúng đối tượng và không còn mâu thuẫn trọng yếu chưa xử lý cho quyết định đó.
4. **Giao một phần:** chỉ các kiện được xác nhận mới được tính đã giao. Kiện còn lại tiếp tục quy trình của chính nó; không tự coi là mất, hủy hay hoàn chỉ vì cùng vận đơn.
5. **Tách quyết định COD:** việc chấp nhận bằng chứng nhận hàng không tự đóng khoản thu. Nếu nội dung tiền bị mờ, giữ vấn đề tiền để xác minh, không đoán theo khoản phải thu.
6. **Bổ sung không xóa lịch sử:** tệp mới có liên kết với yêu cầu bổ sung và tệp cũ; quyết định cũ vẫn truy vết được. Không sửa ảnh gốc để tạo cảm giác hồ sơ ban đầu vốn đã đầy đủ.
7. **Sửa sau xác nhận:** nếu phát hiện sai kiện hoặc bằng chứng không phù hợp sau khi đã chấp nhận, mở hồ sơ rà soát, đánh giá đối tượng và đầu ra bị ảnh hưởng. Không chỉ thay ảnh rồi giữ nguyên mọi kết quả mà không xem xét lại.
8. **Không tự quy lỗi cá nhân:** cảnh báo ảnh trùng, sai thời gian hay thiếu trang tạo tác vụ xác minh, không tự tạo kết luận gian lận hoặc chế tài.

Nếu một trang thiếu chỉ liên quan đến tiền và bằng chứng nhận hàng đã độc lập đáp ứng quy tắc, dịch vụ có thể cho phép xác nhận nhận hàng trong khi COD còn mở. Nếu trang thiếu chứa chữ ký xác nhận cho cả bộ danh sách, không thể áp dụng cách tách đó. Phạm vi chấp nhận phải dựa trên nội dung thực sự được chứng minh.

### 6.3. Hồ sơ truy vết tối thiểu

BA cần thống nhất tập dữ liệu đủ phục vụ vận hành, tránh thu thập thừa:

- Mã bằng chứng và bộ hồ sơ; mã đơn hàng, vận đơn, danh sách kiện liên quan; mã lần giao.
- Loại bằng chứng, vai trò trang, số thứ tự trang và tổng trang nếu biết; phiên bản chứng từ nếu có.
- Tệp gốc được bảo toàn, quan hệ giữa tệp gốc và bản hiển thị được phép dùng.
- Nguồn cung cấp, người ghi nhận, các mốc thời gian cần phân biệt.
- Kết quả kiểm tra, cờ nghi vấn, lý do, người quyết định, thời điểm và phạm vi áp dụng.
- Yêu cầu bổ sung, hạn xử lý, tệp bổ sung, lý do sửa liên kết hoặc thay thế.
- Tham chiếu sự kiện quét và dòng COD có liên quan, không sao chép mọi dữ liệu không cần thiết vào từng ảnh.

Quyền xem ảnh, tải ảnh và sửa liên kết cần tách theo vai trò. Chỉ thu thập tên, chữ ký, hình ảnh người nhận hoặc vị trí khi quy trình được phép và thực sự cần. Không mặc định phải chụp mặt người nhận, giấy tờ tùy thân hay màn hình chứa thông tin thanh toán. Không ghi mã xác thực bí mật vào ảnh hoặc nhật ký kiểm tra.

Bản che thông tin phục vụ tra cứu phải có quan hệ với bản gốc được kiểm soát; việc che không được làm thay đổi ý nghĩa của bằng chứng. Thời gian lưu, phạm vi truy cập và xóa dữ liệu theo chính sách áp dụng phải được xác định riêng, thay vì giữ ảnh vô thời hạn vì “có thể cần”.

## 7. Sản phẩm mẫu: giao hai trong ba kiện, COD chưa đủ cơ sở xác nhận

### 7.1. Dữ kiện và quy tắc đã chốt cho tình huống

Đơn `DH-418`, vận đơn `VD-418`, có ba kiện. Trong ví dụ này, dịch vụ đã có bảng phân bổ COD được phê duyệt theo từng kiện và cho phép thu tương ứng các kiện thực nhận:

| Kiện | COD phân bổ được phép thu khi kiện được nhận | Kết quả được nhân viên báo ở LG-418-01 |
|---|---:|---|
| K-418-01 | 600.000 đồng | Đã bàn giao |
| K-418-02 | 350.000 đồng | Đã bàn giao |
| K-418-03 | 250.000 đồng | Chưa bàn giao |
| **Tổng** | **1.200.000 đồng** | **Báo giao 2/3 kiện** |

Không được áp dụng phép phân bổ này cho một dịch vụ khác khi chưa có quy tắc tương ứng. Đặc biệt, không tự chia COD đều cho số kiện.

Quy tắc riêng của tình huống:

- Xác nhận giao cần ảnh nhận diện từng kiện được giao và bộ chứng từ hai trang cùng lần giao. Trang 1 liệt kê kiện; trang 2 có phần xác nhận và ghi chú giao thiếu.
- Biên nhận COD là thành phần kiểm tra riêng cho khoản thu. Chỉ ghi nhận “nhân viên khai đã thu” khi chưa đủ căn cứ xác minh; không chuyển thành “đã đối soát”.
- Một ảnh đã xác minh thuộc lần giao trước không được dùng làm ảnh nhận diện tại lần giao hiện tại.
- Chấp nhận hồ sơ giao nhận không tự đóng đối soát COD.

Thiết bị mất mạng sau khi nhân viên ghi nhận lần giao; dữ liệu được gửi lên sau đó. Hồ sơ nhận được gồm:

| Thành phần | Quan sát |
|---|---|
| Nhật ký quét | K-418-01 và K-418-02; K-418-02 xuất hiện hai lần trong cùng thao tác |
| Ảnh nhận diện K-418-01 | Rõ, mã khớp và đúng ngữ cảnh LG-418-01 |
| Ảnh gắn cho K-418-02 | Mã nhìn rõ là K-418-03 |
| Hai ảnh chứng từ | Đều là trang 1; chưa có trang 2 |
| Ảnh biên nhận COD | Dòng số tiền bị mờ, không phân biệt chắc chắn được các chữ số |
| Dữ liệu khoản thu | Nhân viên khai đã thu 950.000 đồng; bảng kê nộp tiền cũng ghi 950.000 đồng nhưng chưa hoàn tất đối soát |

### 7.2. Quyết định ở lần kiểm tra đầu

- **Số kiện được báo giao vẫn là hai, không phải ba:** lượt quét lặp của K-418-02 không tăng số kiện. Cần giữ nhật ký để thấy đây là lặp cùng thao tác.
- **Ảnh gắn cho K-418-02 không được chấp nhận:** ảnh thể hiện K-418-03. Không vì thế đổi kết quả của K-418-03 thành đã giao; cần xác minh vì sao ảnh sai được gắn vào hồ sơ.
- **Bộ chứng từ chưa đầy đủ:** hai ảnh trang 1 không thay cho trang 2. Vì trang 2 chứa phần xác nhận bắt buộc, chưa đủ điều kiện xác nhận cuối cùng cho hai kiện theo quy tắc tình huống.
- **Khoản phải thu dự kiến cho hai kiện được báo nhận là 950.000 đồng:** 600.000 + 350.000. Đây chưa phải bằng chứng số tiền thực thu. Dòng khai thu và bảng kê cùng số tiền chưa tự giải quyết ảnh biên nhận mờ hoặc hoàn tất đối soát.
- **K-418-03 vẫn chưa được xác nhận giao:** 250.000 đồng gắn với kiện này không tự được coi là đã thu; cách xử lý tiếp kiện đi theo quy trình giao tiếp hoặc ngoại lệ tương ứng.

Yêu cầu bổ sung cần chỉ rõ ba việc: bằng chứng đúng cho K-418-02, trang 2 cùng bộ chứng từ và căn cứ hợp lệ để xác minh khoản thu. Không yêu cầu nhân viên tạo lại cảnh ký nhận đã qua.

### 7.3. Khi phát hiện ảnh cũ trong lần bổ sung

Nhân viên gửi một ảnh có mã K-418-02. Hệ thống tìm thấy ảnh trùng với hồ sơ lần giao trước của chính kiện đó.

Trước tiên, người kiểm tra loại trừ khả năng đây chỉ là bản gửi lại của LG-418-01 hoặc ảnh của chứng từ chung được phép dùng. Sau xác minh, ảnh được xác định thuộc lần giao trước và không chứng minh bàn giao tại LG-418-01. Kết quả:

- Không chấp nhận ảnh này cho yêu cầu nhận diện tại LG-418-01.
- Giữ tệp, liên kết nguồn và lý do quyết định trong phạm vi truy cập được phép.
- Hồ sơ hiện tại tiếp tục chờ bổ sung hoặc xác minh bằng phương án được cho phép.
- Không tự kết luận nhân viên gian lận chỉ từ việc ảnh xuất hiện lại; trách nhiệm và nguyên nhân phải được xử lý theo quy trình riêng.

Giả sử sau đó bộ phận có thẩm quyền kiểm tra chứng từ gốc và thu được phương án xác minh thay thế đã được quy định cho tình huống không thể chụp lại. Nếu phương án đó xác nhận rõ K-418-01 và K-418-02 đã được nhận, đồng thời trang 2 hợp lệ được bổ sung, có thể xác nhận giao hai kiện trong phạm vi được duyệt. Phải lưu đây là xác minh bổ sung và điều kiện chấp nhận, không ghi rằng ảnh ban đầu đã hợp lệ.

Nếu chưa xác minh được khoản tiền thực thu, trạng thái COD vẫn mở dù phần giao nhận đã đủ. Nếu khoản thu và tiền nộp sau đó được đối soát đầy đủ theo quy trình, mới đóng phần COD tương ứng. Không thay đổi số tiền bằng cách dựa vào một chữ số mờ hoặc “khớp cho đủ”.

### 7.4. Bộ quyết định đầu ra hoàn chỉnh

Chốt nhánh minh họa đến thời điểm bàn giao kết quả như sau: phương án xác minh thay thế được người có thẩm quyền duyệt cho K-418-02, trang 2 đúng bộ đã được bổ sung và xác nhận hai kiện được nhận; khoản thực thu vẫn chưa xác minh xong. Bộ đầu ra cho vận hành là:

| Đối tượng hoặc tác vụ | Quyết định tại thời điểm chốt | Căn cứ và phần còn mở |
|---|---|---|
| K-418-01 tại LG-418-01 | Xác nhận đã giao | Ảnh nhận diện đúng và bộ chứng từ hai trang hợp lệ xác nhận kiện này |
| K-418-02 tại LG-418-01 | Xác nhận đã giao theo xác minh bổ sung được duyệt | Bộ chứng từ đủ và hồ sơ xác minh thay thế; không đổi ảnh sai hoặc ảnh cũ thành hợp lệ |
| K-418-03 | Chưa xác nhận giao | Không có bàn giao được xác nhận; ảnh xuất hiện nhầm không làm phát sinh kết quả giao |
| LG-418-01 và tổng hợp VD-418 | Giao một phần: 2/3 kiện được xác nhận | Không đóng toàn vận đơn là giao đủ; không đóng toàn đơn DH-418 chỉ từ lần giao này |
| Hồ sơ POD | Chấp nhận trong phạm vi K-418-01, K-418-02 | Lưu cả yêu cầu bổ sung, trang 2, phê duyệt thay thế và liên kết tới tệp bị từ chối |
| Nghĩa vụ COD của hai kiện được nhận | 950.000 đồng | Từ bảng phân bổ đã được duyệt: 600.000 + 350.000; 250.000 đồng của K-418-03 chưa tính vào khoản thu lần này |
| COD khai thu và kê nộp | Cùng ghi 950.000 đồng, chưa đóng đối soát | Biên nhận mờ chưa được giải quyết; giao nhận đã đủ không thay cho căn cứ xác minh tiền |
| Tác vụ còn mở | Điều phối xử lý tiếp K-418-03; bộ phận COD xác minh khoản thu | Mỗi tác vụ có người nhận trách nhiệm và hạn theo cấu hình dịch vụ; không tự phát sinh lần giao mới hoặc khoản thu mới |

Ba tiêu chí nghiệm thu của đầu ra này:

1. **Cho trước** trang 2 hợp lệ và xác minh thay thế đã được duyệt, **khi** người kiểm tra chốt hồ sơ, **thì** chỉ K-418-01 và K-418-02 được tính đã giao; hiển thị căn cứ thay thế cho K-418-02 và không đổi kết quả K-418-03.
2. **Cho trước** hai lượt quét K-418-02 là lặp trong cùng thao tác và tệp cũ được gửi lại sau đồng bộ, **khi** tổng hợp, **thì** vẫn có hai kiện được xác nhận, một nghĩa vụ COD 950.000 đồng và không ghi đè quyết định từ chối ảnh cũ.
3. **Cho trước** phần giao nhận đã được chấp nhận nhưng tiền thực thu chưa được xác minh, **khi** cập nhật trạng thái, **thì** COD vẫn mở và không phát hành kết quả “đã đối soát” chỉ vì khai thu bằng kê nộp.

### 7.5. Vì sao chọn thiết kế này?

- **Quyết định theo tập kiện:** chứng từ có thể xác nhận chung nhưng kết quả phải quy về từng kiện. Nhờ vậy kiện thứ ba không bị đóng theo và vận đơn vẫn phản ánh giao một phần.
- **Phân biệt lỗi với biện pháp khắc phục:** ảnh sai và ảnh cũ vẫn bị từ chối, còn kết luận giao dựa trên căn cứ bổ sung được duyệt. Cách này chứng minh được vì sao kết quả thay đổi mà không viết lại lịch sử.
- **Tách nghĩa vụ, khai thu và kê nộp:** cùng con số 950.000 đồng có ba ý nghĩa khác nhau. Giữ riêng ba giá trị đối chiếu giúp bộ phận COD biết còn thiếu việc xác minh nào, thay vì coi số khớp là tiền đã được chứng minh.
- **Ngoại lệ có điểm dừng rõ ràng:** nếu không có phương án thay thế được phép hoặc trang 2 vẫn chưa hợp lệ, không áp dụng bảng kết quả chấp nhận ở trên. Giữ xác nhận cuối cùng của hai kiện ở trạng thái chờ theo quy tắc tình huống, chuyển người phụ trách xử lý quá hạn và không tái dựng cảnh giao nhận.

## 8. Tiêu chí nghiệm thu cho các tình huống trọng yếu

Các tiêu chí sau kiểm tra hành vi nghiệp vụ, không mặc định một công nghệ nhận diện ảnh cụ thể.

| Tình huống đầu vào | Kết quả cần quan sát |
|---|---|
| Ảnh mờ ở nền nhưng mọi trường bắt buộc đều đọc được | Không từ chối chỉ vì điểm chất lượng ảnh thấp; quyết định dựa trên tiêu chí nội dung đã thống nhất |
| Ảnh bị cắt vùng xác nhận bắt buộc | Nêu đúng thành phần thiếu; không cho đóng xác nhận cuối cùng dựa riêng vào ảnh đó |
| Tệp tải lên bị thiếu dữ liệu, còn bản gốc trên thiết bị | Yêu cầu gửi lại tệp; không tạo một lần giao hoặc khoản COD mới |
| Hai ảnh đều là trang 1 của chứng từ hai trang | Hiển thị thiếu trang 2, không báo đủ hai trang |
| Không xác định được tổng số trang hoặc phiên bản chứng từ | Chuyển xác minh thành phần hồ sơ; không tự kết luận đủ trang |
| Ảnh gắn cho kiện A nhưng mã nhìn thấy là kiện B | Không chấp nhận cho A; không tự chuyển B thành đã giao; ghi nhận yêu cầu kiểm tra liên kết |
| Một chứng từ chung rõ ràng xác nhận đúng hai trên ba kiện | Chỉ hai kiện trong phạm vi được xác nhận; kiện còn lại không bị đóng theo |
| Cùng tệp được gửi lại cho cùng bằng chứng sau mất mạng | Một bằng chứng có hiệu lực; lịch sử nhận lại không làm tăng số trang, số kiện hay tiền |
| Cùng ảnh xuất hiện ở lần giao khác | Có cờ nghi vấn và tác vụ xác minh; không tự kết luận gian lận hoặc tự chấp nhận |
| Ảnh đã xác định thuộc lần giao cũ, không phù hợp mục đích hiện tại | Không dùng để đáp ứng yêu cầu của lần giao mới; hồ sơ chờ căn cứ hợp lệ khác |
| Trang 2 đến trước trang 1 do đồng bộ muộn | Ghép đúng chứng từ và thứ tự trang; không sắp thứ tự nghiệp vụ theo lúc máy chủ nhận tệp |
| Tệp cũ bị từ chối được gửi lại sau khi bản bổ sung đã được duyệt | Không ghi đè quyết định hiện hành; giữ quan hệ phiên bản và lịch sử |
| Ảnh tiền thu bị mờ, dòng khai thu bằng số tiền dự kiến | Không tự suy ra số thực thu; giữ yêu cầu xác minh và trạng thái COD phù hợp |
| Phát hiện sai bằng chứng sau khi đã xác nhận giao | Mở rà soát có dấu vết, xác định phạm vi ảnh hưởng đến kiện, lần giao và đầu ra liên quan |
| Người không có quyền xem ảnh hoặc sửa liên kết | Không truy cập hoặc thay đổi được nội dung vượt quyền; nhật ký vẫn phục vụ kiểm tra bởi người được phép |

Khi nghiệm thu, cần quan sát cả kết quả hiển thị lẫn ảnh hưởng phía sau: số kiện đã giao, thông báo cho khách, tác vụ điều phối, bảng kê COD và hồ sơ khiếu nại. Một màn hình báo lỗi đúng nhưng vẫn tự đóng toàn vận đơn là chưa đạt yêu cầu.

## 9. Những điểm BA cần chốt với vận hành

Trước khi bàn giao quy tắc, cần có câu trả lời cụ thể cho các câu hỏi sau:

1. Thành phần nào chứng minh đúng kiện, thành phần nào chứng minh nhận hàng và thành phần nào chứng minh tiền? Có trường hợp dùng chung được chấp nhận không?
2. Mẫu chứng từ nào có nhiều trang, mặt sau hoặc trang ngoại lệ? Nếu không biết tổng trang thì ai xác minh?
3. Nội dung nào bắt buộc đọc được để xác nhận giao đủ, giao một phần và khoản thu tương ứng?
4. Khi phát hiện ảnh mờ hoặc sai kiện ngay tại điểm giao, nhân viên được bổ sung như thế nào? Khi đã rời điểm giao thì phương án nào được phép và ai duyệt?
5. Lỗi nào chỉ giữ phần COD, lỗi nào giữ cả xác nhận giao? Kết quả nào được công bố cho khách trong thời gian chờ?
6. Quét trùng, gửi lại và dữ liệu đến muộn được nhận diện theo ngữ cảnh nào để không đếm thêm kiện, trang hoặc khoản thu?
7. Một ảnh trùng giữa các hồ sơ được chuyển xác minh ra sao? Ai được xem hồ sơ liên quan, và bằng chứng nào đủ để quyết định không chấp nhận?
8. Sau khi đã đóng hồ sơ, phát hiện bằng chứng sai sẽ tác động đến ai, đầu ra nào và quy trình sửa có lưu được lịch sử không?
9. Ai được truy cập ảnh gốc, thời hạn lưu là bao lâu và dữ liệu cá nhân nào không cần thu thập?

Điểm cốt lõi là **kiểm tra đúng phạm vi, đủ nội dung và có dấu vết quyết định**. Không đánh đồng ảnh tải lên với giao thành công, không đánh đồng ảnh trùng với gian lận, và không dùng bằng chứng nhận hàng để bỏ qua việc xác minh tiền thu hộ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chấp nhận ảnh vì dung lượng lớn hoặc điểm độ nét cao, dù dòng số lượng bị lóa | Dùng chỉ số kỹ thuật thay cho nội dung cần chứng minh; có thể xác nhận giao đủ khi thực tế có ghi giao thiếu | Kiểm tra từng trường bắt buộc của quyết định. Sai: “ảnh 4 MB nên đạt” → Đúng: “dòng số lượng không đọc được, cần bổ sung đúng trang” |
| Đếm ba tệp thành đủ ba trang dù hai tệp cùng trang 1 | Nhầm số lần tải với vai trò trang; phần ký hoặc danh sách kiện có thể chưa tồn tại | Đối chiếu vai trò, số trang và phiên bản; chỉ tính mỗi trang cần thiết một lần, nêu rõ trang còn thiếu |
| Ảnh mang mã kiện B được gắn cho A rồi tự đổi mã trên hồ sơ cho khớp | Bỏ qua xung đột giữa ảnh và quét; làm sai cả hai kiện và có thể lộ thông tin người nhận khác | Giữ tệp và liên kết ban đầu, không chấp nhận cho A, mở xác minh người có quyền; chỉ sửa liên kết sau quyết định có lý do |
| Cảnh báo ảnh trùng lập tức trở thành kết luận gian lận | Không phân biệt gửi lại kỹ thuật, chứng từ dùng chung hợp lệ và ảnh không phù hợp; gây quy lỗi sai | Đối chiếu mã bằng chứng, lần giao và phạm vi chứng từ trước; chỉ kết luận tính phù hợp sau xác minh, tách xử lý trách nhiệm cá nhân |
| Tệp bị từ chối đến muộn trở thành bản hiện hành vì có thời điểm tải mới nhất | Sắp phiên bản theo lúc máy chủ nhận thay vì quan hệ bổ sung và quyết định; làm mất hiệu lực bản đúng | Liên kết bản gửi lại với tệp đã bị từ chối, giữ quyết định hiện hành; chỉ rà soát lại nếu có dữ kiện mới thực sự mâu thuẫn |
| Khai thu bằng kê nộp nên tự đóng COD dù biên nhận không đọc được | Trộn hai nguồn ghi nhận chưa được xác minh với bằng chứng thực thu; bỏ sót chênh lệch hoặc thiếu căn cứ | Giữ riêng phải thu, khai thu, tiền nộp và căn cứ đối soát; yêu cầu xác minh được phép, không điền số tiền từ giá trị dự kiến |
| Yêu cầu chụp lại cảnh ký khi người giao đã rời điểm giao | Biến yêu cầu bổ sung thành tái dựng sự kiện; tạo hồ sơ không phản ánh đúng thời điểm | Dùng phương án xác minh bổ sung đã được phê duyệt, ghi đúng thời điểm và nguồn; nếu không có phương án hợp lệ thì giữ hồ sơ chờ xử lý |

## Bài thực hành

Các bài dưới đây là tình huống độc lập. Chỉ áp dụng quy tắc nêu trong từng bài, không cộng dồn mã kiện hoặc số tiền giữa các bài.

1. **Kiểm tra vùng mờ theo mục đích.** Hai hồ sơ độc lập A và B đều không có COD, mỗi hồ sơ giao một kiện. Ảnh nhận diện kiện đã hợp lệ; chứng từ chỉ có một trang xác nhận. Ở A, nền trang mờ nhưng mã kiện, số lượng và phần xác nhận bắt buộc đều rõ. Ở B, mã kiện và phần ký rõ nhưng dòng số lượng nhận bị lóa. Chính sách yêu cầu đọc được cả ba nội dung đó. **Đầu ra:** lập hai dòng quyết định chấp nhận/cần bổ sung, nêu lý do và nội dung phản hồi cho mỗi hồ sơ; chỉ rõ điều gì không được tự suy ra ở B.
2. **Thiếu trang và quét lặp.** LG-B có ba kiện B-201, B-202, B-203. Nhân viên báo giao hai kiện đầu; nhật ký cùng thao tác ghi B-201 hai lần và B-202 một lần. Chứng từ bắt buộc có ba trang: trang 1 và 2 là danh sách, trang 3 là xác nhận cho cả bộ. Máy chủ nhận lần lượt trang 2, trang 1 và bản gửi lại trang 1; các mã và nội dung nhận được đều rõ. Chưa có ngoại lệ được duyệt, không có COD. **Đầu ra:** ghi số kiện được báo giao, số trang khác nhau, phần hồ sơ còn thiếu, trạng thái xác nhận cuối cùng và một yêu cầu bổ sung có phạm vi cụ thể.
3. **Ảnh cũ đến sau bản bổ sung.** Tại LG-C, tệp F0 của kiện C-301 bị từ chối lúc 14:12 sau khi đã xác minh thuộc lần giao trước. Tệp F1 đúng LG-C được kiểm tra và chấp nhận lúc 14:20; các thành phần còn lại đều đạt. Lúc 14:30 máy chủ nhận lại đúng F0 với cùng mã bằng chứng do thiết bị gửi lại sau mất mạng, không có nội dung mới. Người gửi có quyền gửi tệp nhưng không có quyền sửa quyết định kiểm tra. **Đầu ra:** lập ba dòng lịch sử F0/F1/bản gửi lại, xác định bằng chứng có hiệu lực, việc có cần tạo lần giao mới hay kết luận gian lận không, và hai tiêu chí nghiệm thu chống ghi đè.
4. **Thiết kế kết quả giao một phần và COD lệch.** LG-D có D-401, D-402, D-403; COD được phân bổ hợp lệ lần lượt 400.000, 250.000, 150.000 đồng. Dịch vụ cho phép thu theo kiện được nhận. Nhật ký và bộ POD đầy đủ, rõ, đúng LG-D chỉ xác nhận D-401, D-402; D-403 chưa bàn giao. Nhân viên khai thu 640.000 đồng, bảng kê nộp cũng ghi 640.000 đồng nhưng biên nhận thực thu mờ nên chưa xác minh khoản thực thu; chưa hoàn tất đối soát. **Đầu ra:** lập bảng kết quả từng kiện, tổng hợp lần giao, số phải thu, số khai thu, số kê nộp và chênh lệch cần xác minh; phân công hai tác vụ còn mở; viết hai tiêu chí Cho trước–Khi–Thì để tránh đóng toàn vận đơn và tự đóng COD.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Bài 1:** A được chấp nhận cho mục đích xác nhận một kiện vì mọi nội dung bắt buộc vẫn đọc được; phản hồi “đạt nội dung nhận diện, số lượng và xác nhận, không cần chụp lại nền trang”. B cần bổ sung hoặc xác minh dòng số lượng nhận vì chữ ký không cho biết đã nhận bao nhiêu. Phản hồi phải chỉ đúng hồ sơ B và vùng số lượng bị lóa; không đoán số lượng từ đơn hàng hoặc từ chữ ký. Chưa dùng riêng hồ sơ B để chốt giao đủ, nhưng cũng không tự kết luận hàng chưa được bàn giao.
2. **Bài 2:** Có hai kiện được báo giao, không phải ba; chỉ có hai trang khác nhau là trang 1 và 2. Thiếu trang 3 chứa xác nhận cho cả bộ nên chưa kiện nào đủ điều kiện xác nhận cuối cùng theo chính sách của bài này; B-203 vẫn chưa được báo giao. Có thể gửi yêu cầu: “LG-B còn thiếu trang 3 có xác nhận cho B-201, B-202; bổ sung đúng trang 3 cùng phiên bản chứng từ. Bản gửi lại trang 1 đã được nhận, không cần gửi lại danh sách.” Thứ tự máy chủ nhận không thay đổi thứ tự trang và lượt quét lặp không tạo thêm kiện.
3. **Bài 3:** Lịch sử gồm F0 bị từ chối 14:12 với lý do thuộc lần giao trước; F1 được chấp nhận 14:20 cho C-301 tại LG-C; bản nhận F0 lúc 14:30 được gắn là gửi lại của bằng chứng đã từ chối. F1 vẫn có hiệu lực vì bản gửi lại không có dữ kiện mới và người gửi không có quyền đảo quyết định. Không tạo lần giao mới; việc xuất hiện lại ảnh cũng không tự kết luận gian lận. Tiêu chí 1: cho trước F1 đã được duyệt, khi nhận lại F0 cùng mã bằng chứng, thì F1 và kết quả xác nhận không bị ghi đè. Tiêu chí 2: cho trước F0 đã bị từ chối, khi đồng bộ lại, thì giữ được lý do từ chối cùng nhật ký nhận lại, không tăng số bằng chứng có hiệu lực hoặc số kiện đã giao.
4. **Bài 4:** Kết quả là D-401 đã giao, D-402 đã giao, D-403 chưa giao; LG-D giao một phần 2/3 kiện. Phải thu cho hai kiện được nhận là 650.000 đồng; khai thu 640.000 đồng; kê nộp 640.000 đồng. Khai thu thấp hơn nghĩa vụ 10.000 đồng, khai thu so với kê nộp hiện không lệch; khoản thực thu chưa được chứng minh nên chưa được kết luận đã thu đủ hoặc thất thoát 10.000 đồng. 150.000 đồng của D-403 chưa thuộc nghĩa vụ thu lần này. Tác vụ thứ nhất giao điều phối xử lý tiếp D-403; tác vụ thứ hai giao bộ phận COD xác minh tiền thực thu và chênh lệch 10.000 đồng qua nguồn được phép, giữ COD mở. Tiêu chí 1: cho trước POD chỉ bao phủ D-401, D-402, khi chốt lần giao, thì chỉ hai kiện được xác nhận và vận đơn không thành giao đủ. Tiêu chí 2: cho trước biên nhận thực thu chưa đọc được và khai thu thấp hơn phải thu, khi nhận bảng kê 640.000 đồng, thì COD vẫn chờ xác minh/đối soát, không tự nâng khai thu lên 650.000 đồng hoặc đóng khoản thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao ảnh rõ mã kiện vẫn có thể không đủ để xác nhận lần giao hiện tại?
2. Một ảnh có dấu vân tay số trùng với ảnh trong hồ sơ khác có đủ để kết luận gian lận không? Cần loại trừ những khả năng hợp lệ nào?
3. Khi thiết bị mất mạng, vì sao không được dùng thời điểm máy chủ nhận tệp làm thời điểm bàn giao hoặc thứ tự trang?
4. Khi nào một chứng từ có thể xác nhận nhiều kiện mà không cần biến thành nhiều xác nhận độc lập?
5. Ảnh phiếu ghi tiền dự kiến, dòng khai thu và bảng kê nộp có cùng số tiền thì đã đủ để đóng COD chưa? Vì sao?
6. Phân biệt cách xử lý một bản gửi lại tệp đã biết với một bằng chứng đến muộn thực sự mâu thuẫn sau khi hồ sơ đã chốt.

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Câu 1:** Mã rõ chỉ hỗ trợ nhận diện. Ảnh còn phải thuộc đúng lần giao, bao phủ đúng tập kiện và đi cùng thành phần xác nhận bắt buộc; ảnh đúng mã nhưng từ lần trước hoặc thiếu trang ký chưa chứng minh bàn giao lần này.
2. **Câu 2:** Chưa đủ; đây là cờ cần xác minh nguồn và phạm vi. Cần loại trừ bản gửi lại sau mất mạng và một chứng từ chung hợp lệ được tham chiếu cho các kiện nằm trong danh sách; quyết định tệp không phù hợp cũng không tự thay thế quy trình xác định trách nhiệm.
3. **Câu 3:** Việc truyền có thể chậm hoặc đảo thứ tự; nhận trang 2 trước trang 1 không đổi nội dung tài liệu và không tạo sự kiện giao mới. Cần giữ thời điểm ghi nhận sự kiện, thời điểm nhận và danh tính hồ sơ riêng để đối chiếu được sự chậm trễ.
4. **Câu 4:** Khi tài liệu xác định được danh sách kiện và nội dung xác nhận thực sự áp dụng cho danh sách đó, đồng thời dịch vụ cho phép dùng chung. Lưu một bằng chứng với nhiều liên kết có phạm vi giúp tránh suy rộng sang kiện không được liệt kê hoặc đếm nhiều lần một lần xác nhận.
5. **Câu 5:** Chưa mặc nhiên đủ. Tiền dự kiến là nghĩa vụ, khai thu là báo cáo và kê nộp là một bước trong dòng tiền; phải kiểm tra nguồn chứng minh thực thu và điều kiện đối soát của dịch vụ. Con số trùng nhau không khắc phục một trường bắt buộc bị mờ hoặc một căn cứ còn thiếu.
6. **Câu 6:** Bản gửi lại cùng nội dung được gắn vào lịch sử nhận lại, không đảo quyết định có hiệu lực. Bằng chứng mới thực sự mâu thuẫn về tập kiện hoặc tiền cần mở rà soát có thẩm quyền, khoanh vùng đầu ra bị ảnh hưởng và lưu quyết định sửa; không âm thầm thay ảnh rồi viết lại kết quả đã phát hành.

</details>

## Checklist nghiệm thu

- [ ] Mỗi ảnh hoặc chứng từ được liên kết đúng lần giao và đúng tập kiện; kiểm thử ảnh đúng mã nhưng thuộc lần giao cũ không được tự chấp nhận.
- [ ] Quy tắc chỉ rõ trường nào phải đọc được cho nhận diện, số lượng, xác nhận và COD; ảnh mờ nền không bị loại vô cớ, ảnh mờ trường bắt buộc không được đoán nội dung.
- [ ] Bộ kiểm thử có trùng trang, thiếu mặt chứa ngoại lệ và chưa biết tổng trang; số tệp không bị dùng thay số trang hợp lệ.
- [ ] Ảnh sai kiện bị giữ khỏi quyết định đang xét, không tự chuyển kết quả sang kiện xuất hiện trong ảnh; sửa liên kết có quyền và có lý do.
- [ ] Cảnh báo ảnh trùng phân biệt được gửi lại kỹ thuật, dùng chung hợp lệ và cần xác minh; không tự tạo kết luận gian lận.
- [ ] Quét lặp và tải lại cùng tệp không làm tăng số kiện, số trang được công nhận, tác vụ trùng hoặc tiền COD.
- [ ] Thời điểm xảy ra và thời điểm nhận được lưu riêng; trang đến ngược thứ tự vẫn ghép đúng chứng từ và phiên bản.
- [ ] Bản đã bị từ chối gửi lại sau bản được duyệt không ghi đè quyết định hiện hành; dữ kiện mâu thuẫn mới mở rà soát có dấu vết.
- [ ] Giao một phần chỉ đóng các kiện được bằng chứng bao phủ; kiện còn lại và tổng hợp vận đơn không bị gắn giao đủ.
- [ ] COD thể hiện riêng nghĩa vụ, khai thu, kê nộp và căn cứ đối soát; số tiền mờ hoặc lệch không được tự sửa cho khớp.
- [ ] Yêu cầu bổ sung nêu đúng tệp/trang, nội dung thiếu, người xử lý và hạn theo dịch vụ; không yêu cầu tạo lại cảnh bàn giao đã qua.
- [ ] Tệp gốc, quyết định và phê duyệt thay thế truy vết được; kiểm thử chặn người không có quyền xem ảnh hoặc sửa liên kết, chỉ lưu dữ liệu cần thiết theo thời hạn được duyệt.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu mô hình sự kiện, nguồn gốc và bảo toàn bằng chứng. Chúng không tự đặt ra số ảnh bắt buộc, phân bổ COD hoặc quyền phê duyệt ngoại lệ cho mọi doanh nghiệp.

1. [GS1 — EPCIS](https://www.gs1.org/standards/epcis) — Tra cứu mô hình chia sẻ sự kiện chuỗi cung ứng và ngữ cảnh đối tượng, thời gian, địa điểm; dùng khi xác định ảnh đang chứng minh kiện và sự kiện bàn giao nào.
2. [W3C — PROV Overview](https://www.w3.org/TR/prov-overview/) — Tra cứu cách mô tả nguồn gốc dữ liệu, hoạt động và bên chịu trách nhiệm; dùng để lập quan hệ giữa tệp gốc, bản bổ sung và quyết định kiểm tra thay vì chỉ giữ tệp tải lên cuối cùng.
3. [NIST — Digital Evidence Preservation: Considerations for Evidence Handlers, NISTIR 8387](https://www.nist.gov/) — Tìm tài liệu theo đúng tên và mã NISTIR 8387 trên cổng NIST; tra cứu việc bảo toàn bằng chứng số, tính toàn vẹn và hồ sơ xử lý khi cần giữ tệp gốc và giải thích ảnh cũ hoặc ảnh bị thay thế. Đây không phải quy trình tố tụng hay điều kiện giao hàng mặc định của bài.
