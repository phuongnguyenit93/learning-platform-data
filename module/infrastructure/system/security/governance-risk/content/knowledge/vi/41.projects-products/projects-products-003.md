# Risk gate trong dự án

Một dự án hoặc sản phẩm mới có thể tạo ra giá trị kinh doanh nhưng đồng thời đưa vào tổ chức những rủi ro mới: dữ liệu được thu thập thêm, hệ thống mở kết nối mới, nhà cung cấp được cấp quyền, kiến trúc thay đổi hoặc dịch vụ phải đáp ứng yêu cầu sẵn sàng cao hơn. Nếu chỉ đánh giá an ninh ở cuối dự án, nhiều quyết định quan trọng đã được khóa bởi thiết kế, hợp đồng, ngân sách và lịch phát hành. Khi đó, sửa đổi có thể tốn kém, làm chậm tiến độ hoặc buộc tổ chức chấp nhận rủi ro chưa được hiểu đầy đủ.

**Risk gate trong dự án (cổng kiểm soát rủi ro)** là điểm kiểm tra và ra quyết định được đặt tại một giai đoạn xác định của vòng đời dự án hoặc sản phẩm. Tại mỗi cổng, nhóm dự án cung cấp thông tin và bằng chứng để người có thẩm quyền đánh giá rủi ro, mức độ đáp ứng yêu cầu, tình trạng kiểm soát và khả năng chuyển sang giai đoạn tiếp theo. Kết quả có thể là cho phép tiếp tục, cho phép có điều kiện, yêu cầu bổ sung hoặc dừng/chuyển hướng.

Risk gate giúp đưa quản trị rủi ro an ninh thông tin vào các quyết định đầu tư, thiết kế, phát triển, kiểm thử, phát hành và vận hành. Trong module SECURITY_GOVERNANCE_RISK, cơ chế này kết nối việc nhận diện tài sản, đánh giá tác động, khẩu vị rủi ro, nghĩa vụ tuân thủ, mục tiêu kiểm soát, chủ sở hữu và bằng chứng. Bài học trình bày cách thiết kế các cổng phù hợp với quy mô và mức độ rủi ro, xác định tiêu chí quyết định và theo dõi điều kiện sau khi được phê duyệt.

## 1. Risk gate là gì?

Risk gate là một điểm quyết định chính thức hoặc được quy định trong quy trình dự án, nơi rủi ro và các điều kiện kiểm soát được xem xét trước khi dự án tiếp tục một bước có ý nghĩa. Cổng có thể gắn với quyết định cấp ngân sách, chốt kiến trúc, bắt đầu kiểm thử, đưa vào sản xuất, mở rộng người dùng hoặc thay đổi nhà cung cấp.

Một cổng hiệu quả cần có bốn thành phần:

1. **Thời điểm:** cổng nằm ở giai đoạn nào và điều gì kích hoạt việc đánh giá.
2. **Tiêu chí:** yêu cầu, ngưỡng rủi ro và bằng chứng cần đáp ứng.
3. **Thẩm quyền:** ai chuẩn bị, ai đánh giá, ai quyết định và ai có quyền chấp nhận rủi ro.
4. **Kết quả:** quyết định, điều kiện, người phụ trách, thời hạn và cách theo dõi.

Ví dụ, trước khi phát hành một ứng dụng xử lý dữ liệu khách hàng, dự án có thể phải chứng minh đã phân loại dữ liệu, hoàn tất đánh giá rủi ro, xử lý các lỗ hổng nghiêm trọng, kiểm tra quyền truy cập, xác nhận sao lưu và có phương án ứng phó sự cố. Người có thẩm quyền xem bằng chứng và quyết định ứng dụng có đủ điều kiện phát hành hay cần xử lý thêm.

Risk gate không phải chỉ là một cuộc họp trạng thái. Một cuộc họp có thể cập nhật tiến độ nhưng không tạo ra quyết định dựa trên tiêu chí và thẩm quyền rõ ràng. Một cổng thực sự cần lưu được câu hỏi đã xem xét, bằng chứng đã dùng, vấn đề còn tồn tại và căn cứ cho quyết định.

## 2. Vì sao cần đặt cổng rủi ro trong vòng đời dự án?

Rủi ro có thể được tạo ra hoặc thay đổi ở mọi giai đoạn. Quyết định chọn kiến trúc, dữ liệu, nhà cung cấp hoặc mô hình vận hành có thể làm thay đổi đáng kể mức độ phơi lộ. Đánh giá sớm giúp nhóm điều chỉnh trước khi chi phí thay đổi tăng cao.

Các lợi ích chính gồm:

- **Phát hiện sớm:** xác định rủi ro trước khi quyết định khó đảo ngược được thực hiện.
- **Ra quyết định có căn cứ:** lãnh đạo biết điều kiện nào đã đáp ứng, vấn đề nào còn mở và rủi ro nào cần chấp nhận.
- **Bảo vệ tiến độ:** làm rõ yêu cầu từ đầu giúp giảm việc phát hiện thiếu sót ngay trước ngày phát hành.
- **Phân định trách nhiệm:** mỗi điều kiện có chủ sở hữu, thời hạn và bằng chứng.
- **Đồng bộ nhiều chức năng:** nghiệp vụ, kỹ thuật, an ninh, pháp chế, tuân thủ và vận hành cùng đánh giá theo một bộ tiêu chí.
- **Quản lý thay đổi:** thay đổi lớn về dữ liệu, kiến trúc hoặc nhà cung cấp có thể kích hoạt đánh giá lại.
- **Tạo dấu vết quản trị:** quyết định và ngoại lệ được lưu để giải trình, kiểm toán và cải tiến.

Nếu không có cổng, dự án có thể hoàn thành đúng tiến độ nhưng không sẵn sàng về an ninh, tuân thủ hoặc vận hành. Ngược lại, nếu cổng quá nặng và không dựa trên rủi ro, nhóm có thể phải lập nhiều hồ sơ ít giá trị, kéo dài thời gian mà không cải thiện chất lượng quyết định.

## 3. Phân biệt risk gate với checkpoint và kiểm thử

Các hoạt động này có liên quan nhưng mục tiêu khác nhau.

| Hoạt động | Mục tiêu | Kết quả điển hình |
|---|---|---|
| Risk gate | Ra quyết định có điều kiện về việc tiếp tục dự án dựa trên rủi ro và bằng chứng | Go, conditional go, hold hoặc no-go |
| Checkpoint tiến độ | Kiểm tra công việc có đi đúng kế hoạch không | Cập nhật tiến độ, phụ thuộc và vấn đề |
| Security review | Rà soát một khía cạnh an ninh như kiến trúc, cấu hình hoặc luồng dữ liệu | Nhận xét, phát hiện và đề xuất |
| Control testing | Kiểm tra kiểm soát có được thiết kế và vận hành theo tiêu chí không | Kết quả đạt, không đạt hoặc giới hạn |
| Risk assessment | Nhận diện, phân tích và đánh giá rủi ro | Mức rủi ro, ưu tiên và phương án xử lý |
| Release approval | Quyết định phát hành dựa trên nhiều điều kiện như chất lượng, vận hành và rủi ro | Cho phép phát hành hoặc hoãn phát hành |

Risk gate có thể sử dụng kết quả từ security review, kiểm thử, đánh giá rủi ro và checkpoint. Tuy nhiên, người ra quyết định vẫn cần xem các điều kiện tổng thể, các phụ thuộc và rủi ro còn lại.

Ví dụ, một báo cáo kiểm thử xâm nhập không có phát hiện nghiêm trọng không tự động có nghĩa dự án được phép phát hành. Dự án vẫn có thể thiếu phê duyệt xử lý dữ liệu, chưa có chủ sở hữu vận hành, chưa kiểm thử khôi phục hoặc còn một ngoại lệ chưa được chấp nhận đúng thẩm quyền.

## 4. Nguyên tắc thiết kế risk gate

Một hệ thống cổng nên được thiết kế theo các nguyên tắc sau.

### 4.1. Dựa trên mức độ rủi ro

Số lượng và chiều sâu cổng cần tương xứng với mức độ trọng yếu, dữ liệu, tác động, kết nối, phụ thuộc và nghĩa vụ. Một thay đổi nhỏ trong giao diện không nhất thiết cần quy trình như một nền tảng thanh toán mới.

### 4.2. Đặt đúng thời điểm

Cổng cần diễn ra trước quyết định khó đảo ngược hoặc trước khi rủi ro được đưa vào môi trường rộng hơn. Ví dụ, đánh giá quyền dữ liệu và vị trí lưu trữ nên diễn ra trước khi ký hợp đồng hoặc triển khai kiến trúc.

### 4.3. Tiêu chí rõ và kiểm chứng được

Tránh các yêu cầu chung như “an toàn”, “đầy đủ” hoặc “đã rà soát”. Cần xác định kết quả, phạm vi, ngưỡng, bằng chứng và người xác nhận.

### 4.4. Có thẩm quyền thực chất

Người quyết định phải có quyền cho phép tiếp tục, yêu cầu xử lý hoặc chuyển cấp. Nếu cổng chỉ mang tính khuyến nghị mà không có cơ chế xử lý bất đồng, các phát hiện có thể bị bỏ qua.

### 4.5. Không biến cổng thành thủ tục hình thức

Bằng chứng cần hỗ trợ quyết định. Không nên yêu cầu tài liệu chỉ để đủ biểu mẫu nếu không giúp hiểu rủi ro hoặc xác minh kiểm soát.

### 4.6. Có khả năng theo dõi sau quyết định

Quyết định có điều kiện cần được quản lý đến khi điều kiện hoàn thành. Cần có chủ sở hữu, thời hạn, cảnh báo và hậu quả khi không đáp ứng.

### 4.7. Tích hợp vào quy trình dự án hiện có

Cổng nên gắn với giai đoạn đầu tư, kiến trúc, phát triển, kiểm thử và phát hành mà tổ chức đã sử dụng. Nhóm dự án không nên phải duy trì hai bộ quy trình tách rời nếu có thể tích hợp trách nhiệm và bằng chứng.

## 5. Xác định dự án và thay đổi nào cần risk gate

Không phải mọi công việc đều cần cùng một mức kiểm soát. Tổ chức nên định nghĩa tiêu chí kích hoạt dựa trên tác động và mức độ thay đổi.

Các yếu tố kích hoạt có thể gồm:

- Dự án tạo sản phẩm hoặc dịch vụ mới.
- Xử lý dữ liệu cá nhân, dữ liệu nhạy cảm, dữ liệu tài chính hoặc dữ liệu trọng yếu.
- Tích hợp hệ thống với đối tác, nhà cung cấp hoặc mạng bên ngoài.
- Thay đổi kiến trúc, nền tảng, vùng lưu trữ hoặc mô hình triển khai.
- Sử dụng AI, tự động hóa hoặc xử lý dữ liệu theo cách mới.
- Mở rộng cho số lượng người dùng hoặc khách hàng lớn hơn.
- Thay đổi cơ chế xác thực, phân quyền hoặc tài khoản đặc quyền.
- Có yêu cầu pháp lý, hợp đồng hoặc giấy phép mới.
- Dịch vụ có yêu cầu cao về tính sẵn sàng, khôi phục hoặc an toàn.
- Thay đổi có thể ảnh hưởng đến hệ thống sản xuất hoặc hoạt động trọng yếu.
- Sử dụng nhà cung cấp mới hoặc thay đổi quyền truy cập của nhà cung cấp.
- Có phát hiện nghiêm trọng từ sự cố, kiểm toán hoặc kiểm thử.

### Phân tầng dự án

Có thể chia thành các nhóm để điều chỉnh độ sâu:

| Nhóm | Đặc điểm | Cách áp dụng cổng |
|---|---|---|
| Rủi ro thấp | Thay đổi nhỏ, không mở rộng dữ liệu hoặc quyền, phạm vi giới hạn | Cổng rút gọn hoặc xác nhận theo checklist |
| Rủi ro trung bình | Có thay đổi quy trình, tích hợp hoặc dữ liệu nội bộ | Cổng tại thiết kế, kiểm thử và trước phát hành |
| Rủi ro cao | Dữ liệu nhạy cảm, hệ thống trọng yếu, nhà cung cấp quan trọng hoặc kết nối bên ngoài | Đánh giá chuyên sâu, nhiều cổng và phê duyệt liên chức năng |
| Rủi ro rất cao/trọng yếu | Có thể ảnh hưởng lớn đến khách hàng, nghĩa vụ bắt buộc, hoạt động thiết yếu hoặc an toàn | Cổng chính thức, chuyển cấp lãnh đạo và điều kiện không được bỏ qua |

Tiêu chí phân tầng phải được tổ chức phê duyệt. Không nên chỉ dựa vào ngân sách hoặc thời lượng dự án; một thay đổi nhỏ về quyền quản trị hoặc dữ liệu có thể tạo ra rủi ro lớn.

## 6. Vòng đời dự án và các cổng rủi ro

Một mô hình tham khảo có thể đặt cổng tại sáu giai đoạn. Tổ chức có thể gộp hoặc tách cổng tùy quy mô, nhưng cần giữ các quyết định trọng yếu.

~~~text
Ý tưởng và đề xuất
       |
       v
GATE 1: Khởi tạo / sàng lọc rủi ro
       |
       v
GATE 2: Thiết kế / kiến trúc
       |
       v
GATE 3: Sẵn sàng phát triển / mua sắm
       |
       v
GATE 4: Sẵn sàng kiểm thử và xác minh
       |
       v
GATE 5: Sẵn sàng phát hành
       |
       v
GATE 6: Sẵn sàng vận hành / chuyển giao
       |
       v
Theo dõi sau phát hành và quản lý thay đổi
~~~

| Cổng | Câu hỏi chính | Quyết định được hỗ trợ |
|---|---|---|
| Gate 1 – Khởi tạo | Dự án có rủi ro hoặc nghĩa vụ nào cần quản lý ngay từ đầu? | Có tiếp tục lập kế hoạch và bố trí nguồn lực không? |
| Gate 2 – Thiết kế | Kiến trúc và phương án xử lý có kiểm soát được rủi ro chính không? | Có chốt thiết kế hoặc cần thay đổi không? |
| Gate 3 – Phát triển/mua sắm | Điều kiện bảo mật, nhà cung cấp và trách nhiệm đã được đưa vào kế hoạch/hợp đồng chưa? | Có cho phép xây dựng, mua sắm hoặc tích hợp không? |
| Gate 4 – Kiểm thử | Các kiểm soát quan trọng đã triển khai và có thể kiểm chứng chưa? | Có đủ điều kiện vào giai đoạn kiểm thử/nghiệm thu không? |
| Gate 5 – Phát hành | Rủi ro trọng yếu, lỗ hổng, nghĩa vụ và điều kiện phát hành đã được xử lý chưa? | Có được phát hành không? |
| Gate 6 – Vận hành | Chủ sở hữu, giám sát, ứng phó, khôi phục và hỗ trợ đã sẵn sàng chưa? | Có chuyển giao và vận hành chính thức không? |

Một số dự án có thể kết hợp Gate 4 và Gate 5 nếu chu kỳ ngắn. Tuy nhiên, kiểm thử kỹ thuật và quyết định phát hành vẫn cần được ghi nhận rõ để tránh hiểu rằng việc hoàn tất kiểm thử tự động đồng nghĩa với việc được phép đưa vào sản xuất.

## 7. Gate 1 – Sàng lọc rủi ro khi khởi tạo

Mục tiêu của cổng đầu tiên là xác định dự án có thể ảnh hưởng đến tài sản, dữ liệu, hệ thống, khách hàng và nghĩa vụ nào. Đây là thời điểm thích hợp để đưa chi phí và nguồn lực an ninh vào kế hoạch.

Các nội dung cần làm rõ:

- Mục tiêu kinh doanh, chủ sở hữu và phạm vi dự án.
- Loại dữ liệu được thu thập, tạo ra, lưu trữ hoặc chia sẻ.
- Hệ thống, quy trình và dịch vụ bị ảnh hưởng.
- Đối tượng người dùng và bên thứ ba.
- Luồng dữ liệu và kết nối dự kiến.
- Nghĩa vụ pháp lý, hợp đồng và chính sách có thể áp dụng.
- Tác động nếu xảy ra mất bí mật, toàn vẹn hoặc sẵn sàng.
- Các phụ thuộc và giả định quan trọng.
- Mức rủi ro sơ bộ và nhu cầu đánh giá chuyên sâu.

### Bằng chứng đầu vào

- Đề xuất dự án hoặc business case.
- Mô tả sản phẩm/dịch vụ và người dùng.
- Sơ đồ hệ thống hoặc luồng dữ liệu sơ bộ.
- Danh sách dữ liệu và tài sản ban đầu.
- Sàng lọc nghĩa vụ tuân thủ.
- Đánh giá tác động sơ bộ.
- Danh sách nhà cung cấp và phụ thuộc.

### Tiêu chí quyết định

Có thể cho phép dự án tiếp tục lập kế hoạch nếu đã có chủ sở hữu, phạm vi sơ bộ, nhóm rủi ro chính và kế hoạch đánh giá. Nếu chưa biết dữ liệu nào sẽ được xử lý hoặc chưa xác định ai chịu trách nhiệm, cần yêu cầu làm rõ trước khi chốt kiến trúc hoặc ký cam kết bên ngoài.

Gate 1 không nhất thiết yêu cầu mọi rủi ro đã được xử lý. Mục đích là bảo đảm rủi ro được nhận diện đủ sớm và có kế hoạch quản lý.

## 8. Gate 2 – Rà soát thiết kế và kiến trúc

Ở cổng thiết kế, nhóm cần chứng minh kiến trúc dự kiến có khả năng đáp ứng mục tiêu kiểm soát và nghĩa vụ. Đây là giai đoạn quan trọng vì nhiều quyết định về lưu trữ, tích hợp, quyền truy cập và nhà cung cấp sẽ khó thay đổi sau khi triển khai.

Các nội dung thường được xem xét:

- Kiến trúc ứng dụng, hạ tầng, mạng và môi trường.
- Phân loại dữ liệu, luồng dữ liệu và vị trí xử lý.
- Xác thực, phân quyền, quản lý danh tính và tài khoản đặc quyền.
- Mã hóa, quản lý khóa và bảo vệ bí mật.
- Ghi nhật ký, giám sát và khả năng truy vết.
- Sao lưu, khôi phục, tính sẵn sàng và khả năng phục hồi.
- Phân tách môi trường và quản lý thay đổi.
- Tích hợp API và kết nối bên ngoài.
- Phụ thuộc nhà cung cấp và trách nhiệm theo mô hình dịch vụ.
- Yêu cầu riêng tư, lưu giữ, xóa và xử lý dữ liệu.
- Mô hình đe dọa và các kịch bản rủi ro quan trọng.

### Kết quả cần có

- Sơ đồ kiến trúc được rà soát.
- Danh sách rủi ro thiết kế và phương án xử lý.
- Mục tiêu kiểm soát và kiểm soát dự kiến.
- Quyết định về dữ liệu, vị trí lưu trữ và quyền truy cập.
- Yêu cầu bảo mật đưa vào backlog hoặc đặc tả.
- Danh sách vấn đề cần xử lý trước khi triển khai.

Nếu kiến trúc chưa đáp ứng một yêu cầu, nhóm cần sửa thiết kế, đề xuất kiểm soát bù trừ hoặc trình đánh giá rủi ro theo thẩm quyền. Không nên coi việc ghi nhận một rủi ro trong tài liệu là bằng chứng rủi ro đã được xử lý.

## 9. Gate 3 – Sẵn sàng phát triển, mua sắm và tích hợp

Trước khi bắt đầu phát triển hoặc ký kết với nhà cung cấp, tổ chức cần bảo đảm yêu cầu an ninh được chuyển vào công việc và thỏa thuận thực tế.

Các câu hỏi cần xem xét:

- Yêu cầu bảo mật đã được đưa vào user story, tiêu chí nghiệm thu hoặc yêu cầu kỹ thuật chưa?
- Trách nhiệm giữa nhóm dự án và nhà cung cấp đã rõ chưa?
- Hợp đồng có quy định quyền truy cập, xử lý dữ liệu, thông báo sự cố, hỗ trợ và chấm dứt không?
- Nhà cung cấp đã được thẩm định theo mức độ rủi ro chưa?
- Môi trường phát triển có dữ liệu thật hoặc bí mật sản xuất không?
- Quy trình quản lý mã nguồn, thư viện, pipeline và bí mật đã được thiết kế chưa?
- Có tiêu chí kiểm thử bảo mật và nghiệm thu không?
- Các yêu cầu tuân thủ đã được chuyển thành đầu việc có chủ sở hữu chưa?

### Bằng chứng

- Yêu cầu bảo mật trong backlog hoặc đặc tả.
- Đánh giá nhà cung cấp và hồ sơ rủi ro bên thứ ba.
- Hợp đồng, phụ lục bảo mật và thỏa thuận xử lý dữ liệu.
- Tiêu chí nghiệm thu và kế hoạch kiểm thử.
- Quy trình quản lý mã nguồn, cấu hình và bí mật.
- Phân công control owner, operator và risk owner.

Nếu hợp đồng chưa được rà soát hoặc chưa có thỏa thuận về dữ liệu, nhóm cần xử lý trước khi chia sẻ dữ liệu hoặc cấp quyền cho nhà cung cấp. Nếu chỉ còn một điều kiện hành chính ít ảnh hưởng, có thể xem xét cho phép có điều kiện với người chịu trách nhiệm và thời hạn cụ thể.

## 10. Gate 4 – Sẵn sàng kiểm thử và xác minh

Cổng này kiểm tra xem sản phẩm hoặc hệ thống đã đủ hoàn thiện để tiến hành các hoạt động xác minh có ý nghĩa hay chưa. Không nên dùng kiểm thử bảo mật thay cho việc hoàn thiện thiết kế hoặc cấu hình cơ bản.

Nội dung cần xem xét:

- Các kiểm soát chính đã được triển khai trong môi trường phù hợp.
- Cấu hình bảo mật có baseline và được quản lý phiên bản.
- Dữ liệu kiểm thử được kiểm soát và không làm lộ dữ liệu thật không cần thiết.
- Tài khoản kiểm thử và quyền đặc quyền được giới hạn.
- Nhật ký và công cụ giám sát có thu thập được dữ liệu cần thiết.
- Kế hoạch kiểm thử chức năng, bảo mật và hiệu năng đã được phê duyệt.
- Lỗ hổng từ thành phần phụ thuộc và thư viện được quản lý.
- Các kịch bản rủi ro trọng yếu có thủ tục kiểm thử tương ứng.
- Có quy trình ghi nhận, phân loại và khắc phục phát hiện.

### Phương pháp xác minh có thể dùng

- Rà soát cấu hình và kiến trúc.
- Kiểm thử quyền truy cập và phân tách nhiệm vụ.
- Kiểm tra bảo mật ứng dụng và API.
- Kiểm thử lỗ hổng theo phạm vi được phê duyệt.
- Kiểm tra mã nguồn hoặc thành phần phụ thuộc khi phù hợp.
- Kiểm tra ghi nhật ký và cảnh báo.
- Kiểm thử sao lưu và khôi phục.
- Diễn tập xử lý sự cố hoặc kiểm tra quy trình.
- Đánh giá nhà cung cấp và tích hợp.

Kết quả kiểm thử cần được phân loại theo mức độ, gắn với tài sản và rủi ro, có chủ sở hữu và thời hạn khắc phục. Các vấn đề chưa được xử lý cần được đưa vào hồ sơ quyết định ở Gate 5.

## 11. Gate 5 – Sẵn sàng phát hành

Đây là cổng có ảnh hưởng trực tiếp đến quyết định đưa sản phẩm hoặc thay đổi vào sử dụng. Cần đánh giá tổng thể thay vì chỉ nhìn vào một báo cáo kiểm thử.

### Các nhóm tiêu chí

| Nhóm | Câu hỏi cần xác minh | Bằng chứng điển hình |
|---|---|---|
| Rủi ro | Rủi ro trọng yếu đã được xử lý hoặc chấp nhận đúng thẩm quyền chưa? | Risk register, đánh giá rủi ro còn lại, quyết định |
| Lỗ hổng | Phát hiện nghiêm trọng đã được khắc phục hoặc có quyết định phù hợp chưa? | Báo cáo kiểm thử, ticket và kết quả kiểm tra lại |
| Danh tính và quyền | Quyền truy cập, tài khoản đặc quyền và tài khoản dịch vụ đã được kiểm soát chưa? | Danh sách quyền, phê duyệt và kết quả rà soát |
| Dữ liệu | Phân loại, mã hóa, lưu giữ, xóa và luồng dữ liệu đã được xác minh chưa? | Data flow, cấu hình và hồ sơ phê duyệt |
| Tuân thủ | Nghĩa vụ pháp lý, hợp đồng và chính sách đã được xem xét chưa? | Compliance mapping, ý kiến chuyên môn và bằng chứng |
| Giám sát | Nhật ký, cảnh báo và quy trình xử lý có sẵn sàng không? | Cấu hình giám sát, kiểm thử cảnh báo và runbook |
| Khôi phục | Sao lưu, RTO/RPO và phương án phục hồi đã được kiểm thử phù hợp chưa? | Kết quả kiểm thử khôi phục |
| Vận hành | Có chủ sở hữu dịch vụ, người trực, hỗ trợ và quy trình thay đổi không? | Service acceptance, RACI, runbook |
| Nhà cung cấp | Các phụ thuộc và điều kiện bên thứ ba đã được đáp ứng chưa? | Hồ sơ thẩm định, hợp đồng và xác nhận |
| Truyền thông | Người dùng và bộ phận hỗ trợ đã được hướng dẫn về thay đổi chưa? | Kế hoạch truyền thông và đào tạo |

### Điều kiện không nên bỏ qua

Một số điều kiện có thể được xác định là bắt buộc theo luật, hợp đồng, chính sách hoặc quyết định quản trị. Ví dụ: thiếu phê duyệt xử lý dữ liệu bắt buộc, phát hiện lỗ hổng nghiêm trọng chưa có biện pháp bảo vệ, hoặc chưa có chủ sở hữu vận hành cho dịch vụ trọng yếu.

Các điều kiện này cần được phân loại từ trước. Không nên đến cuộc họp phát hành mới tùy tiện quyết định điều gì là “bắt buộc”. Nếu có đề xuất ngoại lệ, phải xác minh ngoại lệ có hợp lệ với nguồn yêu cầu hay không và ai có thẩm quyền chấp nhận phần rủi ro còn lại.

## 12. Gate 6 – Sẵn sàng vận hành và chuyển giao

Phát hành thành công chưa đảm bảo dịch vụ được quản lý tốt trong dài hạn. Trước khi chuyển giao cho vận hành, cần xác nhận các kiểm soát có người thực hiện, dữ liệu giám sát có nơi tiếp nhận và rủi ro còn lại có người theo dõi.

Các nội dung cần có:

- Chủ sở hữu dịch vụ, tài sản, rủi ro và kiểm soát được chỉ định.
- RACI và kênh chuyển cấp được xác nhận.
- Runbook, playbook và tài liệu vận hành sẵn sàng.
- Giám sát, cảnh báo và nhật ký được chuyển cho đội trực.
- Quy trình ứng phó sự cố và liên hệ khẩn cấp được cập nhật.
- Sao lưu, khôi phục và kiểm thử định kỳ có lịch.
- Quản lý lỗ hổng, bản vá và thay đổi có trách nhiệm.
- Hợp đồng, SLA và liên hệ nhà cung cấp được bàn giao.
- Ngoại lệ, phát hiện và hành động còn mở có chủ sở hữu và thời hạn.
- KPI/KRI/KCI và lịch báo cáo được thiết lập.
- Nhóm vận hành được đào tạo và có quyền truy cập phù hợp.

Nếu chưa có người nhận trách nhiệm vận hành hoặc chưa có khả năng giám sát sự cố, cần xem xét hoãn chuyển giao, giới hạn phạm vi phát hành hoặc áp dụng biện pháp tạm thời được phê duyệt.

## 13. Tiêu chí và trạng thái quyết định tại mỗi gate

Tổ chức cần thống nhất trạng thái quyết định để tránh mỗi nhóm hiểu khác nhau.

| Trạng thái | Ý nghĩa | Điều kiện |
|---|---|---|
| Go / Pass | Được phép chuyển giai đoạn | Tiêu chí bắt buộc đáp ứng, bằng chứng đủ và rủi ro trong giới hạn |
| Conditional Go | Được tiếp tục với điều kiện cụ thể | Vấn đề còn lại có thể quản lý, không vi phạm điều kiện không thể miễn trừ, có chủ sở hữu và thời hạn |
| Hold / Pending | Chưa quyết định | Thiếu bằng chứng hoặc thông tin quan trọng; cần bổ sung trước khi quyết định |
| Rework | Cần sửa thiết kế hoặc thực hiện lại công việc | Tiêu chí chưa đạt và cần thay đổi trước khi đánh giá lại |
| No-Go / Fail | Không được chuyển giai đoạn hoặc phát hành | Rủi ro/điều kiện không thể chấp nhận hoặc không có phương án hợp lệ |
| Exception approved | Có ngoại lệ được phê duyệt theo quy trình | Căn cứ, phạm vi, thời hạn, kiểm soát bù trừ và thẩm quyền hợp lệ |

Conditional Go không có nghĩa là mọi vấn đề đều có thể để lại sau. Điều kiện cần nêu rõ hành động, người phụ trách, thời hạn, bằng chứng và hậu quả nếu không hoàn thành. Với rủi ro trọng yếu, có thể yêu cầu hoàn thành trước khi mở rộng người dùng hoặc trước khi đưa dữ liệu thật vào hệ thống.

Exception approved cũng không tự động hợp thức hóa việc không đáp ứng nghĩa vụ pháp lý hoặc hợp đồng bắt buộc. Phải xác định nguồn yêu cầu có cho phép ngoại lệ hay không và giới hạn thẩm quyền của người phê duyệt.

## 14. Xây dựng tiêu chí go/no-go có thể kiểm chứng

Một tiêu chí tốt phải mô tả trạng thái cần đạt, phạm vi, cách xác minh và ngưỡng chấp nhận. Tránh các câu như “đã bảo đảm an ninh” hoặc “đã rà soát đầy đủ”.

Có thể sử dụng cấu trúc:

**Đối tượng + kết quả cần đạt + phạm vi + phương pháp/bằng chứng + ngưỡng + người xác nhận.**

Ví dụ:

| Tiêu chí chung chưa đủ rõ | Tiêu chí có thể kiểm chứng |
|---|---|
| Quyền truy cập an toàn | 100% tài khoản đặc quyền trong phạm vi có chủ sở hữu, phê duyệt hợp lệ và cơ chế xác thực theo tiêu chuẩn đã phê duyệt |
| Đã kiểm thử bảo mật | Các kịch bản kiểm thử trong kế hoạch đã hoàn thành; phát hiện được phân loại; lỗ hổng ở mức không được phép phát hành đã được xử lý và kiểm tra lại |
| Có sao lưu | Các hệ thống trọng yếu trong phạm vi có lịch sao lưu, kết quả theo dõi và kiểm thử khôi phục đáp ứng mục tiêu đã phê duyệt |
| Đã rà soát tuân thủ | Nghĩa vụ áp dụng được xác định, gắn chủ sở hữu và kiểm soát; khoảng trống trọng yếu có quyết định và kế hoạch xử lý |
| Có giám sát | Nguồn nhật ký trọng yếu được tích hợp, cảnh báo thử nghiệm được tiếp nhận và có người chịu trách nhiệm phản hồi |
| Nhà cung cấp đã được duyệt | Thẩm định theo mức rủi ro hoàn tất, điều khoản bắt buộc được ký và trách nhiệm kiểm soát được ghi nhận |

Các ngưỡng định lượng phải được xác định theo chính sách và rủi ro của tổ chức. Không nên dùng một tỷ lệ chung cho mọi hệ thống. Một tài khoản đặc quyền chưa được kiểm soát có thể nghiêm trọng hơn nhiều tài khoản thông thường đã hoàn tất rà soát.

## 15. Tích hợp risk gate với risk register và control framework

Risk gate cần sử dụng cùng hệ thống định danh và thông tin quản trị với hồ sơ rủi ro và kiểm soát của tổ chức. Nếu mỗi giai đoạn dùng một bảng riêng không liên kết, thông tin dễ bị mất khi bàn giao.

Mỗi rủi ro của dự án nên có:

- Risk ID và mô tả kịch bản.
- Tài sản, quy trình và mục tiêu kinh doanh bị ảnh hưởng.
- Khả năng, tác động và mức rủi ro.
- Khẩu vị hoặc giới hạn áp dụng.
- Biện pháp ứng phó.
- Control ID và mục tiêu kiểm soát.
- Control owner và risk owner.
- Bằng chứng, trạng thái và kết quả kiểm tra.
- Rủi ro còn lại và quyết định liên quan.
- Gate mà rủi ro cần được xem xét.

Một kiểm soát có thể hỗ trợ nhiều rủi ro; một rủi ro có thể cần nhiều kiểm soát. Cần duy trì quan hệ truy vết thay vì sao chép thông tin mà không có mã tham chiếu.

~~~text
Project / Product
      |
      +--> Asset and Data Inventory
      |
      +--> Risk Register
      |       |
      |       +--> Risk Treatment
      |               |
      |               +--> Control Objectives / Controls
      |                        |
      |                        +--> Evidence and Monitoring
      |
      +--> Compliance Obligations
      |
      +--> Gate Decision
              |
              +--> Conditions / Exceptions
              |
              +--> Residual Risk Acceptance
              |
              +--> Next Gate / Release / Operation
~~~

Khi rủi ro thay đổi, thông tin cần được cập nhật trong risk register và đưa vào cổng tiếp theo. Không nên giữ nguyên đánh giá ban đầu nếu phạm vi, kiến trúc hoặc mối đe dọa đã thay đổi.

## 16. Vai trò và thẩm quyền ra quyết định

Risk gate là hoạt động liên chức năng. Người chuẩn bị hồ sơ không nhất thiết là người quyết định; người vận hành kiểm soát cũng không tự động có quyền chấp nhận rủi ro.

| Vai trò | Trách nhiệm |
|---|---|
| Sponsor/chủ đầu tư | Bảo đảm mục tiêu, nguồn lực và quyết định kinh doanh; xử lý vấn đề vượt thẩm quyền dự án |
| Project manager | Tổ chức lịch gate, tổng hợp đầu vào, theo dõi điều kiện và điều phối hành động |
| Product owner/business owner | Xác nhận nhu cầu, dữ liệu, tác động khách hàng và tiêu chí chấp nhận |
| Risk owner | Đánh giá và chịu trách nhiệm về rủi ro trong phạm vi được giao |
| Control owner | Xác nhận thiết kế, triển khai, vận hành và bằng chứng của kiểm soát |
| An ninh thông tin | Tư vấn rủi ro, rà soát kiến trúc, yêu cầu và bằng chứng |
| Pháp chế/tuân thủ | Xác minh nghĩa vụ và điều kiện pháp lý, hợp đồng |
| Kiến trúc sư/nhóm kỹ thuật | Cung cấp kiến trúc, luồng dữ liệu, cấu hình và phương án kỹ thuật |
| QA/kiểm thử | Cung cấp kết quả kiểm thử và trạng thái phát hiện |
| Vận hành/SRE | Xác nhận khả năng giám sát, hỗ trợ, khôi phục và tiếp nhận dịch vụ |
| Quản lý nhà cung cấp | Xác nhận thẩm định, hợp đồng, phụ thuộc và trách nhiệm bên thứ ba |
| Người có thẩm quyền phê duyệt | Quyết định Go, Conditional Go, Hold hoặc No-Go theo chính sách |

### RACI minh họa cho Gate 5

| Hoạt động | Project manager | Business owner | Security | Risk owner | Legal/Compliance | Approver |
|---|---|---|---|---|---|---|
| Chuẩn bị hồ sơ gate | A/R | C | C | C | C | I |
| Xác nhận mục tiêu nghiệp vụ | C | A/R | I | C | I | I |
| Đánh giá kiểm soát an ninh | C | C | R | A | C | I |
| Xác minh nghĩa vụ áp dụng | C | C | C | I | A/R | I |
| Đánh giá rủi ro còn lại | C | C | C | A/R | C | I |
| Đề xuất quyết định | R | C | C | C | C | A |
| Theo dõi điều kiện | A/R | R | R | R | C | I |

RACI phải được điều chỉnh theo mô hình quản trị thực tế. Mỗi quyết định cần có một người hoặc cấp chịu trách nhiệm giải trình cuối cùng. Nếu tổ chức quy định một số rủi ro phải được cấp cao hơn chấp nhận, project sponsor không thể tự phê duyệt thay.

## 17. Quy trình tổ chức một buổi risk gate

Một buổi gate hiệu quả cần được chuẩn bị trước, có tiêu chí và hồ sơ đầu vào thống nhất.

### Trước cuộc họp

- Xác định cổng, mục tiêu và phạm vi quyết định.
- Gửi tiêu chí và yêu cầu bằng chứng cho nhóm dự án.
- Thu thập risk register, trạng thái kiểm soát, kết quả kiểm thử và nghĩa vụ.
- Xác nhận người có thẩm quyền và các vai trò cần tham gia.
- Làm rõ vấn đề chưa hoàn thành, phụ thuộc và ngoại lệ.
- Đánh dấu các điều kiện bắt buộc và vấn đề cần chuyển cấp.

### Trong cuộc họp

1. Xác nhận phạm vi và thay đổi kể từ gate trước.
2. Xem xét rủi ro mới và thay đổi mức rủi ro.
3. Đánh giá tiêu chí bắt buộc và bằng chứng.
4. Xem các phát hiện chưa đóng và tác động.
5. Xem xét rủi ro còn lại, phương án và thẩm quyền chấp nhận.
6. Thảo luận điều kiện tiếp tục, giới hạn hoặc phương án quay lui.
7. Đưa ra quyết định và xác định người chịu trách nhiệm.

### Sau cuộc họp

- Ghi biên bản và quyết định.
- Cập nhật risk register và danh sách điều kiện.
- Giao hành động, người phụ trách và thời hạn.
- Lưu bằng chứng và phiên bản hồ sơ đã được xem xét.
- Gửi quyết định đến các bên cần biết.
- Theo dõi điều kiện và kích hoạt lại gate nếu có thay đổi trọng yếu.

Không nên coi việc người tham dự im lặng là phê duyệt. Quyết định phải được ghi nhận rõ, đúng người và đúng thẩm quyền.

## 18. Quản lý điều kiện sau Conditional Go

Conditional Go thường được sử dụng khi còn một số công việc có thể hoàn thành sau quyết định nhưng trước một mốc rủi ro xác định. Nếu không theo dõi, điều kiện có thể bị quên hoặc bị xem như đã được miễn.

Một bản ghi điều kiện cần có:

| Trường | Nội dung |
|---|---|
| Condition ID | Mã điều kiện duy nhất |
| Gate ID | Cổng đã đưa ra điều kiện |
| Mô tả | Kết quả cần hoàn thành |
| Liên kết rủi ro/kiểm soát | Risk ID, Control ID hoặc nghĩa vụ liên quan |
| Chủ sở hữu | Người chịu trách nhiệm |
| Thời hạn | Ngày đến hạn và mốc kiểm tra |
| Bằng chứng | Dữ liệu cần cung cấp để xác minh |
| Người xác nhận | Vai trò có thẩm quyền xác nhận hoàn thành |
| Hậu quả nếu trễ | Dừng mở rộng, giới hạn chức năng, quay lui hoặc chuyển cấp |
| Trạng thái | Open, In progress, Pending validation, Closed hoặc Overdue |

Ví dụ, dự án được phép triển khai cho nhóm người dùng giới hạn với điều kiện hoàn thành kiểm thử khôi phục trước khi mở rộng toàn bộ khách hàng. Điều kiện phải ghi rõ phạm vi người dùng, giới hạn dữ liệu, ngày kiểm tra và người có quyền cho phép mở rộng.

### Khi điều kiện không hoàn thành

Cần đánh giá tác động và hành động theo cam kết ban đầu. Có thể dừng mở rộng, hạn chế chức năng, áp dụng biện pháp tạm thời, quay lui hoặc chuyển cấp. Không nên tự động gia hạn điều kiện mà không xem lại rủi ro và thẩm quyền.

## 19. Quản lý ngoại lệ và chấp nhận rủi ro tại gate

Một dự án có thể còn rủi ro sau khi đã áp dụng kiểm soát. Việc chấp nhận rủi ro cần tuân theo khẩu vị, giới hạn và thẩm quyền của tổ chức.

Hồ sơ chấp nhận rủi ro cần nêu:

- Risk ID và kịch bản cụ thể.
- Tài sản, dữ liệu và hoạt động bị ảnh hưởng.
- Nguyên nhân chưa thể xử lý đầy đủ.
- Kiểm soát hiện có và kiểm soát bù trừ.
- Khả năng, tác động và mức rủi ro còn lại.
- Phương án thay thế đã xem xét.
- Người chấp nhận và căn cứ thẩm quyền.
- Phạm vi, thời hạn và điều kiện rà soát.
- Sự kiện kích hoạt đánh giá lại.
- Kế hoạch xử lý dài hạn nếu có.

Cần phân biệt chấp nhận rủi ro với ngoại lệ kiểm soát. Ngoại lệ cho phép sai khác khỏi một yêu cầu cụ thể theo quy trình; chấp nhận rủi ro là quyết định về phần rủi ro còn lại. Một quyết định không tự động thay thế quyết định kia.

Không thể dùng biên bản gate hoặc chữ ký của sponsor để miễn trừ nghĩa vụ pháp lý, hợp đồng hoặc điều kiện bắt buộc. Nếu một yêu cầu không cho phép ngoại lệ, dự án phải đáp ứng yêu cầu hoặc thay đổi phạm vi/phương án.

## 20. Tích hợp risk gate với Agile và DevOps

Trong môi trường Agile hoặc DevOps, thay đổi được phát hành liên tục và chu kỳ ngắn. Nếu chỉ tổ chức một cuộc gate lớn trước khi phát hành, nhiều rủi ro có thể xuất hiện giữa các lần đánh giá.

Có thể tích hợp theo nhiều lớp:

### 20.1. Security requirements trong backlog

Mỗi epic, feature hoặc user story có thể gắn yêu cầu bảo mật, dữ liệu, quyền và tiêu chí nghiệm thu. Những yêu cầu quan trọng cần được định nghĩa trước khi phát triển.

### 20.2. Definition of Ready

Trước khi đưa công việc vào sprint, nhóm xác nhận đã hiểu dữ liệu, rủi ro, phụ thuộc và yêu cầu kiểm soát có liên quan. Công việc có rủi ro cao cần được tham vấn sớm.

### 20.3. Definition of Done

Một tính năng chỉ được xem là hoàn tất khi đáp ứng tiêu chí chức năng và các tiêu chí an ninh phù hợp, chẳng hạn kiểm thử quyền, nhật ký, xử lý lỗi và tài liệu vận hành.

### 20.4. Pipeline và policy checks

Có thể tự động kiểm tra cấu hình, thành phần phụ thuộc, secret, kiểm thử và một số yêu cầu triển khai. Kết quả tự động cần có quy tắc, chủ sở hữu và cách xử lý false positive hoặc ngoại lệ.

### 20.5. Cổng phát hành theo rủi ro

Thay đổi nhỏ, lặp lại và đã được kiểm soát có thể dùng cơ chế phê duyệt tự động trong giới hạn. Thay đổi lớn về dữ liệu, quyền, kiến trúc hoặc nhà cung cấp cần đánh giá bổ sung và phê duyệt phù hợp.

### 20.6. Giám sát sau triển khai

Sau phát hành, theo dõi lỗi, cảnh báo, hành vi truy cập, chỉ số và rủi ro mới. Sự kiện vượt ngưỡng có thể kích hoạt rollback, hạn chế chức năng hoặc một lần đánh giá gate mới.

Tự động hóa không thay thế trách nhiệm quản trị. Quy tắc pipeline cần được kiểm thử, quản lý thay đổi và có người chịu trách nhiệm; người có thẩm quyền vẫn cần quyết định đối với rủi ro vượt ngưỡng hoặc ngoại lệ trọng yếu.

## 21. Risk gate khi thay đổi sản phẩm hoặc hệ thống đang vận hành

Không chỉ dự án mới mới cần cổng. Thay đổi lớn trên sản phẩm đang vận hành có thể tạo ra rủi ro tương đương một dự án mới.

Các thay đổi nên kích hoạt đánh giá lại khi:

- Thêm loại dữ liệu hoặc mục đích xử lý mới.
- Thay đổi luồng dữ liệu hoặc vị trí lưu trữ.
- Mở API hoặc kết nối với đối tác mới.
- Thay đổi xác thực, phân quyền hoặc tài khoản đặc quyền.
- Thay đổi nhà cung cấp hoặc nhà thầu phụ.
- Mở rộng đáng kể số lượng người dùng.
- Thay đổi cơ chế mã hóa, khóa hoặc sao lưu.
- Chuyển nền tảng, kiến trúc hoặc môi trường.
- Xuất hiện lỗ hổng, sự cố hoặc thay đổi mối đe dọa.
- Thay đổi nghĩa vụ pháp lý hoặc điều khoản hợp đồng.

Có thể sử dụng phân loại thay đổi:

| Loại thay đổi | Cách đánh giá |
|---|---|
| Nhỏ và trong phạm vi đã phê duyệt | Rà soát theo checklist hoặc quy trình thay đổi thông thường |
| Có ảnh hưởng đến kiểm soát | Đánh giá kiểm soát liên quan và cập nhật bằng chứng |
| Thay đổi trọng yếu | Thực hiện risk assessment và gate bổ sung |
| Khẩn cấp | Theo quy trình thay đổi khẩn cấp, có kiểm soát tạm thời và đánh giá sau triển khai |

Không nên để nhãn “hotfix” hoặc “emergency change” trở thành cách bỏ qua kiểm soát. Thay đổi khẩn cấp cần cơ chế phê duyệt phù hợp và rà soát sau khi thực hiện.

## 22. Hồ sơ và bằng chứng cho mỗi risk gate

Hồ sơ cần cho phép người khác hiểu cổng đã xem xét điều gì và vì sao quyết định được đưa ra.

Một bộ hồ sơ có thể gồm:

- Gate ID, dự án, sản phẩm, giai đoạn và ngày.
- Mục tiêu, phạm vi và tiêu chí quyết định.
- Danh sách người tham gia và thẩm quyền.
- Risk register và thay đổi kể từ gate trước.
- Danh mục tài sản, dữ liệu và luồng dữ liệu.
- Nghĩa vụ tuân thủ và kết quả ánh xạ.
- Mục tiêu kiểm soát, control owner và trạng thái.
- Kết quả review, kiểm thử và đánh giá nhà cung cấp.
- Bằng chứng vận hành hoặc kiểm tra.
- Phát hiện, ngoại lệ và điều kiện chưa hoàn thành.
- Đánh giá rủi ro còn lại.
- Quyết định, căn cứ và người phê duyệt.
- Điều kiện, người phụ trách, thời hạn và bằng chứng đóng.
- Phiên bản tài liệu và lịch sử thay đổi.

### Đánh giá chất lượng bằng chứng

Bằng chứng cần:

- Liên quan trực tiếp đến tiêu chí.
- Bao phủ đúng hệ thống, dữ liệu và kỳ.
- Có nguồn, thời điểm và người xác nhận.
- Có thể kiểm tra lại và bảo toàn tính toàn vẹn.
- Đủ mới để phản ánh trạng thái hiện tại.
- Có liên kết đến phát hiện và quyết định tương ứng.

Một slide ghi “security review passed” không đủ nếu không có phạm vi, tiêu chí và kết quả. Một báo cáo kiểm thử từ tháng trước có thể không còn phù hợp nếu kiến trúc đã thay đổi đáng kể sau đó.

## 23. Chỉ số đánh giá hiệu quả của risk gate

Tổ chức nên theo dõi cả chất lượng quyết định và hiệu quả quy trình. Một số chỉ số có thể sử dụng:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ dự án thuộc diện áp dụng có gate đúng giai đoạn | Đo mức độ bao phủ |
| Tỷ lệ gate có đủ bằng chứng trước khi họp | Đo chất lượng chuẩn bị |
| Tỷ lệ điều kiện được hoàn thành đúng hạn | Đo hiệu quả theo dõi sau quyết định |
| Số điều kiện quá hạn theo mức rủi ro | Nhận diện vấn đề cần chuyển cấp |
| Số rủi ro trọng yếu được phát hiện trước phát hành | Đo khả năng phát hiện sớm |
| Số vấn đề an ninh nghiêm trọng phát hiện sau phát hành | Gợi ý khoảng trống trong gate hoặc vận hành |
| Tỷ lệ ngoại lệ có người phê duyệt đúng thẩm quyền | Đo chất lượng quản trị rủi ro |
| Thời gian trung bình xử lý điều kiện gate | Đo độ trễ và điểm nghẽn |
| Tỷ lệ gate phải đánh giá lại do thay đổi phạm vi | Theo dõi chất lượng quản lý thay đổi |
| Tỷ lệ phát hiện tái diễn ở các dự án | Nhận diện vấn đề hệ thống |

Không nên dùng số lượng rủi ro phát hiện trước phát hành như một mục tiêu tối đa hóa đơn giản. Số phát hiện tăng có thể phản ánh khả năng phát hiện tốt hơn; số phát hiện giảm có thể do kiểm soát tốt hoặc do phạm vi đánh giá thiếu. Cần kết hợp với mức độ nghiêm trọng, xu hướng sự cố, chất lượng bằng chứng và rủi ro còn lại.

## 24. Những sai lầm thường gặp khi triển khai risk gate

**Chỉ đặt một cổng ở cuối dự án.** Nhiều quyết định kiến trúc và dữ liệu đã được khóa trước đó. Cần đặt cổng sớm ở các thời điểm có quyết định quan trọng.

**Dùng cùng checklist cho mọi dự án.** Mức độ sâu cần dựa trên tài sản, dữ liệu, tác động và phụ thuộc.

**Không định nghĩa tiêu chí go/no-go.** Cổng dễ biến thành cuộc họp cảm tính nếu không có ngưỡng và bằng chứng.

**Nhầm hoàn thành tài liệu với xử lý rủi ro.** Ghi nhận rủi ro không đồng nghĩa đã giảm rủi ro.

**Để project manager tự chấp nhận mọi rủi ro.** Quyền chấp nhận cần theo khẩu vị và ma trận thẩm quyền của tổ chức.

**Dùng Conditional Go mà không có điều kiện rõ.** Mỗi điều kiện cần chủ sở hữu, thời hạn, bằng chứng và hậu quả nếu không hoàn thành.

**Bỏ qua nghĩa vụ và nhà cung cấp.** Rủi ro có thể đến từ hợp đồng, dữ liệu, nhà thầu phụ hoặc vị trí xử lý.

**Chỉ kiểm tra kỹ thuật.** Vận hành, giám sát, khôi phục, nhân sự và trách nhiệm cũng quyết định mức sẵn sàng.

**Không đánh giá lại khi phạm vi thay đổi.** Một thay đổi lớn có thể làm kết luận ở gate trước không còn đúng.

**Đóng gate mà không theo dõi sau đó.** Điều kiện chưa hoàn thành và rủi ro còn lại có thể bị bỏ quên.

## 25. Ví dụ thực hành: Risk gate cho sản phẩm quản lý khách hàng

Một doanh nghiệp triển khai sản phẩm SaaS quản lý thông tin khách hàng. Sản phẩm có cổng web, API tích hợp với hệ thống bán hàng, cơ sở dữ liệu trên nền tảng đám mây và nhà cung cấp hỗ trợ vận hành. Dữ liệu gồm thông tin liên hệ, lịch sử giao dịch và ghi chú hỗ trợ. Dự án dự kiến phát hành cho một nhóm khách hàng thí điểm trước khi mở rộng.

### 25.1. Gate 1 – Khởi tạo

Nhóm dự án xác định dữ liệu, người dùng, luồng tích hợp và nhà cung cấp. Rủi ro ban đầu gồm truy cập trái phép, rò rỉ dữ liệu qua API, phụ thuộc dịch vụ đám mây và gián đoạn khi chuyển đổi.

Đầu ra: danh mục dữ liệu sơ bộ, risk register, chủ sở hữu và kế hoạch đánh giá.

### 25.2. Gate 2 – Thiết kế

Nhóm kiến trúc xác định mô hình phân quyền theo vai trò, cơ chế xác thực, mã hóa, quản lý khóa, nhật ký và sao lưu. Pháp chế/tuân thủ xác minh nghĩa vụ liên quan đến dữ liệu và hợp đồng. Nhà cung cấp được đánh giá theo phạm vi quyền truy cập.

Đầu ra: kiến trúc được rà soát, mục tiêu kiểm soát, luồng dữ liệu và các rủi ro thiết kế đã có phương án.

### 25.3. Gate 3 – Phát triển và mua sắm

Yêu cầu bảo mật được đưa vào backlog và tiêu chí nghiệm thu. Hợp đồng với nhà cung cấp xác định quyền truy cập, bảo mật, thông báo sự cố, hỗ trợ và xử lý dữ liệu khi chấm dứt. Môi trường thử nghiệm dùng dữ liệu giả lập.

Đầu ra: yêu cầu, hợp đồng, phân công và kế hoạch kiểm thử được xác nhận.

### 25.4. Gate 4 – Kiểm thử

Nhóm thực hiện kiểm thử quyền, API, cấu hình, nhật ký, sao lưu và khôi phục. Các phát hiện được phân loại và giao chủ sở hữu. Một lỗ hổng nghiêm trọng trong API được phát hiện và cần khắc phục trước phát hành.

Đầu ra: báo cáo kiểm thử, kết quả khắc phục và bằng chứng kiểm tra lại.

### 25.5. Gate 5 – Phát hành thí điểm

Nhóm xác nhận các tiêu chí phát hành, bao gồm quyền truy cập, kiểm soát dữ liệu, giám sát, hỗ trợ và khôi phục. Một vấn đề mức trung bình còn mở được đánh giá là có thể quản lý trong phạm vi thí điểm với điều kiện giới hạn người dùng, tăng giám sát và hoàn thành trước khi mở rộng. Người có thẩm quyền phê duyệt điều kiện và risk owner xác nhận rủi ro còn lại theo thẩm quyền.

Đầu ra: quyết định Conditional Go, phạm vi thí điểm, điều kiện, thời hạn và người phụ trách.

### 25.6. Gate 6 – Mở rộng và vận hành

Sau giai đoạn thí điểm, nhóm kiểm tra cảnh báo, phản hồi người dùng, lỗi, kết quả rà soát quyền và việc hoàn thành điều kiện. Vận hành tiếp nhận runbook, lịch sao lưu, quy trình sự cố, danh sách liên hệ và các rủi ro còn lại.

Đầu ra: xác nhận sẵn sàng mở rộng, biên bản bàn giao và kế hoạch giám sát.

Ví dụ cho thấy một dự án có thể được phép tiếp tục trong phạm vi giới hạn khi điều kiện rõ ràng và rủi ro được quản lý đúng thẩm quyền. Tuy nhiên, việc mở rộng cần được đánh giá lại theo tiêu chí đã cam kết.

## 26. Bài tập tình huống

Một ngân hàng triển khai tính năng thanh toán mới trên ứng dụng di động. Tính năng tích hợp với đối tác thanh toán, sử dụng API mới và xử lý dữ liệu giao dịch. Dự án đã hoàn thành phần lớn chức năng nhưng còn các vấn đề:

- Đánh giá nhà cung cấp chưa bao phủ nhà thầu phụ xử lý một phần dữ liệu.
- Một phát hiện kiểm thử API mức cao chưa được kiểm tra lại sau khi sửa.
- Quy trình ứng phó sự cố chưa cập nhật đầu mối của đối tác.
- Kiểm thử khôi phục chưa bao gồm thành phần mới.
- Nhóm vận hành chưa xác nhận khả năng giám sát giao dịch bất thường.

### Nhiệm vụ

1. Xác định những gate đã hoặc cần được thực hiện.
2. Phân loại các vấn đề theo tiêu chí phát hành bắt buộc, điều kiện có thể theo dõi và thông tin cần bổ sung.
3. Xác định tài sản, rủi ro và nghĩa vụ liên quan.
4. Đề xuất bằng chứng cần có trước khi ra quyết định phát hành.
5. Xác định ai có thẩm quyền quyết định và ai chịu trách nhiệm xử lý từng vấn đề.
6. Đề xuất điều kiện nếu chỉ cho phép triển khai thí điểm giới hạn.
7. Nêu sự kiện nào cần kích hoạt đánh giá gate lại.

### Gợi ý phân tích

Tính năng xử lý giao dịch và kết nối đối tác có thể ảnh hưởng đến tài sản trọng yếu, dữ liệu khách hàng và hoạt động thanh toán. Cần xem xét lại Gate 2 về kiến trúc/phụ thuộc, Gate 3 về nhà cung cấp và hợp đồng, Gate 4 về kiểm thử, Gate 5 về phát hành và Gate 6 về vận hành.

Nhà thầu phụ cần được xác định trong phạm vi đánh giá bên thứ ba. Phát hiện API mức cao cần có kết quả kiểm tra lại và xác nhận không còn điều kiện không cho phép phát hành. Quy trình sự cố cần có đầu mối phối hợp và cơ chế thông báo phù hợp. Kiểm thử khôi phục cần bao phủ thành phần mới hoặc có căn cứ chứng minh phần phụ thuộc đã được kiểm tra. Vận hành cần chứng minh nguồn dữ liệu, cảnh báo và người trực đã sẵn sàng.

Nếu xem xét thí điểm, phải giới hạn phạm vi giao dịch và người dùng, xác định ngưỡng dừng, tăng cường giám sát, có người chịu trách nhiệm và thời hạn hoàn thành. Việc chấp nhận rủi ro cần đúng thẩm quyền; không được dùng thí điểm để bỏ qua nghĩa vụ bắt buộc hoặc phát hành với lỗ hổng không được phép.

## 27. Tự kiểm tra kiến thức

**Câu 1.** Risk gate có mục đích chính là gì?

- A. Xác nhận dự án đã hoàn thành đủ tài liệu.
- B. Tạo điểm quyết định dựa trên rủi ro, tiêu chí và bằng chứng trước khi dự án chuyển giai đoạn.
- C. Thay thế toàn bộ kiểm thử kỹ thuật.
- D. Chuyển trách nhiệm an ninh sang project manager.

Đáp án: **B**. Risk gate kết nối đánh giá rủi ro và kiểm soát với quyết định tiếp tục, dừng hoặc tiếp tục có điều kiện.

**Câu 2.** Vì sao cần đặt gate từ giai đoạn khởi tạo và thiết kế?

Đáp án gợi ý: Vì quyết định về dữ liệu, kiến trúc, nhà cung cấp và tích hợp có thể khó thay đổi về sau. Đánh giá sớm giúp xử lý rủi ro trước khi chi phí sửa đổi tăng.

**Câu 3.** Conditional Go cần có những thông tin nào?

Đáp án gợi ý: Điều kiện cụ thể, rủi ro liên quan, người phụ trách, thời hạn, bằng chứng, người xác nhận và hậu quả nếu không hoàn thành.

**Câu 4.** Báo cáo kiểm thử không có lỗ hổng nghiêm trọng có đủ để tự động cho phép phát hành không?

Đáp án: **Không**. Cần xem cả nghĩa vụ, dữ liệu, quyền, giám sát, khôi phục, vận hành, nhà cung cấp và rủi ro còn lại.

**Câu 5.** Ai có quyền chấp nhận rủi ro tại gate?

Đáp án gợi ý: Người hoặc cấp được phân quyền theo khẩu vị rủi ro và ma trận thẩm quyền của tổ chức. Project manager không mặc nhiên có quyền chấp nhận mọi rủi ro.

**Câu 6.** Khi nào cần đánh giá gate lại sau khi đã được phê duyệt?

Đáp án gợi ý: Khi thay đổi trọng yếu về phạm vi, dữ liệu, kiến trúc, nhà cung cấp, quyền, nghĩa vụ, phát hiện mới hoặc sự cố làm thay đổi giả định và mức rủi ro.

**Câu 7.** Vì sao cần lưu bằng chứng và quyết định của từng gate?

Đáp án gợi ý: Để truy vết tiêu chí đã xem xét, thông tin làm căn cứ, người phê duyệt, điều kiện và trạng thái rủi ro; hỗ trợ giám sát, bàn giao, kiểm toán và giải trình.

---

Risk gate giúp tổ chức đưa quyết định về an ninh và rủi ro vào đúng thời điểm của vòng đời dự án. Khi mỗi cổng có mục tiêu, tiêu chí kiểm chứng, thẩm quyền, bằng chứng và cơ chế theo dõi điều kiện, dự án có thể phát hiện rủi ro sớm, xử lý vấn đề trước khi mở rộng và chỉ chuyển sang giai đoạn tiếp theo khi các điều kiện cần thiết đã được đáp ứng hoặc được chấp nhận đúng thẩm quyền.
