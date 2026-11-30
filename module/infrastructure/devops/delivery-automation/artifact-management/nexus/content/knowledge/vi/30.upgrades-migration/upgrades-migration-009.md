# Xác định giới hạn quay lui sau khi đã chuyển đổi lược đồ dữ liệu

Khi nâng cấp Sonatype Nexus Repository, thay đổi phiên bản ứng dụng có thể đi kèm thay đổi cấu trúc hoặc cách lưu trữ dữ liệu. Quá trình khởi động phiên bản mới có thể cập nhật lược đồ, chuyển đổi bản ghi, tái tạo chỉ mục hoặc thay đổi định dạng metadata. Sau khi các thay đổi này được ghi vào kho dữ liệu, việc thay lại bộ cài cũ không đảm bảo Nexus phiên bản trước có thể đọc được dữ liệu mới.

Vì vậy, giới hạn quay lui phải được xác định trước khi bắt đầu nâng cấp. Đội vận hành cần biết chính xác thời điểm dữ liệu không còn tương thích ngược, trạng thái nào có thể phục hồi bằng cách khôi phục bản sao lưu, và dữ liệu phát sinh sau thời điểm sao lưu sẽ được xử lý ra sao.

## 1. Phân biệt quay lui ứng dụng và quay lui dữ liệu

Quay lui ứng dụng là đưa binary, image hoặc cấu hình chạy về phiên bản trước. Quay lui dữ liệu là đưa database, blob store và các trạng thái liên quan về một thời điểm trước đó. Hai thao tác này có quan hệ chặt chẽ nhưng không thể thay thế cho nhau.

Trong Nexus Repository, database lưu metadata và quan hệ giữa repository, component, asset cùng các đối tượng quản lý khác. Blob store lưu nội dung artifact thực tế. Tùy phiên bản và cách triển khai, database có thể nằm trong vùng dữ liệu nhúng hoặc được cung cấp riêng; blob store có thể nằm trên đĩa cục bộ hoặc hệ thống lưu trữ bên ngoài. Cấu hình, thông tin bảo mật và khóa cần thiết để giải mã secret cũng có thể ảnh hưởng đến khả năng khôi phục.

Nếu chỉ đưa ứng dụng về phiên bản cũ nhưng giữ database đã được chuyển đổi, phiên bản cũ có thể gặp lỗi đọc dữ liệu, lỗi khởi động hoặc hoạt động với trạng thái không được hỗ trợ. Nếu chỉ khôi phục database mà giữ blob store ở thời điểm khác, metadata có thể trỏ đến blob không còn tồn tại, hoặc blob store có thể chứa nội dung không còn được database tham chiếu. Một lần quay lui đáng tin cậy phải khôi phục một bộ trạng thái nhất quán.

## 2. Xác định ranh giới tương thích của schema migration

Ranh giới quay lui là thời điểm sớm nhất mà dữ liệu đã thay đổi theo cách khiến phiên bản trước không còn được hỗ trợ hoặc không thể đọc an toàn. Với mỗi lần nâng cấp, hãy xác định ranh giới này từ tài liệu phát hành và hướng dẫn nâng cấp của Sonatype cho đúng phiên bản nguồn, phiên bản đích và kiểu triển khai đang dùng.

Các dấu hiệu cần kiểm tra gồm:

- Phiên bản đích yêu cầu nâng cấp qua một hoặc nhiều phiên bản trung gian.
- Quá trình khởi động thực hiện migration, chuyển đổi định dạng database hoặc cập nhật metadata.
- Migration thay đổi cấu trúc bảng, cách biểu diễn dữ liệu, chỉ mục hoặc quan hệ giữa metadata và blob.
- Tài liệu phiên bản nêu rõ giới hạn downgrade, yêu cầu backup/restore hoặc thay đổi database backend.
- Log khởi động ghi nhận migration bắt đầu, hoàn tất hoặc dừng giữa chừng.

Không suy ra rằng migration có thể đảo ngược chỉ vì nó hoàn tất thành công. Migration có thể được thiết kế theo hướng tiến một chiều; ngay cả khi một số thay đổi có thể đảo ngược về mặt kỹ thuật, Sonatype vẫn có thể không hỗ trợ chạy phiên bản cũ trên database mới. Chỉ coi downgrade trực tiếp là khả thi khi tài liệu chính thức của đúng phiên bản xác nhận rõ điều đó.

Nên mô tả trạng thái nâng cấp theo bốn giai đoạn:

| Giai đoạn | Trạng thái dữ liệu | Cách xử lý quay lui |
|---|---|---|
| Chưa bắt đầu migration | Chưa có thay đổi schema do phiên bản đích tạo ra | Có thể dừng quy trình và trở về phiên bản cũ theo hướng dẫn được hỗ trợ; vẫn phải xác minh không có ghi dữ liệu ngoài dự kiến. |
| Migration đang chạy hoặc không xác định được kết quả | Database có thể đã được cập nhật một phần | Dừng các lần khởi động tiếp theo, giữ log và bản chụp phục vụ điều tra, rồi khôi phục bộ backup nhất quán trước nâng cấp. Không thử mở database này bằng binary cũ. |
| Migration hoàn tất, chưa mở lại ghi dữ liệu | Database đã ở trạng thái mới nhưng chưa phát sinh giao dịch vận hành sau nâng cấp | Ưu tiên sửa lỗi theo hướng tiến; nếu phải quay lui, khôi phục toàn bộ trạng thái trước nâng cấp. Chỉ downgrade trực tiếp khi được hỗ trợ rõ ràng. |
| Migration hoàn tất và đã có ghi dữ liệu mới | Database và blob store có thể chứa artifact, metadata hoặc cấu hình phát sinh sau cutover | Khôi phục backup cũ sẽ làm mất các thay đổi sau backup. Cần kế hoạch đối soát và phát lại dữ liệu, hoặc ưu tiên sửa lỗi trên phiên bản mới. |

Điểm quan trọng là trạng thái “migration hoàn tất” không đồng nghĩa với “có thể downgrade”. Ranh giới tương thích thường được quyết định bởi thay đổi dữ liệu đầu tiên, không phải thời điểm người dùng bắt đầu sử dụng giao diện phiên bản mới.

## 3. Xác định phạm vi dữ liệu phải khôi phục

Trước khi nâng cấp, lập danh sách đầy đủ các thành phần tạo nên trạng thái Nexus. Phạm vi cụ thể phụ thuộc kiến trúc triển khai, nhưng thường cần xem xét:

1. **Database:** toàn bộ dữ liệu metadata và trạng thái giao dịch liên quan, dù database được nhúng hay đặt trên hệ quản trị bên ngoài.
2. **Blob store:** tất cả vùng lưu artifact mà các repository sử dụng, bao gồm vùng lưu trên đĩa hoặc dịch vụ lưu trữ đối tượng.
3. **Cấu hình:** cấu hình repository, kết nối, tác vụ, proxy, TLS và các thiết lập vận hành được quản lý ngoài database.
4. **Thông tin bảo mật:** chứng thư, secret, khóa mã hóa hoặc tệp bảo vệ cần thiết để Nexus đọc lại cấu hình đã mã hóa.
5. **Thành phần mở rộng:** plugin, script và cấu hình bổ sung tương thích với phiên bản cần phục hồi.

Database và blob store phải đại diện cho cùng một điểm thời gian. Một bản backup database được tạo lúc 10:00 không thể mặc nhiên ghép với bản blob store được sao chép lúc 14:00 nếu trong khoảng đó Nexus vẫn nhận upload hoặc thay đổi dữ liệu. Hãy chặn ghi, dừng Nexus theo quy trình phù hợp, hoặc dùng cơ chế snapshot nhất quán của nền tảng lưu trữ để tạo một điểm phục hồi đồng bộ.

Với triển khai nhiều node, cần dừng hoặc đưa toàn bộ node vào trạng thái không nhận ghi trước khi chụp backup. Không để node phiên bản mới tiếp tục ghi trong khi một node phiên bản cũ được đưa trở lại sử dụng cùng kho dữ liệu. Với blob store bên ngoài, cần xác minh cơ chế snapshot, versioning hoặc backup của nhà cung cấp và bảo đảm mọi vùng được repository tham chiếu đều nằm trong phạm vi phục hồi.

## 4. Đặt giới hạn mất dữ liệu và thời gian phục hồi

Hai chỉ số cần được thống nhất trước khi triển khai là:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất khi phải quay lui. Nếu backup được chốt trước nâng cấp và Nexus không nhận ghi cho đến khi quyết định go/no-go, RPO đối với giai đoạn nâng cấp có thể được giới hạn tại điểm backup đó.
- **RTO (Recovery Time Objective):** thời gian tối đa cho phép để khôi phục dịch vụ, tính cả dừng hệ thống, phục hồi database và blob store, khởi động, kiểm tra và mở lại lưu lượng.

Ví dụ, một nhóm vận hành có thể đặt mục tiêu RPO bằng 0 đối với các artifact đã được xác nhận trước cửa sổ nâng cấp và RTO là 90 phút. Đây chỉ là mục tiêu minh họa; nhóm phải tính thời gian phục hồi thực tế từ dung lượng database, dung lượng blob store, băng thông và kết quả diễn tập.

Hãy ghi rõ thời điểm chốt backup, thời điểm bắt đầu migration, thời điểm cho phép CI/CD publish trở lại và người có quyền quyết định tiếp tục hay quay lui. Nếu Nexus đã nhận upload sau backup, cần xác định nguồn có thể phát lại artifact, chẳng hạn pipeline build hoặc registry nguồn. Không được coi các bản ghi phát sinh sau backup là tự động tồn tại sau khi phục hồi.

## 5. Chuẩn bị phương án trước khi nâng cấp

Một phương án quay lui có thể thực hiện được cần hoàn thành các bước sau trước khi chạy migration:

1. **Xác minh đường nâng cấp:** đối chiếu phiên bản hiện tại, phiên bản đích, các phiên bản trung gian bắt buộc, yêu cầu runtime, database và plugin với tài liệu phát hành tương ứng.
2. **Chốt điểm phục hồi:** thông báo cửa sổ bảo trì, tạm dừng pipeline publish và các client có quyền ghi, xử lý hoặc tạm dừng tác vụ có thể làm thay đổi trạng thái repository.
3. **Tạo backup nhất quán:** backup database, tất cả blob store, cấu hình và thông tin bảo mật cần thiết. Ghi nhận phiên bản Nexus, thời điểm backup và vị trí lưu từng thành phần.
4. **Kiểm tra khả năng khôi phục:** phục hồi thử vào môi trường cô lập bằng đúng phiên bản Nexus trước nâng cấp. Kiểm tra đăng nhập, repository, metadata và khả năng tải artifact. Một file backup tồn tại trên đĩa chưa chứng minh rằng nó có thể phục hồi.
5. **Định nghĩa điều kiện dừng:** thống nhất lỗi nào cho phép tiếp tục xử lý trên phiên bản mới, lỗi nào yêu cầu quay lui, thời hạn ra quyết định và người phê duyệt.
6. **Bảo vệ bản backup:** giới hạn quyền ghi, lưu bản sao ở vị trí độc lập với hệ thống đang nâng cấp và giữ lại đủ lâu để hoàn tất giai đoạn xác nhận sau nâng cấp.

Nếu không thể tạo hoặc kiểm chứng backup đồng bộ giữa database và blob store, chưa nên bắt đầu schema migration. Khi chưa biết ranh giới tương thích hoặc chưa có đường phục hồi đã diễn tập, kế hoạch nâng cấp chưa có phương án quay lui đáng tin cậy.

## 6. Thực hiện quay lui khi migration gặp sự cố

Khi quyết định quay lui, thực hiện theo runbook đã được diễn tập. Trình tự tham khảo:

1. Dừng lưu lượng đến Nexus; tạm dừng pipeline và client có thể upload, xóa hoặc thay đổi repository.
2. Dừng toàn bộ node Nexus theo quy trình vận hành. Nếu migration thất bại giữa chừng, không tiếp tục khởi động lặp lại bằng phiên bản cũ để “thử xem có chạy được không”.
3. Lưu log, thông tin phiên bản và bản chụp trạng thái lỗi nếu cần điều tra. Bản chụp này không thay thế backup phục hồi.
4. Chọn đúng bộ backup đã được xác minh, cùng thời điểm cho database và blob store. Kiểm tra lại phiên bản Nexus tương ứng với bộ dữ liệu đó.
5. Khôi phục database, blob store, cấu hình và thành phần bảo mật liên quan theo quy trình của môi trường. Không ghép database từ backup với blob store hiện tại nếu chưa chứng minh được tính nhất quán.
6. Khởi động phiên bản Nexus tương ứng với backup. Với hệ thống nhiều node, xác nhận node đầu tiên hoạt động ổn định rồi mới đưa các node còn lại trở lại theo kiến trúc triển khai.
7. Thực hiện kiểm tra chức năng và đối soát dữ liệu trước khi mở lại lưu lượng ghi. Ghi nhận mọi artifact phát sinh sau thời điểm backup cần được phát lại hoặc xử lý riêng.

Nếu database đã được migration một phần, hãy xem trạng thái đó là không đáng tin cậy cho đến khi được phục hồi hoặc được Sonatype hướng dẫn xử lý. Không sửa trực tiếp schema, xóa bảng, đổi version marker hoặc tự viết script đảo migration để ép phiên bản cũ khởi động; các thao tác này có thể làm mất khả năng phục hồi và vượt khỏi quy trình được hỗ trợ.

## 7. Kiểm chứng sau khi phục hồi

Trước khi mở lại CI/CD và người dùng, xác minh tối thiểu:

- Nexus khởi động bằng đúng phiên bản mục tiêu của phương án phục hồi và log không còn lỗi database hoặc migration.
- Người dùng và quyền truy cập hoạt động đúng; repository hosted, proxy và group hiển thị đúng cấu hình.
- Có thể tìm metadata của một số component đại diện và tải artifact về để kiểm tra checksum với nguồn đáng tin cậy.
- Các blob store được gắn đúng, artifact cũ có thể đọc và không xuất hiện lỗi thiếu nội dung khi tải.
- Các tác vụ cần thiết, chứng thư, kết nối và plugin hoạt động theo cấu hình đã khôi phục.
- Pipeline thử nghiệm có thể resolve dependency hoặc publish artifact theo đúng quyền hạn sau khi nhóm cho phép ghi trở lại.

Chỉ kiểm tra trang đăng nhập hoặc trạng thái tiến trình là chưa đủ. Nexus có thể khởi động thành công nhưng vẫn có lỗi liên kết metadata với blob store, lỗi quyền hoặc lỗi khi tải một nhóm artifact cụ thể.

## 8. Ví dụ: nâng cấp thất bại sau khi schema migration bắt đầu

Giả sử Nexus đang chạy phiên bản A và kế hoạch nâng cấp lên phiên bản B. Trước cửa sổ bảo trì, nhóm đã dừng publish, tạo backup database cùng blob store, backup cấu hình và phục hồi thử thành công trong môi trường kiểm thử. Khi khởi động B, log cho thấy migration bắt đầu nhưng tiến trình dừng do lỗi.

Ở thời điểm này, nhóm chưa biết chắc database đã thay đổi đến đâu. Việc thay binary B bằng A rồi khởi động lại có thể khiến A đọc một schema không tương thích. Runbook đúng là dừng các node, lưu log để điều tra, khôi phục đồng bộ database và blob store từ điểm backup trước nâng cấp, phục hồi cấu hình tương ứng, sau đó khởi động A và chạy kiểm tra dữ liệu.

Nếu B đã khởi động thành công và nhóm cho phép pipeline publish artifact mới trước khi phát hiện lỗi, phục hồi backup trước nâng cấp sẽ đưa hệ thống về trạng thái cũ và bỏ qua các ghi nhận sau backup. Nhóm phải liệt kê artifact bị ảnh hưởng, lấy lại từ pipeline hoặc nguồn phát hành có thẩm quyền, rồi publish lại sau khi hệ thống ổn định. Nếu không thể đối soát đầy đủ, cần cân nhắc sửa lỗi trên B theo hướng tiến thay vì quay lui dữ liệu.

## 9. Checklist quyết định go/no-go

Trước khi bắt đầu migration, người phụ trách nâng cấp cần trả lời được các câu hỏi sau:

- Đường nâng cấp và giới hạn downgrade của đúng cặp phiên bản đã được xác minh chưa?
- Ranh giới schema migration và cách nhận biết migration bắt đầu, hoàn tất hoặc thất bại đã rõ chưa?
- Backup database, toàn bộ blob store, cấu hình và thông tin bảo mật có cùng điểm phục hồi chưa?
- Bản backup đã được phục hồi thử bằng đúng phiên bản Nexus trước nâng cấp chưa?
- RPO, RTO, cửa sổ dừng ghi và người ra quyết định quay lui đã được thống nhất chưa?
- Có cách nhận diện và phát lại artifact được publish sau thời điểm backup không?
- Runbook có bước dừng toàn bộ node, khôi phục đồng bộ và kiểm chứng trước khi mở lại lưu lượng không?

Chỉ bắt đầu nâng cấp khi các câu trả lời đủ rõ để đội vận hành thực hiện được phương án phục hồi trong thời gian cho phép. Sau khi schema migration đã ghi dữ liệu mới, hãy coi việc quay lui là một hoạt động phục hồi toàn bộ trạng thái từ backup, trừ khi Sonatype xác nhận một đường downgrade cụ thể được hỗ trợ.
