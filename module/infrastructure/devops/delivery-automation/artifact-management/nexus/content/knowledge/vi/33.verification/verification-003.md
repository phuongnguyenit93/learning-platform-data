# Kiểm tra phân quyền bằng nhiều vai trò riêng biệt

Phân quyền trong Sonatype Nexus Repository cần được kiểm tra bằng các tài khoản có vai trò khác nhau. Một tài khoản có thể nhận nhiều role; mỗi role tập hợp các privilege và có thể bao gồm role khác. Quyền hiệu lực của tài khoản là tổng hợp các quyền được cấp qua toàn bộ role đó. Vì vậy, kiểm tra một tài khoản quản trị hoặc chỉ nhìn vào cấu hình của một role riêng lẻ chưa đủ để chứng minh người dùng thực tế chỉ làm được những việc được giao.

Bài học này hướng dẫn thiết kế ma trận quyền, tạo các role theo nhiệm vụ, gán chúng cho những tài khoản kiểm thử riêng và xác nhận cả thao tác được phép lẫn thao tác bị từ chối trên các repository Maven, npm hoặc Docker. Ví dụ tên repository và privilege bên dưới dùng Nexus Repository 3; tên mục trong giao diện có thể khác đôi chút giữa các phiên bản.

## 1. Hiểu đúng ba lớp phân quyền

- **User** xác định danh tính đăng nhập. Mỗi người và mỗi dịch vụ CI/CD nên có tài khoản riêng để kết quả kiểm tra và hoạt động có thể truy nguyên.
- **Privilege** mô tả hành động được phép trên một phạm vi cụ thể, chẳng hạn đọc nội dung của một repository, tải artifact lên hoặc quản trị cấu hình repository.
- **Role** gom một hay nhiều privilege và có thể bao gồm role khác. Quản trị viên gán role cho user để cấp quyền theo nhiệm vụ.

Trong Nexus, quyền truy cập repository thường được cấp qua các privilege theo định dạng `nx-repository-view-<format>-<repository>-<action>`. Với Maven, format thường là `maven2`; ví dụ `nx-repository-view-maven2-maven-snapshots-read` cho quyền đọc repository có tên `maven-snapshots`. Các action thường gặp gồm `browse`, `read`, `add`, `edit` và `delete`. Quyền quản trị repository có nhóm privilege riêng, thường bắt đầu bằng `nx-repository-admin-`.

`browse` và `read` phục vụ hai thao tác khác nhau: duyệt hoặc liệt kê nội dung và tải nội dung. Nếu người dùng cần tìm artifact trong giao diện hoặc API rồi tải xuống, hãy kiểm tra cả hai quyền theo hành vi thực tế của phiên bản Nexus đang chạy. `add` phục vụ việc đưa nội dung mới vào repository; `edit` và `delete` có thể làm thay đổi hoặc loại bỏ nội dung hiện có nên cần được cấp riêng và giới hạn chặt.

Quyền được cộng dồn qua các role. Nếu user có role chỉ đọc và đồng thời có role phát hành, user vẫn có quyền phát hành. Một role ít quyền hơn không thu hồi quyền đã được cấp từ role khác. Do đó, khi kiểm tra một tài khoản, luôn xem toàn bộ role được gán trực tiếp, role lồng nhau và quyền anonymous đang áp dụng.

## 2. Xác định phạm vi trước khi tạo role

Liệt kê repository mà từng nhóm người dùng cần truy cập, định dạng của repository và thao tác nghiệp vụ tương ứng. Tách quyền đọc khỏi quyền phát hành và quyền quản trị cấu hình. Không bắt đầu bằng một role có wildcard bao phủ mọi format hoặc mọi repository, vì cách đó khiến phạm vi quyền khó đánh giá và dễ vượt quá nhu cầu.

Với Maven, một mô hình thường gặp là dùng group repository như `maven-public` để tải dependency, còn việc phát hành thực hiện vào hosted repository riêng như `maven-snapshots` hoặc `maven-releases`. Group repository tổng hợp nội dung từ các repository thành viên; pipeline nên publish trực tiếp vào hosted repository được chỉ định. Không cấp quyền upload vào group repository.

Ví dụ ma trận quyền cho một nhóm dự án:

| Nhóm quyền | `maven-public` | `maven-snapshots` | `maven-releases` | Quản trị cấu hình |
|---|---|---|---|---|
| Người dùng chỉ tải artifact | `browse`, `read` | Không cấp trực tiếp nếu chỉ dùng group | Không cấp trực tiếp nếu chỉ dùng group | Không |
| Người phát hành snapshot | `browse`, `read` | `browse`, `read`, `add` | Không cấp | Không |
| Người phát hành release | `browse`, `read` | Không cấp | `browse`, `read`, `add` | Không |
| Quản trị repository | Theo nhu cầu vận hành | Theo phạm vi được giao | Theo phạm vi được giao | Chỉ repository được phụ trách |

Đây là ma trận mẫu, cần điều chỉnh theo cấu trúc repository thực tế. Nếu quy trình cho phép thay thế artifact đã tồn tại, hãy xác định rõ có cần `edit` hay không. Nếu quy trình yêu cầu xóa artifact, hãy tạo quyền xóa riêng cho nhóm chịu trách nhiệm dọn dẹp. Không thêm `edit` hoặc `delete` chỉ để làm cho một thao tác upload thử nghiệm thành công.

## 3. Tạo privilege và role theo nhiệm vụ

Thực hiện trong phần quản trị bảo mật của Nexus, thường nằm dưới **Administration → Security**. Tùy phiên bản và cấu hình, các màn hình quản lý privilege, role và user có thể được trình bày ở những mục con khác nhau.

1. Kiểm tra tên và format chính xác của từng repository trong Nexus. Tên trong privilege phải khớp với repository đích.
2. Tạo các privilege cần thiết cho từng hành động. Ví dụ, quyền đọc group Maven có thể gồm `nx-repository-view-maven2-maven-public-browse` và `nx-repository-view-maven2-maven-public-read`.
3. Tạo privilege phát hành giới hạn ở hosted repository. Ví dụ, role snapshot publisher có thể cần `nx-repository-view-maven2-maven-snapshots-browse`, `...-read` và `...-add`. Thay phần tên rút gọn bằng privilege đầy đủ khi tạo trong giao diện.
4. Tạo role theo nhiệm vụ, chẳng hạn `role-maven-consumer`, `role-snapshot-publisher`, `role-release-publisher` và `role-repository-maintainer`. Gắn đúng các privilege đã xác định vào từng role.
5. Giữ quyền quản trị repository trong role riêng. Người cần upload artifact không mặc nhiên cần quyền thay đổi cấu hình repository, user, role hoặc cấu hình hệ thống.
6. Tạo các tài khoản kiểm thử riêng và gán role tương ứng. Tài khoản pipeline nên là service account riêng cho từng pipeline hoặc phạm vi phát hành, với quyền tối thiểu cần thiết.

Không dựa vào tên role để kết luận quyền của nó. Mở role và kiểm tra danh sách privilege thực tế, bao gồm cả role được lồng vào. Cũng cần kiểm tra các role mặc định và cấu hình anonymous của instance; không giả định mọi cài đặt đều có cùng bộ role hoặc cùng trạng thái anonymous.

Với Nexus edition có hỗ trợ content selector, có thể giới hạn quyền đến một phần đường dẫn hoặc nhóm artifact. Khi dùng cách này, cần kiểm thử cả đường dẫn nằm trong phạm vi và đường dẫn nằm ngoài phạm vi selector. Khả năng sử dụng content selector phụ thuộc edition và phiên bản, vì vậy chỉ đưa vào thiết kế khi instance thực tế hỗ trợ.

## 4. Chuẩn bị tài khoản kiểm thử độc lập

Tạo ít nhất các danh tính kiểm thử sau trong môi trường thử nghiệm hoặc trên repository thử nghiệm:

| Tài khoản | Role được gán | Mục đích |
|---|---|---|
| `test-consumer` | `role-maven-consumer` | Xác nhận chỉ duyệt và tải artifact |
| `test-snapshot-publisher` | `role-maven-consumer`, `role-snapshot-publisher` | Xác nhận có thể tải và phát hành snapshot |
| `test-release-publisher` | `role-maven-consumer`, `role-release-publisher` | Xác nhận có thể tải và phát hành release |
| `test-repository-maintainer` | Role quản trị repository được giới hạn | Xác nhận quyền quản trị đúng repository được giao |

Không dùng chung một tài khoản cho nhiều người kiểm thử vì sẽ khó xác định role nào tạo ra quyền hiệu lực. Không dùng tài khoản `admin` để đại diện cho người dùng thông thường: quyền quản trị rộng có thể làm mọi phép thử dương tính thành công và che khuất lỗi cấu hình role.

Trước khi chạy thử, đăng nhập bằng từng tài khoản và ghi lại các role được gán. Kiểm tra cả role lồng nhau và role rộng được cấp từ trước. Nếu tài khoản đã thuộc một nhóm quyền chung, hãy tính các quyền đó vào kết quả kiểm tra; không thể đánh giá riêng role mới thêm mà bỏ qua quyền đang có.

## 5. Kiểm tra quyền cho phép và quyền bị từ chối

Chạy cả hai loại kiểm tra. Kiểm tra thành công chứng minh tài khoản làm được thao tác cần thiết; kiểm tra bị từ chối chứng minh tài khoản không vượt khỏi phạm vi đã giao. Dùng artifact thử nghiệm có thể nhận diện rõ và repository không chứa dữ liệu phát hành thật.

| Tài khoản | Thao tác | Kết quả mong đợi |
|---|---|---|
| `test-consumer` | Duyệt và tải artifact từ `maven-public` | Cho phép |
| `test-consumer` | Upload vào `maven-snapshots` | Từ chối |
| `test-consumer` | Upload vào `maven-releases` | Từ chối |
| `test-snapshot-publisher` | Tải từ `maven-public` và upload vào `maven-snapshots` | Cho phép |
| `test-snapshot-publisher` | Upload vào `maven-releases` | Từ chối |
| `test-release-publisher` | Tải từ `maven-public` và upload vào `maven-releases` | Cho phép |
| `test-release-publisher` | Upload vào `maven-snapshots` nếu không được giao quyền đó | Từ chối |
| Publisher | Sửa hoặc xóa artifact đã phát hành | Từ chối nếu role không có `edit` hoặc `delete` |
| Consumer hoặc publisher | Tạo user, sửa role hay thay đổi cấu hình repository | Từ chối |

Thực hiện theo trình tự sau:

1. Đăng nhập bằng tài khoản cần kiểm tra trong một phiên trình duyệt riêng. Không tái sử dụng phiên đã đăng nhập admin.
2. Mở trang duyệt repository và tìm một artifact đã biết. Ghi nhận khả năng duyệt danh sách và tải trực tiếp file.
3. Dùng Maven, npm hoặc Docker client để thử thao tác tương ứng với định dạng repository. Ví dụ, consumer thử cài hoặc kéo artifact; publisher thử publish hoặc push vào đúng hosted repository.
4. Thử cùng thao tác ghi trên repository ngoài phạm vi role. Ví dụ, snapshot publisher thử upload vào release repository.
5. Kiểm tra các thao tác nhạy cảm như edit, delete và thay đổi cấu hình bằng một artifact thử nghiệm. Không xóa hoặc ghi đè artifact đang được sử dụng để kiểm tra quyền.
6. Đăng xuất hoàn toàn rồi kiểm tra truy cập anonymous trong cửa sổ riêng tư. Xác nhận endpoint nào được phép đọc công khai và endpoint nào yêu cầu xác thực.
7. Lặp lại phép thử sau khi thay đổi role hoặc privilege để xác nhận quyền hiệu lực đã thay đổi như dự kiến.

Đối với Maven, có thể kiểm tra tải một file đã tồn tại qua URL của group repository và upload một file thử nghiệm vào hosted repository. Với npm, kiểm tra `install` bằng tài khoản đọc và `publish` bằng tài khoản phát hành. Với Docker, kiểm tra `pull` và `push` bằng các tài khoản tương ứng. Lệnh client phải trỏ đúng endpoint và repository; một lần đăng nhập thành công vào Nexus không chứng minh quyền trên mọi repository.

Phản hồi HTTP như `401` hoặc `403` có thể giúp phân biệt lỗi xác thực với lỗi quyền, nhưng không nên kết luận chỉ dựa trên mã trạng thái. Cách phản hồi còn phụ thuộc endpoint, repository, client và cấu hình. Đối chiếu thông báo từ client, log của Nexus, tài khoản đang dùng và privilege được gán để xác định nguyên nhân.

## 6. Kiểm tra anonymous và quyền cộng dồn

Nếu anonymous access được bật, request chưa đăng nhập có thể nhận các quyền từ role anonymous. Hãy thử truy cập bằng phiên chưa xác thực hoặc client không gửi thông tin đăng nhập. Nếu repository chỉ dành cho nội bộ, xác nhận anonymous không thể đọc hoặc duyệt nội dung ngoài chính sách. Nếu có repository công khai, xác nhận anonymous chỉ truy cập được phạm vi dự kiến.

Khi một user có nhiều role, hãy kiểm tra cả quyền hợp lệ và quyền ngoài phạm vi. Ví dụ, `test-snapshot-publisher` có thể nhận quyền đọc từ `role-maven-consumer` và quyền upload snapshot từ `role-snapshot-publisher`. Nếu user này cũng được gán một role tổng quát có quyền upload release, phép thử upload release sẽ thành công dù role snapshot publisher không chứa quyền đó. Khi phát hiện kết quả như vậy, lần ngược tất cả role trực tiếp, role lồng nhau và quyền anonymous liên quan trước khi sửa cấu hình.

Để kiểm tra đúng một role, hãy dùng tài khoản thử nghiệm chỉ có role đó và không có role bổ sung. Sau đó, kiểm tra thêm tổ hợp role thực tế của người dùng hoặc pipeline. Hai phép thử này trả lời hai câu hỏi khác nhau: role riêng cấp những gì, và danh tính thực tế đang có những quyền nào.

## 7. Xử lý khi kết quả không đúng ma trận

- **Người dùng đọc được nhưng không duyệt được:** kiểm tra privilege `browse`, `read`, repository URL và cách client truy cập nội dung.
- **Người dùng duyệt được nhưng tải không được:** kiểm tra `read` trên đúng repository và quyền hiệu lực từ các role.
- **Upload bị từ chối:** xác nhận endpoint là hosted repository, format và tên repository khớp, role có `add`, và client đang xác thực bằng đúng user.
- **Người dùng upload được vào repository ngoài phạm vi:** tìm role rộng, wildcard privilege, role lồng nhau hoặc quyền được cấp trực tiếp đang mở rộng phạm vi.
- **Người dùng xóa hoặc sửa được nội dung ngoài dự kiến:** rà soát `delete`, `edit` và các role quản trị repository; loại bỏ quyền không cần thiết rồi chạy lại cả phép thử cho phép và từ chối.
- **Truy cập không đăng nhập vẫn thành công:** kiểm tra trạng thái anonymous và các privilege trong role anonymous.
- **Kết quả giao diện khác kết quả client:** xác minh user, phiên đăng nhập, endpoint và repository mà từng phép thử sử dụng; kiểm tra log Nexus để đối chiếu request thực tế.

Sau khi sửa, đăng xuất và đăng nhập lại để tránh nhầm lẫn do phiên xác thực cũ. Chạy lại toàn bộ ca kiểm thử liên quan, đặc biệt là các ca từ chối. Chỉ đánh dấu hoàn tất khi quyền được phép vẫn hoạt động và quyền ngoài phạm vi đã bị chặn.

## 8. Lưu bằng chứng kiểm chứng

Ghi lại thời điểm kiểm tra, phiên bản Nexus, repository và format, tên tài khoản kiểm thử, các role hiệu lực, thao tác đã chạy, kết quả mong đợi, kết quả thực tế và dấu vết log hoặc mã phản hồi liên quan. Không lưu mật khẩu, token hay thông tin xác thực vào báo cáo.

Ma trận kiểm thử nên được giữ cùng quy trình vận hành để chạy lại sau khi thay đổi user, role, privilege, repository hoặc cấu hình anonymous. Với tài khoản CI/CD, thực hiện phép thử đọc và phát hành bằng chính service account của pipeline trong môi trường kiểm thử trước khi đưa thay đổi quyền vào quy trình phát hành.

Việc kiểm tra phân quyền chỉ hoàn tất khi từng nhóm người dùng có thể thực hiện đúng công việc, các thao tác ngoài nhiệm vụ bị từ chối và kết quả đã được ghi nhận. Khi repository, role hoặc pipeline thay đổi, cần chạy lại những ca kiểm thử bị ảnh hưởng để duy trì phạm vi truy cập dự kiến.
