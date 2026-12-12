# Cấu hình mặc định an toàn và tách kho tin cậy giữa các môi trường

Xác thực bằng chứng chỉ số chỉ đáng tin khi hệ thống áp dụng nhất quán các quy tắc xác minh và chỉ chấp nhận những CA được phê duyệt cho đúng mục đích. Một cấu hình mặc định quá rộng, chẳng hạn tin mọi CA, bỏ qua lỗi tên máy chủ hoặc chấp nhận chứng chỉ tự ký không kiểm soát, có thể làm mất ý nghĩa của toàn bộ PKI. Rủi ro tăng lên khi nhiều môi trường dùng chung kho tin cậy: chứng chỉ thử nghiệm có thể được chấp nhận trong sản xuất, hoặc một sự cố ở môi trường ít bảo vệ có thể ảnh hưởng đến miền tin cậy quan trọng.

Bài học này trình bày cách thiết lập mặc định an toàn và phân tách kho tin cậy giữa phát triển, kiểm thử, staging và production. Nội dung áp dụng cho an toàn thông tin nói chung, độc lập với ngôn ngữ lập trình, hệ điều hành và nền tảng triển khai.

Sau bài học, bạn có thể:

- Xác định các mặc định an toàn cần có khi xác minh chứng chỉ.
- Giải thích vì sao mỗi môi trường cần miền tin cậy và kho trust anchor riêng.
- Thiết kế cách quản lý, phân phối và rà soát trust anchor.
- Ngăn CA thử nghiệm hoặc chứng chỉ tự ký không được phê duyệt được chấp nhận trong production.
- Quản lý thay đổi, chuyển đổi chứng chỉ và xử lý sự cố cấu hình tin cậy.
- Kiểm thử cấu hình để phát hiện việc mở rộng trust ngoài ý muốn.

## 1. Vì sao cấu hình mặc định quyết định mức độ tin cậy?

Chứng chỉ được chấp nhận dựa trên nhiều quyết định liên kết: trust anchor nào được tin, đường dẫn có hợp lệ không, danh tính có khớp không, chứng chỉ có đúng mục đích không, thuật toán có đủ mạnh không và trạng thái thu hồi có đáp ứng chính sách không. Nếu cấu hình mặc định bỏ qua một điều kiện, tất cả ứng dụng sử dụng cấu hình đó có thể cùng mắc lỗi.

Ví dụ về mặc định không an toàn:

- Chấp nhận mọi chứng chỉ do bất kỳ CA nào trong một kho hệ thống quá rộng cấp.
- Bỏ qua lỗi xác minh hostname hoặc SAN để kết nối tiếp tục.
- Tự động tin chứng chỉ tự ký chỉ vì chữ ký tự ký hợp lệ.
- Tải chứng chỉ trung gian từ AIA rồi thêm trực tiếp vào trust store.
- Bỏ qua lỗi CRL/OCSP mà không có chính sách fail-closed/soft-fail rõ ràng.
- Dùng một kho tin cậy chung cho cả môi trường thử nghiệm và production.
- Cho phép ứng dụng hoặc người dùng tùy ý thêm trust anchor mà không qua phê duyệt.

Mặc định an toàn cần giới hạn quyền tin cậy ở mức cần thiết. Khi thiếu thông tin hoặc không thể xác minh một điều kiện bắt buộc, hệ thống cần từ chối hoặc chuyển sang quy trình ngoại lệ được phê duyệt, thay vì tự mở rộng niềm tin.

## 2. Kho tin cậy và trust anchor

Kho tin cậy (trust store) là tập hợp trust anchor và thông tin chính sách mà một bên xác minh dùng để quyết định chuỗi chứng chỉ nào có thể được chấp nhận. Trust anchor thường là CA gốc hoặc khóa công khai gốc được phân phối qua một quy trình đáng tin cậy.

Cần phân biệt:

- **Trust anchor:** điểm bắt đầu niềm tin do bên xác minh cấu hình hoặc chấp nhận rõ ràng.
- **CA trung gian:** chứng chỉ CA nằm trong đường dẫn và phải được xác minh theo chuỗi cùng các giới hạn áp dụng.
- **Chứng chỉ đầu cuối:** chứng chỉ đại diện cho người dùng, thiết bị, máy chủ hoặc dịch vụ.
- **Issuer cache:** dữ liệu chứng chỉ trung gian được lưu để hỗ trợ xây dựng đường dẫn; việc có mặt trong cache không tự biến chứng chỉ thành trust anchor.
- **CRL/OCSP cache:** dữ liệu trạng thái đã truy xuất; phải xác minh chữ ký, thẩm quyền, phạm vi và độ mới trước khi sử dụng.

Một trust store không nên là tập hợp mọi chứng chỉ mà hệ thống từng gặp. Nó là cấu hình bảo mật có chủ sở hữu, mục đích, phạm vi và quy trình thay đổi.

### Phân phối trust anchor

Trust anchor cần được phân phối qua kênh được kiểm soát, có xác minh tính toàn vẹn và nguồn gốc. Tổ chức nên lưu dấu vân tay, chủ sở hữu, mục đích, thời điểm phê duyệt, phạm vi triển khai và thời hạn rà soát. Khi cài đặt trust anchor mới, cần xác minh dấu vân tay qua kênh độc lập hoặc quy trình phê duyệt đã được thiết lập.

Không nên tin một CA chỉ vì chứng chỉ của CA đó được gửi cùng với chứng chỉ đầu cuối, tải từ AIA hoặc xuất hiện trong một gói cấu hình không rõ nguồn. Những cách này có thể giúp tìm chứng chỉ issuer, nhưng không chứng minh rằng CA được phép trở thành trust anchor.

## 3. Vì sao phải tách kho tin cậy theo môi trường?

Các môi trường phát triển, kiểm thử, staging và production có mục đích, dữ liệu, quyền truy cập và mức độ bảo vệ khác nhau. Môi trường phát triển thường cần chứng chỉ thử nghiệm, CA nội bộ tạm thời hoặc công cụ kiểm thử. Production thường xử lý dữ liệu và giao dịch thật, do đó chỉ nên tin các CA đã được phê duyệt cho mục đích sản xuất.

Nếu các môi trường dùng chung trust store, một CA thử nghiệm có thể vô tình được tin trong production. Một tài khoản quản trị hoặc khóa CA có mức bảo vệ thấp ở môi trường phát triển cũng có thể trở thành điểm ảnh hưởng đến các hệ thống quan trọng.

| Môi trường | Mục đích | Kho tin cậy nên chứa | Điều cần tránh |
|---|---|---|---|
| Phát triển (development) | Phát triển và thử nghiệm chức năng | CA phát triển hoặc trust anchor thử nghiệm được kiểm soát | Dùng khóa CA production hoặc cho phép CA phát triển được tin ở production |
| Kiểm thử (test/QA) | Kiểm thử tích hợp, âm tính và hồi quy | CA kiểm thử riêng, chứng chỉ thử nghiệm có vòng đời rõ | Dùng chứng chỉ production cho dữ liệu giả lập mà không có phê duyệt |
| Staging | Mô phỏng gần production trước khi phát hành | Trust anchor staging riêng hoặc tập tin cậy production được phê duyệt và giới hạn rõ | Dùng chung kho với development hoặc tự động kế thừa mọi CA thử nghiệm |
| Production | Xác thực người dùng, thiết bị và dịch vụ thật | Trust anchor production được phê duyệt, tối thiểu theo mục đích | Tin CA tự ký, CA thử nghiệm hoặc CA không rõ nguồn |

Không có một mô hình duy nhất phù hợp mọi tổ chức. Một số tổ chức dùng phân cấp CA riêng hoàn toàn cho từng môi trường; tổ chức khác có thể dùng cùng một CA gốc được quản trị chặt nhưng tách CA trung gian, profile và trust policy. Dù chọn mô hình nào, production phải có ranh giới tin cậy được xác định và không tự động tin các CA chỉ phục vụ thử nghiệm.

## 4. Mô hình phân tách miền tin cậy

### Mô hình CA riêng cho từng môi trường

Mỗi môi trường có CA gốc hoặc trust anchor riêng, CA trung gian riêng và chính sách phát hành riêng. Cách này tạo ranh giới rõ: chứng chỉ phát triển không được chấp nhận ở production trừ khi có cơ chế tin cậy chéo được phê duyệt.

Ưu điểm:

- Giảm nguy cơ một CA thử nghiệm phát hành chứng chỉ được production chấp nhận.
- Có thể giới hạn quyền quản trị và khóa CA theo mức độ nhạy cảm.
- Dễ thu hồi hoặc thay thế miền tin cậy của một môi trường mà không ảnh hưởng trực tiếp môi trường khác.
- Cho phép chính sách thuật toán, thời hạn và profile khác nhau theo môi trường khi có lý do.

Đổi lại, tổ chức phải vận hành nhiều CA, trust store và quy trình cấp phát hơn. Cần quản lý tốt vòng đời, giám sát và đồng bộ chính sách để tránh cấu hình lệch nhau.

### Mô hình dùng chung CA gốc, tách CA trung gian

Một CA gốc có thể ký các CA trung gian riêng cho development, test, staging và production. Mỗi intermediate được giới hạn theo namespace, mục đích, thời hạn và quyền phát hành. Trust policy của relying party phải xác định rõ intermediate nào được chấp nhận cho môi trường đó.

Mô hình này có thể giảm số trust anchor phải phân phối, nhưng CA gốc trở thành điểm tin cậy có ảnh hưởng rộng. Khóa gốc cần được bảo vệ ở mức cao, quyền ký intermediate cần phân tách và các relying party phải thực thi đúng giới hạn của từng nhánh.

### Mô hình trust store riêng theo ứng dụng hoặc mục đích

Trong một môi trường, các ứng dụng có thể có nhu cầu tin cậy khác nhau. Ví dụ, dịch vụ quản lý thiết bị chỉ cần tin CA thiết bị; cổng API nội bộ chỉ cần tin CA cấp chứng chỉ workload; một dịch vụ công khai có thể chỉ tin các CA công cộng được phê duyệt.

Không nên mặc định mọi ứng dụng đều dùng một trust store rộng nhất. Có thể tách trust store hoặc chính sách xác minh theo mục đích, miễn là việc quản lý và cập nhật được kiểm soát tập trung.

## 5. Mặc định an toàn khi xác minh chứng chỉ

Các mặc định sau tạo nền tảng cho mọi môi trường. Mức độ áp dụng cụ thể có thể khác theo rủi ro, nhưng ngoại lệ phải có chủ sở hữu và thời hạn.

### Chỉ tin CA được phê duyệt

- Chỉ sử dụng trust anchor được cài qua quy trình quản trị đáng tin cậy.
- Không tự động thêm chứng chỉ issuer tải về vào trust store.
- Không tin chứng chỉ tự ký đầu cuối chỉ vì chữ ký tự ký hợp lệ.
- Hạn chế CA được tin theo mục đích và namespace cần thiết.
- Rà soát và loại bỏ CA không còn được phép.

### Bật đầy đủ xác minh danh tính

- Kiểm tra DNS SAN hoặc IP SAN tương ứng với định danh đích.
- Không tắt hostname validation để khắc phục lỗi kết nối.
- Không dùng so khớp một phần hoặc wildcard quá rộng.
- Không dùng Common Name làm phương án bỏ qua SAN khi profile yêu cầu SAN.
- Với chứng chỉ người dùng, thiết bị hoặc dịch vụ, ánh xạ định danh theo quy tắc ổn định và có kiểm soát.

### Kiểm tra mục đích và giới hạn

- Kiểm tra EKU và Key Usage theo vai trò đang xác minh.
- Kiểm tra Basic Constraints, path length và Name Constraints trên đường dẫn.
- Xử lý phần mở rộng critical theo chuẩn; không bỏ qua phần mở rộng chưa hiểu.
- Đối chiếu Certificate Policies khi chính sách relying party yêu cầu.
- Không chấp nhận chứng chỉ chỉ vì chuỗi CA hợp lệ nếu mục đích không phù hợp.

### Kiểm tra thời hạn, trạng thái và thuật toán

- Kiểm tra `notBefore` và `notAfter` trên các chứng chỉ trong đường dẫn.
- Kiểm tra CRL/OCSP hoặc cơ chế trạng thái được chấp nhận.
- Xác minh chữ ký, issuer, phạm vi và độ mới của dữ liệu trạng thái.
- Không biến `unknown`, dữ liệu cũ hoặc lỗi truy xuất thành `good`.
- Áp dụng danh sách thuật toán và tham số được phép có phiên bản.
- Không hạ mức bảo mật âm thầm để tương thích với chứng chỉ cũ.

### Xử lý lỗi theo hướng an toàn

Nếu một kiểm tra bắt buộc thất bại, mặc định là từ chối xác thực hoặc yêu cầu xử lý qua quy trình ngoại lệ đã phê duyệt. Với hệ thống ít nhạy cảm, tổ chức có thể chọn soft fail cho một số lỗi trạng thái nhằm duy trì tính sẵn sàng, nhưng phải giới hạn loại chứng chỉ, thời gian, phạm vi và biện pháp bù đắp. Soft fail không được bỏ qua chữ ký sai, định danh sai, CA không được phép hoặc thuật toán bị cấm.

## 6. Tránh đưa chứng chỉ và CA thử nghiệm vào production

Chứng chỉ thử nghiệm thường được tạo nhanh để kiểm tra chức năng. Chúng có thể dùng tên giả, khóa ngắn hạn, CA tự ký hoặc profile rộng. Nếu được chấp nhận trong production, chúng có thể tạo đường đi xác thực ngoài quy trình quản trị.

Các kiểm soát nên áp dụng:

- CA phát triển và kiểm thử có tên, namespace và trust anchor riêng.
- Chứng chỉ thử nghiệm có định danh dễ phân biệt và thời hạn ngắn theo chính sách.
- Production không cài trust anchor thử nghiệm mặc định.
- Quy trình phát hành production chỉ chấp nhận CSR và profile được phê duyệt.
- Kho lưu trữ, backup và phương tiện phân phối CA production được bảo vệ riêng.
- Quyền truy cập khóa CA production không được cấp cho nhóm phát triển hoặc kiểm thử nếu không có trách nhiệm cụ thể.
- Không sao chép khóa riêng production sang development hoặc test để tiện tái tạo dữ liệu.
- Kiểm tra trust store của production trong mỗi đợt phát hành và sau thay đổi cấu hình.

Nếu cần kiểm thử tích hợp với một CA production, nên dùng chứng chỉ thử nghiệm được phát hành theo profile giới hạn, tài khoản không có quyền nhạy cảm và dữ liệu không phải dữ liệu thật. Việc này cần phê duyệt rõ, thời hạn và quy trình thu hồi sau kiểm thử.

## 7. Quản lý certificate profile theo môi trường

Certificate profile xác định loại chứng chỉ, Subject/SAN, EKU, Key Usage, thuật toán, thời hạn và yêu cầu xác minh. Profile nên được quản lý riêng theo mục đích và môi trường.

| Thuộc tính | Development/Test | Staging | Production |
|---|---|---|---|
| Issuer | CA thử nghiệm riêng | CA staging hoặc issuer được phê duyệt cho staging | CA production được phê duyệt |
| Namespace định danh | Namespace thử nghiệm, không trùng môi trường thật nếu có thể | Namespace staging được xác định rõ | Namespace production đã đăng ký và xác minh |
| Thời hạn | Có thể ngắn hơn để hỗ trợ thử nghiệm | Theo chính sách mô phỏng production | Theo profile và chính sách rủi ro production |
| EKU/KU | Chỉ mục đích cần cho bài kiểm thử | Tương thích mục đích vận hành dự kiến | Chỉ quyền tối thiểu cho mục đích thật |
| Thuật toán | Theo baseline an toàn; không hạ thấp mặc định để tiện | Theo baseline mục tiêu production | Theo chính sách mật mã production |
| Phê duyệt | Quy trình thử nghiệm có kiểm soát | Phê duyệt phát hành staging | Phê duyệt và bằng chứng production đầy đủ |

Không nên dùng profile production làm lý do để chia sẻ khóa production sang môi trường khác. Có thể mô phỏng cấu trúc và chính sách bằng khóa và CA riêng. Khi thay đổi profile, cần phiên bản hóa, kiểm tra ảnh hưởng và xác định thời điểm áp dụng.

## 8. Quản trị trust store và thay đổi cấu hình

Trust store có thể được phân phối ở cấp tổ chức, môi trường, thiết bị hoặc ứng dụng. Dù lưu ở đâu, thay đổi cần có người chịu trách nhiệm và khả năng truy vết.

Quy trình thay đổi nên bao gồm:

1. Yêu cầu thay đổi nêu CA, trust anchor, mục đích, môi trường và lý do.
2. Xác minh nguồn gốc, dấu vân tay và quyền quản lý CA.
3. Đánh giá phạm vi ảnh hưởng: ứng dụng, người dùng, thiết bị, dịch vụ và tenant nào sẽ tin CA này.
4. Kiểm tra chính sách phát hành, giới hạn CA và khả năng thu hồi.
5. Phê duyệt độc lập theo mức rủi ro.
6. Thử nghiệm trong môi trường phù hợp trước khi triển khai rộng.
7. Phân phối qua kênh có xác minh tính toàn vẹn.
8. Kiểm tra sau triển khai và lưu phiên bản cấu hình.
9. Có kế hoạch rollback hoặc loại bỏ trust anchor nếu phát hiện sai sót.

Không nên cho phép ứng dụng tự thêm trust anchor vào kho dùng chung mà không có quy trình. Nếu một ứng dụng cần CA riêng, hãy xác định phạm vi chỉ ứng dụng đó và bảo đảm không mở rộng sang dịch vụ khác.

### Quyền truy cập quản trị

Quyền thêm hoặc xóa trust anchor có thể thay đổi ai được hệ thống tin. Đây là quyền nhạy cảm, cần giới hạn theo vai trò, xác thực mạnh, phê duyệt khi cần và nhật ký không thể bị sửa trái phép. Người có quyền triển khai ứng dụng không nhất thiết phải có quyền thay đổi trust store production.

## 9. Luân chuyển CA và thay trust anchor

CA và trust anchor có vòng đời dài, nhưng vẫn có thể cần thay thế do thuật toán, khóa, tổ chức hoặc chính sách thay đổi. Việc thay trust anchor có thể ảnh hưởng đến nhiều chứng chỉ và relying party.

Một kế hoạch chuyển đổi cần:

- Kiểm kê ứng dụng và hệ thống đang tin trust anchor cũ.
- Xác định trust anchor mới, dấu vân tay và quy trình phân phối.
- Phân phối trust anchor mới trước khi chuyển issuer nếu cần giai đoạn chồng lấp.
- Phát hành chứng chỉ mới theo chuỗi mới và kiểm thử đường dẫn ở từng môi trường.
- Xác định thời điểm dừng chấp nhận CA cũ.
- Thu hồi hoặc loại bỏ CA cũ theo chính sách và đánh giá tác động.
- Kiểm tra không còn ứng dụng phụ thuộc vào trust anchor đã loại bỏ.
- Lưu hồ sơ phê duyệt, thời gian chuyển đổi và kết quả.

Giai đoạn chồng lấp có thể cần thiết để tránh gián đoạn, nhưng không nên kéo dài vô thời hạn. Chỉ duy trì đồng thời hai trust anchor khi có mục đích, phạm vi và thời hạn rõ ràng.

## 10. Tách biệt kho tin cậy trong môi trường đa tenant

Một môi trường có thể phục vụ nhiều tổ chức hoặc tenant. Nếu tất cả tenant dùng chung trust store rộng, chứng chỉ do CA của tenant này cấp có thể bị chấp nhận trong ngữ cảnh tenant khác.

Các biện pháp:

- Xác định miền tin cậy và issuer được phép cho từng tenant.
- Ràng buộc ánh xạ định danh với tenant đã xác minh.
- Không dùng chung namespace SAN hoặc định danh nội bộ nếu không có cơ chế phân biệt.
- Kiểm tra CA, profile và phạm vi chứng chỉ trước khi ánh xạ principal.
- Tách trust store hoặc áp dụng trust policy riêng khi cần cô lập mạnh.
- Kiểm thử chứng chỉ của tenant khác để đảm bảo bị từ chối.

Việc một CA được tin trong một tenant không có nghĩa CA đó được tin toàn cục. Trust cần được đánh giá theo ngữ cảnh kết nối và phạm vi tài nguyên.

## 11. Vận hành, giám sát và phát hiện cấu hình lệch

Sau khi triển khai, trust store và chính sách có thể thay đổi do cập nhật hệ thống, cài đặt phần mềm, khôi phục backup hoặc thao tác quản trị. Cần có cơ chế phát hiện cấu hình thực tế lệch khỏi baseline đã phê duyệt.

Thông tin nên kiểm tra định kỳ:

- Danh sách trust anchor theo môi trường và ứng dụng.
- Dấu vân tay, chủ sở hữu, ngày thêm, ngày rà soát và mục đích của từng CA.
- Chứng chỉ trung gian được cache và nguồn tải về.
- Profile chứng chỉ và phiên bản chính sách thuật toán.
- Cấu hình xác minh hostname, EKU, Key Usage và trạng thái thu hồi.
- Quyền quản trị trust store và lịch sử thay đổi.
- Các chứng chỉ thử nghiệm xuất hiện trong production.
- Lỗi xác minh tăng đột biến hoặc chứng chỉ được cấp bởi issuer ngoài dự kiến.

Các dấu hiệu cảnh báo gồm:

- Một trust anchor mới xuất hiện mà không có yêu cầu thay đổi.
- CA phát triển được cài vào production.
- Nhiều ứng dụng đột ngột chấp nhận chứng chỉ từ issuer lạ.
- Kiểm tra hostname hoặc trạng thái thu hồi bị tắt.
- Chứng chỉ production được phát hành với profile hoặc thuật toán ngoài baseline.
- Quyền quản trị trust store được mở rộng bất thường.

Nhật ký nên ghi ai thay đổi, thay đổi gì, ở môi trường nào, khi nào và dựa trên phê duyệt nào. Không lưu khóa riêng hoặc bí mật mở khóa trong nhật ký.

## 12. Xử lý sự cố cấu hình tin cậy

Khi xác minh chứng chỉ thất bại sau một thay đổi, cần tìm nguyên nhân mà không tắt các kiểm tra bảo mật để khôi phục kết nối một cách tạm thời.

### Một chứng chỉ hợp lệ bị từ chối

Kiểm tra theo thứ tự:

1. Chứng chỉ có còn trong thời hạn không?
2. Định danh SAN có khớp đích không?
3. Đường dẫn có kết thúc ở trust anchor được môi trường này chấp nhận không?
4. CA trung gian có đúng vai trò, Key Usage và Name Constraints không?
5. EKU và Key Usage của chứng chỉ đầu cuối có phù hợp không?
6. Thuật toán và tham số có đáp ứng baseline không?
7. CRL/OCSP có hợp lệ và đủ mới không?
8. Kho tin cậy có bị thay đổi hoặc thiếu trust anchor sau cập nhật không?

Không nên thêm CA mới vào production chỉ để làm hết lỗi. Trước tiên phải xác minh CA đó có được phê duyệt cho đúng mục đích và môi trường không.

### Một chứng chỉ không được phép lại được chấp nhận

Đây là tình huống cần ưu tiên điều tra. Kiểm tra trust store, CA mới được thêm, cấu hình bỏ qua hostname/EKU, đường dẫn thay thế, cache và thay đổi chính sách. Nếu có nguy cơ tin nhầm CA, cần giới hạn kết nối, loại bỏ trust anchor không hợp lệ, thu hồi chứng chỉ liên quan và đánh giá các phiên đã xác thực.

### Không truy cập được CRL/OCSP

Phân biệt lỗi mạng, DNS, endpoint, chữ ký phản hồi và dữ liệu trạng thái quá cũ. Áp dụng đúng chính sách fail-closed/soft-fail của môi trường. Không được chuyển một lỗi truy xuất thành kết quả `good` hoặc tắt kiểm tra thu hồi trên diện rộng.

## 13. Triển khai thay đổi giữa các môi trường

Một thay đổi PKI nên được thử nghiệm theo từng môi trường với cùng một bộ tiêu chí chấp nhận, nhưng dùng CA, khóa và dữ liệu phù hợp với môi trường đó.

Quy trình gợi ý:

1. Xác định mục tiêu thay đổi: thêm CA, thay trust anchor, đổi profile hoặc cập nhật thuật toán.
2. Tạo thay đổi và hồ sơ kiểm thử trong development bằng trust domain riêng.
3. Kiểm thử âm tính: chứng chỉ từ CA sai, sai tên, sai EKU, hết hạn, bị thu hồi và thuật toán không được phép phải bị từ chối.
4. Chuyển cấu hình đã được rà soát sang test/QA và staging qua quy trình phê duyệt.
5. Xác nhận staging không tin CA thử nghiệm ngoài dự kiến và có hành vi tương đương baseline production.
6. Phê duyệt production riêng, xác minh gói cấu hình và dấu vân tay trust anchor trước triển khai.
7. Triển khai theo đợt, giám sát lỗi xác minh và có phương án rollback.
8. Sau triển khai, kiểm tra lại trust store thực tế và loại bỏ cấu hình tạm.

Không sao chép nguyên kho tin cậy từ development lên production. Chỉ đưa vào môi trường tiếp theo những trust anchor và chính sách đã được phê duyệt cho môi trường đó.

## 14. Checklist cấu hình mặc định an toàn

### Trust store

- [ ] Mỗi môi trường có kho tin cậy hoặc trust policy được xác định riêng.
- [ ] Trust anchor được phân phối qua kênh đáng tin và có dấu vân tay được xác minh.
- [ ] Không tự động tin chứng chỉ AIA, CA trung gian hoặc chứng chỉ tự ký đầu cuối.
- [ ] CA thử nghiệm không được tin trong production.
- [ ] Quyền thêm/xóa trust anchor bị giới hạn và có kiểm toán.
- [ ] Có lịch rà soát và kế hoạch thay thế trust anchor.

### Xác minh chứng chỉ

- [ ] Kiểm tra đầy đủ chuỗi, thời hạn, chữ ký và vai trò CA.
- [ ] Bật xác minh SAN/hostname theo đúng loại định danh.
- [ ] Kiểm tra EKU, Key Usage, Basic Constraints và Name Constraints.
- [ ] Áp dụng chính sách thuật toán và tham số được phép.
- [ ] Kiểm tra trạng thái CRL/OCSP và độ mới.
- [ ] Không bỏ qua lỗi xác minh bắt buộc trong production.

### Phân tách môi trường và vận hành

- [ ] Không chia sẻ khóa riêng CA production với môi trường thấp hơn.
- [ ] Certificate profile và namespace phân biệt môi trường.
- [ ] Có quy trình phê duyệt và kiểm thử thay đổi trước production.
- [ ] Có giám sát cấu hình lệch và trust anchor ngoài dự kiến.
- [ ] Có quy trình ứng cứu khi CA hoặc trust store bị xâm nhập.
- [ ] Nhật ký đủ để truy vết nhưng không chứa khóa riêng hoặc bí mật mở khóa.

## 15. Tình huống tự đánh giá

**Tình huống 1: Một CA phát triển được thêm vào trust store production để nhóm kỹ thuật kiểm thử nhanh.** Có thể giữ lại sau khi kiểm thử kết thúc không?

Không. CA thử nghiệm không nên nằm trong kho tin cậy production nếu không có phê duyệt rõ cho mục đích đó. Cần loại bỏ sau kiểm thử và xác nhận không còn ứng dụng nào tin CA này.

**Tình huống 2: Một chứng chỉ trung gian được tải thành công từ AIA.** Có nên thêm nó vào trust store làm trust anchor không?

Không. Chứng chỉ tải về chỉ là dữ liệu issuer để xây dựng đường dẫn. Nó phải được xác minh đến trust anchor đã được chấp nhận; việc tải thành công không tạo ra niềm tin.

**Tình huống 3: Một ứng dụng production gặp lỗi hostname sau khi thay chứng chỉ.** Có nên tắt hostname validation để dịch vụ hoạt động lại không?

Không. Cần sửa SAN hoặc cấu hình định danh đích, sau đó kiểm thử lại. Tắt hostname validation có thể khiến chứng chỉ của máy chủ khác được chấp nhận.

**Tình huống 4: Staging và production cùng tin một CA gốc nhưng dùng CA trung gian khác nhau.** Mô hình này có thể an toàn không?

Có thể, nếu CA gốc được bảo vệ ở mức phù hợp, các intermediate được giới hạn và relying party chỉ chấp nhận đúng nhánh theo môi trường. Cần kiểm thử để chứng minh chứng chỉ staging không được chấp nhận trong production ngoài chính sách.

**Tình huống 5: Sau cập nhật cấu hình, một số chứng chỉ production hợp lệ bị từ chối vì thiếu trust anchor.** Có nên nhập toàn bộ trust store của staging vào production không?

Không. Cần xác định chính xác CA nào được phê duyệt cho production, xác minh nguồn và dấu vân tay, rồi thêm qua quy trình thay đổi có kiểm soát. Không nhập nguyên kho từ môi trường khác.

**Tình huống 6: Một tài khoản có quyền triển khai ứng dụng cũng có quyền thêm CA vào trust store production.** Đây có phải phân tách nhiệm vụ phù hợp không?

Không nhất thiết. Quyền triển khai và quyền thay đổi miền tin cậy có tác động khác nhau. Nên tách quyền, yêu cầu phê duyệt độc lập và ghi nhật ký thay đổi trust anchor.

## 16. Kết luận

Cấu hình mặc định an toàn cần chỉ tin CA được phê duyệt, xác minh đầy đủ chuỗi, định danh, mục đích, thuật toán, thời hạn và trạng thái thu hồi. Trust store là cấu hình bảo mật quan trọng, không phải bộ sưu tập chứng chỉ được tự động mở rộng. Việc phân tách trust anchor, CA trung gian, profile và chính sách theo môi trường giúp ngăn chứng chỉ thử nghiệm được chấp nhận trong production và giới hạn phạm vi ảnh hưởng khi có sự cố.

Tổ chức cần quản lý trust anchor qua quy trình phê duyệt, phân phối có xác minh, rà soát định kỳ và thay đổi có thể kiểm toán. Khi triển khai giữa các môi trường, chỉ chuyển những cấu hình đã được phê duyệt cho môi trường đích; không sao chép nguyên kho tin cậy hoặc khóa CA production sang môi trường thấp hơn. Khi có lỗi xác minh, cần tìm nguyên nhân và sửa cấu hình đúng chính sách, không tắt kiểm tra để che lỗi. Các nguyên tắc này giúp duy trì ranh giới tin cậy rõ ràng và vận hành xác thực chứng chỉ nhất quán.
