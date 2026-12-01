# Quản lý phiên bản và thời hạn hỗ trợ của từng golden path

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) cung cấp các lộ trình chuẩn (golden paths) để lập trình viên khởi tạo dịch vụ, cấp tài nguyên và triển khai theo những quy tắc đã được tổ chức kiểm chứng. Một golden path thường kết hợp template, cấu hình pipeline, chính sách bảo vệ, tài liệu, tích hợp vận hành và các mặc định kỹ thuật. Những thành phần này thay đổi theo thời gian khi nền tảng nâng cấp, yêu cầu bảo mật thay đổi hoặc công nghệ cũ hết vòng đời hỗ trợ.

Vì vậy, mỗi golden path cần có phiên bản rõ ràng và chính sách hỗ trợ được công bố. Người dùng cần biết mình đang dùng phiên bản nào, phiên bản đó tương thích với những thành phần nào, còn được hỗ trợ đến khi nào và phải làm gì khi cần nâng cấp. Đội nền tảng cần biết những phiên bản nào đang được sử dụng, phiên bản nào cần vá lỗi, khi nào phải ngừng phát hành và cách chuyển người dùng sang lộ trình mới.

Quản lý phiên bản tốt giúp golden path phát triển mà không làm các nhóm bất ngờ trước thay đổi. Nó cũng biến việc ngừng hỗ trợ thành một quy trình có thể dự đoán, có phương án chuyển đổi và có người chịu trách nhiệm.

## 1. Vì sao golden path cần vòng đời phiên bản?

Golden path không phải một file template được tạo một lần rồi giữ nguyên. Nó là sản phẩm nền tảng có nhiều thành phần phụ thuộc lẫn nhau:

- Template khởi tạo repository và cấu trúc ứng dụng.
- Pipeline build, test, kiểm tra bảo mật và triển khai.
- Phiên bản action, plugin, builder hoặc công cụ được sử dụng.
- Cấu hình runtime, container base image và tài nguyên mặc định.
- Chính sách về quyền, secret, mạng, dữ liệu và phê duyệt.
- Tài liệu hướng dẫn, runbook và quy trình hỗ trợ.
- Tích hợp với service catalog, hệ thống cấp phát và công cụ quan sát.

Một thay đổi ở một thành phần có thể ảnh hưởng tới dịch vụ đã được tạo từ template. Ví dụ, pipeline chuyển sang một phiên bản runner mới có thể làm thay đổi cú pháp cấu hình; base image mới có thể bỏ một thư viện cũ; chính sách bảo mật mới có thể yêu cầu bổ sung metadata hoặc quyền truy cập.

Nếu không quản lý phiên bản, người dùng khó xác định cấu hình của họ được tạo từ bộ quy tắc nào. Đội nền tảng cũng khó trả lời những câu hỏi như: dịch vụ nào còn dùng phiên bản dễ bị tổn thương, nhóm nào cần được thông báo, hay thay đổi nào có thể gây gián đoạn.

Quản lý phiên bản tạo ra một hợp đồng giữa đội nền tảng và người dùng. Hợp đồng đó mô tả nội dung của lộ trình, khả năng tương thích, mức hỗ trợ, thời điểm thay đổi và trách nhiệm nâng cấp.

## 2. Xác định một golden path gồm những gì

Trước khi đánh số phiên bản, cần xác định ranh giới của đối tượng được version. Nếu template, pipeline và policy thay đổi độc lập nhưng được gọi chung là một golden path, đội nền tảng phải làm rõ phiên bản đại diện cho toàn bộ gói hay từng thành phần.

Một golden path có thể được mô hình hóa như một sản phẩm gồm:

| Thành phần | Ví dụ | Cách quản lý thay đổi |
|---|---|---|
| Template | Khung service web, worker hoặc API | Phiên bản template và schema đầu vào |
| Workflow | Pipeline build/test/deploy | Phiên bản workflow hoặc action |
| Policy | Quy tắc quyền, tài nguyên và bảo mật | Phiên bản policy hoặc mã quy tắc |
| Runtime profile | Phiên bản runtime, base image, cluster profile | Ma trận tương thích và thời hạn hỗ trợ |
| Tài liệu | Hướng dẫn, runbook, migration guide | Phiên bản tài liệu hoặc phạm vi áp dụng |
| Integration | Service catalog, secret store, observability | Phiên bản API và hợp đồng tích hợp |

Có hai cách phổ biến để quản lý:

- **Phiên bản gói golden path:** một phiên bản đại diện cho tập hợp template, workflow, policy và tài liệu đã được kiểm thử cùng nhau. Cách này giúp người dùng chọn một gói rõ ràng và giúp đội nền tảng công bố ma trận tương thích.
- **Phiên bản từng thành phần:** mỗi thành phần có vòng đời riêng, còn golden path khai báo những phiên bản thành phần mà nó sử dụng. Cách này linh hoạt hơn nhưng cần quản lý tương thích cẩn thận.

Một tổ chức có thể kết hợp cả hai. Phiên bản gói giúp người dùng chọn lộ trình; metadata thành phần giúp đội nền tảng truy vết chính xác pipeline action, base image hay policy đang được sử dụng.

Không nên đánh số phiên bản nếu chưa xác định nội dung nào được bao gồm và cách xác định phiên bản đang áp dụng. Một số thay đổi như cập nhật tài liệu có thể không cần phát hành phiên bản mới của toàn bộ gói, trong khi thay đổi contract đầu vào hoặc hành vi triển khai thường cần được quản lý như thay đổi phiên bản.

## 3. Thiết kế quy tắc versioning dễ hiểu

Quy tắc phiên bản cần giúp người dùng nhận biết mức độ ảnh hưởng của một bản phát hành. Với golden path có contract rõ ràng, có thể dùng Semantic Versioning theo dạng:

`MAJOR.MINOR.PATCH`

- **MAJOR:** thay đổi không tương thích với cách sử dụng trước đó, chẳng hạn xóa trường đầu vào, đổi ý nghĩa cấu hình, thay đổi cấu trúc repository bắt buộc hoặc thay đổi quy trình khiến người dùng phải sửa dịch vụ.
- **MINOR:** bổ sung khả năng tương thích ngược, chẳng hạn thêm tùy chọn đầu vào có giá trị mặc định, thêm bước kiểm tra không phá vỡ quy trình hiện tại hoặc bổ sung tích hợp tùy chọn.
- **PATCH:** sửa lỗi hoặc cập nhật nhỏ không làm thay đổi contract đã công bố, chẳng hạn sửa lỗi template, cập nhật tài liệu hoặc vá thành phần theo cách tương thích.

Ví dụ, `2.4.1` có thể biểu thị bản vá thứ nhất của phiên bản tính năng 2.4. Khi thêm một tùy chọn đầu vào không bắt buộc và giữ nguyên hành vi mặc định, đội nền tảng có thể phát hành `2.5.0`. Khi đổi cấu trúc pipeline yêu cầu người dùng cập nhật cấu hình, thay đổi có thể cần `3.0.0`.

Semantic Versioning là quy ước hữu ích, nhưng chỉ có ý nghĩa nếu đội nền tảng định nghĩa rõ contract và tuân thủ nó. Không nên tăng số MINOR cho một thay đổi làm hỏng repository đã tạo, hoặc dùng PATCH để âm thầm thay đổi quyền production.

### Phân biệt phiên bản template và phiên bản dịch vụ được tạo

Phiên bản golden path mô tả bộ khung và quy trình dùng để tạo hoặc quản lý dịch vụ. Nó không phải phiên bản ứng dụng được phát hành. Một service có thể được khởi tạo từ golden path `web-service@2.4.1`, sau đó ứng dụng có phiên bản release `1.8.0` và container image digest riêng.

Cần lưu mối liên hệ này trong metadata để truy vết nguồn gốc:

- Golden path ID và version đã dùng khi khởi tạo.
- Thời điểm tạo service và phiên bản template.
- Các phiên bản thành phần quan trọng được pin.
- Các lần migration hoặc nâng cấp đã áp dụng.
- Phiên bản ứng dụng và artifact được triển khai độc lập.

Một dự án được tạo từ template không tự động nhận thay đổi mới mỗi khi template phát hành. Template thường tạo ra bản sao nội dung vào repository của người dùng. Vì vậy, nâng cấp template cần có cơ chế migration, cập nhật có chọn lọc hoặc công cụ đồng bộ được thiết kế rõ ràng.

## 4. Quản lý contract và khả năng tương thích

Người dùng cần biết phiên bản golden path hoạt động với những phiên bản nào của nền tảng và hệ sinh thái công cụ. Ma trận tương thích giúp tránh tình huống template mới yêu cầu một tính năng API mà IDP hoặc runner hiện tại chưa hỗ trợ.

Các chiều tương thích có thể bao gồm:

- Phiên bản API của IDP và service catalog.
- Phiên bản CLI hoặc portal hỗ trợ tạo và nâng cấp.
- Phiên bản runner, builder, action hoặc plugin của pipeline.
- Phiên bản runtime, framework và base image.
- Phiên bản Kubernetes hoặc nền tảng hạ tầng liên quan.
- Phiên bản policy engine và schema metadata.
- Phiên bản hệ thống quan sát hoặc secret integration.

Ví dụ ma trận minh họa:

| Golden path | IDP API | Pipeline runner | Runtime | Trạng thái |
|---|---|---|---|---|
| web-service 2.4.x | v1, v2 | runner 3.x | runtime 20 | Được hỗ trợ |
| web-service 2.5.x | v2 | runner 3.x | runtime 20, 22 | Được hỗ trợ |
| web-service 3.0.x | v2 | runner 4.x | runtime 22 | Được hỗ trợ có điều kiện |
| web-service 1.x | v1 | runner 2.x | runtime 16 | Deprecated, đang trong thời gian chuyển đổi |

Đây chỉ là ví dụ. Ma trận thực tế phải được kiểm thử và công bố theo những thành phần mà tổ chức đang vận hành.

### Contract cần được kiểm tra tự động

Contract của golden path có thể bao gồm schema đầu vào, tên file được sinh, biến cấu hình, output, quyền cần thiết và hành vi pipeline. Nên có kiểm tra tự động để phát hiện thay đổi không tương thích trước khi phát hành:

- Kiểm tra schema và trường bắt buộc/tùy chọn.
- So sánh cấu trúc file được sinh giữa các phiên bản.
- Chạy kiểm thử template trên repository mẫu.
- Kiểm thử pipeline với phiên bản runner được hỗ trợ.
- Kiểm tra policy và quyền của workload.
- Xác minh tài liệu và migration guide.
- Kiểm thử nâng cấp từ các phiên bản còn được hỗ trợ.

Một bản phát hành chỉ nên được đánh dấu stable sau khi những kiểm tra phù hợp với phạm vi thay đổi đã đạt. Với thay đổi có ảnh hưởng tới production, cần thử nghiệm trong môi trường đại diện và xác nhận phương án rollback hoặc khôi phục.

## 5. Công bố vòng đời hỗ trợ cho từng phiên bản

Số phiên bản chưa trả lời câu hỏi người dùng quan tâm nhất: phiên bản đó còn được hỗ trợ đến khi nào? Mỗi golden path cần công bố trạng thái vòng đời và thời hạn rõ ràng.

Một mô hình vòng đời có thể gồm:

| Trạng thái | Ý nghĩa | Hành động của người dùng |
|---|---|---|
| Preview | Đang thử nghiệm, có thể thay đổi | Dùng trong phạm vi thử nghiệm, không mặc định cho production |
| Current/Stable | Phiên bản được khuyến nghị cho dự án mới | Dùng cho dịch vụ mới và các trường hợp phù hợp |
| Maintenance | Chủ yếu nhận sửa lỗi và bản vá bảo mật | Lập kế hoạch chuyển sang phiên bản mới |
| Deprecated | Đã có thông báo ngừng khuyến nghị và thời hạn chuyển đổi | Không tạo service mới bằng phiên bản này, chuẩn bị migration |
| End of Support (EOS) | Hết thời gian hỗ trợ | Không còn cam kết sửa lỗi hoặc hỗ trợ thông thường |
| Retired | Đã ngừng phát hành hoặc bị gỡ khỏi catalog tạo mới | Dùng quy trình ngoại lệ hoặc tài liệu lưu trữ nếu còn cần |

Tên trạng thái có thể khác nhau giữa các tổ chức. Điều quan trọng là định nghĩa rõ ý nghĩa, quyền sử dụng, cam kết sửa lỗi và hành động tiếp theo.

### Phân biệt Deprecated, EOS và Retired

Ba trạng thái này thường bị nhầm lẫn:

- **Deprecated** là thông báo rằng phiên bản sẽ được thay thế hoặc ngừng khuyến nghị. Người dùng vẫn có thời gian để chuẩn bị chuyển đổi.
- **EOS** là mốc kết thúc cam kết hỗ trợ. Đội nền tảng không còn bảo đảm cung cấp sửa lỗi, tương thích hoặc hỗ trợ vận hành cho phiên bản đó.
- **Retired** là trạng thái phiên bản đã bị rút khỏi danh mục phát hành hoặc hệ thống tạo mới. Tài liệu lịch sử có thể vẫn được lưu để truy vết.

Một phiên bản có thể đã EOS nhưng chưa bị gỡ khỏi repository hoặc chưa được xóa khỏi catalog. Việc giữ lại metadata lịch sử giúp xác định dịch vụ nào đang dùng phiên bản cũ và hỗ trợ điều tra.

## 6. Xác định thời hạn hỗ trợ phù hợp

Không có một thời hạn hỗ trợ cố định phù hợp với mọi golden path. Thời hạn cần dựa trên rủi ro, mức độ quan trọng, tốc độ thay đổi của công nghệ phụ thuộc và khả năng đội nền tảng duy trì nhiều phiên bản.

Các yếu tố cần xem xét:

- **Mức độ quan trọng của dịch vụ:** golden path dùng cho dịch vụ production trọng yếu có thể cần thời gian chuyển đổi dài hơn.
- **Rủi ro bảo mật:** runtime hoặc dependency có lỗ hổng nghiêm trọng có thể cần thời hạn xử lý ngắn hơn.
- **Khả năng tương thích:** thay đổi schema hoặc API lớn cần thời gian để nhóm phát triển điều chỉnh.
- **Khối lượng người dùng:** phiên bản đang được nhiều service sử dụng cần kế hoạch migration và hỗ trợ có tổ chức.
- **Năng lực duy trì:** đội nền tảng phải đủ khả năng vá lỗi, kiểm thử và hỗ trợ các nhánh còn cam kết.
- **Vòng đời thành phần phụ thuộc:** golden path không nên cam kết hỗ trợ lâu hơn khả năng hỗ trợ của runtime hoặc công cụ cốt lõi nếu không có phương án thay thế.

Có thể công bố chính sách theo ngày cụ thể, theo khoảng thời gian sau phát hành hoặc theo số phiên bản stable gần nhất. Ví dụ, tổ chức có thể cam kết duy trì phiên bản major hiện tại và một phiên bản major trước trong một khoảng thời gian được công bố. Đây chỉ là lựa chọn chính sách; đội nền tảng cần cân nhắc khả năng vận hành và mức độ rủi ro trước khi cam kết.

Ngày bắt đầu và kết thúc hỗ trợ nên được lưu rõ ràng, dùng một múi giờ thống nhất và hiển thị dễ hiểu. Không nên dùng các cụm mơ hồ như “sẽ hỗ trợ trong thời gian hợp lý” hoặc “sớm ngừng hỗ trợ” mà không có mốc xem xét.

## 7. Công bố chính sách hỗ trợ theo mức cam kết

Không phải mọi phiên bản trong vòng đời đều nhận cùng một mức hỗ trợ. Chính sách nên nêu rõ đội nền tảng sẽ làm gì trong từng giai đoạn.

| Giai đoạn | Sửa lỗi chức năng | Bản vá bảo mật | Hỗ trợ sự cố | Tính năng mới |
|---|---|---|---|---|
| Preview | Theo khả năng thử nghiệm | Theo rủi ro và phạm vi preview | Giới hạn | Có thể thay đổi |
| Stable | Có | Có | Có theo quy trình hỗ trợ | Có |
| Maintenance | Lỗi nghiêm trọng và lỗi được chọn | Có theo mức độ rủi ro | Có trong phạm vi công bố | Thường không |
| Deprecated | Có thể chỉ xử lý vấn đề chuyển đổi quan trọng | Theo chính sách ngoại lệ và rủi ro | Có giới hạn trong thời gian chuyển đổi | Không |
| EOS | Không cam kết | Không cam kết thông thường | Không cam kết thông thường | Không |
| Retired | Không | Không | Theo quy trình lưu trữ/ngoại lệ nếu có | Không |

Bảng này là khung tham khảo. Một chính sách thực tế cần mô tả cách xử lý lỗ hổng nghiêm trọng, lỗi làm gián đoạn triển khai, lỗi gây mất dữ liệu hoặc trường hợp pháp lý bắt buộc phải thay đổi.

Đặc biệt, không nên hiểu EOS là lý do để bỏ qua một rủi ro bảo mật đang tồn tại. Nếu phiên bản hết hỗ trợ chứa thành phần có lỗ hổng nghiêm trọng, đội nền tảng cần công bố phương án giảm thiểu hoặc migration khẩn cấp, ngay cả khi không còn hỗ trợ đầy đủ cho nhánh đó.

## 8. Công bố deprecation và thông báo thay đổi

Thông báo deprecation cần đến đúng người đang sử dụng phiên bản bị ảnh hưởng. Một thông báo chỉ đăng trên trang tin nội bộ có thể không đủ nếu nhóm phát triển không thường xuyên theo dõi kênh đó.

Mỗi thông báo nên có:

- Golden path ID, phiên bản bị ảnh hưởng và phiên bản thay thế.
- Lý do deprecation hoặc EOS.
- Ngày thông báo, ngày bắt đầu deprecation và ngày EOS.
- Những thay đổi kỹ thuật và tác động tới dịch vụ hiện hữu.
- Các điều kiện tương thích và rủi ro nếu tiếp tục sử dụng.
- Hướng dẫn migration và cách kiểm tra sau nâng cấp.
- Kênh hỗ trợ, owner và quy trình yêu cầu ngoại lệ.
- Cách xử lý trường hợp không thể hoàn thành migration đúng hạn.

Có thể thông báo theo nhiều kênh phù hợp: portal, catalog, release notes, email nhóm owner, cảnh báo trong CLI hoặc thông báo khi tạo pipeline. Khi người dùng mở một service đang dùng phiên bản deprecated, portal nên hiển thị trạng thái và ngày EOS ngay tại nơi họ làm việc.

### Nhắm đúng đối tượng bị ảnh hưởng

Catalog có thể lưu phiên bản golden path được dùng khi service được tạo hoặc nâng cấp. Đội nền tảng có thể truy vấn các service liên quan, owner và môi trường để tạo danh sách người cần thông báo.

Không nên gửi thông báo chung cho toàn bộ lập trình viên nếu chỉ một số service bị ảnh hưởng. Ngược lại, không nên chỉ gửi cho người đã tạo service ban đầu; trách nhiệm có thể đã chuyển sang nhóm khác. Thông báo nên định tuyến theo owner hiện tại và lưu lại lịch sử gửi/tiếp nhận nếu chính sách tổ chức yêu cầu.

## 9. Lập kế hoạch migration giữa các phiên bản

Thông báo phiên bản mới không tự động nâng cấp những repository đã được tạo từ template. Đội nền tảng cần cung cấp một lộ trình chuyển đổi có thể thực hiện và kiểm tra.

Migration có thể gồm các loại thay đổi:

- Bổ sung hoặc đổi tên trường metadata.
- Cập nhật pipeline và action.
- Thay base image hoặc runtime.
- Chuyển cách quản lý secret hoặc quyền workload.
- Thay đổi cấu trúc repository hoặc vị trí file.
- Chuyển sang API, policy hoặc môi trường mới.

Một migration guide tốt cần nêu điều kiện đầu vào, thay đổi sẽ thực hiện, bước thủ công nếu có, kết quả mong đợi, cách kiểm tra và cách phục hồi khi lỗi. Nếu có thể tự động hóa, nên cung cấp công cụ migration có chế độ xem trước và báo cáo thay đổi.

Ví dụ, nâng cấp từ `web-service@2.x` lên `3.x` có thể yêu cầu:

1. Kiểm tra repository có dùng cấu trúc pipeline cũ không.
2. Xác định runtime và base image hiện tại.
3. Tạo nhánh migration để thay đổi cấu hình.
4. Cập nhật pipeline và metadata theo contract mới.
5. Chạy kiểm tra build, test, security và deployment ở môi trường development.
6. Thử triển khai staging và xác nhận quan sát, rollback.
7. Review thay đổi và phát hành theo quy trình của nhóm.
8. Cập nhật catalog để ghi nhận phiên bản golden path mới.

Một công cụ migration có thể kiểm tra trước:

~~~bash
idp golden-path upgrade   --service orders-api   --from 2.4.1   --to 3.0.0   --dry-run
~~~

Lệnh trên chỉ minh họa giao diện CLI. Một lần chạy dry-run nên cho biết file nào sẽ đổi, cấu hình nào cần người dùng quyết định, bước nào không tự động hóa và các điều kiện chưa đạt. Công cụ không nên tự ghi đè thay đổi riêng của nhóm mà không có diff để review.

### Phân biệt migration và cập nhật tự động

Một số cập nhật có thể được áp dụng tự động, như vá action dùng chung hoặc sửa một giá trị mặc định không ảnh hưởng contract. Những thay đổi khác cần chủ sở hữu service review và xác nhận.

Nên phân loại:

- **Platform-managed update:** đội nền tảng quản lý thành phần tập trung và có thể cập nhật theo chính sách.
- **Repository migration:** thay đổi được tạo thành pull request để nhóm xem xét và merge.
- **Manual migration:** yêu cầu quyết định kiến trúc hoặc thao tác nghiệp vụ, cần nhóm dịch vụ thực hiện.
- **Exception:** chưa thể nâng cấp và cần biện pháp giảm thiểu rủi ro, owner và thời hạn.

Đội nền tảng nên tránh thay đổi âm thầm file do người dùng sở hữu. Nếu dùng bot tạo pull request, cần ghi rõ lý do, diff, kiểm tra đã chạy và thời hạn hỗ trợ phiên bản hiện tại.

## 10. Xử lý trường hợp không thể nâng cấp đúng hạn

Có những ứng dụng không thể migration ngay do phụ thuộc cũ, thời gian kiểm thử dài, quy trình nghiệp vụ hoặc giới hạn của bên thứ ba. Chính sách hỗ trợ cần có cơ chế ngoại lệ, nhưng ngoại lệ phải được quản lý.

Một yêu cầu ngoại lệ nên có:

- Service và golden path version đang sử dụng.
- Lý do chưa thể nâng cấp và các phụ thuộc liên quan.
- Mức độ quan trọng, dữ liệu và môi trường bị ảnh hưởng.
- Rủi ro nếu tiếp tục sử dụng phiên bản cũ.
- Biện pháp giảm thiểu, chẳng hạn giới hạn quyền hoặc cô lập workload.
- Owner chịu trách nhiệm và người phê duyệt.
- Ngày hết hạn ngoại lệ và kế hoạch migration.

Ngoại lệ không nên trở thành cách gia hạn hỗ trợ vô thời hạn. Trước ngày hết hạn, hệ thống có thể nhắc owner đánh giá lại và cập nhật kế hoạch. Nếu rủi ro vượt ngưỡng chấp nhận, tổ chức có thể yêu cầu chuyển đổi sớm hoặc dừng sử dụng thành phần bị ảnh hưởng.

## 11. Quản lý phiên bản và thời hạn hỗ trợ bằng metadata

Catalog và portal cần hiển thị phiên bản cùng trạng thái hỗ trợ ở nơi người dùng có thể tìm thấy. Metadata nên có cấu trúc để hệ thống có thể truy vấn, cảnh báo và tổng hợp.

Ví dụ:

~~~yaml
goldenPath:
  id: web-service
  version: 2.5.0
  channel: stable
  lifecycle: maintenance
  releasedAt: "2026-10-15"
  deprecatedAt: "2026-11-15"
  endOfSupportAt: "2027-03-31"
  replacement:
    id: web-service
    version: 3.0.0
  compatibility:
    idpApi: "v2"
    runner: "3.x"
    runtime:
      - "20"
      - "22"
  support:
    securityFixes: true
    bugFixes: critical
    featureUpdates: false
  documentation:
    releaseNotes: docs/web-service/2.5.0/release-notes
    migrationGuide: docs/web-service/3.0.0/migration
~~~

Đây là schema minh họa. Metadata thực tế cần quy định kiểu ngày giờ, trạng thái hợp lệ, cách biểu diễn khoảng phiên bản, điều kiện tương thích và nguồn có thẩm quyền. Nếu ngày EOS thay đổi, phải có quy trình phê duyệt và thông báo cho những nhóm bị ảnh hưởng.

Mỗi service sử dụng golden path cũng cần lưu thông tin tương ứng:

~~~yaml
platform:
  goldenPath:
    id: web-service
    version: 2.4.1
    adoptedAt: "2026-09-10"
    lastMigrationAt: null
    supportStatus: deprecated
~~~

Ví dụ này cho biết phiên bản được dùng lúc tạo hoặc lần nâng cấp gần nhất. Không nên chỉ suy ra phiên bản hiện tại từ tên template hoặc tên branch vì chúng có thể thay đổi. Cần cập nhật metadata khi migration hoàn tất và xác minh bằng kiểm tra repository hoặc pipeline.

## 12. Quy trình phát hành phiên bản mới

Một quy trình release có thể được tổ chức theo các bước:

1. **Đề xuất thay đổi:** mô tả vấn đề, nhóm người dùng bị ảnh hưởng và kết quả mong muốn.
2. **Phân loại mức thay đổi:** xác định patch, minor hay major dựa trên contract và khả năng tương thích.
3. **Kiểm tra phụ thuộc:** cập nhật ma trận runtime, runner, API, policy và công cụ.
4. **Kiểm thử:** chạy contract tests, kiểm tra template, pipeline, policy và migration từ phiên bản được hỗ trợ.
5. **Thử nghiệm:** phát hành preview hoặc canary cho nhóm đại diện khi thay đổi có rủi ro.
6. **Công bố:** phát hành notes, tài liệu, ma trận tương thích, trạng thái hỗ trợ và ngày EOS liên quan.
7. **Theo dõi:** đo tỷ lệ áp dụng, lỗi sau nâng cấp, yêu cầu hỗ trợ và vấn đề tương thích.
8. **Điều chỉnh vòng đời:** chuyển phiên bản cũ sang maintenance hoặc deprecated theo chính sách.

Một release cần có owner và người chịu trách nhiệm phê duyệt. Với thay đổi bảo mật khẩn cấp, quy trình có thể rút gọn nhưng vẫn cần ghi nhận lý do, phạm vi ảnh hưởng, kiểm thử tối thiểu và cách thông báo.

Không nên phát hành nhiều phiên bản major cùng lúc nếu đội nền tảng không có khả năng hỗ trợ migration cho các nhánh cũ. Một số phiên bản preview có thể tồn tại song song, nhưng danh mục cần chỉ rõ phiên bản stable được khuyến nghị để người dùng không phải tự đoán.

## 13. Ví dụ: ngừng hỗ trợ golden path web-service 2.x

Giả sử đội nền tảng đang hỗ trợ `web-service@2.5.0`. Phiên bản này sử dụng runner cũ và base image sắp hết hỗ trợ. Đội nền tảng phát hành `web-service@3.0.0` với pipeline mới, runtime được cập nhật và cách cấp danh tính workload an toàn hơn.

Một kế hoạch chuyển đổi có thể diễn ra như sau:

| Giai đoạn | Hoạt động | Kết quả cần có |
|---|---|---|
| Phát hành 3.0.0 | Công bố tính năng, contract và migration guide | Phiên bản mới sẵn sàng |
| Thông báo deprecation 2.x | Xác định service và owner đang dùng 2.x | Danh sách bị ảnh hưởng |
| Thời gian chuyển đổi | Tạo pull request migration, hỗ trợ thử nghiệm | Nhóm đánh giá và sửa thay đổi |
| Gần EOS | Nhắc owner chưa hoàn tất, xem xét ngoại lệ | Kế hoạch còn lại được xác nhận |
| EOS 2.x | Kết thúc cam kết hỗ trợ theo chính sách | Không tạo mới, không cam kết sửa lỗi thông thường |
| Retire 2.x | Gỡ khỏi lựa chọn tạo service, giữ metadata lịch sử | Catalog phản ánh đúng vòng đời |

Nếu một dịch vụ không thể nâng cấp vì thư viện bên thứ ba chưa tương thích, nhóm có thể đề nghị ngoại lệ. Đội nền tảng đánh giá rủi ro, xác định biện pháp giảm thiểu và thời hạn. Trường hợp này được ghi nhận để không nhầm lẫn giữa service đã migration và service vẫn chạy phiên bản cũ.

## 14. Theo dõi mức sử dụng và rủi ro của từng phiên bản

Đội nền tảng cần biết phiên bản nào đang được dùng, ai sở hữu các service đó và mức độ rủi ro khi hết hỗ trợ. Catalog có thể cung cấp dữ liệu tổng hợp cho dashboard vòng đời golden path.

Một số chỉ số hữu ích:

| Nhóm đo lường | Chỉ số | Cách sử dụng |
|---|---|---|
| Adoption | Số service theo golden path version | Hiểu mức sử dụng từng phiên bản |
| Migration | Tỷ lệ service đã chuyển sang phiên bản được khuyến nghị | Theo dõi tiến độ chuyển đổi |
| Support exposure | Số service còn dùng phiên bản deprecated hoặc EOS | Xác định rủi ro còn tồn tại |
| Compatibility | Tỷ lệ service vượt qua kiểm tra tương thích | Phát hiện cấu hình không được hỗ trợ |
| Upgrade health | Tỷ lệ migration thành công, tỷ lệ rollback | Đánh giá chất lượng hướng dẫn và công cụ |
| Reliability | Lỗi pipeline hoặc triển khai theo phiên bản | Phát hiện regression của release |
| Support load | Số ticket theo phiên bản và loại lỗi | Điều chỉnh ưu tiên hỗ trợ |
| Documentation | Tỷ lệ phiên bản có release notes và migration guide | Đánh giá mức đầy đủ của thông tin |

Cần xác định mẫu số và cách phân loại. Ví dụ, tỷ lệ migration không nên tính các service đã retired như thể chúng vẫn cần nâng cấp. Số service dùng EOS nên phân biệt production và môi trường thử nghiệm, nhưng cả hai vẫn cần được quản lý theo chính sách.

Có thể đặt cảnh báo trước các mốc quan trọng: khi phiên bản chuyển sang deprecated, khi còn một khoảng thời gian nhất định tới EOS hoặc khi phát hiện service dùng runtime có lỗ hổng. Cảnh báo nên đến owner hiện tại và có liên kết tới hướng dẫn xử lý.

## 15. Trách nhiệm giữa đội nền tảng và đội phát triển

Quản lý vòng đời golden path là trách nhiệm phối hợp. Đội nền tảng sở hữu lộ trình, contract, phát hành và chính sách hỗ trợ. Đội phát triển sở hữu ứng dụng được tạo ra và quyết định thời điểm áp dụng thay đổi trong phạm vi quy trình của mình.

| Hoạt động | Đội nền tảng | Đội phát triển |
|---|---|---|
| Định nghĩa versioning | Đề xuất và duy trì quy tắc | Sử dụng đúng contract đã công bố |
| Công bố support window | Xác định và thông báo mốc | Theo dõi phiên bản đang dùng |
| Migration guide/tool | Cung cấp, kiểm thử và hỗ trợ | Review và áp dụng migration |
| Đánh giá rủi ro | Cung cấp thông tin về thành phần nền tảng | Đánh giá tác động lên ứng dụng và nghiệp vụ |
| Ngoại lệ | Xem xét, phê duyệt theo chính sách | Nêu lý do, biện pháp giảm thiểu và kế hoạch |
| Cập nhật catalog | Cung cấp metadata và tích hợp đồng bộ | Duy trì owner và trạng thái service chính xác |
| Sự cố sau release | Điều tra lỗi thuộc golden path | Cung cấp bằng chứng và xác nhận tác động ứng dụng |

Đội nền tảng cần công bố cam kết đủ rõ để nhóm phát triển lập kế hoạch. Đội phát triển cần duy trì metadata owner và phiên bản sử dụng để thông báo đến đúng người. Khi trách nhiệm này không rõ, phiên bản cũ có thể tồn tại lâu mà không ai nhận ra.

## 16. Những sai lầm thường gặp

- **Chỉ đổi số phiên bản mà không có contract:** người dùng không biết thay đổi nào tương thích hoặc cần migration.
- **Không phân biệt version template với version ứng dụng:** khó truy vết nguồn gốc và đánh giá phạm vi ảnh hưởng.
- **Coi template mới tự động cập nhật repository cũ:** thay đổi được sinh ra không tự lan sang bản sao đã tạo.
- **Không công bố ngày EOS:** nhóm phát triển không thể lập kế hoạch nâng cấp.
- **Thông báo deprecation quá muộn:** người dùng không đủ thời gian kiểm thử và chuyển đổi.
- **Hỗ trợ quá nhiều phiên bản không có giới hạn:** đội nền tảng phải duy trì nhiều nhánh và ma trận tương thích phức tạp.
- **Gỡ phiên bản ngay khi phát hành bản mới:** có thể làm gián đoạn nhóm chưa thể migration.
- **Cho phép ngoại lệ không thời hạn:** rủi ro và chi phí bảo trì tiếp tục tích lũy.
- **Không theo dõi service đang dùng phiên bản nào:** thông báo không tới đúng owner và không thể đo tiến độ.
- **Chỉ đo số lượt tải template:** không phản ánh phiên bản có được áp dụng, nâng cấp và vận hành thành công hay không.

## 17. Tiêu chí của một chính sách vòng đời golden path tốt

Một chính sách có thể vận hành được thường đáp ứng các tiêu chí sau:

- Mỗi golden path có ID, phiên bản và ranh giới thành phần rõ ràng.
- Quy tắc versioning phản ánh đúng mức độ tương thích của thay đổi.
- Có ma trận tương thích với API, runner, runtime, policy và công cụ liên quan.
- Mỗi phiên bản có trạng thái vòng đời, ngày phát hành và thời hạn hỗ trợ.
- Chính sách Stable, Maintenance, Deprecated, EOS và Retired được giải thích rõ.
- Release notes và migration guide được công bố cùng thay đổi liên quan.
- Catalog ghi nhận service nào đang sử dụng phiên bản nào và owner hiện tại.
- Có quy trình thông báo, migration, ngoại lệ và xử lý rủi ro bảo mật.
- Kiểm thử tự động xác minh contract, tương thích và đường nâng cấp.
- Đội nền tảng đo adoption, migration, lỗi và mức phơi nhiễm phiên bản hết hỗ trợ.

Khi phiên bản và thời hạn hỗ trợ được quản lý minh bạch, golden path có thể tiếp tục cải tiến mà không làm người dùng mất khả năng dự đoán. Lập trình viên biết mình đang dựa vào phiên bản nào và cần chuẩn bị điều gì; đội nền tảng biết phạm vi hỗ trợ và rủi ro còn tồn tại; tổ chức có thể nâng cấp công nghệ theo lộ trình thay vì xử lý các phiên bản cũ một cách bị động.

