# Chức năng đúng và các đặc tính chất lượng ngoài chức năng

Một phần mềm có thể thực hiện đúng nghiệp vụ nhưng vẫn khiến người dùng thất vọng: trang phản hồi quá chậm, dữ liệu bị lộ, dịch vụ thường xuyên gián đoạn hoặc giao diện không thể sử dụng bằng bàn phím. Ngược lại, một ứng dụng có giao diện đẹp và tải nhanh vẫn không đạt chất lượng nếu tính sai kết quả hoặc cho phép thực hiện nghiệp vụ trái quy tắc.

Vì vậy, kiểm thử chất lượng phải xem xét cả **chức năng đúng** lẫn **các đặc tính chất lượng ngoài chức năng**. Hai nhóm này bổ sung cho nhau và cùng quyết định sản phẩm có đáp ứng nhu cầu trong bối cảnh sử dụng thực tế hay không.

Bài học thuộc module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử phần mềm: phân biệt error, defect và failure; hiểu verification và validation; chọn cấp độ, loại và kỹ thuật kiểm thử; thiết kế test case; chuẩn bị dữ liệu, môi trường; lựa chọn kiểm thử thủ công hoặc tự động; ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Trong phạm vi bài này, các khái niệm đó được dùng để phân tích và kiểm chứng chất lượng chức năng cũng như chất lượng ngoài chức năng.

Sau bài học, người học có thể:

- Phân biệt yêu cầu chức năng với yêu cầu chất lượng ngoài chức năng và viết tiêu chí chấp nhận có thể kiểm chứng.
- Giải thích mối quan hệ giữa lỗi do con người gây ra (error), khiếm khuyết trong sản phẩm (defect) và hành vi sai quan sát được (failure).
- Phân biệt verification với validation và chọn cách kiểm chứng phù hợp.
- Nhận diện các đặc tính chất lượng thường gặp, chuyển chúng thành tình huống và chỉ số kiểm thử.
- Thiết kế test case, chuẩn bị dữ liệu và môi trường, chọn cách kiểm thử phù hợp với rủi ro.
- Ghi nhận kết quả và lỗi đủ bằng chứng, sau đó đánh giá độ bao phủ theo yêu cầu và rủi ro.

## 1. Chất lượng phần mềm gồm những gì?

Chất lượng phần mềm là mức độ sản phẩm đáp ứng các yêu cầu đã nêu và nhu cầu hợp lý của những bên liên quan trong một bối cảnh sử dụng cụ thể. Chất lượng không đồng nghĩa với việc chương trình chạy được, không có lỗi được báo cáo hay có thật nhiều test case.

Khi phân tích yêu cầu, hãy đặt hai câu hỏi:

1. **Phần mềm phải làm gì?** Đây là nhóm yêu cầu chức năng: hành vi, quy tắc nghiệp vụ, dữ liệu đầu vào và kết quả đầu ra.
2. **Phần mềm phải hoạt động tốt đến mức nào và trong những điều kiện nào?** Đây là nhóm yêu cầu chất lượng ngoài chức năng: tốc độ, độ tin cậy, an toàn, bảo mật, khả năng tương thích, khả năng sử dụng và những ràng buộc chất lượng khác.

Ví dụ với chức năng đăng ký một khóa học:

| Nhóm yêu cầu | Ví dụ | Câu hỏi kiểm thử |
| --- | --- | --- |
| Chức năng | Học viên đủ điều kiện và còn chỗ có thể đăng ký khóa học. | Khi thỏa điều kiện, hệ thống có ghi nhận đúng lượt đăng ký không? |
| Chức năng | Không cho phép một học viên đăng ký cùng khóa học hai lần. | Gửi yêu cầu lặp lại có tạo bản ghi trùng không? |
| Hiệu năng | Ở tải dự kiến, 95% yêu cầu đăng ký hoàn tất trong tối đa 2 giây. | Độ trễ p95 có đạt ngưỡng khi chạy tải đại diện không? |
| Bảo mật | Học viên chỉ xem được thông tin đăng ký của tài khoản mình. | Tài khoản khác có thể đọc dữ liệu bằng cách thay mã định danh không? |
| Độ tin cậy | Khi hai người cùng đăng ký chỗ cuối, hệ thống không ghi nhận vượt số chỗ. | Các yêu cầu đồng thời có được xử lý nhất quán không? |
| Khả năng sử dụng | Người dùng có thể hoàn thành đăng ký và hiểu rõ lý do khi thao tác không thành công. | Người dùng có tìm được hành động chính và hiểu thông báo lỗi không? |

Một luồng nghiệp vụ có thể đồng thời chịu nhiều yêu cầu chất lượng. Chẳng hạn, đăng ký khóa học phải đúng quy tắc, phản hồi đủ nhanh, bảo vệ dữ liệu cá nhân và xử lý nhất quán khi có nhiều người thao tác cùng lúc.

### 1.1. Yêu cầu chức năng

Yêu cầu chức năng mô tả dịch vụ, hành động hoặc quy tắc mà hệ thống phải cung cấp. Nó thường trả lời các câu hỏi:

- Ai được thực hiện hành động nào?
- Điều kiện trước khi thực hiện là gì?
- Dữ liệu nào được nhận, kiểm tra, lưu hoặc trả về?
- Quy tắc nghiệp vụ nào phải được áp dụng?
- Trạng thái hệ thống thay đổi ra sao khi thành công hoặc thất bại?
- Những trường hợp ngoại lệ nào phải được xử lý?

Ví dụ: “Khi học viên đã hoàn thành các học phần tiên quyết và khóa học còn chỗ, hệ thống cho phép đăng ký. Nếu không thỏa một trong hai điều kiện, hệ thống từ chối và hiển thị lý do.” Câu này có thể được tách thành điều kiện, hành động, kết quả và trường hợp từ chối để tạo test case.

Đánh giá tính phù hợp chức năng thường xem xét ba khía cạnh:

- **Đầy đủ chức năng:** các chức năng cần thiết đã được cung cấp chưa?
- **Đúng đắn chức năng:** kết quả của chức năng có chính xác theo quy tắc và dữ liệu không?
- **Phù hợp chức năng:** chức năng có giúp người dùng hoàn thành đúng mục tiêu công việc không?

Một nút “Đăng ký” có thể hoạt động và lưu dữ liệu, nhưng nếu người dùng không thể biết khóa học có yêu cầu tiên quyết hay không thì luồng chức năng vẫn có thể chưa phù hợp với mục tiêu sử dụng.

### 1.2. Yêu cầu chất lượng ngoài chức năng

Yêu cầu chất lượng ngoài chức năng mô tả mức chất lượng, điều kiện vận hành hoặc giới hạn mà sản phẩm phải đáp ứng. Những câu như “hệ thống phải nhanh”, “giao diện phải thân thiện” hay “ứng dụng phải an toàn” chưa đủ rõ để kiểm thử. Cần chuyển chúng thành tiêu chí có thể quan sát và đo lường.

Ví dụ:

- Chưa kiểm chứng được: “Trang danh sách khóa học phải nhanh.”
- Có thể kiểm chứng: “Với 500 phiên người dùng đồng thời trong môi trường kiểm thử đã thống nhất, 95% yêu cầu tải danh sách khóa học hoàn tất trong tối đa 2 giây; tỷ lệ lỗi máy chủ dưới 1%.”

Khi viết yêu cầu chất lượng, hãy xác định ít nhất: **đối tượng đo**, **điều kiện đo**, **chỉ số**, **ngưỡng chấp nhận** và **cách thu thập bằng chứng**. Nếu không có các yếu tố này, nhóm phát triển và kiểm thử dễ hiểu “nhanh”, “ổn định” hoặc “dễ dùng” theo những cách khác nhau.

## 2. Chức năng đúng: từ yêu cầu đến bằng chứng

Chức năng đúng (functional correctness) là mức độ hành vi và kết quả của chức năng phù hợp với yêu cầu, quy tắc nghiệp vụ và dữ liệu được xác định. Người kiểm thử cần một **cơ sở kiểm thử** (test basis) đáng tin cậy, chẳng hạn đặc tả, user story, tiêu chí chấp nhận, quy định nghiệp vụ hoặc hợp đồng API.

Để kiểm tra một chức năng, hãy xác định:

1. Điều kiện ban đầu và quyền của tác nhân.
2. Dữ liệu đầu vào hợp lệ, không hợp lệ và dữ liệu ở biên.
3. Quy tắc nghiệp vụ cần áp dụng.
4. Kết quả mong đợi: phản hồi, dữ liệu được lưu, trạng thái thay đổi và tác động phụ.
5. Kết quả quan sát được và bằng chứng để so sánh với kết quả mong đợi.

Ví dụ, với quy tắc “không thể đăng ký nếu khóa học đã đủ chỗ”, kiểm thử chỉ nhìn thông báo trên giao diện là chưa đủ. Cần kiểm tra trạng thái đăng ký được lưu, số chỗ còn lại và hành vi khi gửi nhiều yêu cầu gần như đồng thời. Nếu giao diện báo thất bại nhưng cơ sở dữ liệu vẫn tạo đăng ký, chức năng chưa đúng.

Kết quả mong đợi phải được xác định trước khi chạy test. Nguồn xác định kết quả đó được gọi là **test oracle**. Oracle có thể là quy tắc nghiệp vụ, phép tính độc lập, dữ liệu tham chiếu đã được duyệt, hợp đồng API hoặc kết quả do chuyên gia nghiệp vụ xác nhận. Không nên lấy chính kết quả của chương trình đang kiểm thử làm chuẩn duy nhất để kết luận chương trình đúng.

Chức năng đúng không chứng minh toàn bộ chất lượng. Một API có thể trả đúng dữ liệu nhưng mất 20 giây mới trả lời; một chức năng có thể tính đúng nhưng để lộ dữ liệu cho người không có quyền. Vì vậy, mỗi luồng quan trọng cần được đánh giá theo cả kết quả nghiệp vụ và các yêu cầu chất lượng liên quan.

## 3. Phân biệt error, defect và failure

Ba thuật ngữ này mô tả các mắt xích khác nhau trong quá trình một vấn đề xuất hiện và được phát hiện.

| Thuật ngữ | Ý nghĩa trong kiểm thử | Ví dụ |
| --- | --- | --- |
| **Error** | Hành động hoặc quyết định sai của con người trong khi phân tích, thiết kế, lập trình, cấu hình hay vận hành. | Lập trình viên hiểu nhầm điều kiện “còn chỗ” và viết phép so sánh sai. |
| **Defect** | Khiếm khuyết trong một sản phẩm công việc như yêu cầu, thiết kế, mã nguồn, dữ liệu hoặc cấu hình. | Mã nguồn dùng `capacity > enrolled` trong khi quy tắc cần kiểm tra số chỗ còn lại đúng bằng 0. |
| **Failure** | Hành vi hoặc kết quả quan sát được khi hệ thống không thực hiện đúng chức năng được yêu cầu trong một điều kiện cụ thể. | Học viên vẫn đăng ký được khi khóa học đã đủ chỗ. |

Mối quan hệ thường gặp:

```mermaid
flowchart LR
    E[Error: con người mắc sai sót] --> D[Defect: khiếm khuyết trong sản phẩm]
    D --> C[Điều kiện kích hoạt]
    C --> F[Failure: hành vi sai được quan sát]
```

Không phải error nào cũng tạo ra defect trong sản phẩm cuối cùng; hoạt động review có thể phát hiện và sửa sai sót trước khi phát hành. Không phải defect nào cũng gây failure trong mọi lần chạy: nó có thể chỉ xuất hiện với một loại dữ liệu, trạng thái, tải hoặc cấu hình nhất định. Một failure cũng có thể do nhiều yếu tố kết hợp, ví dụ defect trong mã nguồn cộng với cấu hình môi trường không phù hợp.

Trong giao tiếp hằng ngày, từ “error” đôi khi được dùng để chỉ thông báo lỗi lúc chạy. Khi phân tích chất lượng, cần ghi rõ đang nói đến sai sót của con người, khiếm khuyết trong sản phẩm hay failure quan sát được để tránh nhầm lẫn.

Khi phát hiện failure, người kiểm thử nên lưu điều kiện tái hiện và bằng chứng, sau đó hỗ trợ nhóm tìm defect gốc. Báo cáo failure là mô tả điều đã quan sát; kết luận nguyên nhân gốc cần có bằng chứng từ điều tra.

## 4. Verification và validation

**Verification** và **validation** đều giúp xây dựng niềm tin vào sản phẩm, nhưng trả lời hai câu hỏi khác nhau:

- **Verification – chúng ta có xây dựng sản phẩm đúng theo đặc tả không?** Hoạt động này kiểm tra sản phẩm công việc có tuân thủ yêu cầu, thiết kế, quy chuẩn hoặc hợp đồng đã xác định không.
- **Validation – chúng ta có xây dựng đúng sản phẩm mà người dùng cần không?** Hoạt động này đánh giá sản phẩm có giải quyết nhu cầu và phù hợp với bối cảnh sử dụng thực tế không.

| Khía cạnh | Verification | Validation |
| --- | --- | --- |
| Trọng tâm | Sự phù hợp với đặc tả và tiêu chí đã thống nhất. | Mức đáp ứng nhu cầu, mục tiêu và kỳ vọng của người dùng. |
| Câu hỏi | “Có làm đúng theo yêu cầu không?” | “Yêu cầu và sản phẩm có giải quyết đúng vấn đề không?” |
| Cách thực hiện | Review yêu cầu, kiểm tra thiết kế, phân tích mã tĩnh, kiểm thử theo đặc tả. | Kiểm thử chấp nhận, thử nghiệm với người dùng, đánh giá quy trình nghiệp vụ trong bối cảnh thật hoặc mô phỏng phù hợp. |
| Ví dụ | Kiểm tra hệ thống từ chối đăng ký khi thiếu học phần tiên quyết theo đặc tả. | Quan sát nhân viên đào tạo và học viên sử dụng quy trình đăng ký để xác định quy trình có hỗ trợ công việc thực tế không. |

Verification có thể diễn ra trước khi chạy chương trình thông qua review, walkthrough, inspection hoặc phân tích tĩnh. Validation thường cần đánh giá sản phẩm hoặc nguyên mẫu trong bối cảnh sử dụng, nhưng cũng có thể bắt đầu sớm bằng prototype và phản hồi người dùng. Kiểm thử động có thể đóng góp bằng chứng cho cả hai.

Một sản phẩm có thể vượt qua verification nhưng không vượt qua validation nếu nhóm đã triển khai chính xác một yêu cầu được hiểu sai. Ngược lại, phản hồi người dùng tích cực trong một buổi thử nghiệm không thay thế việc kiểm tra đầy đủ các quy tắc, quyền truy cập và giới hạn đã cam kết. Hai hoạt động cần được kết hợp.

## 5. Các đặc tính chất lượng ngoài chức năng

Các đặc tính dưới đây là những nhóm thường gặp khi phân tích chất lượng sản phẩm. Tên gọi và cách phân nhóm có thể thay đổi theo tiêu chuẩn, phiên bản tiêu chuẩn hoặc lĩnh vực. Khi làm dự án, hãy thống nhất mô hình chất lượng và thuật ngữ với nhóm; quan trọng nhất là yêu cầu phải đo hoặc quan sát được.

| Đặc tính | Câu hỏi cần trả lời | Ví dụ về cách kiểm thử |
| --- | --- | --- |
| **Hiệu năng và hiệu quả sử dụng tài nguyên** | Hệ thống phản hồi nhanh đến đâu và tiêu thụ tài nguyên thế nào ở tải dự kiến? | Đo độ trễ p50/p95/p99, thông lượng, tỷ lệ lỗi, CPU, bộ nhớ và thời gian tăng tải. |
| **Độ tin cậy** | Hệ thống có duy trì hoạt động, xử lý lỗi và phục hồi đúng cách không? | Kiểm thử độ ổn định, ngắt kết nối, khởi động lại, phục hồi dữ liệu và hành vi khi phụ thuộc bị lỗi. |
| **Bảo mật** | Dữ liệu và chức năng có được bảo vệ trước truy cập hoặc thay đổi trái phép không? | Kiểm tra xác thực, phân quyền, quản lý phiên, kiểm soát đầu vào, bảo vệ dữ liệu và ghi nhật ký. |
| **Khả năng sử dụng và khả năng tiếp cận** | Người dùng có thể học, hiểu và hoàn thành nhiệm vụ với các phương thức tương tác cần thiết không? | Thử nghiệm tác vụ, điều hướng bàn phím, nhãn cho trình đọc màn hình, độ rõ của thông báo và khả năng phục hồi sau thao tác sai. |
| **Khả năng tương thích** | Sản phẩm có hoạt động đúng khi kết hợp với trình duyệt, thiết bị, hệ điều hành hoặc hệ thống khác không? | Kiểm tra ma trận trình duyệt/thiết bị, API tích hợp, định dạng dữ liệu và khả năng cùng tồn tại. |
| **Khả năng bảo trì và kiểm thử** | Nhóm có thể hiểu, sửa đổi, phân tích và kiểm tra sản phẩm với mức nỗ lực hợp lý không? | Review cấu trúc, đo độ phức tạp phù hợp, kiểm tra khả năng cô lập thành phần, log và độ ổn định của bộ test. |
| **Khả năng chuyển đổi và triển khai** | Sản phẩm có thể cài đặt, cấu hình hoặc chuyển sang môi trường được hỗ trợ không? | Thử triển khai sạch, nâng cấp, rollback, chuyển cấu hình và kiểm tra phụ thuộc môi trường. |
| **An toàn** | Hệ thống có ngăn ngừa hoặc giảm thiểu nguy cơ gây tổn hại cho con người, tài sản hay môi trường không? | Kiểm tra giới hạn an toàn, tình huống lỗi nguy hiểm, cơ chế dừng và hành vi khi cảm biến hoặc thành phần an toàn hỏng. |

Không phải mọi sản phẩm đều có mức ưu tiên như nhau cho tất cả đặc tính. Hệ thống quản lý khóa học có thể ưu tiên bảo mật dữ liệu cá nhân, tính nhất quán đăng ký và khả năng sử dụng. Hệ thống điều khiển thiết bị y tế hoặc công nghiệp cần phân tích an toàn ở mức nghiêm ngặt hơn. Mức ưu tiên phải dựa trên người dùng, miền nghiệp vụ, hậu quả khi lỗi và cam kết sản phẩm.

### 5.1. Chuyển đặc tính thành tiêu chí kiểm thử

Một đặc tính chỉ có thể được đánh giá nhất quán khi nhóm xác định cách đo. Có thể dùng mẫu sau:

> Khi **[tác nhân/sự kiện]** xảy ra trong **[điều kiện và tải]**, hệ thống phải **[phản hồi mong đợi]** với **[chỉ số/ngưỡng]**.

Ví dụ:

- Hiệu năng: Khi 500 người dùng đồng thời tải danh sách khóa học trong giờ cao điểm, p95 của thời gian phản hồi không vượt quá 2 giây và tỷ lệ lỗi máy chủ dưới 1%.
- Độ tin cậy: Khi dịch vụ gửi email tạm thời không khả dụng, đăng ký hợp lệ vẫn được lưu một lần; thông báo được xếp hàng để gửi lại và không tạo bản ghi đăng ký trùng.
- Bảo mật: Khi học viên A thay mã đăng ký trong yêu cầu để truy cập dữ liệu của học viên B, hệ thống từ chối và không tiết lộ dữ liệu của B.
- Khả năng sử dụng: Người dùng mới thuộc nhóm mục tiêu có thể hoàn tất tác vụ đăng ký trong một buổi thử nghiệm với tỷ lệ hoàn thành và số lỗi thao tác đạt ngưỡng đã thống nhất.
- Tương thích: Các luồng đăng nhập và đăng ký chính hoạt động trên những phiên bản trình duyệt và kích thước màn hình được nêu trong ma trận hỗ trợ.

Các ngưỡng trên chỉ là ví dụ. Dự án phải thống nhất ngưỡng dựa trên dữ liệu sử dụng, năng lực hạ tầng, nhu cầu người dùng, ràng buộc pháp lý và cam kết dịch vụ. Không nên tự đặt một con số rồi coi đó là chuẩn chung cho mọi sản phẩm.

### 5.2. Cân bằng giữa các đặc tính

Các đặc tính có thể hỗ trợ hoặc xung đột với nhau. Mã hóa và kiểm tra quyền có thể tăng bảo mật nhưng làm tăng chi phí xử lý; cache cải thiện hiệu năng nhưng có nguy cơ trả dữ liệu cũ; thu thập log giúp điều tra nhưng log quá chi tiết có thể làm lộ thông tin nhạy cảm. Tối ưu một chỉ số riêng lẻ có thể làm giảm chất lượng tổng thể.

Khi có xung đột, nhóm cần:

1. Xác định mục tiêu kinh doanh và rủi ro cần kiểm soát.
2. Ghi rõ các đặc tính bị ảnh hưởng và giới hạn chấp nhận.
3. Đo trên kịch bản đại diện thay vì dựa vào cảm nhận.
4. Ghi lại quyết định, giả định và đánh đổi để có thể đánh giá lại khi điều kiện thay đổi.

## 6. Chọn cấp độ và loại kiểm thử

Đặc tính chất lượng cần được kiểm chứng ở cấp độ phù hợp. Bốn cấp độ thường dùng là:

| Cấp độ | Phạm vi | Ví dụ liên quan đến đăng ký khóa học |
| --- | --- | --- |
| **Unit/component** | Một hàm hoặc thành phần nhỏ, thường được cô lập bằng mock hoặc stub khi phù hợp. | Kiểm tra hàm xác định điều kiện tiên quyết và phép tính số chỗ còn lại. |
| **Integration** | Giao tiếp và phối hợp giữa các thành phần hoặc hệ thống. | Kiểm tra dịch vụ đăng ký, cơ sở dữ liệu, dịch vụ thanh toán và hàng đợi thông báo phối hợp đúng. |
| **System** | Hành vi của hệ thống hoàn chỉnh trong môi trường được kiểm soát. | Kiểm tra toàn bộ luồng đăng ký, hiệu năng, phân quyền và phục hồi khi một dịch vụ phụ thuộc bị lỗi. |
| **Acceptance** | Mức đáp ứng tiêu chí chấp nhận và nhu cầu nghiệp vụ của người dùng hoặc bên nghiệm thu. | Nhân viên đào tạo xác nhận quy trình mở lớp, đăng ký, hủy đăng ký và xem danh sách đáp ứng công việc thực tế. |

Không phải mọi đặc tính đều chỉ được kiểm tra ở system test. Kiểm tra phân quyền có thể bắt đầu ở unit và integration; kiểm tra hiệu năng của một truy vấn có thể diễn ra sớm ở cấp thành phần; khả năng sử dụng cần quan sát người dùng ở cấp luồng hoặc sản phẩm. Cấp độ được chọn theo nơi rủi ro phát sinh và nơi có thể thu được bằng chứng đáng tin cậy.

Các **loại kiểm thử** là một chiều phân loại khác với cấp độ:

- **Kiểm thử chức năng:** kiểm tra hành vi và quy tắc nghiệp vụ.
- **Kiểm thử ngoài chức năng:** kiểm tra hiệu năng, tải, sức chịu đựng, độ tin cậy, bảo mật, khả năng sử dụng, tương thích và các thuộc tính liên quan.
- **Kiểm thử cấu trúc:** dùng hiểu biết về cấu trúc bên trong như nhánh, điều kiện, đường đi hoặc luồng dữ liệu để thiết kế kiểm thử.
- **Kiểm thử thay đổi:** kiểm thử xác nhận (confirmation/retesting) để xác minh lỗi đã sửa và kiểm thử hồi quy (regression) để tìm tác động ngoài dự kiến lên phần đã hoạt động.
- **Kiểm thử tĩnh:** đánh giá yêu cầu, thiết kế, mã nguồn hoặc tài liệu mà không thực thi phần mềm, ví dụ review và phân tích tĩnh.
- **Kiểm thử động:** thực thi phần mềm với dữ liệu và điều kiện xác định để quan sát kết quả.

Kiểm thử hộp đen tập trung vào đầu vào, đầu ra và hành vi quan sát được; hộp trắng sử dụng hiểu biết về cấu trúc bên trong; hộp xám kết hợp cả hai. Đây là các cách tiếp cận thiết kế kiểm thử, không phải cấp độ kiểm thử. Một test case hộp đen có thể chạy ở cấp system, còn kiểm thử nhánh hộp trắng thường phù hợp ở cấp thành phần.

## 7. Thiết kế test case cho chức năng và chất lượng

Test case cần liên kết với cơ sở kiểm thử và mục tiêu chất lượng. Một test case rõ ràng thường có:

| Thành phần | Nội dung cần ghi |
| --- | --- |
| ID và tên | Mã duy nhất, mô tả ngắn mục tiêu. |
| Tham chiếu | Yêu cầu, rủi ro, tiêu chí chấp nhận hoặc defect liên quan. |
| Tiền điều kiện | Trạng thái hệ thống, quyền người dùng, cấu hình và dữ liệu cần có. |
| Dữ liệu kiểm thử | Đầu vào, tài khoản, trạng thái và dữ liệu biên. |
| Các bước | Thao tác theo thứ tự đủ rõ để người khác có thể thực hiện. |
| Kết quả mong đợi | Phản hồi, trạng thái, dữ liệu, chỉ số hoặc giới hạn cần đạt. |
| Kết quả thực tế | Những gì quan sát được khi chạy. |
| Bằng chứng và trạng thái | Log, ảnh, trace, số đo; Pass, Fail, Blocked hoặc trạng thái theo quy ước nhóm. |

Một số kỹ thuật thiết kế test case hữu ích:

**Phân vùng tương đương (equivalence partitioning):** chia đầu vào thành các nhóm được kỳ vọng xử lý giống nhau, sau đó chọn đại diện. Với số lượng chỗ còn lại, có thể phân vùng thành số âm hoặc dữ liệu sai định dạng, bằng 0, và số dương.

**Phân tích giá trị biên (boundary value analysis):** kiểm tra quanh ranh giới vì sai sót thường xuất hiện ở phép so sánh và giới hạn. Nếu khóa học chỉ nhận đăng ký khi còn chỗ, hãy kiểm tra còn 1 chỗ, còn 0 chỗ và trạng thái có nhiều yêu cầu cùng tranh chỗ cuối.

**Bảng quyết định (decision table):** liệt kê các tổ hợp điều kiện và hành động. Với đăng ký khóa học, hai điều kiện có thể là “đủ tiên quyết” và “còn chỗ”; bảng giúp bao phủ đủ các tổ hợp cho phép hoặc từ chối.

| Đủ tiên quyết? | Còn chỗ? | Kết quả mong đợi |
| --- | --- | --- |
| Có | Có | Cho đăng ký nếu các điều kiện khác đều hợp lệ. |
| Có | Không | Từ chối vì khóa học đã đủ chỗ. |
| Không | Có | Từ chối vì chưa đủ tiên quyết. |
| Không | Không | Từ chối; thông báo phải phản ánh quy tắc ưu tiên đã thống nhất. |

**Kiểm thử chuyển trạng thái (state transition):** xác định trạng thái hợp lệ, sự kiện và chuyển đổi được phép. Ví dụ, đăng ký có thể chuyển từ `PENDING` sang `CONFIRMED` hoặc `REJECTED`; không được chuyển từ `REJECTED` sang `CONFIRMED` nếu chưa có thao tác hợp lệ tạo lại đăng ký.

**Kiểm thử tổ hợp (pairwise/combinatorial):** giảm số tổ hợp cần chạy khi có nhiều tham số như trình duyệt, vai trò, loại khóa học và trạng thái tài khoản. Kỹ thuật này không thay thế việc kiểm tra các tổ hợp có rủi ro cao hoặc các quy tắc yêu cầu tổ hợp cụ thể.

**Kiểm thử thăm dò (exploratory testing):** người kiểm thử vừa học hệ thống, thiết kế và thực hiện kiểm thử dựa trên mục tiêu phiên. Cách này hữu ích để tìm vấn đề về khả năng sử dụng, luồng bất ngờ và giả định chưa được ghi trong đặc tả. Nên ghi lại mục tiêu, dữ liệu, thao tác đáng chú ý và phát hiện để người khác có thể theo dõi.

Không cần tạo một test case riêng cho mọi câu chữ trong yêu cầu. Hãy chọn kỹ thuật phù hợp với cấu trúc dữ liệu, quy tắc, trạng thái và hậu quả của lỗi; sau đó bảo đảm mỗi yêu cầu quan trọng có bằng chứng kiểm thử tương ứng.

## 8. Chuẩn bị dữ liệu và môi trường kiểm thử

Kết quả kiểm thử chỉ đáng tin khi điều kiện chạy được kiểm soát và có thể mô tả lại. Trước khi thực thi, hãy xác nhận:

- **Phiên bản:** build, commit hoặc phiên bản ứng dụng đang kiểm thử; phiên bản API và các thành phần liên quan.
- **Cấu hình:** biến môi trường, feature flag, quyền truy cập, giới hạn tài nguyên và cấu hình dịch vụ.
- **Hạ tầng và phụ thuộc:** cơ sở dữ liệu, cache, hàng đợi, dịch vụ ngoài, mạng và chứng thư cần thiết.
- **Thiết bị và nền tảng:** hệ điều hành, trình duyệt, kích thước màn hình, trình đọc màn hình hoặc thiết bị chuyên dụng khi thuộc phạm vi.
- **Khả năng quan sát:** log, metric, trace, đồng hồ hệ thống và quyền xem bằng chứng.
- **Khả năng tái lập:** cách khởi tạo trạng thái, làm sạch dữ liệu và phục hồi môi trường sau khi chạy.

Dữ liệu kiểm thử nên bao gồm dữ liệu hợp lệ, không hợp lệ, biên, dữ liệu lớn, trạng thái đặc biệt và các tổ hợp có rủi ro. Với đăng ký khóa học, cần có tài khoản đủ tiên quyết, thiếu tiên quyết, đã đăng ký, bị khóa, khóa học còn một chỗ, hết chỗ và các phiên đồng thời.

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được ẩn danh và được phép sử dụng. Không đưa mật khẩu, token, dữ liệu cá nhân thật hoặc bí mật sản xuất vào báo cáo và log kiểm thử. Nếu cần dùng bản sao dữ liệu thực tế, phải tuân thủ quy trình phê duyệt, giảm thiểu dữ liệu và bảo vệ môi trường của tổ chức.

Với kiểm thử hiệu năng, cần ghi rõ kích thước dữ liệu, mô hình tải, thời gian làm nóng, thời lượng đo, số người dùng đồng thời và cấu hình máy. Với kiểm thử bảo mật, cần xác định phạm vi và quyền kiểm thử. Với kiểm thử độ tin cậy, cần định nghĩa sự kiện lỗi được mô phỏng và điều kiện phục hồi. Thiếu các thông tin này khiến số đo khó so sánh hoặc khó tái hiện.

## 9. Chọn kiểm thử thủ công hay tự động

Kiểm thử thủ công và tự động đều có vai trò. Chọn cách thực hiện dựa trên mục tiêu, rủi ro, tần suất lặp lại và độ ổn định của chức năng.

| Cách thực hiện | Phù hợp khi | Điểm cần lưu ý |
| --- | --- | --- |
| **Thủ công** | Cần quan sát trải nghiệm, đánh giá nội dung, khám phá hành vi mới hoặc kiểm tra một tình huống ít lặp lại. | Kết quả có thể phụ thuộc người thực hiện; cần ghi bước, dữ liệu và bằng chứng để tái lập. |
| **Tự động** | Cần chạy lặp lại thường xuyên, kiểm tra hồi quy, xác nhận hợp đồng API, kiểm tra dữ liệu hoặc đo tải theo kịch bản. | Cần duy trì dữ liệu, môi trường, oracle và bộ test; test không ổn định có thể tạo cảnh báo sai. |

Các nguyên tắc lựa chọn:

1. Tự động hóa những kiểm tra lặp lại có kết quả mong đợi rõ và giá trị duy trì lâu dài.
2. Giữ kiểm thử thăm dò và đánh giá trải nghiệm có con người tham gia khi cần phán đoán theo ngữ cảnh.
3. Đưa kiểm tra phù hợp vào đúng tầng: kiểm tra logic gần unit, hợp đồng và tích hợp ở tầng dịch vụ, luồng người dùng ở system hoặc acceptance.
4. Đo chi phí tạo, chạy, sửa và điều tra test; tự động hóa không có lợi nếu chi phí duy trì vượt giá trị phát hiện lỗi.
5. Xem công cụ tự động là phương tiện thu thập bằng chứng. Một kịch bản tự động chạy xanh không chứng minh yêu cầu đã đầy đủ hoặc oracle đã đúng.

Ví dụ: kiểm tra quy tắc không đăng ký trùng nên được chạy tự động trong bộ hồi quy. Đánh giá xem thông báo từ chối có dễ hiểu với học viên mới hay không cần thử nghiệm với người dùng. Kiểm tra tải 500 phiên đồng thời cần công cụ tạo tải và số đo có kiểm soát.

## 10. Ghi nhận và xử lý defect

Khi một test case cho kết quả khác với mong đợi, trước tiên hãy xác nhận test basis, dữ liệu, môi trường và cách thực hiện. Nếu có đủ bằng chứng cho thấy sản phẩm không đáp ứng yêu cầu, tạo báo cáo defect rõ ràng.

Một báo cáo tốt thường có:

- **Tiêu đề:** ngắn, nêu hành vi sai và điều kiện chính.
- **Môi trường và phiên bản:** build, nền tảng, cấu hình, trình duyệt hoặc thiết bị liên quan.
- **Tiền điều kiện và dữ liệu:** tài khoản, trạng thái và dữ liệu cần để tái hiện; che thông tin nhạy cảm.
- **Các bước tái hiện:** tuần tự, cụ thể, không bỏ qua bước quan trọng.
- **Kết quả mong đợi và thực tế:** mô tả sự khác biệt có thể quan sát.
- **Bằng chứng:** ảnh, video, log, request/response đã loại bỏ bí mật, trace hoặc số đo.
- **Tần suất và phạm vi ảnh hưởng:** luôn xảy ra, thỉnh thoảng, chỉ trên một nền tảng hay chỉ dưới tải nhất định.
- **Liên kết:** test case, yêu cầu, rủi ro hoặc báo cáo liên quan.

Phân biệt **severity** và **priority**:

- Severity mô tả mức độ nghiêm trọng của tác động. Ví dụ, lộ dữ liệu cá nhân có thể có severity cao dù chỉ xảy ra trong một điều kiện hiếm.
- Priority mô tả mức độ cần xử lý sớm theo kế hoạch và nguồn lực. Một lỗi giao diện nhỏ nhưng chặn toàn bộ buổi đăng ký sắp diễn ra có thể được ưu tiên cao trong thời điểm đó.

Không suy ra priority chỉ từ severity; nhóm cần cân nhắc tác động, khả năng xảy ra, số người bị ảnh hưởng, thời điểm phát hành và phương án giảm thiểu. Việc phân loại cũng không nhằm quy trách nhiệm cá nhân. Mục tiêu là mô tả vấn đề, hiểu nguyên nhân và giảm nguy cơ tái diễn.

Sau khi defect được sửa, chạy kiểm thử xác nhận để kiểm tra đúng lỗi đã được khắc phục. Tiếp đó chạy kiểm thử hồi quy ở các vùng có thể bị ảnh hưởng, đặc biệt là luồng nghiệp vụ, tích hợp và đặc tính chất lượng liên quan.

## 11. Đánh giá độ bao phủ theo rủi ro

Không thể kiểm thử mọi dữ liệu, trạng thái, thiết bị và điều kiện tải. Độ bao phủ cần được đánh giá dựa trên điều gì quan trọng, hậu quả của lỗi và bằng chứng đã thu được.

Một cách sắp xếp đơn giản là ước lượng:

\[
\text{Rủi ro} = \text{Khả năng xảy ra} \times \text{Mức tác động}
\]

Đây là mô hình hỗ trợ ưu tiên, không phải phép đo chính xác tuyệt đối. Một số phương pháp quản lý rủi ro còn xét khả năng phát hiện, mức phơi nhiễm hoặc các yếu tố khác. Hãy thống nhất thang điểm và cách diễn giải trong dự án.

| Tình huống | Khả năng xảy ra | Mức tác động | Hướng ưu tiên kiểm thử |
| --- | --- | --- | --- |
| Đăng ký vượt số chỗ khi nhiều người cùng thao tác | Có thể xảy ra vào giờ cao điểm | Cao: sai dữ liệu và ảnh hưởng quyền lợi học viên | Kiểm thử đồng thời, tính nhất quán, phục hồi và kiểm tra dữ liệu sau giao dịch. |
| Học viên xem được hồ sơ của người khác | Có thể do lỗi phân quyền hoặc thay mã định danh | Rất cao: lộ dữ liệu cá nhân | Kiểm thử quyền ở API và giao diện, kiểm thử truy cập ngang quyền và kiểm tra log. |
| Một biểu tượng lệch nhẹ trên trang ít dùng | Có thể xảy ra | Thấp nếu không cản trở thao tác | Kiểm tra theo phạm vi hỗ trợ và mức ảnh hưởng; ưu tiên sau các luồng trọng yếu. |

Để đánh giá bao phủ, kết hợp ít nhất ba góc nhìn:

- **Bao phủ yêu cầu:** mỗi yêu cầu hoặc tiêu chí chấp nhận quan trọng đã có test case và kết quả chưa? Yêu cầu nào chưa có bằng chứng?
- **Bao phủ rủi ro:** các tình huống rủi ro cao đã được kiểm thử ở điều kiện đại diện chưa? Có kiểm tra biên, lỗi phụ thuộc, tải và phục hồi khi cần không?
- **Bao phủ cấu trúc:** với các phần phù hợp, mức bao phủ câu lệnh, nhánh hoặc điều kiện có cho thấy vùng mã chưa được thực thi không? Chỉ số này hỗ trợ tìm khoảng trống nhưng không chứng minh hành vi đúng.

Ví dụ, 90% câu lệnh được chạy không có nghĩa 90% yêu cầu đã được kiểm thử. Một test case có thể thực thi nhiều dòng mã nhưng không kiểm tra kết quả; một yêu cầu bảo mật quan trọng có thể chưa có test case dù độ bao phủ mã cao. Ngược lại, một số phần mã ít được chạy có thể là nhánh dự phòng hiếm gặp nhưng có hậu quả lớn khi kích hoạt.

Một ma trận truy vết đơn giản giúp nhóm nhìn thấy khoảng trống:

| Yêu cầu hoặc rủi ro | Test case | Cấp độ / loại | Mức ưu tiên | Bằng chứng / trạng thái |
| --- | --- | --- | --- | --- |
| Không đăng ký khi hết chỗ | TC-ENR-BOUNDARY | System / chức năng | Cao | Kết quả chạy và trạng thái dữ liệu |
| Không vượt số chỗ khi có yêu cầu đồng thời | TC-ENR-CONCURRENCY | Integration, system / chức năng và độ tin cậy | Rất cao | Log giao dịch, số đo tải, dữ liệu sau chạy |
| Không đọc được hồ sơ người khác | TC-SEC-ACCESS | API, system / bảo mật | Rất cao | Request/response đã che dữ liệu nhạy cảm và log kiểm tra |
| Đáp ứng thời gian phản hồi | TC-PERF-COURSE-LIST | System / hiệu năng | Cao | Báo cáo p95, thông lượng và tỷ lệ lỗi |

Độ bao phủ nên được báo cáo kèm mẫu số, phạm vi, điều kiện và giới hạn. Ví dụ: “12/15 yêu cầu ưu tiên cao có test case đã thực thi trên build X trong môi trường Y; 3 yêu cầu còn thiếu bằng chứng.” Cách báo cáo này hữu ích hơn một tỷ lệ phần trăm không giải thích phạm vi.

## 12. Ví dụ tổng hợp: kiểm thử chức năng đăng ký khóa học

Giả sử hệ thống có các yêu cầu sau:

- Học viên đủ tiên quyết có thể đăng ký khi khóa học còn chỗ.
- Hệ thống từ chối đăng ký trùng và hiển thị lý do khi không đủ điều kiện.
- Không ghi nhận số lượt đăng ký vượt sức chứa, kể cả khi nhiều yêu cầu đến đồng thời.
- Chỉ chủ tài khoản hoặc vai trò được cấp quyền mới xem được thông tin đăng ký.
- Ở tải đã thống nhất, p95 của thao tác đăng ký không vượt ngưỡng hiệu năng.

Quy trình thiết kế kiểm thử có thể thực hiện như sau:

1. **Làm rõ test basis:** xác nhận định nghĩa “đủ tiên quyết”, cách tính sức chứa, quy tắc xử lý yêu cầu đồng thời, vai trò truy cập và tải mục tiêu với bên nghiệp vụ/kỹ thuật.
2. **Phân loại yêu cầu:** quy tắc đủ điều kiện và chống trùng là chức năng; thời gian phản hồi là hiệu năng; quyền xem dữ liệu là bảo mật; không vượt sức chứa là yêu cầu chức năng có khía cạnh độ tin cậy và nhất quán.
3. **Đánh giá rủi ro:** lộ dữ liệu và vượt sức chứa có tác động cao nên được ưu tiên. Xác định điều kiện có thể kích hoạt như thay mã tài khoản hoặc nhiều người tranh chỗ cuối.
4. **Thiết kế test case:** dùng bảng quyết định cho điều kiện tiên quyết/sức chứa, giá trị biên cho chỗ cuối, kiểm thử đồng thời cho giao dịch và kiểm thử phân quyền cho quyền truy cập.
5. **Chuẩn bị dữ liệu và môi trường:** tạo tài khoản theo vai trò, khóa học có các trạng thái sức chứa, dữ liệu đăng ký sẵn, môi trường có cấu hình và công cụ quan sát đã xác nhận.
6. **Chọn cách thực hiện:** tự động hóa các quy tắc và hồi quy ổn định; dùng công cụ tạo tải cho kiểm thử hiệu năng/đồng thời; thực hiện kiểm thử thăm dò để tìm vấn đề về luồng và thông báo.
7. **Thu thập bằng chứng:** lưu kết quả mong đợi/thực tế, trạng thái dữ liệu, log, trace, số đo và cấu hình chạy.
8. **Báo cáo và theo dõi:** tạo defect cho failure có thể tái hiện, phân loại severity/priority, kiểm tra bản sửa và chạy hồi quy theo vùng ảnh hưởng.
9. **Đánh giá bao phủ:** đối chiếu yêu cầu và rủi ro với test case đã chạy; nêu rõ phần chưa kiểm thử, giới hạn môi trường và rủi ro còn lại trước khi đưa ra khuyến nghị phát hành.

Ví dụ này cho thấy một chức năng không thể được đánh giá chỉ bằng một ca kiểm thử “đăng ký thành công”. Cần kiểm tra cả trường hợp bị từ chối, dữ liệu biên, tương tác đồng thời, quyền truy cập, hiệu năng và khả năng phục hồi theo mức rủi ro.

## 13. Những sai lầm thường gặp

- **Chỉ kiểm tra luồng thành công:** bỏ qua dữ liệu biên, trạng thái lỗi, quyền truy cập và các yêu cầu ngoài chức năng.
- **Yêu cầu chất lượng mơ hồ:** dùng từ “nhanh”, “ổn định”, “dễ dùng” mà không xác định điều kiện và ngưỡng đo.
- **Đồng nhất verification với validation:** sản phẩm khớp đặc tả chưa chắc giải quyết đúng nhu cầu thực tế.
- **Coi mọi defect đều tạo failure ngay lập tức:** defect có thể chỉ được kích hoạt trong điều kiện cụ thể.
- **Chỉ dựa vào kiểm thử giao diện:** nhiều quy tắc, lỗi tích hợp và vấn đề bảo mật cần được kiểm tra ở API, thành phần hoặc dữ liệu.
- **Tự động hóa mọi thứ:** test khó bảo trì hoặc không có oracle rõ ràng có thể tạo chi phí lớn mà ít giá trị.
- **Dùng code coverage làm thước đo chất lượng duy nhất:** mã được thực thi không đồng nghĩa kết quả đã được xác minh.
- **Báo lỗi thiếu điều kiện tái hiện:** không ghi phiên bản, dữ liệu và môi trường khiến nhóm khó xác minh hoặc điều tra.

## 14. Checklist thực hành

Trước khi kết luận một tính năng đạt chất lượng, hãy tự kiểm tra:

- [ ] Yêu cầu chức năng và quy tắc nghiệp vụ đã rõ, có kết quả mong đợi kiểm chứng được.
- [ ] Yêu cầu chất lượng đã có điều kiện đo, chỉ số và ngưỡng chấp nhận phù hợp.
- [ ] Đã phân tích các error/defect có thể dẫn đến failure và điều kiện kích hoạt.
- [ ] Đã có hoạt động verification và validation phù hợp với giai đoạn sản phẩm.
- [ ] Đã chọn cấp độ, loại và kỹ thuật kiểm thử dựa trên rủi ro.
- [ ] Test case có tiền điều kiện, dữ liệu, bước chạy và oracle rõ ràng.
- [ ] Môi trường, phiên bản, cấu hình và dữ liệu có thể mô tả và tái lập.
- [ ] Đã cân nhắc phần nên kiểm thử thủ công và phần có giá trị tự động hóa.
- [ ] Failure được ghi nhận với kết quả mong đợi, thực tế và bằng chứng cần thiết.
- [ ] Bao phủ yêu cầu và rủi ro được báo cáo cùng phạm vi, giới hạn và phần chưa có bằng chứng.

## Kết luận

Chức năng đúng xác nhận phần mềm thực hiện đúng hành vi và quy tắc đã cam kết. Các đặc tính chất lượng ngoài chức năng cho biết phần mềm thực hiện những hành vi đó nhanh, ổn định, an toàn, dễ sử dụng và tương thích đến mức nào trong bối cảnh thực tế. Muốn đánh giá đáng tin cậy, nhóm cần chuyển yêu cầu thành tiêu chí kiểm chứng được, hiểu chuỗi error–defect–failure, kết hợp verification với validation, thiết kế test case có oracle rõ ràng và ưu tiên kiểm thử theo rủi ro. Báo cáo chất lượng tốt luôn đi kèm bằng chứng, phạm vi kiểm tra và những rủi ro còn lại.
