# Kết hợp kết quả tự động với nhận xét của người đánh giá

Đánh giá chất lượng mã hiệu quả cần kết hợp hai nguồn phản hồi: kết quả tự động từ kiểm thử, phân tích mã và các điều kiện CI; cùng nhận xét của người đánh giá (reviewer) khi đọc thay đổi trong ngữ cảnh sản phẩm. Công cụ giúp kiểm tra nhất quán và nhanh chóng trên nhiều dòng mã. Con người hiểu mục tiêu của thay đổi, quy tắc nghiệp vụ, ranh giới kiến trúc và những đánh đổi mà công cụ khó suy ra. Khi hai nguồn này được nối thành một quy trình rõ ràng, người viết có thể sửa đúng vấn đề, reviewer tập trung vào quyết định quan trọng và nhóm duy trì chất lượng qua từng pull request (PR).

Kết hợp phản hồi không có nghĩa là chờ tất cả nhận xét xuất hiện rồi xử lý như một danh sách ngang hàng. Mỗi phát hiện cần được hiểu theo nguồn gốc, mức độ ảnh hưởng và người có trách nhiệm. Kết quả tự động thường là tín hiệu có thể tái tạo; nhận xét của reviewer là đánh giá có ngữ cảnh và cần trao đổi khi chưa thống nhất. Cả hai đều cần được xác minh trước khi quyết định hợp nhất.

## Hai nguồn phản hồi bổ sung cho nhau

### Kết quả tự động cho biết điều gì?

CI và công cụ phân tích có thể chạy kiểm thử, kiểm tra kiểu dữ liệu, lint, phân tích tĩnh, quét bảo mật, đo coverage và duplication, hoặc đánh giá Quality Gate. Chúng có thể kiểm tra cùng một tiêu chuẩn trên mọi PR và gắn kết quả với commit cụ thể. Khi cấu hình ổn định, nhóm dễ nhận ra thay đổi nào làm xuất hiện lỗi hoặc làm một chỉ số suy giảm.

Kết quả tự động thường trả lời các câu hỏi như:

- Có kiểm thử nào thất bại? Thất bại ở bước nào và có thể tái hiện trên commit nào?
- Rule nào phát hiện vấn đề, ở file và dòng nào?
- Phần mã mới có đáp ứng các điều kiện của Quality Gate không?
- Coverage hoặc duplication của phần thay đổi có biến động đáng kể không?
- Một vị trí có dấu hiệu rủi ro bảo mật cần người có chuyên môn xem xét không?

Tuy nhiên, công cụ chỉ đánh giá những gì được cấu hình và có thể quan sát. Test có thể không bao phủ yêu cầu nghiệp vụ; phân tích tĩnh có thể tạo false positive; một chỉ số đạt ngưỡng vẫn có thể che khuất trường hợp biên. Trạng thái CI màu xanh vì vậy là bằng chứng hữu ích, nhưng không phải kết luận rằng thay đổi chắc chắn đúng.

### Người đánh giá bổ sung điều gì?

Reviewer đọc thay đổi cùng mục đích PR, thiết kế liên quan và cách hệ thống được sử dụng. Họ có thể phát hiện vấn đề về hành vi nghiệp vụ, tính nhất quán của API, khả năng tương thích ngược, ranh giới module, trải nghiệm người dùng, khả năng vận hành hoặc cách xử lý dữ liệu mà rule tự động chưa mô hình hóa.

Nhận xét của reviewer thường trả lời những câu hỏi như:

- Thay đổi có thực hiện đúng yêu cầu và giữ các hành vi hiện có không?
- Trách nhiệm của module có rõ ràng và phù hợp với kiến trúc không?
- Các trường hợp lỗi, dữ liệu biên và tác động đến thành phần gọi đã được xử lý chưa?
- Test có kiểm tra kết quả có ý nghĩa hay chỉ chạy qua mã?
- Có cách triển khai đơn giản, dễ bảo trì hoặc an toàn hơn không?

Reviewer cũng có thể nhận ra một cảnh báo tự động không áp dụng trong ngữ cảnh cụ thể. Khi đó, nhận xét của con người giúp nhóm xác minh và ghi nhận lý do, thay vì âm thầm bỏ qua kết quả.

| Nguồn | Điểm mạnh | Giới hạn cần lưu ý |
|---|---|---|
| Kiểm thử và phân tích tự động | Lặp lại được, kiểm tra nhanh, áp dụng cùng quy tắc trên nhiều PR, chỉ ra vị trí và bằng chứng kỹ thuật. | Phụ thuộc cấu hình, dữ liệu test và khả năng mô hình hóa; có thể bỏ sót yêu cầu hoặc tạo cảnh báo sai. |
| Review của con người | Hiểu ngữ cảnh, nghiệp vụ, thiết kế, tác động liên thành phần và những đánh đổi. | Có thể khác nhau giữa reviewer, phụ thuộc thời gian và kiến thức; nhận xét có thể thiếu nhất quán nếu tiêu chí không rõ. |

## Tổ chức vòng phản hồi trong một pull request

Một vòng phản hồi có thể tổ chức theo trình tự sau. Các bước có thể diễn ra song song khi CI đang chạy, nhưng quyết định cuối cùng cần dựa trên cùng phiên bản thay đổi.

1. **Người viết mô tả thay đổi:** nêu vấn đề cần giải quyết, cách triển khai, phạm vi ảnh hưởng, cách kiểm thử và những điểm cần reviewer chú ý. PR nên liên kết ticket hoặc tài liệu yêu cầu nếu có.
2. **CI kiểm tra commit:** chạy các bước phù hợp như build, test, lint, phân tích mã và kiểm tra Quality Gate. Mỗi kết quả phải gắn với commit đã phân tích để tránh nhầm báo cáo cũ với mã mới.
3. **Reviewer đọc ngữ cảnh và diff:** trước hết hiểu mục tiêu, sau đó xem cách triển khai, các nhánh xử lý, test và những phần có rủi ro. Reviewer có thể dùng báo cáo tự động để chọn khu vực cần đọc kỹ hơn.
4. **Hai nguồn phản hồi được phân loại:** lỗi CI, cảnh báo phân tích, câu hỏi nghiệp vụ và đề xuất cải thiện được nhận diện riêng. Nhóm xác định vấn đề nào phải sửa trước khi hợp nhất, vấn đề nào cần trao đổi hoặc có thể ghi thành công việc tiếp theo.
5. **Người viết phản hồi và cập nhật:** giải thích quyết định, sửa mã, bổ sung test hoặc cung cấp bằng chứng. Sau khi có commit mới, CI chạy lại và reviewer kiểm tra phần thay đổi liên quan.
6. **Reviewer xác nhận và đưa ra quyết định:** các yêu cầu cần thiết đã được xử lý, CI của phiên bản cuối cùng đạt điều kiện và các nhận xét quan trọng đã được giải quyết. PR được chấp thuận theo quy tắc của repository.
7. **Nhóm rút kinh nghiệm:** vấn đề lặp lại được chuyển thành test, rule, hướng dẫn hoặc cải tiến quy trình phù hợp.

```text
Người viết tạo PR và nêu mục tiêu
              |
              v
      CI kiểm tra commit <--------+
              |                  |
              v                  |
    Kết quả tự động              |
              |                  |
              v                  |
   Reviewer đọc diff và ngữ cảnh |
              |                  |
              v                  |
   Phân loại, trao đổi phản hồi   |
              |                  |
              v                  |
   Người viết sửa / giải thích ---+
              |
              v
    CI và review xác nhận phiên bản mới
              |
              v
       Chấp thuận và hợp nhất
              |
              v
   Cập nhật test, rule, hướng dẫn
```

Điểm quan trọng của vòng lặp là mỗi lần sửa đều tạo ra một phiên bản mới cần được xác nhận. Nếu CI đã đạt ở commit trước nhưng người viết tiếp tục thay đổi mã, trạng thái cũ không đủ để chứng minh phiên bản mới đạt yêu cầu. Tương tự, reviewer cần xem lại phần bị ảnh hưởng sau khi có commit mới thay vì giả định nhận xét trước đó đã được giải quyết.

## Phân loại phản hồi để chọn đúng hành động

Không phải mọi thông báo đều có cùng ý nghĩa. Một cách phân loại thực tế là:

| Loại phản hồi | Ví dụ | Hành động phù hợp |
|---|---|---|
| Lỗi kiểm thử hoặc build | Unit test thất bại, biên dịch không thành công. | Xác định nguyên nhân, sửa mã hoặc test, chạy lại bước thất bại. |
| Vi phạm rule hoặc Quality Gate | Có lỗi mới ở mức nghiêm trọng, điều kiện coverage của mã mới không đạt. | Xem rule và bằng chứng, sửa vấn đề hoặc xử lý ngoại lệ theo quyền hạn đã thống nhất. |
| Cảnh báo cần xác minh | Security hotspot, cảnh báo có thể là false positive. | Kiểm tra ngữ cảnh, nhờ đúng chuyên gia nếu cần, ghi rõ kết luận và căn cứ. |
| Vấn đề về hành vi hoặc nghiệp vụ | API trả kết quả không đúng khi dữ liệu rỗng, quy tắc tính phí chưa đầy đủ. | Làm rõ yêu cầu, bổ sung xử lý và test xác nhận hành vi. |
| Vấn đề thiết kế hoặc bảo trì | Trách nhiệm module không rõ, logic lặp lại, hàm khó hiểu. | Trao đổi phương án, cân nhắc phạm vi refactor và tác động đến thay đổi hiện tại. |
| Câu hỏi hoặc đề xuất | Vì sao dùng cache? Có thể đặt tên rõ hơn không? | Trả lời bằng ngữ cảnh hoặc cập nhật nếu đề xuất cải thiện tính đúng đắn, dễ hiểu. |

Để ưu tiên, hãy xem xét ít nhất bốn yếu tố: mức độ nghiêm trọng, khả năng xảy ra, phạm vi ảnh hưởng và việc vấn đề có thuộc phạm vi thay đổi hiện tại hay không. Lỗi bảo mật hoặc lỗi làm sai dữ liệu thường cần xử lý ngay. Một đề xuất định dạng nhỏ có thể được sửa nhanh hoặc để lại tùy quy ước nhóm. Nếu nhiều cảnh báo cùng xuất hiện, nên xử lý nguyên nhân gốc thay vì đóng từng thông báo bằng cách che cảnh báo.

Quality Gate và review trả lời hai loại quyết định khác nhau. Gate xác nhận các điều kiện tự động đã cấu hình có đạt hay không. Reviewer xác nhận thay đổi có thể chấp nhận về mặt hành vi, thiết kế và ngữ cảnh. Một PR thường cần cả hai điều kiện theo chính sách của nhóm; việc reviewer chấp thuận không tự làm cho một gate thất bại trở thành đạt, và gate đạt cũng không thay thế review.

## Viết nhận xét có thể hành động

Một nhận xét tốt giúp người viết hiểu vấn đề, tác động và bước tiếp theo. Khi có thể, hãy đặt nhận xét tại dòng mã liên quan và mô tả hành vi có thể xảy ra. Tránh chỉ ghi “sai”, “cần tối ưu” hoặc “viết lại” vì người nhận không biết tiêu chí nào cần đáp ứng.

Một nhận xét hữu ích thường có ba phần:

1. **Quan sát:** điều gì trong mã hoặc kết quả kiểm tra đang gây lo ngại?
2. **Tác động:** tình huống nào có thể làm phát sinh lỗi, rủi ro hoặc chi phí bảo trì?
3. **Hướng xử lý hoặc câu hỏi:** cần thay đổi gì, cần thêm test nào, hoặc thông tin nào sẽ giúp xác minh?

Ví dụ, thay vì viết:

> Hàm này chưa ổn, hãy sửa lại.

Có thể viết:

> Khi danh sách đơn hàng rỗng, nhánh này vẫn truy cập phần tử đầu tiên. Request có thể phát sinh lỗi thay vì trả về danh sách rỗng như hợp đồng API. Bạn có thể bổ sung nhánh xử lý dữ liệu rỗng và test cho trường hợp này không?

Nhận xét nên phân biệt mức bắt buộc và mức gợi ý. Nếu vấn đề ảnh hưởng tính đúng đắn hoặc bảo mật, hãy nói rõ đây là điều kiện cần giải quyết trước khi hợp nhất. Nếu chỉ là cải thiện phong cách hoặc một lựa chọn thiết kế có nhiều phương án hợp lý, hãy trình bày như đề xuất và giải thích lợi ích. Cách diễn đạt này giúp người viết hiểu mức độ ưu tiên mà không phải đoán ý reviewer.

Khi nhận xét một cảnh báo tự động, nên giữ lại thông tin nhận diện rule, vị trí và bằng chứng. Nếu kết quả có vẻ sai, nêu lý do cụ thể và tình huống đã kiểm tra. Không nên sao chép toàn bộ báo cáo công cụ vào PR nếu liên kết hoặc phần tóm tắt đã đủ để người viết truy cập chi tiết.

## Người viết phản hồi và đóng vòng trao đổi

Người viết chịu trách nhiệm phản hồi từng nhận xét có ý nghĩa. Có thể sửa mã, bổ sung test, cung cấp thêm thông tin hoặc giải thích vì sao đề xuất không phù hợp. Một phản hồi rõ ràng giúp reviewer xác định được điều gì đã thay đổi và cần kiểm tra lại ở đâu.

Ví dụ về cách phản hồi:

- **Đã sửa:** “Đã thêm nhánh xử lý danh sách rỗng và test cho cả trường hợp rỗng lẫn có dữ liệu trong commit mới.”
- **Cần làm rõ:** “Hợp đồng hiện tại quy định dữ liệu rỗng trả về 400. Bạn đang đề xuất đổi sang 200 với danh sách rỗng phải không? Tôi muốn xác nhận vì thay đổi này ảnh hưởng client hiện tại.”
- **Không áp dụng đề xuất:** “Hai đoạn kiểm tra có vẻ giống nhau nhưng thuộc hai chính sách nghiệp vụ khác nhau. Gộp chúng sẽ làm module phụ thuộc vào chính sách của module còn lại. Tôi đã bổ sung test để thể hiện khác biệt này.”
- **Cần xác minh chuyên môn:** “Scanner đánh dấu vị trí này là hotspot. Tôi đã kiểm tra luồng dữ liệu và chuyển kết quả cùng bằng chứng cho người phụ trách bảo mật xem xét.”

Sau khi cập nhật, người viết nên đánh dấu nhận xét đã được xử lý theo cơ chế của nền tảng PR. Reviewer cần xác nhận thay đổi trước khi đóng cuộc trao đổi nếu đó là yêu cầu bắt buộc. Nếu hai bên chưa thống nhất, hãy trao đổi trực tiếp về yêu cầu và bằng chứng; khi cần, mời người sở hữu module hoặc chuyên gia phù hợp tham gia. Không nên đóng nhận xét chỉ để làm danh sách trông sạch hơn.

Một nhận xét chỉ được xem là hoàn tất khi có kết quả kiểm chứng phù hợp. Với thay đổi mã, kết quả có thể là test mới đã chạy, cảnh báo đã biến mất hoặc reviewer xác nhận logic mới. Với quyết định thiết kế, kết quả có thể là lý do được thống nhất và ghi lại ở nơi nhóm có thể tìm lại. Việc đóng một thread không tự chứng minh vấn đề đã được giải quyết.

## Ví dụ thực tế: PR bổ sung API tra cứu đơn hàng

Giả sử một PR thêm API tra cứu đơn hàng theo mã khách hàng. CI chạy thành công phần lớn kiểm thử nhưng báo coverage của mã mới thấp hơn mục tiêu. Công cụ phân tích cũng cảnh báo một nhánh có thể xử lý giá trị null không an toàn. Reviewer đọc diff và nhận thấy API chưa giới hạn quyền truy cập theo khách hàng đang đăng nhập.

Các phản hồi cần được xử lý theo bản chất:

| Phát hiện | Ai hoặc bước nào xử lý | Bằng chứng cần có trước khi đóng |
|---|---|---|
| Coverage thấp ở nhánh dữ liệu không tồn tại | Người viết bổ sung test cho trường hợp không tìm thấy đơn hàng và xác nhận kết quả API. | Test kiểm tra status và response body theo hợp đồng. |
| Cảnh báo null | Người viết kiểm tra đầu vào và thêm xử lý rõ ràng. | Test cho giá trị null hoặc dữ liệu thiếu; phân tích chạy lại không còn cảnh báo hợp lệ. |
| Thiếu kiểm tra quyền truy cập | Reviewer nêu tình huống khách hàng A thử đọc đơn hàng của khách hàng B; người viết sửa logic phân quyền. | Test xác nhận người dùng chỉ truy cập được dữ liệu được phép. |

Sau các cập nhật, CI chạy lại trên commit mới. Reviewer xem phần xử lý phân quyền, test mới và các thay đổi liên quan. Nếu Quality Gate đạt, các nhận xét bắt buộc đã được xác minh và reviewer chấp thuận, PR có thể được hợp nhất. Nếu coverage vẫn chưa đạt do cấu hình hoặc dữ liệu đo không đúng, nhóm cần điều tra báo cáo và xử lý theo quy trình ngoại lệ có căn cứ; không nên bỏ qua điều kiện chỉ vì PR đã được review.

Ví dụ này cho thấy công cụ và con người phát hiện những lớp vấn đề khác nhau. Coverage cảnh báo một khoảng trống kiểm thử; phân tích tĩnh chỉ ra một mẫu xử lý đáng ngờ; reviewer phát hiện rủi ro quyền truy cập gắn với ngữ cảnh nghiệp vụ. Khi các phát hiện được gom vào cùng vòng trao đổi và xác nhận trên cùng phiên bản mã, nhóm giảm nguy cơ hợp nhất một thay đổi mới chỉ đạt một phần yêu cầu.

## Quy tắc phối hợp để vòng phản hồi không bị tắc

Nhóm nên thống nhất một số quy ước trước khi số lượng PR và cảnh báo tăng lên:

- **PR có phạm vi rõ:** mô tả mục tiêu, thay đổi chính, cách kiểm thử và rủi ro đã biết. PR quá lớn nên được chia theo lát cắt có thể review độc lập.
- **Kết quả CI gắn với commit:** khi có commit mới, trạng thái kiểm tra cũ cần được nhận diện là cũ hoặc chạy lại theo cấu hình repository.
- **Có người chịu trách nhiệm:** người viết xử lý thay đổi; reviewer đánh giá và xác nhận; người quản lý rule hoặc CI xử lý cấu hình; chuyên gia bảo mật xem xét phát hiện cần chuyên môn.
- **Ưu tiên theo rủi ro:** lỗi nghiêm trọng và vấn đề ảnh hưởng hành vi được xử lý trước đề xuất phong cách. Tránh biến mọi nhận xét thành điều kiện chặn PR.
- **Giới hạn thời gian phản hồi:** nhóm thống nhất kỳ vọng về thời gian review và cách báo khi PR bị chờ, để thay đổi không nằm lâu mà không có chủ sở hữu.
- **Ghi nhận ngoại lệ:** nếu chấp nhận một rủi ro hoặc bỏ qua cảnh báo, cần có lý do, phạm vi, người phê duyệt và thời điểm xem xét lại khi thích hợp.
- **Không biến review thành cuộc tranh luận cá nhân:** tập trung vào mã, yêu cầu, bằng chứng và tác động. Khi có nhiều phương án hợp lý, thống nhất tiêu chí quyết định trước khi tranh luận cách triển khai.

Nếu CI chậm hoặc thường xuyên không ổn định, nhóm nên tách lỗi hạ tầng khỏi lỗi sản phẩm và cải thiện độ tin cậy của pipeline. Nếu reviewer thường lặp lại cùng một nhận xét, có thể bổ sung hướng dẫn, ví dụ mã, lint rule hoặc test tự động. Nếu cảnh báo tự động quá nhiều và ít hữu ích, người quản lý profile cần xem xét rule, mức độ và cách áp dụng thay vì yêu cầu reviewer đọc tất cả như nhau.

## Học từ phản hồi để cải thiện hệ thống

Mỗi PR là một cơ hội cải thiện quy trình. Nhóm có thể định kỳ xem lại:

- Những loại lỗi nào thường lọt qua CI hoặc review?
- Cảnh báo nào thường là false positive hoặc không dẫn đến hành động?
- Những nhận xét nào lặp lại qua nhiều PR và có thể chuyển thành rule, test hay hướng dẫn?
- Thời gian chờ CI và thời gian chờ review có làm chậm việc tích hợp không?
- Các ngoại lệ có được xem xét lại và loại bỏ khi không còn cần thiết không?

Chọn chỉ số phản ánh chất lượng vòng phản hồi thay vì chỉ đếm số comment hoặc số cảnh báo đã đóng. Có thể theo dõi thời gian từ lúc phát hiện đến khi xác nhận sửa xong, tỷ lệ build thất bại do nguyên nhân sản phẩm so với hạ tầng, số lỗi được phát hiện sau khi hợp nhất, hoặc xu hướng các vấn đề lặp lại. Cần đọc các số liệu cùng ngữ cảnh; ví dụ, thời gian review ngắn không có ý nghĩa nếu reviewer bỏ qua các thay đổi rủi ro.

Khi một vấn đề lặp lại, hãy đưa giải pháp về đúng lớp. Lỗi hành vi có thể cần test hồi quy; quy ước định dạng có thể cần lint; mẫu lỗi phổ biến có thể cần rule phân tích; hướng dẫn kiến trúc có thể cần tài liệu và ví dụ; khoảng trống trong cách review có thể cần checklist hoặc chia sẻ kiến thức. Không nên tự động hóa mọi nhận xét của con người: chỉ chuyển thành rule khi tiêu chí đủ rõ, có thể kiểm tra nhất quán và tạo tín hiệu hữu ích.

Kết hợp kết quả tự động với nhận xét của người đánh giá tạo ra vòng phản hồi có thể kiểm chứng. Công cụ cung cấp tín hiệu nhanh và nhất quán; reviewer bổ sung ngữ cảnh và đánh giá tác động; người viết phản hồi bằng thay đổi hoặc bằng chứng; CI và reviewer xác nhận lại phiên bản mới. Khi nhóm phân loại rõ phản hồi, viết nhận xét cụ thể và học từ vấn đề lặp lại, mỗi PR vừa kiểm soát chất lượng thay đổi hiện tại vừa góp phần cải thiện cách phát triển phần mềm lâu dài.
