# Tắt tính năng khẩn cấp và giới hạn đối với tác dụng phụ đã xảy ra

Tách triển khai khỏi phát hành giúp đội ngũ đưa mã mới vào môi trường mà chưa phải bật ngay hành vi mới cho người dùng. Feature flag có thể giữ tính năng ở trạng thái tắt, mở cho một nhóm nhỏ hoặc bật theo từng giai đoạn. Khi phát hiện lỗi sau phát hành, đội ngũ cũng có thể dùng flag để ngừng kích hoạt hành vi gây sự cố mà không cần triển khai lại toàn bộ ứng dụng.

Tuy nhiên, **tắt tính năng không đồng nghĩa với hoàn tác những gì tính năng đã làm**. Nếu phiên bản mới đã gửi email, phát lệnh thanh toán, ghi dữ liệu, phát message hoặc gọi webhook, việc chuyển flag sang off thường chỉ ngăn các lần thực thi tiếp theo đi qua nhánh tính năng đó. Tác dụng phụ đã xảy ra cần được đánh giá và xử lý riêng.

Một quy trình khẩn cấp đáng tin cậy phải xác định được tính năng cần tắt, phạm vi ảnh hưởng, thời gian truyền trạng thái đến các instance, công việc đang chạy và các side effect đã commit. Đội ngũ cần kiểm tra rằng hành vi mới thực sự dừng, hệ thống còn lại vẫn hoạt động và dữ liệu đã phát sinh được đối soát trước khi kết luận sự cố đã được kiểm soát.

## 1. Phân biệt deploy, release và tắt tính năng

Ba hành động này tác động đến các lớp khác nhau:

- **Deploy:** đưa artifact và cấu hình của một phiên bản vào môi trường đích. Mã mới có thể đã nằm trên máy chủ hoặc container.
- **Release:** cho phép một tính năng hoặc hành vi được sử dụng bởi một nhóm người dùng, tenant hoặc toàn bộ hệ thống.
- **Disable feature:** ngừng kích hoạt một hành vi đang được điều khiển bằng feature flag hoặc cơ chế điều khiển tương đương.

Ví dụ, một phiên bản Orders API có thể đã được deploy lên toàn bộ replica nhưng tính năng tính phí mới vẫn off. Khi đội ngũ bật flag cho 5% tenant, đó là bước release có kiểm soát. Nếu phát hiện tính phí sai, tắt flag có thể ngăn tenant mới đi vào logic tính phí đó trong các request tiếp theo.

Việc tắt flag không nhất thiết đưa ứng dụng về binary cũ. Process vẫn chạy cùng artifact, các endpoint khác vẫn hoạt động và schema có thể đã được mở rộng. Điều này hữu ích khi lỗi nằm trong một nhánh tính năng độc lập và phiên bản hiện tại có thể tiếp tục phục vụ các chức năng còn lại.

Cũng cần phân biệt việc tắt một tính năng với việc thu hồi quyền truy cập. Feature flag điều khiển hành vi phát hành; authorization policy quyết định chủ thể nào được phép thực hiện hành động. Không dùng flag làm ranh giới bảo mật duy nhất hoặc thay thế kiểm tra quyền ở server.

## 2. Mục tiêu của cơ chế tắt khẩn cấp

Một emergency kill switch là cơ chế cho phép người hoặc hệ thống có thẩm quyền ngăn nhanh một hành vi cụ thể khi có rủi ro. Nó cần hỗ trợ một số mục tiêu:

- Ngừng tạo thêm tác dụng phụ từ nhánh tính năng có lỗi.
- Giới hạn người dùng, tenant, khu vực hoặc loại giao dịch bị ảnh hưởng.
- Giữ các chức năng độc lập tiếp tục hoạt động nếu an toàn.
- Cho phép xác minh trạng thái flag và thời điểm thay đổi trên các instance.
- Cung cấp đường thao tác rõ ràng trong sự cố, không phụ thuộc vào một chuỗi deploy dài.
- Lưu dấu vết ai đã thay đổi, thay đổi gì, vì sao và kết quả ra sao.

Kill switch cần có phạm vi nhỏ và tên gọi thể hiện rõ hành vi mà nó điều khiển. Một flag như `disable_new_pricing` hoặc `enable_new_checkout` dễ hiểu hơn một biến chung như `mode=2`. Với tính năng nguy hiểm, cần xác định trước trạng thái an toàn khi flag chưa được tải hoặc hệ thống điều khiển không truy cập được.

Một kill switch tốt không chỉ có nút off. Nó cần một hợp đồng hành vi: khi off thì request mới đi theo nhánh nào, job đang chạy được xử lý ra sao, dữ liệu nào vẫn được đọc, các API nào tiếp tục khả dụng và những side effect nào bị chặn.

## 3. Thiết kế flag để có thể tắt an toàn

Feature flag nên được thiết kế ngay khi xây dựng tính năng, không đợi đến khi xảy ra sự cố mới bổ sung.

Một định nghĩa flag cần nêu:

- **Tên và mục đích:** hành vi cụ thể được điều khiển.
- **Owner:** nhóm hoặc người chịu trách nhiệm.
- **Default:** giá trị khi chưa có cấu hình hoặc không thể lấy trạng thái.
- **Scope:** toàn hệ thống, môi trường, tenant, user, khu vực hoặc request.
- **Evaluation point:** thời điểm ứng dụng đọc và áp dụng flag.
- **Off behavior:** hành vi thay thế khi flag tắt.
- **Propagation:** cách trạng thái mới đến các instance và cache.
- **Audit:** cách ghi nhận thay đổi và người thực hiện.
- **Expiry/review:** thời điểm xem xét hoặc loại bỏ flag tạm thời.

Nên đặt flag tại ranh giới có thể ngăn side effect. Ví dụ, nếu mục tiêu là dừng tạo thanh toán mới, kiểm tra flag phải nằm trước lệnh gọi payment provider và trước khi ghi trạng thái “đang yêu cầu thanh toán”. Chỉ ẩn nút thanh toán ở giao diện không đủ vì client cũ hoặc request trực tiếp vẫn có thể gọi API.

Một ví dụ logic minh họa:

~~~text
handlePayment(request):
    authorize(request)
    validate(request)

    if emergencyPaymentDisabled():
        return controlledUnavailableResponse()

    claimIdempotencyKey(request)
    createPaymentAttempt()
    callPaymentProvider()
    persistResult()
~~~

Thứ tự thực tế phải được thiết kế cùng transaction và idempotency. Điểm quan trọng là kiểm tra flag ở server trước khi bắt đầu side effect không thể đảo ngược. Nếu request đã qua điểm kiểm tra và đang gọi provider, thay đổi flag không tự hủy được lời gọi đó.

Không nên dùng một flag duy nhất để điều khiển nhiều hành vi không liên quan. Nếu tắt toàn bộ checkout chỉ để ngăn một phương thức thanh toán lỗi, tác động có thể lớn hơn cần thiết. Chia flag theo năng lực hoặc đường xử lý giúp giới hạn blast radius.

## 4. Chọn trạng thái mặc định và hành vi khi control plane lỗi

Ứng dụng có thể đọc flag từ dịch vụ cấu hình từ xa, SDK, file cục bộ hoặc cache. Cần quyết định điều gì xảy ra khi không thể lấy trạng thái mới.

Không có một default đúng cho mọi flag:

- Với tính năng mới chưa được phát hành, default off thường an toàn hơn.
- Với một đường xử lý thiết yếu đã được xác minh, tự động tắt khi control plane lỗi có thể gây gián đoạn lớn.
- Với một hành vi có thể gây mất dữ liệu hoặc side effect tài chính, trạng thái không rõ có thể cần chặn hành động mới cho đến khi xác minh.
- Với flag chỉ ảnh hưởng đến trải nghiệm tùy chọn, có thể tiếp tục dùng giá trị cache gần nhất trong một giới hạn được xác định.

Chính sách cần phân biệt **không tải được cấu hình lần đầu** với **mất kết nối sau khi đã tải cấu hình hợp lệ**. Hai tình huống có thể có cách xử lý khác nhau.

Một số nguyên tắc:

- Ghi rõ default trong code và cấu hình, không để giá trị ngầm định khó hiểu.
- Đặt TTL cho cache và quy định thời gian tối đa một instance được dùng trạng thái cũ.
- Với kill switch quan trọng, hỗ trợ cập nhật nhanh hoặc một đường điều khiển dự phòng đã được kiểm soát.
- Không để lỗi truy cập feature flag khiến mọi request rơi vào trạng thái cho phép ngoài ý muốn.
- Không làm cho dịch vụ flag trở thành dependency đồng bộ bắt buộc trên mỗi request nếu điều đó tạo điểm lỗi mới; dùng cache và cơ chế cập nhật phù hợp.
- Ghi nhận trạng thái flag mà instance thực sự đang sử dụng, cùng thời điểm cập nhật gần nhất.

Nếu chọn fail-closed cho một thao tác nhạy cảm, cần phản hồi có kiểm soát để người dùng biết hành động tạm thời không khả dụng. Không nên trả thành công giả hoặc âm thầm bỏ qua bước nghiệp vụ.

## 5. Phạm vi tắt: toàn hệ thống hay một nhóm cụ thể?

Tắt toàn bộ tính năng có thể là hành động nhanh nhất nhưng cũng có thể làm gián đoạn nhiều người dùng không bị ảnh hưởng. Nếu kiến trúc hỗ trợ, hãy chọn phạm vi nhỏ nhất đủ để kiểm soát sự cố.

Các phạm vi thường dùng:

| Phạm vi | Ví dụ | Khi phù hợp |
|---|---|---|
| Một request hoặc workflow | Chặn loại giao dịch có điều kiện lỗi | Lỗi chỉ xuất hiện ở một loại thao tác |
| Một user hoặc tài khoản nội bộ | Tắt cho tài khoản thử nghiệm | Sự cố được tái hiện ở một nhóm nhỏ |
| Một tenant | Tắt tính năng cho tenant có cấu hình đặc biệt | Hệ thống đa tenant |
| Một khu vực | Tắt ở một region hoặc market | Lỗi phụ thuộc hạ tầng hoặc quy định khu vực |
| Một phương thức hoặc provider | Ngừng một payment method | Một tích hợp ngoài gặp lỗi |
| Toàn bộ tính năng | Tắt logic mới trên mọi instance | Lỗi nghiêm trọng hoặc phạm vi chưa xác định |

Cần xác định thứ tự ưu tiên giữa flag toàn cục và flag theo tenant. Ví dụ, global off phải có quyền chặn mọi override theo tenant; một tenant không được tự bật lại tính năng sau khi đã bị kill switch toàn cục vô hiệu hóa.

Không để client tự quyết định phạm vi an toàn. Server phải đánh giá flag và policy trên request thực tế. Các thuộc tính dùng để chọn cohort cần được xác thực và không được tin trực tiếp nếu client có thể sửa.

## 6. Quy trình tắt tính năng trong sự cố

Khi có tín hiệu cho thấy một tính năng gây lỗi, mục tiêu đầu tiên là ngăn tác động tiếp tục tăng. Một trình tự vận hành có thể gồm:

1. **Xác nhận tín hiệu:** xác định service, version, flag, loại giao dịch và thời điểm bắt đầu bất thường.
2. **Chọn phạm vi:** xác định nên tắt cho một cohort, provider, region hay toàn bộ tính năng.
3. **Đánh giá off behavior:** kiểm tra đường xử lý thay thế có an toàn và không phụ thuộc vào phần đang lỗi.
4. **Thực hiện thay đổi:** người có quyền dùng control plane hoặc quy trình khẩn cấp để chuyển flag sang off.
5. **Xác nhận propagation:** kiểm tra các instance, worker, cache và vùng triển khai đã nhận trạng thái mới.
6. **Kiểm tra request mới:** gửi test an toàn hoặc quan sát telemetry để xác nhận nhánh tính năng không còn được gọi.
7. **Xử lý công việc đang chạy:** kiểm tra request, job và message đã qua điểm kiểm tra flag trước khi tắt.
8. **Đối soát side effect:** xác định giao dịch, dữ liệu và lời gọi bên ngoài đã xảy ra.
9. **Thông báo và ghi nhận:** cập nhật incident record, người quyết định, thời điểm và tác động đã giới hạn.

Nếu lỗi có thể gây mất dữ liệu, vi phạm bảo mật hoặc tác động tài chính, dùng hard stop theo runbook đã xác định. Không chờ đủ dữ liệu thống kê mới ngừng một hành vi có bằng chứng gây hại rõ ràng.

Tắt flag chỉ là một bước giảm tác động. Sự cố chỉ được xem là đã được kiểm soát khi trạng thái mới đã lan đến các thành phần cần thiết, request mới không còn tạo side effect bị cấm và công việc đang chạy đã được xử lý theo chính sách.

## 7. Propagation, cache và request đang thực thi

Một thay đổi flag ở control plane không nhất thiết có hiệu lực đồng thời trên tất cả instance. Có thể tồn tại độ trễ do polling, event delivery, local cache, SDK refresh hoặc kết nối mạng.

Cần biết:

- Flag được cập nhật bằng push hay polling?
- Chu kỳ refresh và TTL cache là bao lâu?
- Khi mất kết nối, instance giữ giá trị cũ trong bao lâu?
- Worker có dùng snapshot flag lúc khởi động không?
- Các region hoặc cluster có nhận cùng revision không?
- Có cách xác định instance nào chưa nhận trạng thái mới không?

Một request đã đọc flag là on có thể tiếp tục xử lý sau khi flag chuyển off. Nếu request đó đã đi qua ranh giới side effect, kill switch không tự thu hồi hành động. Với tác vụ dài, cần kiểm tra flag tại checkpoint an toàn hoặc gửi cancellation đến worker nếu thao tác có thể hủy.

Không nên kiểm tra flag liên tục ở mọi dòng code nếu điều đó tạo trạng thái không nhất quán trong cùng một transaction. Hãy xác định thời điểm evaluation theo ngữ nghĩa nghiệp vụ. Với thao tác có side effect, có thể cần kiểm tra lại ngay trước khi gọi provider hoặc commit, đồng thời xử lý race condition giữa lần kiểm tra và hành động.

Nếu cần dừng gần như tức thời, có thể phối hợp flag với cơ chế ngắt ở gateway, queue consumer hoặc provider adapter. Mỗi lớp cần có tín hiệu và cách xác minh riêng.

## 8. Những gì việc tắt flag không thể hoàn tác

Đây là giới hạn quan trọng nhất khi xử lý khẩn cấp. Tắt tính năng thường ngăn các lần thực thi tương lai; nó không đảo ngược side effect đã xảy ra.

| Side effect đã xảy ra | Vì sao tắt flag không hoàn tác | Hướng xử lý có thể cần |
|---|---|---|
| Email hoặc SMS đã gửi | Nhà cung cấp đã chuyển thông điệp ra ngoài | Gửi thông báo đính chính nếu phù hợp, ghi nhận phạm vi người nhận |
| Thanh toán đã được capture | Provider hoặc ngân hàng đã xử lý giao dịch | Đối soát và refund/void theo quy trình |
| Webhook đã gửi | Hệ thống nhận có thể đã thực hiện hành động | Gửi event bù hoặc phối hợp với bên nhận |
| Message đã publish | Consumer có thể đã xử lý hoặc lưu kết quả | Deduplication, replay có kiểm soát hoặc compensating event |
| Dữ liệu đã commit | Transaction đã được ghi bền vững | Migration sửa dữ liệu, reconciliation hoặc bù trừ |
| Tài khoản/quyền đã thay đổi | Policy hoặc hệ thống ngoài đã áp dụng trạng thái mới | Khôi phục quyền theo audit và xác minh truy cập |
| File/object đã tạo hoặc xóa | Storage đã thực hiện thao tác | Khôi phục từ versioning/backup hoặc tạo đối tượng thay thế |
| Tác vụ bên ngoài đã khởi chạy | Hệ thống khác đã nhận lệnh | Tra cứu trạng thái và yêu cầu hủy nếu provider hỗ trợ |

Cần phân biệt side effect **đã được yêu cầu**, **đã được chấp nhận**, **đã hoàn tất** và **đã được đối soát**. Một request timeout đến payment provider có thể có trạng thái chưa rõ; không gửi lệnh hoàn tiền hoặc thanh toán lại trước khi tra cứu giao dịch gốc.

Tắt flag cũng không xóa code, schema, record, message hay log. Nó chỉ thay đổi quyết định thực thi theo logic được thiết kế. Nếu tính năng đã tạo dữ liệu mới, các consumer hoặc báo cáo khác có thể tiếp tục đọc dữ liệu đó sau khi flag off.

## 9. Xử lý tác dụng phụ bằng compensating action và reconciliation

Khi side effect không thể đảo ngược trực tiếp, đội ngũ cần dùng hành động bù trừ hoặc đối soát.

**Compensating action** là một hành động nghiệp vụ mới nhằm giảm hoặc sửa tác động của hành động trước. Nó không xóa lịch sử đã xảy ra.

Ví dụ:

- Một khoản thanh toán đã capture có thể cần refund hoặc void theo trạng thái giao dịch.
- Một đơn hàng đã tạo sai phí có thể cần điều chỉnh, ghi credit hoặc hoàn tiền.
- Một webhook đã kích hoạt quy trình bên ngoài có thể cần event bù hoặc yêu cầu bên nhận hủy bước tiếp theo.
- Một quyền đã cấp sai có thể cần thu hồi, sau đó kiểm tra audit và hoạt động đã thực hiện trong khoảng quyền còn hiệu lực.
- Một message đã xử lý sai có thể cần phát correction event hoặc chạy job sửa dữ liệu.

Compensating action phải có định danh riêng, có thể retry an toàn và lưu quan hệ với thao tác gốc. Cần tránh thực hiện bù trừ hai lần nếu worker bị retry hoặc người vận hành chạy lại lệnh.

**Reconciliation** là quá trình đối chiếu trạng thái giữa các hệ thống để tìm bản ghi thiếu, trùng hoặc không khớp. Ví dụ, đối chiếu order, payment provider, ledger và event store để xác định giao dịch nào đã capture, giao dịch nào mới được authorize và giao dịch nào chưa có kết quả rõ ràng.

Một quy trình bù trừ nên:

1. Xác định tập bản ghi bị ảnh hưởng bằng khoảng thời gian, version, flag revision và định danh giao dịch.
2. Tra cứu trạng thái thực tế tại hệ thống nguồn có thẩm quyền.
3. Phân loại từng trường hợp: chưa xảy ra, đã hoàn tất, đang xử lý, thất bại hoặc chưa xác định.
4. Chọn hành động bù trừ theo quy tắc nghiệp vụ.
5. Thực hiện với idempotency key hoặc unique operation ID.
6. Xác minh kết quả tại hệ thống liên quan.
7. Lưu audit và báo cáo số lượng bản ghi đã xử lý, còn chờ hoặc cần can thiệp thủ công.

Không dùng một lệnh SQL xóa hàng loạt để “hoàn tác” side effect nếu chưa hiểu quan hệ với ledger, event, audit và hệ thống bên ngoài. Việc sửa dữ liệu cần có owner, phạm vi, bản ghi trước/sau và phương án phục hồi.

## 10. Tác vụ đang chạy và message đã nằm trong queue

Một flag off có thể ngăn worker nhận job mới, nhưng các message đã được publish vẫn còn trong queue. Nếu consumer tiếp tục xử lý chúng, side effect vẫn có thể xảy ra sau khi người vận hành đã tắt tính năng.

Cần xác định riêng:

- Có dừng producer phát message mới không?
- Consumer có kiểm tra trạng thái feature trước khi xử lý không?
- Message đã enqueue trước thời điểm tắt có được xử lý, giữ lại hay chuyển sang quarantine?
- Có thể phân biệt message được tạo bởi phiên bản hoặc flag revision nào không?
- Job đang chạy có thể hủy an toàn hay phải hoàn tất?
- Có dead-letter queue hoặc cơ chế replay không?

Không xóa queue một cách máy móc. Message có thể chứa công việc hợp lệ hoặc cần cho việc phục hồi. Tùy semantics, có thể pause consumer, route message sang queue cách ly, đánh dấu message không còn hợp lệ hoặc tiếp tục xử lý theo handler tương thích.

Nếu message đã được consumer xử lý, tắt flag không thu hồi side effect. Cần kiểm tra ack, transaction, outbox/inbox và trạng thái downstream. Khi replay, consumer phải idempotent hoặc có deduplication để không tạo thêm tác dụng phụ.

Với scheduler, cần tắt lịch tạo job mới và xử lý các lần chạy đã được lập lịch. Với batch, cần xác định checkpoint và quy tắc tiếp tục. Với webhook retry, cần ngăn cơ chế gửi lại tiếp tục kích hoạt hành vi đã bị vô hiệu hóa nếu đó là mục tiêu của sự cố.

## 11. Phân biệt kill switch với rollback và roll-forward

Các hành động phục hồi có thể được kết hợp nhưng không thay thế nhau:

| Hành động | Tác động chính | Giới hạn |
|---|---|---|
| Tắt feature flag | Ngăn nhánh tính năng được kích hoạt trong các lần đánh giá tiếp theo | Không hoàn tác side effect đã xảy ra |
| Chuyển traffic về version cũ | Đưa request mới về artifact ổn định trước đó | Không sửa dữ liệu hoặc giao dịch đã ghi |
| Rollback artifact | Khởi chạy lại binary/image cũ | Có thể không tương thích schema hoặc dữ liệu mới |
| Roll-forward | Deploy bản sửa mới | Cần build, kiểm thử và promotion |
| Compensating action | Tạo hành động nghiệp vụ bù cho tác động cũ | Không xóa lịch sử và có thể cần bên ngoài phối hợp |
| Reconciliation | Đối chiếu và phát hiện trạng thái không khớp | Không tự sửa nếu chưa có quyết định nghiệp vụ |

Một trình tự thường dùng là tắt flag để ngăn thêm tác động, giữ nguyên hoặc điều chỉnh traffic, điều tra dữ liệu đã phát sinh rồi chọn rollback hoặc fix forward. Nếu lỗi nằm trong toàn bộ process hoặc dependency, tắt flag có thể không đủ và cần rollback/traffic shift.

Không rollback một cách tự động chỉ vì kill switch đã được bật. Trước khi chạy binary cũ, xác minh schema, message format, config và dữ liệu mới vẫn tương thích. Nếu không, phiên bản cũ có thể làm hỏng thêm dữ liệu hoặc không khởi động được.

## 12. Quyền thao tác, audit và kiểm soát khẩn cấp

Tắt tính năng khẩn cấp có thể ảnh hưởng trực tiếp đến doanh thu hoặc khả năng sử dụng dịch vụ. Quyền điều khiển cần được giới hạn nhưng vẫn đủ nhanh trong sự cố.

Một chính sách phù hợp nên quy định:

- Nhóm nào được phép bật/tắt flag trong vận hành thường ngày.
- Ai được phép dùng kill switch toàn cục.
- Có cần xác nhận kép với thay đổi phạm vi lớn hay không.
- Những flag nào được phép thay đổi tự động theo guardrail.
- Làm thế nào để override một flag đang bị policy khác quản lý.
- Ai được phép bật lại tính năng sau khi sự cố được xử lý.
- Mọi thay đổi có được ghi audit và thông báo đến incident channel không.

Audit record nên lưu flag key, giá trị trước/sau, scope, config revision, thời điểm, actor, lý do, incident ID và kết quả propagation. Không ghi secret hoặc dữ liệu cá nhân không cần thiết.

Cần tránh hai cực đoan: quá nhiều bước phê duyệt làm chậm phản ứng khẩn cấp, hoặc bất kỳ ai cũng có thể tắt tính năng diện rộng. Có thể định nghĩa quyền break-glass với phạm vi rõ, thời hạn và audit bắt buộc; sau sự cố cần review lại hành động.

## 13. Kiểm thử kill switch trước khi cần dùng

Một kill switch chưa được thử có thể không hoạt động đúng khi sự cố xảy ra. Cần kiểm tra trong staging hoặc môi trường cô lập:

- Tắt flag có ngăn request mới đi vào nhánh tính năng không?
- Các instance và region nhận trạng thái mới trong bao lâu?
- Nếu flag service mất kết nối, instance dùng default hay cache nào?
- Request đã bắt đầu trước khi tắt có thể tạo side effect tiếp không?
- Worker có tiếp tục xử lý message cũ không?
- API trả trạng thái phù hợp khi tính năng off không?
- Các chức năng không liên quan có tiếp tục hoạt động?
- Ai có quyền tắt và bật lại?
- Audit record có đầy đủ không?
- Có thể xác định chính xác phiên bản và cohort đang bị ảnh hưởng không?

Cần diễn tập tình huống propagation chậm, cache cũ, một region mất kết nối và request đang chạy qua điểm side effect. Với kill switch quan trọng, có thể kiểm tra định kỳ và đo thời gian từ lúc thay đổi đến khi mọi instance xác nhận trạng thái off.

Test side effect cần dùng sandbox hoặc dữ liệu giả lập. Không dùng thao tác thanh toán, gửi email hoặc xóa dữ liệu production làm bài kiểm tra kill switch.

## 14. Ví dụ: tắt khẩn cấp luồng thanh toán mới

Giả sử một phiên bản đã được deploy và luồng thanh toán mới được bật cho 10% tenant. Sau khi mở rộng, dashboard phát hiện một nhóm giao dịch có trạng thái “đang xử lý” kéo dài. Một số request trả timeout; chưa rõ payment provider đã capture tiền hay chưa.

**Bước 1 — Giới hạn tác động:** dừng tăng tỷ lệ và tắt flag của luồng thanh toán mới ở phạm vi toàn bộ tenant đang dùng candidate. Xác nhận các instance nhận flag revision mới.

**Bước 2 — Ngăn request mới:** kiểm tra request mới không còn gọi adapter thanh toán mới. Nếu cần, route traffic về luồng ổn định đã được xác minh hoặc trả trạng thái tạm thời không khả dụng cho phương thức đó.

**Bước 3 — Xử lý request đang chạy:** xác định các request đã qua điểm gọi provider. Không giả định việc tắt flag đã hủy các request này. Theo dõi trạng thái và dùng transaction reference để tra cứu.

**Bước 4 — Đối soát:** so sánh order, payment attempt, provider transaction và ledger. Phân loại giao dịch đã capture, chỉ authorize, thất bại hoặc chưa rõ.

**Bước 5 — Bù trừ:** chỉ refund hoặc void các giao dịch đã xác nhận cần điều chỉnh. Mỗi thao tác bù có idempotency key riêng và được lưu audit.

**Bước 6 — Phục hồi:** xác định lỗi trong candidate, tạo bản sửa hoặc chọn phiên bản ổn định tương thích. Chạy lại test chéo version, smoke test và đối soát trước khi mở lại.

**Bước 7 — Bật lại có kiểm soát:** chỉ bật sau khi owner xác nhận nguyên nhân đã được khắc phục, side effect cũ đã được xử lý và guardrail mới đã sẵn sàng. Bắt đầu từ cohort nhỏ và theo dõi riêng.

Trong ví dụ này, kill switch ngăn thêm giao dịch đi qua luồng mới. Nó không thể tự hoàn tiền, xóa payment attempt hoặc thu hồi giao dịch đã được provider xử lý. Những việc đó cần đối soát và hành động nghiệp vụ riêng.

## 15. Checklist tắt khẩn cấp và xử lý side effect

Trước khi phát hành tính năng, hãy xác nhận:

- [ ] Tính năng có flag hoặc cơ chế disable phù hợp với mức rủi ro.
- [ ] Flag có owner, mục đích, default, scope và off behavior rõ ràng.
- [ ] Kiểm tra flag nằm phía server trước điểm tạo side effect.
- [ ] Global kill switch có quyền ưu tiên hơn override theo cohort.
- [ ] Chính sách khi control plane mất kết nối và cache hết hạn đã được xác định.
- [ ] Đã đo propagation time và có cách nhận diện instance dùng revision cũ.
- [ ] Request, worker, scheduler và message đang chạy có cách xử lý khi tắt.
- [ ] Đã xác định side effect nào có thể không đảo ngược.
- [ ] Có idempotency, reconciliation và compensating action cho giao dịch liên quan.
- [ ] Quyền break-glass, audit và thông báo sự cố được định nghĩa.
- [ ] Đã diễn tập tắt flag, xác minh hành vi và bật lại trong môi trường an toàn.
- [ ] Rollback/roll-forward được đánh giá riêng với việc tắt flag.
- [ ] Có owner xác nhận dữ liệu và nghiệp vụ trước khi kết thúc incident.

Khi xảy ra sự cố, tắt tính năng khẩn cấp giúp ngăn các lần thực thi tiếp theo đi vào nhánh có lỗi, với điều kiện trạng thái đã truyền đến các instance và các đường xử lý liên quan. Nó không xóa hoặc đảo ngược side effect đã commit, message đã xử lý, giao dịch đã gửi đến provider hay dữ liệu đã ghi. Đội ngũ cần tách rõ việc ngăn tác động mới khỏi việc đối soát và bù trừ tác động cũ, sau đó xác minh cả hành vi runtime lẫn kết quả nghiệp vụ trước khi bật lại tính năng.

