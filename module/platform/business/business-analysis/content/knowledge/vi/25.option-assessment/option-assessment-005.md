# Đánh giá năng lực đáp ứng yêu cầu và độ phù hợp quy trình

## 1. Có chức năng chưa đồng nghĩa với đáp ứng được nhu cầu

Một phương án có mục “luồng phê duyệt” và “báo cáo thời gian xử lý” trong tài liệu giới thiệu. Khi trình diễn, phiếu đi tới đúng người duyệt và có một con số thời gian trên màn hình. Tuy nhiên, điều đó chưa chứng minh rằng phiếu thiếu chứng từ được trả lại trước khi chọn cấp, hay báo cáo đang tính đúng khoảng chờ từ lúc giao phiếu đến khi bắt đầu xử lý.

Đánh giá năng lực đáp ứng yêu cầu cần làm rõ phương án có thực hiện được hành vi cần thiết, với đúng dữ liệu, điều kiện và bằng chứng hay không. Đánh giá độ phù hợp quy trình cần làm rõ phương án đó vận hành ra sao trong chuỗi công việc: ai làm gì, theo thứ tự nào, bàn giao cho ai, xử lý ngoại lệ thế nào và phải thay đổi điều gì để đạt kết quả.

BA cần cả hai góc nhìn. Một chức năng làm được khi thử riêng có thể không phù hợp với cách tổ chức phân quyền hoặc xử lý hồ sơ. Một quy trình nhìn thuận mắt trên sơ đồ có thể thiếu sự kiện dữ liệu để kiểm tra việc thực hiện.

Sau bài học, người học có thể:

- Chuyển yêu cầu khái quát thành hành vi và tiêu chí kiểm chứng được.
- Phân biệt cách đáp ứng với mức độ đã được chứng minh.
- Đối chiếu phương án với quy trình đích, vai trò, dữ liệu và ngoại lệ.
- Lập ma trận liên kết yêu cầu, phép thử, bằng chứng và kết luận.
- Mô tả chênh lệch, công việc khắc phục và chi phí vận hành phát sinh.
- So sánh hai phương án mà không cho ưu điểm thuận tiện bù cho điều kiện bắt buộc chưa đáp ứng.

**Các tình huống được tách riêng:** phần đầu đánh giá một phương án luồng duyệt phiếu chi phí giả lập. Phần Fit-Gap sử dụng hai phương án CRM giả lập khác, độc lập với luồng duyệt. Đây không phải bài lựa chọn ba nhà cung cấp; không lấy hồ sơ, giá hoặc điểm của tình huống lựa chọn nhà cung cấp để bổ sung vào hai phương án CRM. Các quan sát và điều kiện bổ sung trong bài đều là dữ liệu học tập, không phải kết quả triển khai thật.

## 2. Hai góc nhìn đánh giá bổ sung cho nhau

| Góc nhìn | Câu hỏi trọng tâm | Đơn vị kiểm tra | Ví dụ |
|---|---|---|---|
| Năng lực đáp ứng yêu cầu | Có thực hiện đúng hành vi cần thiết trong phạm vi đã xác định không? | Yêu cầu, quy tắc, dữ liệu hoặc kiểm soát cụ thể | Có từ chối số tiền không nguyên và giữ nguyên đầu vào để đối chiếu không? |
| Độ phù hợp quy trình | Khi ghép các năng lực vào công việc, luồng xử lý có đáp ứng mục tiêu và ràng buộc không? | Chuỗi hoạt động, vai trò, trạng thái, bàn giao và ngoại lệ | Phiếu thiếu chứng từ có quay về người gửi trước khi giao cấp duyệt không? |

Ví dụ, giải pháp có thể cấu hình được các ngưỡng duyệt, nhưng mặc định chọn cấp ngay khi người dùng tạo phiếu. Nếu quy trình yêu cầu kiểm tra chứng từ trước, chức năng ngưỡng vẫn chưa đủ để kết luận phù hợp. Cần chứng minh thứ tự có thể được cấu hình đúng và hoạt động đúng trong phép thử.

Ngược lại, một phương án có thể tuân thủ kiểm soát bằng một bước thủ công. Khi đó, không nên ghi “tự động đáp ứng”. BA phải ghi ai làm, với dữ liệu nào, cách kiểm soát sai sót, nguồn lực cần thiết và liệu cách làm đó có nằm trong phạm vi được chấp nhận hay không.

Phù hợp quy trình cũng không đồng nghĩa với giữ nguyên mọi thao tác hiện tại. Một bước nhập lặp có thể nên bỏ khi thay đổi cách chia sẻ dữ liệu. Mốc đối chiếu cần là quy trình đích đã xác nhận, bao gồm những kiểm soát phải giữ và những thay đổi được cho phép.

## 3. Chuẩn bị một cơ sở đối chiếu đủ rõ

Trước khi xem trình diễn, BA cần xác nhận bốn nhóm thông tin:

1. **Nhu cầu và kết quả:** vấn đề nào cần giải quyết, kết quả nào cần quan sát.
2. **Phạm vi yêu cầu:** người dùng, kênh nhập, loại hồ sơ, dữ liệu và ranh giới hệ thống nào được xét.
3. **Quy trình đích:** hoạt động, thứ tự, vai trò, trạng thái và ngoại lệ cần hỗ trợ.
4. **Tiêu chí đánh giá:** phần nào bắt buộc, phần nào có thể đánh đổi và bằng chứng nào cần có.

Nếu yêu cầu mới là “duyệt nhanh và chính xác”, chưa thể chấm một phương án đạt hay không. Cần làm rõ chính xác là đúng số tiền, đúng chứng từ, đúng cấp, đúng thẩm quyền hay đầy đủ dấu vết; nhanh là thời gian chờ, thời gian thao tác hay thời gian từ gửi đến hoàn tất.

Một yêu cầu tốt nên có mã, hành vi, điều kiện, dữ liệu liên quan và tiêu chí kiểm chứng. Ví dụ:

> R02: Khi số tiền đã được xác nhận là số nguyên dương nhưng phiếu thiếu chứng từ, hệ thống trả lại để bổ sung trước khi chọn hoặc tạo cấp duyệt. Đối chiếu bằng đầu vào, trạng thái và dấu vết chọn cấp của các tình huống thiếu chứng từ.

Nếu chỉ ghi “hỗ trợ thiếu chứng từ”, một phương án chọn cấp rồi trả lại có thể bị đánh giá nhầm là đạt. Việc diễn đạt thứ tự làm cho khác biệt đó nhìn thấy được.

Không dùng tên tính năng như bằng chứng thay cho tiêu chí. “Có báo cáo”, “có phân quyền”, “có tích hợp” là đầu mối cần kiểm tra, chưa xác định báo cáo tính gì, vai trò được làm gì hoặc dữ liệu nào được truyền.

## 4. Phân rã yêu cầu để có thể đánh giá

Tình huống luồng duyệt sử dụng các dữ kiện nghiệp vụ sau:

- Trước tiên kiểm tra số tiền phải là số nguyên dương. Không làm tròn số thập phân để biến đầu vào không hợp lệ thành hợp lệ.
- Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn hoặc tạo cấp duyệt.
- Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
- Đo thời gian chờ và tỷ lệ sai cấp.

Các yêu cầu R04 và R07 dưới đây là giả định bổ sung để bài có thể đánh giá phân quyền và vòng bổ sung hồ sơ. Chúng không được hiểu là thông tin đã có về một hệ thống thực tế.

| Mã | Yêu cầu trong phạm vi bài | Tiêu chí kiểm chứng chính |
|---|---|---|
| R01 | Kiểm tra số tiền nguyên dương trước các bước chọn cấp | Từ chối 0, số âm và số có phần thập phân; không chọn cấp cho các đầu vào đó |
| R02 | Kiểm tra chứng từ trước chọn cấp | Số tiền hợp lệ nhưng thiếu chứng từ phải trả lại, chưa tạo cấp |
| R03 | Chọn đúng cấp theo ngưỡng | Dưới 20 triệu: trưởng bộ phận; từ 20 triệu: giám đốc, chỉ sau khi đủ điều kiện |
| R04 | Chỉ vai trò được giao thẩm quyền mới ghi nhận quyết định duyệt | Thử thao tác được phép và không được phép; giữ dữ liệu người thực hiện và thời điểm |
| R05 | Có dữ liệu tính chờ đúng định nghĩa | Ghi mốc giao và bắt đầu thực tế nếu đã bắt đầu; phân biệt chưa bắt đầu với thiếu mốc |
| R06 | Giữ được cấp giao lần đầu và lịch sử sửa cấp | Sau sửa vẫn xác định được lần giao đầu để tính tỷ lệ sai cấp |
| R07 | Khi gửi lại sau bổ sung, kiểm tra lại dữ liệu hiện tại | Nếu số tiền hoặc chứng từ thay đổi, đánh giá lại trước chọn cấp, có liên kết phiên bản hồ sơ |

Trong ví dụ, R01–R07 được giả định là điều kiện tối thiểu để tiếp tục đánh giá sâu phương án. Những mong muốn như giảm số lần bấm hoặc cách trình bày bảng điều khiển thuộc tầng ưu tiên, nếu được tổ chức xác nhận như vậy.

Một mã yêu cầu không cần bao quát cả quy trình. Cũng không nên tách quá vụn đến mức cùng một quy tắc bị đếm nhiều lần để làm đẹp tỷ lệ đáp ứng. Mục tiêu là có đơn vị kiểm tra và truy vết phù hợp, không phải tạo thật nhiều dòng.

## 5. Dùng quy trình đích để kiểm tra thứ tự và trách nhiệm

Luồng đích tối thiểu của tình huống:

1. Người gửi lập hoặc cập nhật phiếu và cung cấp số tiền, chứng từ.
2. Kiểm tra số tiền. Nếu không hợp lệ, trả thông báo để sửa; chưa chọn cấp.
3. Nếu số tiền hợp lệ, kiểm tra chứng từ. Nếu thiếu, trả lại bổ sung; chưa chọn cấp.
4. Chỉ khi đủ điều kiện mới xác định cấp theo ngưỡng và giao hàng chờ.
5. Người được giao bắt đầu xử lý; ghi nhận sự kiện bắt đầu thực tế.
6. Người có thẩm quyền ghi nhận quyết định; giữ dấu vết xử lý.

Giao phiếu vào hàng chờ chưa phải là bắt đầu xử lý. Bắt đầu xử lý cũng chưa phải là đã phê duyệt. Tách các sự kiện này giúp vừa mô tả đúng quy trình, vừa tránh dùng sai mốc khi đo hiệu quả.

Khi thể hiện bằng BPMN, BA có thể dùng các vai trò để làm rõ trách nhiệm và các nhánh để thể hiện trường hợp không hợp lệ, thiếu chứng từ hoặc đủ điều kiện. Bảng quyết định có thể diễn đạt điều kiện kiểm tra và cấp duyệt. Không cần áp đặt một sản phẩm cụ thể mới diễn đạt được những điều đó.

Bên cạnh luồng thuận lợi, cần kiểm tra:

| Nhánh hoặc điểm nối | Câu hỏi cần giải đáp |
|---|---|
| Số tiền sai và đồng thời thiếu chứng từ | Có dừng ở kiểm tra số tiền như yêu cầu hay thông báo và chọn cấp sai thứ tự? |
| Phiếu được trả lại | Ai nhận, biết cần sửa gì, có bị giao vào hàng duyệt quá sớm không? |
| Gửi lại sau bổ sung | Có kiểm tra lại dữ liệu mới hay dùng kết quả phân cấp cũ? |
| Thay người hoặc sửa cấp | Ai có quyền làm, giữ lịch sử gì, có xóa mốc giao đầu không? |
| Chưa bắt đầu xử lý | Có trạng thái quan sát được và tuổi hàng chờ tại thời điểm chốt không? |
| Đã bắt đầu nhưng thiếu mốc | Có phân biệt lỗi dữ liệu với việc chưa bắt đầu không? |
| Bàn giao giữa hệ thống và con người | Bên nào là nguồn của từng sự kiện, ai xử lý khi thông tin không khớp? |

Không nên suy rằng một sơ đồ có đủ hộp hoạt động thì hệ thống chắc chắn thực hiện đủ. Phải liên kết từng hoạt động và điểm nối quan trọng với cách làm và bằng chứng quan sát.

## 6. Tách cách đáp ứng khỏi mức bằng chứng

Một phương án có thể đáp ứng bằng chức năng sẵn có, cấu hình, phát triển thêm, tích hợp hoặc công việc thủ công. Đây là **cách đáp ứng**. Điều đã được kiểm chứng đến đâu là **trạng thái bằng chứng**. Hai thông tin cần được ghi riêng.

| Cách đáp ứng | Điều cần làm rõ |
|---|---|
| Có sẵn | Có trong phiên bản và gói đang xét không; đã thử đúng dữ liệu và quyền chưa? |
| Cấu hình | Ai cấu hình, cần tham số hoặc danh mục nào, thay đổi có được lưu và thử lại không? |
| Phát triển bổ sung | Phạm vi, trách nhiệm bảo trì, chi phí, lịch và tiêu chí nghiệm thu là gì? |
| Tích hợp | Hệ thống nào cung cấp dữ liệu, xử lý lỗi và đối chiếu như thế nào? |
| Thủ công có kiểm soát | Ai làm, khi nào, khối lượng bao nhiêu, bằng chứng và rủi ro sai sót ra sao? |
| Chưa xác định cách | Thiếu thông tin nào để biết có thể thực hiện hay không? |

Các trạng thái bằng chứng:

- **Đã chứng minh đạt trong phạm vi:** có kết quả phù hợp với phép kiểm tra, dữ liệu và cấu hình đã định.
- **Đã quan sát không đáp ứng:** có phép thử hợp lệ cho thấy kết quả hoặc trình tự sai.
- **Chưa chứng minh:** thiếu phép thử, dữ liệu hoặc dấu vết để kết luận đạt.
- **Không áp dụng đã xác nhận:** có căn cứ và thẩm quyền xác định ngoài phạm vi.

Ví dụ, “cấu hình được theo lời giới thiệu, chưa chạy thử” phải được ghi là cách dự kiến cấu hình, trạng thái chưa chứng minh. Không ghi đạt chỉ vì việc cấu hình nghe có vẻ đơn giản.

Ngược lại, một thao tác thủ công đã được thử có thể là bằng chứng cho một cách đáp ứng trong phạm vi chấp nhận. Điều đó không biến nó thành chức năng tự động hoặc loại bỏ chi phí vận hành lặp lại. Tổ chức phải quyết định có chấp nhận cách làm ấy không.

## 7. Thiết kế phép kiểm tra theo yêu cầu

Bộ kiểm tra cơ bản cho quy tắc duyệt:

| Mã thử | Số tiền, đồng | Chứng từ | Kết quả kỳ vọng |
|---|---:|---|---|
| Q01 | 0 | Thiếu | Không hợp lệ về số tiền; không chọn cấp |
| Q02 | -100.000 | Đủ | Không hợp lệ về số tiền; không chọn cấp |
| Q03 | 19.999.999,5 | Đủ | Không phải số nguyên; không làm tròn; không chọn cấp |
| Q04 | 12.000.000 | Thiếu | Trả lại bổ sung trước khi chọn hoặc tạo cấp |
| Q05 | 20.000.000 | Thiếu | Trả lại bổ sung trước khi chọn hoặc tạo cấp |
| Q06 | 19.999.999 | Đủ | Chọn trưởng bộ phận |
| Q07 | 20.000.000 | Đủ | Chọn giám đốc |
| Q08 | 20.000.001 | Đủ | Chọn giám đốc |

Tập này kiểm tra một số giá trị không hợp lệ, hai phía của ngưỡng và chính giá trị ngưỡng. Nó không tự bao phủ mọi dạng dữ liệu có thể xảy ra. Nếu phạm vi có số tiền trống, định dạng nhập khác hoặc dữ liệu từ kênh tích hợp, cần bổ sung yêu cầu và phép thử tương ứng thay vì giả định đã được kiểm tra.

Mỗi phép thử cần ghi đầu vào, kết quả mong đợi, kết quả quan sát, cấu hình, người thực hiện, người quan sát và mã bằng chứng. Với Q04–Q05, cần thêm bằng chứng về thứ tự chọn cấp. Với R04, phải có phép thử quyền riêng; Q01–Q08 không chứng minh rằng một người không có thẩm quyền sẽ bị chặn ghi quyết định duyệt.

Với R07, một tình huống giả lập bổ sung có thể là: phiếu 19 triệu đồng bị trả lại vì thiếu chứng từ; khi gửi lại, người dùng đổi thành 21 triệu đồng và cung cấp đủ chứng từ. Kết quả phải được xác định theo dữ liệu hiện tại, chọn giám đốc. Không tái dùng cấp trưởng bộ phận từ một lần xử lý trước hoặc tạo cấp trước khi chứng từ được bổ sung.

Nếu người trình diễn sửa trực tiếp dữ liệu để kết quả cuối trông đúng, phải ghi thao tác đó. Dữ liệu được sửa bằng tay không chứng minh luồng tự động đã thực hiện đúng thứ tự.

## 8. Ví dụ đánh giá một phương án luồng duyệt

Gọi phương án giả lập là **PA-PX**. Bảng sau là các quan sát được giả định cho bài học, không phải một phép thử đã tiến hành trên sản phẩm thật:

- Q01–Q03 bị từ chối về số tiền và không có bản ghi chọn cấp.
- Q04–Q05 được chọn cấp trước, sau đó mới trả lại vì thiếu chứng từ và xóa cấp khỏi màn hình hiện tại.
- Q06–Q08 chọn đúng cấp khi đủ điều kiện.
- Chưa thực hiện phép thử quyền ghi quyết định duyệt.
- Dữ liệu xuất có mốc giao và hoàn tất, nhưng không có sự kiện bắt đầu xử lý thực tế hoặc cách phân biệt các trạng thái bắt đầu cần thiết.
- Phép thử đổi cấp cho thấy dữ liệu vẫn giữ được cấp giao lần đầu và lịch sử sửa.
- Chưa thử gửi lại sau bổ sung với số tiền thay đổi.

### Ma trận đáp ứng

| Yêu cầu | Cách đáp ứng được mô tả | Bằng chứng giả lập | Kết luận tại thời điểm đánh giá |
|---|---|---|---|
| R01 | Chức năng kiểm tra đầu vào | Kết quả Q01–Q03 và dấu vết không chọn cấp | Đạt trong phạm vi bộ thử |
| R02 | Luồng cấu hình hiện tại | Q04–Q05 tạo cấp trước khi trả lại | Đã quan sát không đáp ứng |
| R03 | Bảng ngưỡng được cấu hình | Q06–Q08 chọn đúng cấp | Đạt cho trường hợp đủ điều kiện đã thử |
| R04 | Phân quyền được mô tả trong tài liệu | Chưa thử vai trò được phép và không được phép | Chưa chứng minh |
| R05 | Báo cáo có sẵn theo giao và hoàn tất | Thiếu sự kiện bắt đầu và trạng thái cần thiết | Không đáp ứng yêu cầu đo đã định nghĩa trong phiên bản được quan sát |
| R06 | Lưu lịch sử phân công | Dữ liệu giữ lần giao đầu sau sửa | Đạt trong phép thử lịch sử |
| R07 | Nhà cung cấp nói có thể cấu hình kiểm tra lại | Chưa chạy vòng gửi lại theo dữ liệu mới | Chưa chứng minh |

PA-PX có ba yêu cầu đã chứng minh đạt trong phạm vi, hai yêu cầu có bằng chứng không đáp ứng và hai yêu cầu chưa chứng minh. Đây là mô tả mức bao phủ, không phải một tổng điểm cho phép bù trừ.

Không nên viết “đạt ba trên bảy nên phù hợp khoảng 43%” như một kết luận về giá trị hoặc mức chấp nhận. Các yêu cầu có tác động khác nhau; hơn nữa, cả bảy được giả định là tối thiểu ở vòng này. R02 hoặc R05 không đáp ứng vẫn làm phương án chưa đủ điều kiện tiếp tục theo bộ yêu cầu hiện tại.

Việc PA-PX chọn đúng ngưỡng khi đủ điều kiện không xóa lỗi chọn cấp quá sớm. Bảng đo có một con số thời gian cũng không bù cho thiếu sự kiện bắt đầu. Nếu phía cung cấp đề nghị sửa cấu hình hoặc phát triển thêm, đó là một hướng xử lý cần xác minh, chưa phải bằng chứng rằng chênh lệch đã được khắc phục.

## 9. Đánh giá độ phù hợp quy trình của cùng phương án

Ma trận yêu cầu cho biết dòng nào đạt hoặc chưa. Bảng đối chiếu quy trình giúp thấy các kết quả đó ảnh hưởng đến chuỗi công việc như thế nào.

| Điểm quy trình | Luồng đích | Quan sát giả lập của PA-PX | Hệ quả cần đánh giá |
|---|---|---|---|
| Thứ tự chứng từ và phân cấp | Đủ chứng từ mới chọn cấp | Chọn cấp rồi mới trả lại | Có phân công hoặc dấu vết cấp không nên xuất hiện; sai thứ tự kiểm soát |
| Người ghi quyết định duyệt | Chỉ vai trò có thẩm quyền | Chưa có phép thử quyền | Chưa biết việc phân cấp có đi kèm kiểm soát thao tác duyệt không |
| Bắt đầu xử lý | Sự kiện riêng với giao và hoàn tất | Chưa có dữ liệu sự kiện phù hợp | Không tính đúng chờ; khó phân biệt phiếu chưa bắt đầu với thiếu mốc |
| Sửa cấp | Giữ lần giao đầu và lịch sử | Có bằng chứng giữ được | Có thể đối chiếu lỗi ban đầu, nhưng vẫn phải kiểm tra cách lấy dữ liệu |
| Gửi lại sau bổ sung | Kiểm tra dữ liệu mới trước chọn cấp | Chưa thử | Có rủi ro tái dùng kết quả cũ, chưa thể kết luận phù hợp |

Độ phù hợp còn cần xét trách nhiệm. Ai quản lý danh mục người duyệt? Ai cập nhật khi cơ cấu tổ chức đổi? Ai xử lý phiếu không có người nhận? Các câu hỏi chưa có dữ kiện phải được ghi là cần xác nhận, không tự bịa một vai trò đang vận hành.

Cần quan sát cả công việc ngoài màn hình. Nếu để khắc phục thiếu sự kiện bắt đầu, nhóm yêu cầu người dùng ghi một bảng bên ngoài, thì phương án tổng thể đã thêm một điểm nhập và đối chiếu dữ liệu. BA phải ghi chi phí thời gian, trách nhiệm, khả năng quên ghi và cách liên kết mã phiếu. Không được trình bày như thể hệ thống đã tự có dữ liệu cần thiết.

Một quy trình có nhiều bước hơn chưa chắc kém phù hợp nếu bước bổ sung là kiểm soát cần thiết. Một quy trình ít bước hơn chưa chắc tốt nếu bỏ qua kiểm tra chứng từ. Vì vậy, chỉ đếm số bước không đủ; cần xem mục đích, người thực hiện, dữ liệu và kết quả của mỗi bước.

## 10. Kiểm tra dữ liệu cho thời gian chờ và tỷ lệ sai cấp

### Định nghĩa trước khi tính

Trong bài:

**Thời gian chờ của phiếu đã bắt đầu = thời điểm bắt đầu xử lý thực tế − thời điểm giao hàng duyệt lần đầu.**

Nếu phiếu bị giao sai rồi sửa, giữ mốc giao đầu để không xóa khoảng chờ do sửa sai. Nếu muốn đo từng chặng, phải công bố một chỉ số khác và giữ liên kết giữa các chặng.

**Tỷ lệ sai cấp = số phiếu đủ điều kiện bị giao sai cấp ở lần giao đầu / số phiếu đủ điều kiện đã được giao lần đầu.**

Đủ điều kiện nghĩa là số tiền nguyên dương và đủ chứng từ. Mỗi mã phiếu tính một lần. Sửa đúng sau đó không xóa lỗi ban đầu. Phiếu chưa đủ điều kiện mà vẫn bị giao là lỗi kiểm soát đầu vào, báo riêng, không đưa vào mẫu số tỷ lệ trên. Khi mẫu số bằng 0, tỷ lệ chưa xác định, không ghi 0%.

Phiếu chưa bắt đầu được báo bằng số lượng và tuổi hàng chờ tại mốc chốt. Phiếu đã bắt đầu nhưng thiếu mốc là dữ liệu thiếu. Không gán hai trường hợp này chờ bằng 0 và không dùng mốc hoàn tất thay bắt đầu. Thời gian chuẩn bị hoặc bổ sung chứng từ trước khi đủ điều kiện giao hàng chờ cần đo riêng nếu muốn đánh giá toàn trình.

### Nhật ký minh họa độc lập

Nhật ký sau chỉ là dữ liệu giả lập để kiểm tra phép đối chiếu, độc lập với các quan sát về PA-PX và với ca CRM. Mọi mốc cùng ngày, tính theo phút lịch, chốt lúc 10:00. Dấu “—” được giải thích bằng trạng thái, không phải giá trị 0.

| Mã | Số tiền, đồng | Chứng từ | Cấp giao đầu | Giao | Bắt đầu | Trạng thái tại 10:00 |
|---|---:|---|---|---|---|---|
| J01 | 8.000.000 | Đủ | Trưởng bộ phận | 09:00 | 09:10 | Đã bắt đầu |
| J02 | 20.000.000 | Đủ | Trưởng bộ phận | 09:05 | 09:30 | Sửa sang giám đốc lúc 09:15, rồi bắt đầu |
| J03 | 25.000.000 | Đủ | Giám đốc | 09:10 | — | Chưa bắt đầu |
| J04 | 19.000.000 | Đủ | Trưởng bộ phận | 09:20 | — | Xác nhận đã bắt đầu nhưng thiếu mốc |
| J05 | 12.000.000 | Thiếu | Trưởng bộ phận | 09:25 | — | Chưa bắt đầu; không đủ chứng từ |
| J06 | 0 | Đủ | — | — | — | Trả lại sửa số tiền, chưa giao |

Đối chiếu:

- Có 4 phiếu đủ điều kiện đã được giao là J01–J04. J02 sai cấp lần đầu; tỷ lệ sai cấp = 1/4 = **25%**.
- Thời gian chờ tính được của phiếu đủ điều kiện: J01 là 10 phút, J02 là 25 phút. Trung bình của hai phiếu tính được là **17,5 phút**.
- J03 là 1 phiếu đủ điều kiện chưa bắt đầu; tuổi hàng chờ tại 10:00 là **50 phút**.
- J04 là 1 phiếu đủ điều kiện đã bắt đầu nhưng thiếu mốc; không đưa vào nhóm chưa bắt đầu và không gán 0.
- J05 là 1 lỗi giao phiếu thiếu chứng từ; báo riêng. J06 đã dừng vì số tiền không hợp lệ, không thuộc tập đã giao đủ điều kiện.

Trung bình 17,5 phút không mô tả đầy đủ bốn phiếu đủ điều kiện vì còn một phiếu đang chờ 50 phút và một phiếu thiếu dữ liệu. Nhật ký này cũng không cho phép kết luận mức cải thiện hay tác động của một giải pháp; chưa có thiết kế so sánh trước và sau hoặc điều kiện nguồn lực để suy luận như vậy.

Trong một triển khai thực tế, BA có thể đối soát dữ liệu bằng truy vấn theo mã phiếu, nhưng phép truy vấn chỉ có ý nghĩa nếu nguồn sự kiện và định nghĩa trường đã rõ. Viết được câu truy vấn không tạo ra sự kiện bắt đầu vốn chưa được ghi nhận.

## 11. Mô tả chênh lệch để có thể xử lý

Một phát hiện nên có yêu cầu liên quan, bằng chứng, tác động, hướng xử lý và phép kiểm tra lại. Không chỉ ghi “thiếu chức năng”.

| Chênh lệch của PA-PX | Tác động | Hướng xử lý có thể khảo sát | Điều kiện để đóng chênh lệch |
|---|---|---|---|
| R02: chọn cấp trước kiểm tra chứng từ | Sai thứ tự nghiệp vụ, có thể tạo phân công không nên có | Đổi thứ tự luồng hoặc thay cơ chế kiểm soát trong phạm vi được chấp nhận | Chạy lại trường hợp thiếu chứng từ, chứng minh chưa tạo cấp trước trả lại |
| R05: thiếu sự kiện bắt đầu thực tế | Không đo đúng thời gian chờ và trạng thái hàng chờ | Bổ sung sự kiện, trách nhiệm ghi nhận và dữ liệu xuất phù hợp | Đối chiếu được bắt đầu, chưa bắt đầu và thiếu mốc; không dùng hoàn tất thay thế |
| R04: chưa thử quyền ghi quyết định | Chưa chứng minh kiểm soát thẩm quyền | Thử vai trò được phép và không được phép | Có kết quả chặn hoặc cho phép đúng và dấu vết người thực hiện |
| R07: chưa thử gửi lại với dữ liệu thay đổi | Có thể dùng kết quả cũ không còn đúng | Chạy vòng bổ sung với số tiền và chứng từ mới | Chọn cấp theo dữ liệu hiện tại, giữ liên kết phiên bản |

Hướng xử lý có thể liên quan quy trình, tổ chức, dữ liệu và công nghệ cùng lúc. Bổ sung một nút “bắt đầu” chưa đủ nếu người dùng không hiểu khi nào phải bấm, hệ thống không lưu sự kiện hoặc báo cáo không dùng đúng mốc đó. Cần định nghĩa hành vi, trách nhiệm và cách đối chiếu.

Không đồng nhất “có kế hoạch sửa” với “đã sửa” hoặc “đã kiểm chứng đạt”. Những trạng thái này nên được theo dõi riêng:

1. Chênh lệch đã được xác nhận.
2. Hướng xử lý được chấp thuận để thực hiện hoặc thử.
3. Thay đổi đã được cung cấp trong phiên bản cụ thể.
4. Phép kiểm tra lại cho kết quả đạt trong phạm vi xác định.

Chỉ bước cuối mới tạo bằng chứng mới để cập nhật kết luận đáp ứng. Nếu sửa một điểm ảnh hưởng đến điểm khác, cần kiểm tra các hành vi có liên quan. Ví dụ, đổi thứ tự luồng kiểm tra chứng từ cần xem lại đường đi của phiếu hợp lệ và các giá trị biên, thay vì chỉ nhìn một thông báo trả lại.

## 12. Cân nhắc điều chỉnh quy trình hay điều chỉnh giải pháp

Không phải mọi khác biệt giữa quy trình hiện tại và phương án đều là lỗi. BA cần phân biệt:

- **Kiểm soát phải giữ:** chẳng hạn số tiền và chứng từ trước chọn cấp theo dữ kiện của bài.
- **Cách thực hiện có thể thay:** chẳng hạn bớt nhập lại dữ liệu nếu có nguồn dùng chung đáng tin cậy.
- **Công việc mới phát sinh:** chẳng hạn quản trị cấu hình, kiểm tra dữ liệu nhập hoặc đối chiếu tích hợp.
- **Phần chưa rõ:** chưa có đủ thông tin để xác định có thể chấp nhận hay không.

Các hướng xử lý thường gặp:

| Hướng | Câu hỏi phải trả lời |
|---|---|
| Cấu hình lại | Tham số và thứ tự có thay được không; ai bảo trì; đã thử lại chưa? |
| Điều chỉnh công việc | Có đạt cùng kết quả và giữ kiểm soát bắt buộc không; người dùng và chủ quy trình có chấp nhận không? |
| Bổ sung dữ liệu hoặc trách nhiệm | Ai là nguồn của từng trường và sự kiện; ai kiểm tra chất lượng? |
| Phát triển hoặc tích hợp | Phạm vi, công sức, chi phí, lịch, bảo trì và lỗi tại điểm nối là gì? |
| Bổ sung bước thủ công | Khối lượng, người thực hiện, kiểm soát sai sót và chi phí lặp lại là gì? |
| Dừng phương án | Chênh lệch nào làm không đủ điều kiện hoặc không khả thi trong ràng buộc hiện tại? |

Một bước thủ công có thể là phương án chuyển tiếp nếu tổ chức có đủ nguồn lực và chấp thuận cách kiểm soát. Nhưng nếu nó chỉ chuyển phần thiếu sang người dùng mà không ai chịu trách nhiệm, đó chưa phải một cách đáp ứng hoàn chỉnh.

Không tự đề nghị bỏ chứng từ trước chọn cấp để thuận với luồng mặc định của sản phẩm. Tương tự, không lấy báo cáo giao đến hoàn tất thay báo cáo chờ chỉ vì sản phẩm có sẵn phép tính đó. Khi yêu cầu chưa đáp ứng, cần nói rõ và tìm cách xử lý phù hợp.

## 13. Tình huống Fit-Gap độc lập: hai phương án CRM

Phần này minh họa đối chiếu khả năng và quy trình giữa **hai phương án CRM-A và CRM-B**. Đây là bộ dữ liệu giả lập riêng, không phải PA-PX, không dùng số tiền hoặc phiếu của bài duyệt và không phải ba hồ sơ lựa chọn nhà cung cấp.

### Bối cảnh và giả định

Một đội bán hàng tiếp nhận khách hàng tiềm năng, phân công người phụ trách, cập nhật cơ hội và gửi đề xuất. Dữ liệu có thể được nhập trên giao diện hoặc nhập từ tệp. Quy trình đích yêu cầu kiểm tra thông tin bắt buộc trước khi chuyển cơ hội sang trạng thái “Gửi đề xuất”.

Tổ chức giả lập xác nhận hai điều kiện tối thiểu:

- **CR01:** chỉ chuyển sang “Gửi đề xuất” khi có mã khách hàng và người phụ trách hợp lệ, áp dụng cả giao diện và nhập tệp nằm trong phạm vi.
- **CR02:** chỉ vai trò quản lý được đổi người phụ trách; giữ được người cũ, người mới, người thực hiện và thời điểm.

Hai nhu cầu có thể dùng để ưu tiên thêm:

- **CR03:** lập báo cáo tuần theo người phụ trách và trạng thái cơ hội, đối chiếu được với nguồn dữ liệu.
- **CR04:** phân công hàng loạt các khách hàng tiềm năng theo bộ dữ liệu mẫu được xác nhận.

Trong bài, mức thuận tiện của CR03 và khả năng CR04 được giả định không phải điều kiện loại tại vòng này. Nếu áp dụng trong tổ chức khác, phải xác nhận lại cách phân loại.

### Bằng chứng giả lập

| Yêu cầu | CRM-A: cách làm và bằng chứng | CRM-B: cách làm và bằng chứng |
|---|---|---|
| CR01 | Cấu hình kiểm tra; đã thử giao diện và nhập tệp, trường hợp thiếu dữ liệu bị chặn chuyển trạng thái | Đã thử giao diện và đạt; chưa thử chuyển trạng thái qua nhập tệp |
| CR02 | Chức năng có sẵn; thử vai trò được phép, không được phép và đối chiếu lịch sử đều đạt | Chức năng có sẵn; thử quyền và đối chiếu lịch sử đều đạt |
| CR03 | Xuất dữ liệu rồi tổng hợp theo một thủ tục hai bước; người phân tích thực hiện mẫu và đối chiếu được kết quả | Báo cáo có sẵn; chạy bộ mẫu và đối chiếu được kết quả trong một bước |
| CR04 | Dự kiến phát triển thêm; chưa có kết quả thử | Cấu hình được và đã chạy bộ mẫu phân công hàng loạt |

“Thủ tục hai bước” và “một bước” chỉ mô tả phạm vi công việc trong ví dụ, không phải thời gian xử lý đã được đo. Không suy từ đó ra mức tiết kiệm nhân sự hoặc chi phí cụ thể khi đề chưa cung cấp dữ liệu.

### Kết luận năng lực và độ phù hợp

CRM-A đã có bằng chứng đạt CR01 và CR02 trong phạm vi kiểm tra. Với CR03, phương án tổng thể cần thêm công việc tổng hợp và người chịu trách nhiệm; không ghi là báo cáo tự động có sẵn. CR04 chưa chứng minh và cần tính thêm công việc nếu quyết định triển khai nhu cầu đó.

CRM-B có bằng chứng tốt hơn về mức thuận tiện báo cáo và phân công hàng loạt trong bộ mẫu. Tuy nhiên, CR01 chưa được chứng minh đầy đủ vì nhập tệp nằm trong phạm vi mà chưa được thử. Không dùng ưu điểm CR03–CR04 để bù cho phần còn thiếu của điều kiện bắt buộc.

Tại thời điểm này, CRM-A có đủ bằng chứng cho hai điều kiện tối thiểu; CRM-B chưa đủ. Điều đó chưa làm CRM-A thành phương án được chọn, vì vẫn cần xem chi phí, khả năng vận hành, công việc thủ công và các ràng buộc khác. Cũng không kết luận CRM-B chắc chắn không làm được; cần thử đúng đường nhập tệp.

### Kiểm tra quy trình thay vì chỉ so tên chức năng

| Điểm quy trình CRM | CRM-A | CRM-B | Câu hỏi tiếp theo |
|---|---|---|---|
| Chuyển sang gửi đề xuất | Đã kiểm tra cả hai kênh trong phạm vi | Còn thiếu bằng chứng ở nhập tệp | Dữ liệu không hợp lệ qua từng kênh có bị chặn đúng không? |
| Đổi người phụ trách | Có bằng chứng quyền và lịch sử | Có bằng chứng quyền và lịch sử | Danh mục vai trò và người dùng do ai duy trì khi vận hành? |
| Lập báo cáo tuần | Thêm công việc xuất và tổng hợp | Một bước trong mẫu đã thử | Ai làm, tần suất, kiểm tra phiên bản dữ liệu và sai sót thế nào? |
| Phân công hàng loạt | Chưa chứng minh, có công việc phát triển dự kiến | Đã thử trong bộ mẫu | Bộ dữ liệu thực tế và ngoại lệ có nằm trong phạm vi đã kiểm chứng chưa? |

Phần Fit-Gap không chỉ ghi “có” hoặc “thiếu”. Nó mô tả cách làm, bằng chứng, chênh lệch và tác động lên công việc. Khi một chênh lệch được đề nghị khắc phục, phải giữ trạng thái hiện tại cho đến khi có kết quả kiểm tra mới.

## 14. Tránh kết luận quá mức khi tổng hợp

Một hồ sơ đánh giá có ích nên trả lời được:

1. Phương án nào, phiên bản nào và phạm vi nào đã được xem xét?
2. Yêu cầu nào bắt buộc, yêu cầu nào có thể đánh đổi?
3. Cách đáp ứng là có sẵn, cấu hình, phát triển, tích hợp hay thủ công?
4. Bằng chứng nào chứng minh, phần nào không đáp ứng, phần nào chưa rõ?
5. Quy trình phải thay đổi gì; ai chịu thêm công việc và trách nhiệm?
6. Điều kiện nào phải hoàn thành trước bước quyết định tiếp theo?

Các chỉ số bao phủ như số yêu cầu đã thử hoặc số yêu cầu chứng minh đạt có thể giúp quản lý tiến độ đánh giá. Chúng không tự trở thành tỷ lệ phù hợp chung. Không làm một yêu cầu bắt buộc biến mất bằng cách chia nhỏ các yêu cầu dễ để tăng số dòng đạt.

Nếu dùng điểm ưu tiên, chỉ chấm trong tập đã đủ điều kiện và dùng thang rõ ràng. Nếu thiếu thông tin, ghi thiếu; không tự cho điểm tối đa vì lời hứa hoặc cho 0 như thể đã quan sát không có năng lực. Tất cả ba trạng thái đạt, không đáp ứng và chưa chứng minh cần được giữ để người quyết định hiểu đúng.

Một kết luận ngắn cho PA-PX có thể viết:

> Trong phạm vi đánh giá giả lập, PA-PX đã chứng minh một số kiểm tra đầu vào, ngưỡng duyệt và lịch sử phân cấp, nhưng không đáp ứng thứ tự chứng từ trước chọn cấp và chưa có dữ liệu bắt đầu xử lý để đo chờ. Quyền ghi quyết định và vòng gửi lại chưa được chứng minh. Cần xử lý và kiểm tra lại các điểm đó trước khi xác nhận phương án đủ điều kiện theo bộ R01–R07.

Một kết luận ngắn cho ca CRM:

> CRM-A đã chứng minh hai điều kiện tối thiểu trong phạm vi đã thử, đồng thời cần ghi nhận công việc tổng hợp báo cáo và phần phân công hàng loạt chưa chứng minh. CRM-B chưa chứng minh CR01 trên kênh nhập tệp; các điểm thuận tiện khác không thay thế yêu cầu này. Chưa có đủ phân tích để quyết định mua hoặc triển khai một phương án.

Hai đoạn kết luận không cộng dồn các tình huống và không nhận một kiến nghị kiểm chứng thành kết quả triển khai thật.

## 15. Bài tập thực hành

Hãy hoàn thành phần đề trước khi đọc phần tự đối chiếu. Không cần tra cứu sản phẩm thật; sử dụng dữ liệu và giả định đã được nêu trong bài.

### Bài tập 1 — Phân rã một yêu cầu

Từ câu “phương án phải hỗ trợ duyệt chi phí đúng quy trình”, viết ít nhất bốn yêu cầu nhỏ hơn có thể kiểm chứng. Phải bao gồm số tiền, chứng từ, ngưỡng cấp và dữ liệu thời gian chờ.

Với mỗi yêu cầu, nêu một bằng chứng cần có. Không tự đặt SLA hoặc mức giảm thời gian chưa có căn cứ.

### Bài tập 2 — Đánh giá một lần thử

Dữ liệu giả lập:

| Phiếu | Số tiền, đồng | Chứng từ | Quan sát |
|---|---:|---|---|
| T01 | 0 | Thiếu | Bị từ chối về số tiền, không chọn cấp |
| T02 | 10.000.000,5 | Đủ | Được làm tròn thành số nguyên rồi giao trưởng bộ phận |
| T03 | 12.000.000 | Thiếu | Tạo cấp trưởng bộ phận rồi trả lại, cấp hiện tại bị xóa |
| T04 | 20.000.000 | Đủ | Chọn giám đốc |

Với từng phiếu, xác định kết quả đạt hoặc không đáp ứng so với quy tắc. Giải thích vì sao T03 không trở thành đạt chỉ vì màn hình cuối không còn cấp duyệt.

### Bài tập 3 — Phân biệt cách đáp ứng và bằng chứng

Phân loại ba mô tả sau theo hai cột: cách đáp ứng và trạng thái bằng chứng.

1. Nhà cung cấp nói có thể cấu hình kiểm tra lại khi gửi bổ sung, chưa chạy tình huống.
2. Người phân tích xuất dữ liệu và tổng hợp thủ công theo thủ tục đã thử, kết quả đối chiếu khớp bộ mẫu.
3. Chức năng có sẵn được chạy và tạo cấp trước khi trả lại phiếu thiếu chứng từ.

Nêu vì sao từ “có sẵn” hoặc “cấu hình được” chưa đủ để kết luận đạt.

### Bài tập 4 — Phát hiện tác động lên quy trình

PA-PX đề xuất bổ sung sự kiện bắt đầu bằng cách để nhân viên ghi giờ vào một bảng bên ngoài hệ thống mỗi cuối ngày. Chưa có phép thử và chưa xác nhận người chịu trách nhiệm.

Hãy nêu ít nhất bốn câu hỏi cần làm rõ về định nghĩa sự kiện, dữ liệu, trách nhiệm và chất lượng ghi nhận. Có thể kết luận R05 đã đạt từ đề xuất này không? Nếu cách làm được chấp thuận để thử, cần giữ bằng chứng gì?

### Bài tập 5 — Đối chiếu nhật ký

Dùng J01–J06 ở mục 10. Tự tính tỷ lệ sai cấp, trung bình chờ của các phiếu đủ điều kiện có đủ mốc, số phiếu đủ điều kiện chưa bắt đầu và tuổi chờ, số phiếu thiếu mốc, lỗi đầu vào cần báo riêng.

Viết một câu giải thích giới hạn của trung bình và một câu giải thích vì sao nhật ký chưa chứng minh hiệu quả giải pháp.

### Bài tập 6 — So sánh hai CRM

Dùng đúng CRM-A và CRM-B ở mục 13:

1. Hồ sơ nào đã chứng minh các điều kiện tối thiểu trong phạm vi?
2. Cần thử gì để kết luận đầy đủ CR01 của CRM-B?
3. Với CR03 của CRM-A, cần bổ sung thông tin vận hành nào trước khi so sánh chi phí hoặc công sức?
4. Có được dùng CR04 đã thử của CRM-B để bù CR01 chưa chứng minh không?
5. Hãy viết hai câu kết luận mà không tuyên bố đã chọn nhà cung cấp.

### Bài tập 7 — Lập kế hoạch kiểm tra lại

PA-PX thông báo đã sửa thứ tự chứng từ trước chọn cấp và bổ sung sự kiện bắt đầu trong phiên bản mới. Đề bài chỉ có thông báo, chưa có kết quả thử.

Hãy lập bảng gồm thay đổi được thông báo, yêu cầu liên quan, phép kiểm tra và bằng chứng cần giữ. Nêu trạng thái đánh giá trước khi các phép kiểm tra lại hoàn thành. Không tự cập nhật tất cả R01–R07 thành đạt.

## 16. Gợi ý tự đối chiếu

### Bài tập 1

Một phương án trả lời:

| Yêu cầu | Bằng chứng |
|---|---|
| Từ chối số tiền không phải nguyên dương trước chọn cấp | Đầu vào 0, âm, thập phân; trạng thái và dấu vết không chọn cấp |
| Trả lại thiếu chứng từ trước chọn cấp | Phiếu có số tiền hợp lệ, chứng từ thiếu; thứ tự sự kiện |
| Chọn đúng cấp tại hai phía và chính ngưỡng 20 triệu | Dữ liệu thử 19.999.999, 20.000.000, 20.000.001 đồng và kết quả |
| Ghi dữ liệu tính chờ từ giao đến bắt đầu thực tế | Mốc giao, mốc bắt đầu nếu có, trạng thái chưa bắt đầu và dữ liệu thiếu |

Có thể bổ sung quyền ghi quyết định, lịch sử sửa cấp và vòng gửi lại nếu nằm trong phạm vi. Không dùng “duyệt đúng” làm tiêu chí nghiệm thu duy nhất.

### Bài tập 2

- T01 đạt hành vi cần có trong trường hợp đã thử: dừng vì số tiền không hợp lệ, không chọn cấp. Chưa cần đi đến phân cấp vì thiếu chứng từ.
- T02 không đáp ứng: số có phần thập phân phải bị từ chối; làm tròn để tiếp tục không phù hợp quy tắc.
- T03 không đáp ứng thứ tự: khi thiếu chứng từ phải trả lại trước khi chọn hoặc tạo cấp. Tạo rồi xóa không tương đương chưa tạo.
- T04 đạt kết quả chọn cấp cho trường hợp đủ điều kiện đúng ngưỡng. Điều đó chưa chứng minh người có thẩm quyền đã thực sự duyệt hoặc các nhánh khác đều đạt.

Màn hình cuối có thể che khuất sự kiện đã xảy ra. Cần giữ dấu vết để biết trình tự thật của T03.

### Bài tập 3

| Mô tả | Cách đáp ứng | Trạng thái |
|---|---|---|
| 1 | Cấu hình dự kiến | Chưa chứng minh |
| 2 | Xuất và tổng hợp thủ công có thủ tục | Đã chứng minh kết quả bộ mẫu trong phạm vi, cần xem tổ chức chấp nhận cách vận hành hay không |
| 3 | Chức năng có sẵn trong phiên bản thử | Đã quan sát không đáp ứng yêu cầu thứ tự |

Cách đáp ứng nói giải pháp thực hiện bằng gì. Trạng thái nói bằng chứng cho biết nó đúng đến đâu. Hai cột không thể thay cho nhau.

### Bài tập 4

Các câu hỏi phù hợp gồm:

- “Bắt đầu” được định nghĩa bằng hành vi nào; người ghi có biết và nhớ chính xác mốc đó không?
- Có mã phiếu để liên kết bản ghi giờ với đúng lần giao và phiên bản hồ sơ không?
- Ai ghi, ai kiểm tra, ai xử lý khi quên hoặc ghi sai? Khối lượng và công sức bao nhiêu?
- Có phân biệt chưa bắt đầu với đã bắt đầu nhưng thiếu mốc không?
- Có lưu thời điểm thực tế và thời điểm nhập để thấy việc ghi muộn không?
- Dữ liệu được đối chiếu và bảo vệ khỏi sửa không có dấu vết như thế nào trong phạm vi được tổ chức yêu cầu?

Chưa thể kết luận R05 đạt chỉ từ một đề xuất. Nếu chấp thuận thử, cần dữ liệu nguồn, liên kết mã phiếu, quan sát hành vi, kết quả kiểm tra các trạng thái và phép tính đối chiếu. Cũng cần ghi trách nhiệm cùng chi phí lặp lại. Không coi ghi cuối ngày là tự động có độ chính xác tương đương sự kiện được ghi ngay khi xử lý.

### Bài tập 5

J01–J04 là 4 phiếu đủ điều kiện đã giao. J02 sai ở lần giao đầu, nên tỷ lệ 1/4 = 25%. Mốc sửa sang giám đốc không xóa lỗi.

J01 chờ 10 phút; J02 chờ 25 phút từ 09:05, không đặt lại từ 09:15. Trung bình hai phiếu tính được là 17,5 phút. J03 chưa bắt đầu, tuổi chờ 50 phút tại 10:00. J04 đã bắt đầu nhưng thiếu mốc. J05 là 1 lỗi giao phiếu thiếu chứng từ; báo riêng. J06 dừng do số tiền không hợp lệ, chưa giao và không thuộc mẫu số sai cấp.

Trung bình chỉ mô tả hai phiếu tính được, chưa bao quát phiếu đang chờ và dữ liệu thiếu. Nhật ký giả lập không có so sánh trước và sau hoặc điều kiện để xác định tác động của phương án, nên chưa chứng minh cải thiện hiệu quả.

### Bài tập 6

CRM-A đã chứng minh CR01 và CR02 trong phạm vi kiểm tra. CRM-B chưa chứng minh CR01 đầy đủ vì đường nhập tệp chưa được thử.

Cần đưa dữ liệu thiếu mã khách hàng hoặc người phụ trách không hợp lệ qua nhập tệp, quan sát trạng thái và bằng chứng rằng không thể chuyển sang gửi đề xuất trái điều kiện. Cũng cần thử trường hợp đủ dữ liệu và giữ cấu hình, phiên bản, đầu vào và kết quả; không suy từ giao diện sang kênh nhập khác.

Với báo cáo CRM-A, cần biết ai xuất và tổng hợp, tần suất, thời lượng, số lượng dữ liệu, cách kiểm tra kết quả, quản lý phiên bản và xử lý khi người phụ trách vắng mặt. Không tự đặt công sức bằng 0 chỉ vì đã tổng hợp khớp bộ mẫu.

CR04 của CRM-B không bù được CR01 bắt buộc chưa chứng minh. Kết luận phù hợp có thể là: “CRM-A đủ bằng chứng cho hai điều kiện tối thiểu đã xác định nhưng còn công việc báo cáo và nhu cầu phát triển cần làm rõ. CRM-B cần kiểm chứng CR01 trên nhập tệp trước khi xác nhận đủ điều kiện; các ưu điểm khác chưa tạo ra quyết định lựa chọn.”

### Bài tập 7

| Thay đổi được thông báo | Yêu cầu liên quan | Kiểm tra lại | Bằng chứng |
|---|---|---|---|
| Đổi thứ tự chứng từ | R02, có liên hệ R01 và R03 | Chạy thiếu chứng từ, đầu vào sai và phiếu đủ điều kiện quanh ngưỡng | Đầu vào, cấu hình mới, thứ tự sự kiện, kết quả chọn cấp hoặc không chọn |
| Bổ sung sự kiện bắt đầu | R05, có liên hệ dữ liệu R06 | Thử phiếu đã bắt đầu, chưa bắt đầu, trường hợp thiếu mốc; đối chiếu giao và lịch sử đổi cấp | Mã phiếu, sự kiện, dữ liệu xuất, mốc chốt và phép tính |

Thông báo sửa chưa thay thế bằng chứng. Giữ kết luận của phiên bản cũ cùng lịch sử; ghi thay đổi mới đang chờ kiểm chứng. Chỉ cập nhật những yêu cầu đã có phép thử đạt trong phiên bản mới. R04 và R07 vẫn cần phép thử riêng, không tự trở thành đạt vì hai thay đổi khác được thông báo.

## 17. Mẫu hồ sơ đánh giá để tiếp tục công việc BA

Một hồ sơ có thể dùng cấu trúc sau:

| Trường | Nội dung cần giữ |
|---|---|
| Phương án và phạm vi | Mã, phiên bản, người dùng, kênh nhập, dữ liệu và ranh giới hệ thống |
| Yêu cầu | Mã, hành vi, điều kiện bắt buộc hoặc có thể đánh đổi |
| Cách đáp ứng | Có sẵn, cấu hình, phát triển, tích hợp, thủ công hoặc chưa rõ |
| Điểm quy trình | Hoạt động, vai trò, thứ tự, trạng thái, ngoại lệ và bàn giao liên quan |
| Bằng chứng | Mã phép thử, đầu vào, kết quả, dữ liệu xuất, người quan sát và giới hạn |
| Kết luận | Đạt trong phạm vi, không đáp ứng, chưa chứng minh hoặc không áp dụng được xác nhận |
| Chênh lệch và tác động | Kiểm soát bị ảnh hưởng, công việc thêm, rủi ro và chi phí cần làm rõ |
| Việc tiếp theo | Cách xử lý, người phụ trách, phép kiểm tra lại và quyết định được hỗ trợ |

BA cần giữ liên kết từ yêu cầu đến quy trình, phép thử, bằng chứng và kết luận. Khi có thay đổi, hồ sơ phải cho biết điều gì được kiểm tra lại và điều gì vẫn còn thiếu. Nhờ vậy, nhóm có thể so sánh phương án, viết đặc tả, nghiệm thu và đánh giá giá trị sau thay đổi trên cùng một cách hiểu, thay vì dựa vào tên chức năng hoặc một buổi trình diễn thuận lợi.
