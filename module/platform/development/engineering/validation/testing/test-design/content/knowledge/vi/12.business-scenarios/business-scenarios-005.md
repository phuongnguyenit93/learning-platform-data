# Kiểm tra gián đoạn, quay lại và thao tác lặp

Kịch bản nghiệp vụ thường kéo dài qua nhiều bước, nhiều màn hình hoặc nhiều dịch vụ. Trong quá trình đó, người dùng có thể mất kết nối, đóng ứng dụng, hết phiên đăng nhập, gặp lỗi thanh toán hoặc phải thử lại thao tác. Dịch vụ phía sau cũng có thể khởi động lại, xử lý chậm hoặc gửi lại một thông điệp đã nhận. Nếu chỉ kiểm tra luồng thành công liên tục từ đầu đến cuối, nhóm dễ bỏ sót lỗi mất dữ liệu, tạo bản ghi trùng, thực hiện tác động hai lần hoặc khôi phục sai trạng thái.

Thiết kế kịch bản kiểm thử cần xem xét điều gì xảy ra khi một quy trình bị gián đoạn, người dùng quay lại và tiếp tục, hoặc một thao tác được gửi nhiều lần. Mục tiêu là xác minh hệ thống giữ được tính nhất quán của nghiệp vụ, phục hồi theo quy tắc đã xác định và không tạo tác động ngoài ý muốn.

Ba tình huống có liên quan nhưng cần phân biệt:

- **Gián đoạn (interruption):** quy trình bị ngắt trước khi hoàn tất, ví dụ mất mạng, đóng trình duyệt, dịch vụ tạm ngừng hoặc phiên hết hạn.
- **Quay lại và tiếp tục (resume/recovery):** người dùng hoặc hệ thống tiếp tục quy trình từ trạng thái đã lưu, hoặc bắt đầu lại theo một quy tắc được xác định.
- **Thao tác lặp (repeated action/retry):** cùng một yêu cầu hoặc sự kiện được gửi lại do người dùng bấm nhiều lần, timeout, cơ chế retry hoặc thông điệp được phát lại.

Một kịch bản tốt phải mô tả trạng thái trước khi gián đoạn, điểm gián đoạn, dữ liệu đã được lưu đến đâu, cách khôi phục, thao tác lặp có thể xuất hiện và kết quả cuối cùng cần xác minh.

## 1. Vì sao cần kiểm thử gián đoạn và khôi phục?

Trong thực tế, một quy trình hiếm khi chạy trong điều kiện lý tưởng. Người dùng có thể chuyển mạng, làm mới trang hoặc quay lại sau vài giờ. Một request có thể đã được máy chủ xử lý nhưng phản hồi không đến được trình duyệt. Một dịch vụ có thể ghi dữ liệu thành công rồi gặp lỗi trước khi gửi sự kiện cho dịch vụ tiếp theo.

Nếu không kiểm tra các tình huống này, hệ thống có thể gặp những lỗi như:

- Người dùng nhập dữ liệu dài nhưng mất toàn bộ khi phiên hết hạn.
- Đơn hàng đã được tạo nhưng giao diện báo lỗi; người dùng thử lại và tạo đơn thứ hai.
- Thanh toán đã thành công nhưng trạng thái đơn hàng vẫn là Chờ thanh toán.
- Một lần đăng ký được ghi hai lần do người dùng bấm nút liên tục.
- Quy trình tiếp tục từ bước sai và bỏ qua một điều kiện bắt buộc.
- Tác vụ đã hoàn tất nhưng thông điệp được gửi lại làm trừ tồn kho lần nữa.
- Dữ liệu hiển thị sau khi quay lại khác với dữ liệu đã được lưu.
- Hệ thống cho phép tiếp tục một quy trình đã hết hạn hoặc đã bị hủy.

Kiểm thử các tình huống gián đoạn giúp xác minh ba thuộc tính quan trọng:

1. **Tính bền vững của dữ liệu:** dữ liệu đã được xác nhận lưu phải tồn tại sau gián đoạn theo chính sách lưu trữ.
2. **Tính nhất quán của nghiệp vụ:** trạng thái, giao dịch và tác động liên quan phải phản ánh cùng một kết quả.
3. **Tính an toàn khi thử lại:** thao tác lặp không tạo thêm hiệu ứng nghiệp vụ ngoài quy tắc.

Đây không chỉ là kiểm tra khả năng hoạt động lại của ứng dụng. Cần kiểm tra cả điều kiện nghiệp vụ trước và sau khi phục hồi.

## 2. Phân biệt gián đoạn, hủy, lỗi và thử lại

Các tình huống này có thể trông giống nhau ở giao diện nhưng có ý nghĩa khác nhau đối với dữ liệu.

| Tình huống | Ý nghĩa | Câu hỏi kiểm thử |
|---|---|---|
| Gián đoạn tạm thời | Quy trình dừng ngoài dự kiến nhưng có thể tiếp tục | Dữ liệu đã lưu còn nguyên không? |
| Người dùng chủ động hủy | Người dùng yêu cầu dừng quy trình | Tài nguyên được giải phóng và trạng thái được cập nhật thế nào? |
| Lỗi nghiệp vụ | Điều kiện không cho phép tiếp tục | Hệ thống từ chối đúng và giữ dữ liệu hợp lệ không? |
| Lỗi kỹ thuật | Thành phần xử lý gặp sự cố | Có rollback, retry hoặc trạng thái chờ xử lý không? |
| Thử lại | Gửi lại thao tác sau khi chưa nhận được kết quả rõ ràng | Có tạo tác động trùng không? |
| Tiếp tục | Tiếp tục từ tiến độ đã lưu | Hệ thống có khôi phục đúng bước và dữ liệu không? |
| Bắt đầu lại | Tạo một lượt quy trình mới | Lượt cũ được xử lý thế nào và có bị nhầm lẫn không? |

Không nên coi việc đóng trang là hủy nghiệp vụ nếu yêu cầu không quy định như vậy. Ngược lại, một nút “Hủy” có thể phải giải phóng chỗ giữ, hoàn lại hạn mức hoặc ghi nhận lịch sử hủy. Hãy dùng đúng định nghĩa trong yêu cầu để thiết kế kết quả mong đợi.

## 3. Xác định điểm gián đoạn trong một quy trình

Để thiết kế kịch bản có ý nghĩa, trước tiên hãy mô tả luồng nghiệp vụ và xác định các điểm mà hệ thống có thể bị ngắt. Mỗi điểm có thể tạo ra một trạng thái dữ liệu khác nhau.

Ví dụ, quy trình đăng ký khóa học có các bước:

~~~text
Chọn khóa học
    |
    v
Nhập thông tin học viên
    |
    v
Kiểm tra điều kiện và giữ chỗ
    |
    v
Xác nhận thanh toán
    |
    v
Tạo đăng ký chính thức
    |
    v
Gửi xác nhận
~~~

Các điểm gián đoạn cần xem xét:

- Sau khi chọn khóa học nhưng trước khi nhập thông tin.
- Sau khi nhập thông tin nhưng trước khi lưu bản nháp.
- Sau khi hệ thống giữ chỗ nhưng trước khi thanh toán.
- Sau khi cổng thanh toán xử lý nhưng trước khi trình duyệt nhận phản hồi.
- Sau khi đăng ký được tạo nhưng trước khi gửi thông báo.
- Trong lúc người dùng quay lại và tải lại trạng thái đăng ký.

Một điểm gián đoạn quan trọng là ranh giới giữa hai hệ thống. Ví dụ, cổng thanh toán đã trừ tiền nhưng ứng dụng chưa ghi nhận kết quả. Đây là tình huống có kết quả không chắc chắn từ phía người dùng: thao tác có thể đã thành công dù giao diện chưa nhận được phản hồi.

### 3.1. Lập bản đồ điểm lưu và điểm cam kết

Không phải mọi dữ liệu nhập trên giao diện đều đã được lưu bền vững. Hãy xác định:

- Dữ liệu chỉ nằm trong bộ nhớ hoặc trạng thái giao diện.
- Dữ liệu đã được lưu nháp.
- Tài nguyên đã được giữ tạm thời.
- Giao dịch đã được xác nhận ở hệ thống bên ngoài.
- Bản ghi nghiệp vụ chính thức đã được tạo.
- Tác động phụ đã được đưa vào hàng đợi hoặc hoàn tất.

Một bảng đơn giản có thể giúp nhóm chọn điểm kiểm thử:

| Bước | Dữ liệu hoặc tác động | Điểm lưu/commit | Rủi ro khi gián đoạn |
|---|---|---|---|
| Nhập thông tin | Thông tin học viên | Có thể chưa lưu | Mất dữ liệu nhập |
| Lưu bản nháp | Bản nháp đăng ký | Sau khi xác nhận lưu | Khôi phục sai phiên bản |
| Giữ chỗ | Sức chứa lớp | Khi giữ chỗ thành công | Chỗ bị giữ quá lâu hoặc bị mất |
| Thanh toán | Giao dịch | Theo xác nhận của cổng thanh toán | Trừ tiền nhưng chưa ghi nhận |
| Tạo đăng ký | Bản ghi đăng ký | Khi giao dịch nghiệp vụ commit | Tạo trùng hoặc thiếu đăng ký |
| Gửi thông báo | Email hoặc thông báo ứng dụng | Theo trạng thái hàng đợi/gửi | Bỏ sót hoặc gửi lặp |

Các thuật ngữ “đã lưu”, “đã xác nhận” và “đã hoàn tất” cần được định nghĩa theo hệ thống thực tế. Một request trả về thành công chưa chắc đồng nghĩa tất cả tác động bất đồng bộ đã hoàn tất.

## 4. Thiết kế kịch bản khi quy trình bị gián đoạn

Với mỗi điểm gián đoạn, cần xác định nguyên nhân, thời điểm, trạng thái dữ liệu và hành vi mong đợi khi người dùng hoặc hệ thống quay lại.

### 4.1. Gián đoạn do kết nối mạng

Các tình huống thường gặp:

- Mất mạng trước khi request được gửi.
- Mất mạng khi request đang truyền.
- Máy chủ đã xử lý nhưng phản hồi bị mất.
- Kết nối được khôi phục sau một khoảng thời gian.
- Người dùng chuyển từ Wi-Fi sang mạng di động.

Ba trường hợp đầu có kết quả khác nhau. Nếu request chưa đến máy chủ, có thể chưa có tác động. Nếu máy chủ đã xử lý nhưng phản hồi mất, tác động có thể đã xảy ra. Nếu request đang truyền, phía client không thể tự suy ra kết quả chỉ từ lỗi kết nối.

Test case cần kiểm tra hệ thống hiển thị trạng thái phù hợp, cho phép truy vấn kết quả trước khi gửi lại khi cần, và tránh tạo giao dịch trùng.

### 4.2. Đóng ứng dụng hoặc trình duyệt

Hãy kiểm tra việc đóng ứng dụng tại các điểm:

- Trước khi dữ liệu được lưu.
- Sau khi lưu nháp.
- Trong khi gửi request.
- Sau khi máy chủ commit nhưng trước khi giao diện cập nhật.
- Khi một quy trình đang chờ dịch vụ bên ngoài.

Sau khi mở lại, hệ thống cần khôi phục theo chính sách: hiển thị bản nháp, tiếp tục quy trình, yêu cầu đăng nhập lại hoặc thông báo quy trình đã hết hạn. Không được mặc định mọi dữ liệu đều phải được lưu tự động nếu yêu cầu chỉ cam kết lưu sau khi người dùng bấm Lưu.

### 4.3. Phiên đăng nhập hết hạn

Phiên có thể hết hạn trong lúc người dùng đang nhập dữ liệu hoặc đang thực hiện một giao dịch.

Cần kiểm tra:

- Hệ thống nhận biết phiên hết hạn và yêu cầu xác thực lại đúng cách.
- Dữ liệu đã lưu trước đó được giữ theo chính sách.
- Dữ liệu chưa lưu được xử lý theo yêu cầu đã công bố.
- Sau khi đăng nhập lại, người dùng có thể tiếp tục nếu còn quyền và quy trình chưa hết hạn.
- Quyền được kiểm tra lại khi tiếp tục, tránh dùng một phiên cũ để thực hiện thao tác đã bị thu hồi quyền.
- Request gửi trong lúc phiên hết hạn không tạo tác động nghiệp vụ ngoài ý muốn.

Nếu người dùng bị khóa hoặc quyền đã thay đổi trong thời gian gián đoạn, việc đăng nhập lại không đồng nghĩa họ vẫn được phép tiếp tục thao tác cũ.

### 4.4. Dịch vụ phụ thuộc tạm ngừng

Một quy trình có thể phụ thuộc vào dịch vụ thanh toán, gửi email, xác minh danh tính, vận chuyển hoặc lưu trữ tệp. Khi một dịch vụ ngừng hoạt động, hệ thống cần có hành vi rõ ràng:

- Từ chối ngay và giữ trạng thái nguồn.
- Đưa yêu cầu vào trạng thái chờ xử lý.
- Thử lại tự động theo chính sách.
- Cho phép người dùng thử lại sau.
- Thực hiện hành động bù nếu tác động trước đó đã xảy ra.

Test case cần phân biệt lỗi trước khi tác động được ghi nhận với lỗi sau khi tác động đã được xác nhận. Ví dụ, timeout khi gọi cổng thanh toán không đủ để kết luận thanh toán thất bại.

## 5. Kiểm tra quay lại và tiếp tục quy trình

Khôi phục (recovery) là đưa quy trình về trạng thái có thể tiếp tục hoặc kết thúc an toàn sau gián đoạn. Tiếp tục (resume) là cho phép người dùng hoặc hệ thống đi tiếp từ điểm đã lưu theo quy tắc.

Một kịch bản quay lại cần xác minh:

1. Đúng người dùng và đúng quy trình được khôi phục.
2. Trạng thái hiện tại được tải từ nguồn dữ liệu có thẩm quyền.
3. Dữ liệu đã lưu được hiển thị đầy đủ và chính xác.
4. Hệ thống xác định đúng bước tiếp theo.
5. Guard và quyền được đánh giá lại.
6. Các tài nguyên tạm thời còn hiệu lực hoặc được giải phóng đúng cách.
7. Không lặp lại hành động đã hoàn tất.
8. Lịch sử và thông báo phản ánh đúng diễn biến.

### 5.1. Khôi phục từ bản nháp

Giả sử học viên điền thông tin cá nhân và thông tin liên hệ, lưu bản nháp, rồi đóng trình duyệt. Khi quay lại:

- Bản nháp được tìm đúng theo tài khoản và mã quy trình.
- Các trường đã lưu hiển thị đúng.
- Các trường chưa lưu không được giả định là đã tồn tại.
- Bản nháp không bị biến thành đăng ký chính thức.
- Người dùng có thể sửa và lưu tiếp nếu quy trình còn mở.

Nên kiểm tra cả dữ liệu rỗng, ký tự Unicode, tệp đính kèm và các trường phụ thuộc nhau. Một màn hình được khôi phục nhưng một số trường bị mất hoặc hiển thị từ phiên bản cũ vẫn là lỗi.

### 5.2. Khôi phục từ bước trung gian

Một quy trình có thể có trạng thái như Chờ thanh toán, Chờ phê duyệt hoặc Đang xử lý. Khi quay lại, hệ thống cần khôi phục đúng trạng thái nghiệp vụ chứ không chỉ nhớ trang giao diện cuối cùng.

Ví dụ, nếu học viên đã thanh toán thành công nhưng đăng ký đang chờ hệ thống đối soát, khi quay lại cần hiển thị trạng thái đã được xác nhận từ nguồn dữ liệu. Không được đưa người dùng trở lại bước thanh toán như thể chưa có giao dịch, trừ khi quy trình và trạng thái giao dịch cho phép thực hiện tiếp an toàn.

### 5.3. Khôi phục sau khi quy trình đã hết hạn

Một bản nháp hoặc chỗ giữ tạm thời có thể có thời hạn. Khi người dùng quay lại sau thời hạn:

- Hệ thống xác định quy trình đã hết hạn.
- Tài nguyên tạm được giải phóng đúng quy tắc.
- Người dùng không thể tiếp tục bằng một trạng thái giữ cũ.
- Dữ liệu cần lưu lịch sử vẫn được giữ theo chính sách.
- Người dùng được hướng dẫn bắt đầu quy trình mới nếu được phép.

Cần kiểm tra ngay trước, đúng tại và ngay sau thời điểm hết hạn nếu ranh giới thời gian ảnh hưởng đến hành vi. Đồng thời, xác định múi giờ, độ chính xác thời gian và nguồn thời gian được dùng để quyết định.

## 6. Thiết kế kiểm thử thao tác lặp và retry

Thao tác lặp có thể xuất phát từ người dùng hoặc hệ thống:

- Người dùng bấm nút hai lần vì giao diện phản hồi chậm.
- Trình duyệt tự gửi lại request sau lỗi mạng.
- Ứng dụng di động retry khi kết nối được khôi phục.
- Gateway hoặc message broker phát lại thông điệp.
- Worker xử lý một công việc nhiều lần sau khi khởi động lại.
- Người dùng gửi lại biểu mẫu vì không nhìn thấy kết quả lần đầu.

Điều cần kiểm tra là **hiệu ứng nghiệp vụ** của các lần gửi. Tùy hợp đồng, hệ thống có thể trả lại kết quả cũ, báo yêu cầu đã xử lý hoặc từ chối bản sao. Nhưng cùng một thao tác không được tạo tác động ngoài quy tắc, chẳng hạn tạo hai đơn hàng hoặc trừ tiền hai lần.

### 6.1. Phân biệt retry với một yêu cầu nghiệp vụ mới

Hai request giống nhau về nội dung chưa chắc là cùng một thao tác. Người dùng có thể chủ động tạo hai đơn hàng giống nhau, hoặc gửi lại một yêu cầu cũ vì không biết lần đầu đã thành công.

Hệ thống thường cần một định danh thao tác, mã giao dịch hoặc idempotency key để nhận diện lần gửi lại. Cần xác định:

- Khóa nào đại diện cho một thao tác nghiệp vụ?
- Khóa có phạm vi theo người dùng, endpoint hay loại thao tác?
- Khóa được lưu trong bao lâu?
- Hai request cùng khóa nhưng khác payload được xử lý thế nào?
- Sau khi khóa hết hạn, request cũ có thể được gửi lại không?
- Một yêu cầu mới có chủ đích cần dùng định danh mới nào?

Không nên chỉ so sánh nội dung request để kết luận hai thao tác là một. Quy tắc nhận diện phải theo hợp đồng của hệ thống.

### 6.2. Kiểm tra tính idempotent

Một thao tác idempotent có hiệu ứng nghiệp vụ tương đương khi được thực hiện một lần hoặc nhiều lần với cùng định danh thao tác.

Ví dụ, yêu cầu xác nhận một khoản thanh toán với cùng mã giao dịch được gửi lại. Kết quả mong đợi có thể là:

- Chỉ một bản ghi thanh toán có hiệu lực.
- Đơn hàng chỉ chuyển trạng thái một lần.
- Số dư hoặc số tiền đã thu không bị cộng hai lần.
- Hệ thống trả lại kết quả trước đó hoặc phản hồi trùng theo hợp đồng.
- Lịch sử ghi nhận được lần xử lý hoặc lần gửi lại theo thiết kế.

Idempotent không có nghĩa mọi lần gọi phải trả cùng mã HTTP hoặc cùng nội dung phản hồi. Điều quan trọng là không tạo thêm hiệu ứng nghiệp vụ ngoài ý muốn.

### 6.3. Cùng khóa nhưng payload khác nhau

Một trường hợp quan trọng là request gửi lại dùng cùng idempotency key nhưng dữ liệu thay đổi. Ví dụ, lần đầu yêu cầu thanh toán 500.000 VND, lần sau dùng cùng khóa nhưng gửi 600.000 VND.

Hệ thống cần có quy tắc rõ: từ chối vì khóa đã gắn với payload khác, trả kết quả cũ hoặc xử lý theo hợp đồng khác. Test case nên xác minh:

- Không tạo giao dịch thứ hai ngoài ý muốn.
- Không thay đổi dữ liệu của yêu cầu đã được ghi nhận.
- Phản hồi giải thích xung đột theo giao diện hoặc API.
- Khóa không bị gắn nhầm với một payload mới.

### 6.4. Retry sau timeout khi kết quả chưa rõ

Đây là tình huống dễ gây lỗi nhất. Máy chủ có thể đã commit giao dịch nhưng client bị timeout trước khi nhận phản hồi.

Kịch bản cần kiểm tra:

1. Gửi request với một định danh thao tác.
2. Cho phép máy chủ hoàn tất commit.
3. Làm mất phản hồi trước khi client nhận được.
4. Client gửi lại cùng định danh thao tác.
5. Hệ thống trả kết quả phù hợp và không thực hiện tác động lần hai.
6. Đối chiếu trạng thái cuối, số bản ghi và các tác động liên quan.

Nếu hệ thống chưa hỗ trợ cơ chế nhận diện retry, cần ghi nhận đây là yêu cầu hoặc rủi ro cần làm rõ. Không nên giả định client có thể biết chắc thao tác thất bại chỉ vì không nhận được phản hồi.

## 7. Kiểm tra xử lý một phần và rollback

Một quy trình nhiều bước có thể hoàn tất một phần trước khi gặp lỗi. Ví dụ, hệ thống đã giữ chỗ nhưng chưa tạo đăng ký; đã trừ tiền nhưng chưa cập nhật đơn; đã lưu bản ghi nhưng chưa gửi thông báo.

Cần xác định mỗi bước thuộc một trong các nhóm:

- **Có thể rollback:** dữ liệu có thể được đưa về trạng thái trước đó trong cùng giao dịch hoặc bằng hành động bù.
- **Có thể thử lại:** hành động có thể được thực hiện lại mà không tạo tác động trùng.
- **Không thể đảo ngược trực tiếp:** cần hành động bù hoặc quy trình xử lý riêng.
- **Chờ xử lý:** hệ thống giữ trạng thái trung gian đến khi có kết quả từ thành phần phụ thuộc.

Ví dụ, nếu giữ chỗ thành công nhưng thanh toán thất bại, hệ thống có thể giải phóng chỗ ngay hoặc giữ trong một khoảng thời gian. Nếu thanh toán đã thành công nhưng tạo đăng ký thất bại, hệ thống có thể thử lại tạo đăng ký hoặc đưa giao dịch vào đối soát. Các quyết định này phải xuất phát từ yêu cầu nghiệp vụ.

### 7.1. Bảng kiểm tra theo điểm commit

| Điểm gián đoạn | Trạng thái trước lỗi | Hành vi khôi phục cần xác minh |
|---|---|---|
| Trước khi lưu bản nháp | Dữ liệu chỉ ở giao diện | Theo chính sách, dữ liệu chưa lưu có thể mất; không tạo bản ghi giả |
| Sau khi lưu bản nháp | Bản nháp đã được ghi | Tải lại đúng dữ liệu và tiếp tục nếu còn hiệu lực |
| Sau khi giữ chỗ | Chỗ đã được giữ tạm | Giữ hoặc giải phóng đúng thời hạn, không giữ trùng |
| Sau khi thanh toán thành công | Cổng thanh toán đã xác nhận | Đối soát và ghi nhận đúng một giao dịch |
| Sau khi tạo đăng ký | Bản ghi chính thức đã commit | Không tạo bản ghi thứ hai khi retry |
| Trước khi gửi thông báo | Nghiệp vụ đã hoàn tất | Gửi lại thông báo theo cơ chế hàng đợi, không lặp quá mức cho phép |

### 7.2. Kiểm tra rollback và hành động bù

Rollback đưa dữ liệu trong phạm vi giao dịch trở về trạng thái trước đó. Hành động bù (compensating action) tạo một giao dịch mới để xử lý tác động đã xảy ra, ví dụ hoàn tiền sau khi đơn bị hủy.

Test case cần kiểm tra:

- Dữ liệu nào được rollback.
- Tác động bên ngoài nào không thể rollback trực tiếp.
- Hành động bù có được tạo đúng một lần không.
- Trạng thái trung gian được hiển thị thế nào.
- Khi hành động bù thất bại, hệ thống có theo dõi và thử lại không.
- Lịch sử có đủ thông tin để truy vết cả hành động gốc và hành động bù không.

Không nên yêu cầu mọi thứ quay về trạng thái ban đầu nếu nghiệp vụ cần lưu lịch sử hoặc phải giữ bằng chứng giao dịch. Kết quả mong đợi phải mô tả trạng thái nghiệp vụ đúng sau phục hồi.

## 8. Kịch bản xuyên suốt: đăng ký khóa học và thanh toán

Giả sử học viên đăng ký một khóa học có giới hạn chỗ. Quy trình gồm chọn lớp, nhập thông tin, giữ chỗ, thanh toán và tạo đăng ký chính thức. Dưới đây là các kịch bản minh họa để chuyển thành test case.

| ID kịch bản | Điểm gián đoạn hoặc lặp | Tiền điều kiện | Kết quả cần xác minh |
|---|---|---|---|
| BS-01 | Đóng trình duyệt sau khi lưu bản nháp | Bản nháp đã lưu, quy trình còn hạn | Quay lại đúng bản nháp và dữ liệu |
| BS-02 | Mất mạng trước khi gửi yêu cầu giữ chỗ | Chưa có yêu cầu được máy chủ xử lý | Không tạo giữ chỗ ngoài ý muốn |
| BS-03 | Mất phản hồi sau khi giữ chỗ thành công | Máy chủ đã giữ chỗ | Truy vấn được trạng thái, retry không giữ trùng |
| BS-04 | Phiên hết hạn trước khi thanh toán | Chỗ đang được giữ | Xác thực lại và xử lý thời hạn giữ chỗ đúng |
| BS-05 | Timeout sau khi thanh toán thành công | Cổng thanh toán đã xác nhận | Không thu tiền lần hai, đăng ký được đối soát |
| BS-06 | Bấm xác nhận đăng ký hai lần | Đăng ký đã được tạo ở lần đầu | Chỉ một đăng ký có hiệu lực |
| BS-07 | Dịch vụ gửi email tạm ngừng | Đăng ký đã hoàn tất | Đăng ký vẫn đúng, thông báo được xử lý lại theo cơ chế |
| BS-08 | Quay lại sau khi chỗ giữ đã hết hạn | Quy trình cũ hết hiệu lực | Không tiếp tục bằng chỗ giữ cũ |
| BS-09 | Hai thiết bị tiếp tục cùng một quy trình | Cùng tài khoản, cùng mã quy trình | Không ghi đè dữ liệu hoặc tạo tác động trùng |
| BS-10 | Hủy trong khi thanh toán đang xử lý | Có giao dịch chưa rõ kết quả | Xử lý theo quy tắc hủy, đối soát và hoàn tiền |

Các kịch bản này là danh sách điểm xuất phát, không phải quy tắc mặc định cho mọi nền tảng. Mỗi kết quả cần được xác nhận trong đặc tả. Ví dụ, hệ thống có thể cho phép tiếp tục trên hai thiết bị nhưng cần kiểm soát phiên bản; hoặc chỉ cho phép một thiết bị chỉnh sửa tại một thời điểm.

### 8.1. Test case chi tiết: timeout sau khi thanh toán thành công

**TC-REC-05 — Khôi phục kết quả sau timeout thanh toán**

- **Yêu cầu liên quan:** Một giao dịch thanh toán đã được cổng thanh toán xác nhận không được ghi nhận hoặc thu tiền lần thứ hai khi client gửi lại yêu cầu.
- **Kịch bản:** BS-05.
- **Tiền điều kiện:** Đơn đăng ký đang Chờ thanh toán; mã định danh thao tác thanh toán chưa được dùng; cổng thanh toán giả lập có thể xác nhận giao dịch.
- **Dữ liệu:** Số tiền phải trả 1.200.000 VND; mã giao dịch duy nhất; idempotency key ổn định cho thao tác.
- **Bước thực hiện:**
  1. Gửi yêu cầu thanh toán với idempotency key đã chuẩn bị.
  2. Cho cổng thanh toán xác nhận giao dịch và ghi nhận kết quả thành công.
  3. Ngắt phản hồi về client sau khi giao dịch đã được xác nhận.
  4. Mở lại trang hoặc khôi phục kết nối.
  5. Truy vấn trạng thái giao dịch hoặc gửi lại yêu cầu với cùng idempotency key theo hợp đồng.
  6. Đối chiếu trạng thái đăng ký, giao dịch và số tiền.
- **Kết quả mong đợi:** Hệ thống nhận diện giao dịch đã thành công; không thu hoặc ghi nhận tiền lần hai; đăng ký được cập nhật theo đúng quy trình; số tiền đã thu là 1.200.000 VND; trạng thái cuối và lịch sử nhất quán; client nhận được kết quả rõ ràng.
- **Bằng chứng:** Mã giao dịch, idempotency key, phản hồi API, trạng thái đăng ký, bản ghi thanh toán và số lần ghi nhận hiệu ứng nghiệp vụ.

Test này phải điều khiển được thời điểm mất phản hồi. Nếu chỉ tắt mạng ngẫu nhiên, không biết chắc request đã được xử lý đến đâu và kết quả khó tái hiện.

### 8.2. Test case chi tiết: bấm nút xác nhận nhiều lần

**TC-REC-06 — Không tạo đăng ký trùng khi xác nhận lặp**

- **Yêu cầu liên quan:** Một quy trình đăng ký chỉ tạo một bản ghi đăng ký có hiệu lực cho cùng học viên và cùng lớp theo quy tắc duy nhất.
- **Kịch bản:** BS-06.
- **Tiền điều kiện:** Học viên đủ điều kiện; lớp còn chỗ; chưa có đăng ký tương ứng; dữ liệu biểu mẫu hợp lệ.
- **Dữ liệu:** Một mã học viên và một mã lớp hợp lệ; cùng định danh thao tác cho các lần gửi lại nếu API hỗ trợ.
- **Bước thực hiện:** Gửi hai yêu cầu xác nhận gần như đồng thời hoặc thực hiện thao tác bấm lặp theo cách kiểm soát được; sau đó tải lại trạng thái đăng ký.
- **Kết quả mong đợi:** Chỉ có một đăng ký có hiệu lực; số chỗ bị trừ đúng một; không phát sinh thanh toán hoặc thông báo trùng ngoài quy tắc; các phản hồi thể hiện kết quả đã xử lý hoặc xung đột theo hợp đồng.
- **Bằng chứng:** Số lượng bản ghi đăng ký, số chỗ còn lại, mã giao dịch, lịch sử và phản hồi của từng request.

Nếu nghiệp vụ cho phép học viên đăng ký nhiều lớp hoặc đăng ký lại sau khi hủy, khóa duy nhất cần bao gồm đúng phạm vi. Không được áp dụng quy tắc “một học viên chỉ có một đăng ký” nếu yêu cầu không quy định như vậy.

## 9. Kiểm thử khôi phục trên nhiều thiết bị và phiên

Người dùng có thể mở cùng một quy trình trên trình duyệt máy tính, điện thoại hoặc nhiều tab. Điều này tạo ra rủi ro ghi đè dữ liệu và thao tác cạnh tranh.

Các tình huống nên xem xét:

- Mở cùng bản nháp ở hai tab, sửa ở cả hai rồi lưu.
- Đăng nhập cùng tài khoản trên hai thiết bị và tiếp tục một quy trình.
- Một thiết bị hoàn tất thao tác, thiết bị kia vẫn giữ dữ liệu cũ.
- Một phiên bị thu hồi trong khi phiên khác đang thao tác.
- Hai thiết bị gửi cùng một yêu cầu xác nhận.
- Một thiết bị hủy quy trình trong khi thiết bị kia tiếp tục.

Hệ thống có thể dùng kiểm soát phiên bản, khóa chỉnh sửa, phát hiện xung đột hoặc quy tắc ưu tiên cập nhật. Test case cần xác minh cơ chế thực tế:

- Có cảnh báo khi dữ liệu đã thay đổi ở phiên khác không?
- Dữ liệu cũ có bị ghi đè âm thầm không?
- Trạng thái được tải lại từ máy chủ có đúng không?
- Các hành động nghiệp vụ có được thực hiện tối đa theo quy tắc không?
- Người dùng có thể giải quyết xung đột và tiếp tục an toàn không?

Không nên giả định hệ thống phải hợp nhất mọi thay đổi tự động. Nếu yêu cầu quy định một phiên có quyền cập nhật duy nhất, test cần xác minh phiên còn lại bị từ chối hoặc chuyển sang chế độ chỉ đọc.

## 10. Thiết kế dữ liệu và môi trường để tái hiện gián đoạn

Kịch bản gián đoạn khó kiểm thử nếu không kiểm soát được trạng thái và thời điểm. Cần chuẩn bị dữ liệu và công cụ phù hợp để có thể tái hiện.

### 10.1. Dữ liệu cần ghi nhận

- ID quy trình, đơn hàng hoặc đăng ký.
- ID người dùng và vai trò cần thiết.
- Trạng thái ban đầu và dữ liệu đã lưu.
- Mã giao dịch hoặc idempotency key.
- Thời điểm tạo, thời hạn và thời điểm hết hạn.
- Số lần gửi request hoặc sự kiện.
- Kết quả từ dịch vụ phụ thuộc.
- Trạng thái tài nguyên như chỗ giữ, quota hoặc tồn kho.

Dùng dữ liệu riêng cho mỗi lần chạy để tránh test trước ảnh hưởng test sau. Với test retry, cần tái sử dụng đúng định danh thao tác trong cùng một kịch bản; với thao tác nghiệp vụ mới, cần tạo định danh mới theo quy tắc.

### 10.2. Cách tạo gián đoạn có kiểm soát

Tùy môi trường, có thể dùng:

- Proxy kiểm thử để ngắt hoặc trì hoãn request/response.
- Stub hoặc mock dịch vụ phụ thuộc để trả timeout, lỗi hoặc kết quả chậm.
- Cấu hình tắt/bật một dịch vụ thử nghiệm.
- Công cụ tự động hóa trình duyệt để đóng tab hoặc tải lại trang tại điểm xác định.
- Đồng hồ giả lập hoặc dữ liệu thời gian điều khiển được để kiểm tra hết hạn.
- Bộ phát sự kiện để gửi trùng, gửi sai thứ tự hoặc gửi đồng thời.
- Hook kiểm thử tại ranh giới commit để mô phỏng tiến trình dừng.

Không nên dựa vào thao tác ngẫu nhiên nếu mục tiêu là kiểm tra một ranh giới cụ thể. Hãy ghi lại cách tạo lỗi, thời điểm lỗi và bằng chứng cho biết request đã được xử lý đến bước nào.

### 10.3. Làm sạch dữ liệu sau kiểm thử

Sau mỗi kịch bản, cần xác định dữ liệu nào phải được giữ để kiểm tra và dữ liệu nào có thể dọn dẹp. Không xóa bằng chứng trước khi xác minh:

- Đơn hàng hoặc đăng ký có bị tạo trùng không.
- Thanh toán có bị ghi nhận nhiều lần không.
- Chỗ giữ hoặc quota có được giải phóng không.
- Thông điệp chờ có được xử lý xong không.
- Lịch sử có thể truy vết đầy đủ không.

Dữ liệu kiểm thử nên được gắn nhãn hoặc dùng không gian riêng để tránh ảnh hưởng dữ liệu của người khác.

## 11. Truy vết kịch bản gián đoạn và khôi phục

Một kịch bản nên liên kết với yêu cầu, điểm gián đoạn, cơ chế phục hồi và test case cụ thể. Ma trận có thể có dạng:

| Requirement ID | Điểm gián đoạn | Hành vi phục hồi | Kịch bản | Test case |
|---|---|---|---|---|
| REQ-REG-01 | Sau lưu bản nháp | Tải lại dữ liệu đã lưu | BS-01 | TC-REC-01 |
| REQ-REG-02 | Mất phản hồi khi giữ chỗ | Truy vấn và không giữ trùng | BS-03 | TC-REC-02 |
| REQ-PAY-01 | Timeout sau commit thanh toán | Nhận diện giao dịch cũ | BS-05 | TC-REC-05 |
| REQ-REG-03 | Xác nhận đăng ký lặp | Chỉ một hiệu ứng đăng ký | BS-06 | TC-REC-06 |
| REQ-REG-04 | Quay lại sau hết hạn | Không tiếp tục bằng chỗ giữ cũ | BS-08 | TC-REC-08 |
| REQ-NOTIFY-01 | Dịch vụ thông báo ngừng | Gửi lại theo cơ chế hàng đợi | BS-07 | TC-REC-07 |

ID trong bảng là ví dụ minh họa. Trong dự án, hãy dùng ID yêu cầu và test case thật. Một yêu cầu có thể liên kết với nhiều kịch bản; một kịch bản có thể có nhiều test case cho các điểm gián đoạn khác nhau.

Truy vết giúp trả lời:

- Yêu cầu nào cần bảo đảm khả năng tiếp tục?
- Điểm commit nào đã có kiểm thử phục hồi?
- Trường hợp nào kiểm tra retry và tính idempotent?
- Kịch bản nào chưa có cách tạo lỗi tái hiện được?
- Lỗi phát hiện ảnh hưởng đến yêu cầu, quy trình và test case nào?

## 12. Đánh giá độ bao phủ của kịch bản

Không nên chỉ đếm số kịch bản. Hãy xem bộ test đã bao phủ các loại gián đoạn, ranh giới commit và kết quả phục hồi quan trọng chưa.

Có thể theo dõi các chiều sau:

- **Độ bao phủ điểm gián đoạn:** các điểm trước/sau lưu, giữ tài nguyên, commit và tác động bên ngoài đã được xem xét.
- **Độ bao phủ nguyên nhân:** mất mạng, timeout, đóng ứng dụng, hết phiên, dịch vụ lỗi và khởi động lại.
- **Độ bao phủ khôi phục:** tiếp tục, bắt đầu lại, hết hạn, rollback, retry và hành động bù.
- **Độ bao phủ thao tác lặp:** gửi lại tuần tự, gửi đồng thời, cùng khóa khác payload và thông điệp phát lại.
- **Độ bao phủ tính nhất quán:** số bản ghi, số tiền, số chỗ, trạng thái và lịch sử sau phục hồi.
- **Độ bao phủ thiết bị/phiên:** nhiều tab, nhiều thiết bị hoặc phiên bị thu hồi nếu thuộc phạm vi.

Một bảng theo dõi có thể dùng các trạng thái Chưa phân tích, Đã thiết kế, Đã thực thi, Đạt, Không đạt hoặc Bị chặn. Cần phân biệt test case đã được viết với test case đã chạy. Một kịch bản được đánh dấu “Đã bao phủ” chỉ khi có test case phù hợp và bằng chứng xác nhận hành vi.

## 13. Mẫu test case cho gián đoạn, tiếp tục và thao tác lặp

| Thành phần | Nội dung cần ghi |
|---|---|
| Test case ID | Mã duy nhất |
| Requirement ID | Yêu cầu hoặc quy tắc nghiệp vụ nguồn |
| Business scenario ID | Kịch bản xuyên suốt liên quan |
| Điểm gián đoạn | Bước hoặc ranh giới commit nơi xảy ra lỗi |
| Nguyên nhân | Mất mạng, timeout, đóng ứng dụng, hết phiên, lỗi dịch vụ... |
| Trạng thái trước gián đoạn | Trạng thái và dữ liệu đã lưu |
| Hành động khôi phục | Quay lại, tiếp tục, truy vấn, retry, rollback hoặc bù |
| Định danh thao tác | Request ID, transaction ID hoặc idempotency key nếu có |
| Bước thực hiện | Các bước tạo và xử lý gián đoạn |
| Kết quả mong đợi | Trạng thái cuối, dữ liệu, phản hồi và tác động |
| Bằng chứng | Log, API, bản ghi, sự kiện và số lần thực hiện |
| Dọn dẹp | Dữ liệu cần giữ và dữ liệu có thể xóa sau xác minh |

Một test case nên nêu rõ thời điểm gây gián đoạn tương đối với thao tác commit. Cụm từ “ngắt mạng trong lúc thanh toán” chưa đủ vì chưa biết cổng thanh toán đã nhận request, đã trừ tiền hay đã gửi kết quả.

## 14. Những sai sót thường gặp

**Chỉ kiểm tra việc mở lại ứng dụng:** Giao diện mở được không chứng minh dữ liệu đã lưu đúng hoặc quy trình có thể tiếp tục an toàn. Hãy xác minh trạng thái nghiệp vụ và dữ liệu có thẩm quyền.

**Không phân biệt request chưa xử lý với request đã commit nhưng mất phản hồi:** Hai tình huống cần kết quả khôi phục khác nhau. Hãy điều khiển điểm gián đoạn và xác định bằng chứng commit.

**Retry bằng một định danh mới:** Điều này có thể biến lần thử lại thành một thao tác nghiệp vụ mới và tạo giao dịch trùng. Hãy dùng đúng định danh theo hợp đồng retry.

**Chỉ kiểm tra phản hồi mà không kiểm tra tác động:** Một request có thể trả lỗi nhưng vẫn tạo bản ghi hoặc trừ tiền. Hãy đối chiếu dữ liệu và hiệu ứng sau xử lý.

**Coi đóng trang là hủy quy trình:** Đóng giao diện có thể chỉ là gián đoạn. Hãy phân biệt với thao tác hủy nghiệp vụ được xác nhận.

**Bỏ qua thời hạn của tài nguyên tạm:** Chỗ giữ hoặc phiên làm việc có thể hết hạn khi người dùng vắng mặt. Hãy kiểm tra trước, tại và sau mốc hết hạn.

**Không kiểm tra thông điệp hoặc sự kiện trùng:** Hệ thống có thể nhận cùng một sự kiện nhiều lần sau khi khởi động lại. Hãy xác minh hiệu ứng nghiệp vụ không bị nhân đôi.

**Không kiểm tra hành động bù:** Nếu một tác động không thể rollback, hệ thống có thể cần hoàn tiền hoặc giải phóng tài nguyên. Hãy kiểm tra cả kết quả bù và khả năng retry của nó.

**Dựa vào lỗi ngẫu nhiên:** Ngắt mạng không kiểm soát khiến không biết hệ thống dừng ở bước nào. Hãy tạo gián đoạn tại điểm xác định và lưu bằng chứng.

**Không làm sạch hoặc cô lập dữ liệu:** Một lần chạy có thể làm thay đổi số chỗ, quota hoặc lịch sử của lần chạy tiếp theo. Hãy dùng dữ liệu riêng và xác minh trước khi dọn dẹp.

## Kết luận

Kiểm tra gián đoạn, quay lại và thao tác lặp giúp xác minh một quy trình nghiệp vụ vẫn nhất quán khi người dùng hoặc dịch vụ không thể hoàn tất luồng liên tục. Người kiểm thử cần xác định điểm lưu và commit, tạo gián đoạn có kiểm soát, kiểm tra cách khôi phục, đánh giá retry và tính idempotent, đồng thời đối chiếu trạng thái, dữ liệu và tác động bên ngoài. Khi từng kịch bản được liên kết với yêu cầu và có bằng chứng tái hiện được, nhóm có thể phát hiện rõ nguy cơ mất dữ liệu, giao dịch trùng và phục hồi sai trạng thái.
