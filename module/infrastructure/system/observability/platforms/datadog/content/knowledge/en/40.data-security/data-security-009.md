# Kiểm soát việc chia sẻ dashboard, notebook và ảnh chụp

Một graph có thể chứa tên service, tenant, hostname hoặc số liệu kinh doanh. Một notebook có thể chứa cả truy vấn, nhận định điều tra và log đã trích. Một ảnh chụp có thể mang các thông tin đó ra khỏi nơi quyền truy cập ban đầu được kiểm soát.

Vì vậy, chia sẻ dữ liệu quan sát cần được xem như tạo một đường truy cập hoặc một bản sao có người nhận và vòng đời riêng. Chọn đúng cơ chế giúp người nhận có đủ thông tin để quyết định mà không mở rộng nội dung ngoài nhu cầu.

Bài học sử dụng Datadog dashboard, notebook và các hình thức xuất ảnh/PDF. Tình huống xuyên suốt là đội checkout cần phối hợp với một đối tác về độ trễ API. Tất cả tên, số liệu và nội dung mẫu đều là dữ liệu học tập.

## 1. Bắt đầu từ câu hỏi người nhận cần trả lời

Trước khi chọn Share, viết rõ:

```text
Người nhận:
Nhóm kỹ thuật của đối tác đang điều tra API liên quan.

Câu hỏi:
Trong khoảng đã xác định, API có tăng lỗi hoặc độ trễ không?
Nhóm request nào phù hợp với cuộc điều tra?

Thông tin cần:
Time range, endpoint đã chuẩn hóa, request count, error rate,
độ trễ và mô tả ngắn về phạm vi.

Thông tin không cần:
Raw payload, customer identifiers, credentials,
tên hệ thống nội bộ không phục vụ câu hỏi.
```

Đây là nhu cầu của ví dụ, không phải chính sách chung cho mọi đối tác.

Một người nhận nội bộ có thể cần graph sống để tiếp tục điều tra. Một người nhận bên ngoài có thể chỉ cần kết quả tổng hợp của một cửa sổ. Hai công việc không nhất thiết cần cùng loại link.

Không chia sẻ cả dashboard vận hành chỉ vì graph cần thiết nằm trong đó. Có thể chuẩn bị một nội dung riêng đủ phục vụ câu hỏi.

## 2. Phân biệt bốn thứ thường cùng được gọi là “link”

| Hình thức | Người nhận có thể nhận được | Cần kiểm tra |
| --- | --- | --- |
| URL nội bộ Datadog | Tài sản hoặc truy vấn trong ngữ cảnh đăng nhập | Quyền tài sản và dữ liệu của người mở |
| Shared Dashboard | Một đường xem ngoài trải nghiệm nội bộ thông thường | Share type, đối tượng và ngữ nghĩa quyền |
| Widget Share URL/embed | Hình ảnh hoặc nội dung nhúng theo cơ chế | Chế độ public/private và phạm vi |
| File hoặc ảnh được gửi | Bản sao của nội dung tại lúc tạo | Người nhận, nơi lưu và khả năng thu hồi bản sao |

Datadog có các nhóm tính năng Shared Dashboards, graph embeds, Widget Share URLs và scheduled reports. Chúng có cơ chế khác nhau. [Dashboard Sharing](https://docs.datadoghq.com/dashboards/sharing/).

Không suy ra quyền của một hình thức từ hình thức khác. Một URL cùng mang tên dashboard có thể là URL nội bộ hoặc share URL; hai trường hợp cần được nhận diện rõ.

Một ảnh thumbnail trong chat cũng là nội dung đã hiển thị. Đừng chỉ kiểm tra trang nguồn mà bỏ qua preview.

## 3. Quyền sửa tài sản khác quyền đọc dữ liệu

Một dashboard có thể có nhiều người xem nhưng chỉ một nhóm được sửa. Việc giới hạn người sửa không tự giới hạn tập dữ liệu mà người xem có thể đọc.

Datadog hỗ trợ cấu hình permissions trên dashboard và dùng template variables để chọn góc nhìn theo tags/facets. [Dashboard Configuration](https://docs.datadoghq.com/dashboards/configure/).

Phân biệt:

```text
Asset control:
Ai được mở/sửa tài sản theo khả năng của sản phẩm?

Data control:
Dữ liệu nào được trả về cho danh tính hoặc cơ chế thực thi?

Content control:
Text, hình ảnh và bản trích nào đã nằm trong tài sản?
```

Với Data Access Control, người dùng nội bộ có quyền dữ liệu khác nhau có thể xem cùng dashboard/notebook nhưng nhận query results khác nhau. [Data Access Control — Dashboards and Notebooks](https://docs.datadoghq.com/account_management/rbac/data_access/#dashboards-and-notebooks).

Điều đó không khiến mọi nội dung tĩnh tự được phân loại theo từng người xem. Khi dán một đoạn log hoặc viết nhận định có dữ liệu nhạy cảm vào text, phải quản lý nội dung đó theo chính tài sản.

Không dùng template variable có giá trị mặc định hẹp như một cam kết quyền đọc. Nó là một lựa chọn hiển thị; policy và cơ chế chia sẻ phải được xem riêng.

## 4. Shared Dashboard có ngữ nghĩa quyền riêng

Datadog Shared Dashboards hỗ trợ các dạng public và invite-only; invite-only có thể giới hạn theo email/domain và cấu hình hạn truy cập. [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/).

Người xem thấy telemetry hiển thị theo quyền người tạo shared dashboard. [Data Access Control — Shared Dashboards](https://docs.datadoghq.com/account_management/rbac/data_access/#dashboards-and-notebooks).

Điểm cần giữ:

> Người nhận Shared Dashboard không nên được giả định sẽ nhận đúng tập dữ liệu bị giới hạn như khi họ mở URL nội bộ bằng tài khoản riêng.

Nếu người tạo có quyền rộng, dashboard được chia sẻ có thể hiển thị nhiều dữ liệu hơn phạm vi người nhận thường thấy trong organization.

Vì vậy, trước khi tạo share:

1. Xác định đúng dashboard và mục đích.
2. Đọc từng widget và nội dung tĩnh.
3. Kiểm tra query, groups, variables và time range.
4. Loại nội dung ngoài nhu cầu bằng thiết kế bản chia sẻ.
5. Chọn share type phù hợp chính sách.
6. Xác minh kết quả bằng ngữ cảnh người nhận được phép thử.
7. Ghi owner và cách kết thúc chia sẻ.

Không cần cấp người nhận quyền đọc mọi logs để họ xem một kết quả tổng hợp. Chọn đường chia sẻ đúng với nội dung đã được cho phép.

## 5. Public link và invite-only phục vụ các phạm vi khác nhau

| Cách chia sẻ | Cần quyết định |
| --- | --- |
| Public | Nội dung có phù hợp cho bất kỳ ai có link không? |
| Invite-only theo email | Danh sách người nhận cụ thể có đúng không? |
| Theo domain | Mọi người thuộc domain đó có cùng nhu cầu không? |
| Nội bộ có đăng nhập | Người dùng và quyền dữ liệu thực tế là gì? |
| Bản sao tĩnh | Người nhận có cần dữ liệu cập nhật không? |

Một domain có thể gồm nhân viên, nhà thầu, tài khoản dùng chung và nhiều nhóm. Không coi chọn domain là tương đương chọn vài người trong cuộc điều tra.

Một link khó đoán không phải danh sách người nhận. Nếu cơ chế là public, cần đánh giá theo phạm vi public thực sự.

Nếu chỉ cần vài người đọc trong một sự cố, chọn phạm vi đó theo cơ chế và quyền hiện có. Không chuyển public chỉ vì một người gặp khó khăn đăng nhập mà chưa tìm đúng nguyên nhân.

Bài này hướng dẫn quyết định kỹ thuật. Việc gửi lời mời hoặc xuất dữ liệu thật cần nằm trong công việc đã được tổ chức cho phép.

## 6. Chuẩn bị một dashboard dành riêng cho nội dung cần chia sẻ

Ví dụ dashboard nội bộ đang có:

```text
1. Request rate theo endpoint.
2. Error rate theo region.
3. p95 latency.
4. Log stream có customer ID.
5. Top tenants theo doanh thu.
6. Hostnames và cluster names.
7. Ghi chú chứa link tới cấu hình nội bộ.
```

Đối tác trong ví dụ chỉ cần ba nhóm tín hiệu đầu với phạm vi phù hợp.

Thiết kế bản phục vụ phối hợp:

| Nội dung | Quyết định minh họa |
| --- | --- |
| Request count | Giữ để hiểu mẫu số |
| Error rate | Giữ định nghĩa lỗi và cửa sổ |
| p95 | Giữ đơn vị và phạm vi |
| Endpoint | Dùng route được chuẩn hóa |
| Region | Dùng mức chi tiết cần cho điều tra |
| Raw log stream | Không đưa vào bản này |
| Tenant/customer list | Không thuộc nhu cầu |
| Ghi chú | Viết lại thành thông tin kỹ thuật cần thiết |

Đây là bản nội dung được chuẩn bị, không phải chỉ giấu widget trên màn hình trước khi chụp.

Nếu tạo bản sao từ dashboard, kiểm tra lại query và text vì bản sao có thể mang theo nội dung không cần thiết. Không mặc định thao tác clone đã loại thông tin.

## 7. Kiểm tra variables và khả năng mở rộng góc nhìn

Một dashboard hiển thị đúng lúc đầu có thể cho phép người xem thay:

- Service.
- Environment.
- Region.
- Endpoint.
- Khoảng thời gian.
- Nhóm dữ liệu hoặc giá trị bộ lọc.

Vì vậy, đánh giá cả tập góc nhìn mà cơ chế chia sẻ cho phép, không chỉ giá trị mặc định.

Một phiếu kiểm tra:

```text
Variable:
Giá trị đang hiển thị:
Giá trị người nhận có thể chọn:
Widget nào dùng variable:
Widget nào có query riêng:
Phạm vi lớn nhất có thể được hiển thị:
Kết quả thử:
```

Nếu một widget không sử dụng variable chung, nó có thể vẫn hiển thị phạm vi rộng hơn các widget cạnh bên. Đọc query của từng widget.

Đừng giả định một filter trên tiêu đề dashboard đã áp vào mọi thành phần. Cũng không coi một input trong giao diện là policy dữ liệu độc lập.

Khi không thể hạn chế góc nhìn theo nhu cầu bằng cơ chế hiện tại, dùng một nội dung khác có scope cố định phù hợp. Không cần mở rộng quyền để giữ nguyên dashboard ban đầu.

## 8. Kiểm tra thông tin ngoài giá trị biểu đồ

Dữ liệu có thể xuất hiện ở:

| Vị trí | Ví dụ |
| --- | --- |
| Title | Tên khách hàng hoặc service nội bộ |
| Legend | Tenant, hostname, endpoint có định danh |
| Tooltip | Giá trị chi tiết hoặc nhóm ít mẫu |
| Table | Dòng dữ liệu có ID hoặc nội dung log |
| Query label | Tên hệ thống hoặc pattern nghiệp vụ |
| Markdown/text | Giả thuyết, credentials vô tình dán, link nội bộ |
| Custom link | URL có token hoặc tham số nhạy cảm |
| Variable values | Danh sách tên tài nguyên |
| Hình ảnh | Console, tab trình duyệt, ảnh chụp cũ |

Ẩn một cột không luôn tương đương loại dữ liệu khỏi nội dung có thể mở bằng những tương tác khác. Kiểm tra trạng thái render và đường tương tác được cơ chế hỗ trợ.

Không chỉ tìm các từ “password” hoặc “token”. Một danh sách khách hàng, doanh thu theo nhóm hoặc kiến trúc hạ tầng có thể là nội dung ngoài nhu cầu dù không có secret.

Đặt câu hỏi thực dụng: người nhận cần biết giá trị này để giải quyết vấn đề gì?

## 9. Widget Share URLs và preview cần được nhận diện

Widget Share URLs tạo ảnh widget để dùng ngoài Datadog. Các chế độ hiện có gồm:

| Mode | Hành vi chính |
| --- | --- |
| Public | Ai có URL có thể xem ảnh, ứng dụng có thể render public preview |
| Private | Yêu cầu xác thực cùng organization; private unfurl hỗ trợ theo điều kiện Slack |
| Disabled | Không tạo/đọc share URLs theo cơ chế này trong khi disabled |

Tính năng này khác Clipboard nội bộ và Snapshots API. [Widget Share URLs](https://docs.datadoghq.com/dashboards/sharing/widget_public_urls/).

Do đó, trước khi copy/paste một widget vào chat, biết organization đang dùng mode nào và ứng dụng đích có tạo preview không.

Một link nguồn có thể yêu cầu đăng nhập nhưng ảnh preview lại theo mode chia sẻ ảnh. Không suy ra “trang nguồn bị khóa” là “thumbnail không thể được xem”.

Khi dùng dữ liệu thật, không dán thử vào một kênh rộng chỉ để xem preview. Chọn nội dung tổng hợp và đích thử được phép.

## 10. Graph embed là một đường chia sẻ riêng

Datadog cho tạo embed code từ graph và quản lý các shared graphs trong Public Sharing settings; có thao tác Revoke cho từng graph. [Share Graphs](https://docs.datadoghq.com/dashboards/sharing/graphs/).

Một embed đặt trong wiki nội bộ không tự được bảo vệ bởi cùng mô hình của wiki nếu nội dung được phục vụ qua một URL chia sẻ khác. Cần kiểm tra cơ chế thật của cả trang chứa và nội dung nhúng.

Một hồ sơ embed nên có:

```text
Graph:
Nội dung và scope:
Trang hoặc hệ thống đặt embed:
Người có thể xem trang:
Cơ chế truy cập embed:
Owner:
Thời điểm xem lại:
Cách revoke:
```

Không ghi share URL hoặc embed key vào nơi công khai để tiện quản lý nếu nó mở đường đọc nội dung ngoài ý định.

Tắt trang wiki không nhất thiết thu hồi URL embed đã được sao chép. Kết thúc chia sẻ cần tác động đúng đường đã tạo.

## 11. Notebook cần được đọc như một tài liệu, không chỉ một graph

Notebook có thể chứa:

- Live graph.
- Text giải thích.
- Logs được lưu hoặc trích.
- Query và code block.
- Ảnh chụp.
- Nhận định về nguyên nhân.
- Link tới ticket, repository hoặc cấu hình.

Mỗi thành phần có tính chất khác nhau. Query result có thể chịu giới hạn theo người đọc; một đoạn text đã dán không tự biến đổi theo policy của nguồn.

Trong Datadog, notebook có Share options như Private to me và Custom để điều chỉnh quyền theo khả năng được hỗ trợ. Đặt Organization access thành Viewer chỉ thu hồi edit access của phần còn lại; không nên đọc nó như “chỉ team này được xem”. [Notebooks — Permissions](https://docs.datadoghq.com/notebooks/#permissions).

Khi chọn cơ chế, đọc chính thao tác đang thay đổi: view, edit hoặc privacy mode. Nếu giao diện chỉ giới hạn người sửa, đừng hứa với data owner rằng nội dung đã được giới hạn người xem tương ứng.

Đặt notebook trong folder có tên team cũng không thay thế việc kiểm tra quyền của notebook.

## 12. Chuẩn bị notebook để bàn giao đúng phạm vi

Một cách tổ chức nội dung:

| Phần | Nội dung |
| --- | --- |
| Tóm tắt | Điều đã xảy ra, phạm vi và mức xác nhận |
| Bằng chứng tổng hợp | Graph có time range và định nghĩa rõ |
| Phát hiện | Quan sát tách khỏi giả thuyết |
| Chi tiết hạn chế | Chỉ ở nơi phù hợp nếu thật sự cần |
| Liên kết nguồn | Đúng quyền và không chứa credentials |
| Giới hạn | Dữ liệu thiếu hoặc chưa kiểm chứng |
| Owner | Người duy trì và quyết định cập nhật |

Nếu bản nội bộ có raw log phục vụ điều tra, bản phục vụ đối tác có thể chỉ cần mô tả loại lỗi và biểu đồ tương ứng. Tách nội dung theo nhiệm vụ, không chỉ đổi tiêu đề thành “external”.

Khi viết nhận định, giữ mức chắc chắn. Một đoạn “nghi ngờ đối tác gây lỗi” chưa được kiểm chứng có thể bị hiểu như kết luận nếu gửi ngoài bối cảnh cuộc điều tra.

Thêm scope, cửa sổ và điều chưa biết giúp người nhận hiểu dữ liệu mà không phải tiếp cận toàn bộ nguồn nhạy cảm.

## 13. PDF, ảnh chụp và snapshot là bản sao có vòng đời riêng

Datadog cho tải notebook thành PDF qua giao diện. Notebook cũng có graph snapshots ở time range cố định để giữ hình ảnh khi dữ liệu đã vượt retention theo cơ chế sản phẩm. [Notebook Download và Snapshots](https://docs.datadoghq.com/notebooks/).

Phân biệt:

| Hình thức | Đặc tính cần quản lý |
| --- | --- |
| Live graph | Có thể thay dữ liệu theo thời gian và query |
| Snapshot | Hình ảnh của một góc nhìn cụ thể |
| PDF | Nội dung đã xuất thành file |
| Screenshot | Pixels người tạo đã chụp |
| Link | Đường mở lại nội dung theo cơ chế riêng |

Đổi quyền tài sản gốc không tự thu hồi một file đã được tải hoặc ảnh đã gửi. Người nhận có thể còn bản sao trong thiết bị, chat hoặc kho tài liệu.

Vì vậy, quyết định nội dung và người nhận trước khi xuất. Không dùng việc “sẽ xóa dashboard sau” làm phương án duy nhất cho một ảnh chụp chứa dữ liệu ngoài phạm vi.


## 14. Tạo ảnh chụp có đủ ngữ cảnh để dùng được

Ảnh chụp giúp chốt một quan sát, nhưng có thể vừa lộ nội dung ngoài nhu cầu vừa thiếu thông tin để diễn giải.

Trước khi chụp:

1. Chọn đúng graph hoặc vùng nội dung cần thiết.
2. Đặt time range rõ ràng, ưu tiên khoảng cố định khi mô tả một sự kiện đã xảy ra.
3. Giữ đơn vị, legend cần thiết và định nghĩa nhóm.
4. Kiểm tra query scope và các giá trị được hiển thị.
5. Loại bỏ nội dung không thuộc câu hỏi.
6. Kiểm tra vùng xung quanh trước khi xuất.

Các chi tiết thường bị lọt vào ảnh:

| Vùng | Thông tin có thể xuất hiện |
| --- | --- |
| Thanh địa chỉ | URL, query string hoặc tên tài sản |
| Tab trình duyệt | Tên khách hàng, ticket hoặc hệ thống khác |
| Sidebar | Tên organization, team hoặc tài nguyên |
| Notification | Nội dung chat, email hoặc cảnh báo khác |
| Tooltip đang mở | ID, hostname hoặc nhóm dữ liệu cụ thể |
| Phần dưới graph | Raw logs hoặc bảng chi tiết ngoài mục đích |

Không nhất thiết chụp toàn màn hình để chứng minh graph đến từ Datadog. Có thể bổ sung nguồn và phạm vi bằng chú thích phù hợp.

Đồng thời, đừng cắt bỏ trục tung hay mẫu số chỉ để ảnh trông ít thông tin hơn. Ví dụ một error rate 50% trên hai request khác đáng kể với 50% trên hàng trăm nghìn request.

Một chú thích dùng được:

```text
Nguồn: graph tổng hợp của service mẫu checkout.
Phạm vi: route /v1/payments, môi trường học tập.
Khoảng: 10:00–10:15 UTC.
Chỉ số: tỷ lệ request có HTTP 5xx / tổng request.
Giới hạn: chưa xác định nguyên nhân từ graph này.
```

Nguồn ảnh và cách diễn giải là hai việc khác nhau. Một graph thật vẫn có thể bị hiểu sai nếu chú thích thiếu phạm vi.

## 15. Che dữ liệu phải được kiểm tra trên bản thực sự sẽ gửi

Cách tốt nhất trong nhiều tình huống là chuẩn bị dữ liệu phù hợp trước khi tạo bản xuất. Nếu cần che trên ảnh hoặc tài liệu, thao tác che phải tạo ra một đầu ra không còn hiển thị nội dung cần loại.

Không dùng một hình chữ nhật có thể di chuyển trong tài liệu chỉnh sửa như bằng chứng rằng dữ liệu bên dưới đã biến mất khỏi mọi dạng xuất.

Quy trình thực dụng:

```text
Chuẩn bị nội dung phù hợp
→ tạo bản xuất
→ mở chính file đầu ra
→ kiểm tra mọi trang/vùng nhìn thấy
→ xác nhận tên file và đích nhận
→ gửi theo công việc đã được phép
```

Với PDF hoặc tài liệu có text, chỉ nhìn một trang chưa đủ. Kiểm tra xem nội dung cần loại có còn trong text có thể chọn/tìm, trang khác, annotation hoặc thành phần khác của bản xuất hay không, tùy định dạng và công cụ.

Với ảnh, kiểm tra ở kích thước đủ lớn để đọc chữ nhỏ. Nếu dùng công cụ chỉnh sửa có layers hoặc giữ bản gốc, chọn loại đầu ra phù hợp và kiểm tra file nhận cuối cùng. Không gửi nhầm tài liệu làm việc còn chứa phiên bản trước.

Một phương pháp che không đạt yêu cầu nếu phải giải thích với người nhận rằng “hãy đừng bỏ lớp phủ này ra”.

Không giả định mọi thao tác crop hoặc export đều xử lý giống nhau. Kiểm tra đầu ra thật; tránh hứa rằng một công cụ đã xóa metadata hoặc nội dung ẩn khi chưa xác minh.

Nếu phần cần che quá nhiều, tạo graph tổng hợp mới thường rõ ràng và ít sai sót hơn việc chỉnh từng vùng ảnh.

## 16. Báo cáo định kỳ là một đường phân phối lặp lại

Scheduled Reports có thể gửi dashboard dưới dạng PDF định kỳ tới email, Slack hoặc Microsoft Teams. Time frame của report có thể khác dashboard; các giá trị trong Edit Variables cũng được cấu hình riêng. Một dashboard có thể có nhiều report. [Scheduled Reports](https://docs.datadoghq.com/dashboards/sharing/scheduled_reports/).

Vì vậy, việc thu hẹp dashboard đang mở không chứng minh report tiếp theo đã thu hẹp tương ứng.

Kiểm tra một lịch báo cáo như một cấu hình độc lập:

| Thành phần | Câu hỏi |
| --- | --- |
| Nguồn | Đúng dashboard phục vụ đối tượng này chưa? |
| Phạm vi | Variables và time frame thực tế của report là gì? |
| Đích | Đúng email, workspace, team và channel chưa? |
| Thành viên | Ai có thể đọc tại đích hiện nay? |
| Chu kỳ | Lịch còn phục vụ một nhu cầu đang tồn tại không? |
| Owner | Ai xử lý khi nguồn hoặc người nhận thay đổi? |
| Kết thúc | Khi nào cần pause, sửa hoặc xóa lịch? |

Một channel riêng trong lúc điều tra có thể thay đổi thành viên sau đó. Một email nhóm có thể được chuyển tiếp hoặc mở rộng. Cần theo dõi đích thật, không chỉ tên hiển thị quen thuộc.

Các nút Send Test Email hoặc Send Test Message thực hiện gửi thử; không xem đó là preview không có tác động. Datadog cho quản lý report qua Configure Reports, gồm pause, edit và delete. [Managing Reports](https://docs.datadoghq.com/dashboards/sharing/scheduled_reports/#managing-reports).

Chỉ thực hiện gửi thử tới người nhận và đích đã được phép. Có thể dùng dữ liệu học tập để kiểm tra hình thức trước khi thiết lập phân phối dữ liệu thật.

Kết thúc sự cố không tự có nghĩa lịch báo cáo đã dừng. Đưa lịch vào hồ sơ bàn giao nếu nó được tạo cho một nhiệm vụ tạm thời.

## 17. Tạm dừng và thu hồi có kết quả khác nhau

Với Shared Dashboard, Paused chặn truy cập nhưng giữ URL và có thể khôi phục quyền cũ khi chuyển Active. Unshare xóa URL cùng cấu hình chia sẻ; chia sẻ lại tạo URL và cấu hình mới. [Shared Dashboard States](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/#share-states).

Do đó:

| Mục đích | Điều cần xác nhận |
| --- | --- |
| Tạm ngưng trong khi xem lại | Trạng thái đang chặn người xem; điều kiện để mở lại |
| Kết thúc đường chia sẻ cũ | Đã dùng thao tác thu hồi phù hợp và kiểm tra link cũ |
| Thay danh sách người nhận | Phạm vi mới khớp nhu cầu; đường khác còn tồn tại không |
| Ngừng phát tán bản mới | Các lịch và cơ chế tạo bản xuất đã được xử lý |
| Xử lý bản sao đã gửi | Có danh sách nơi nhận; không hứa thu hồi tự động |

Widget Share URLs cũng có tính chất cần chú ý: khi bật lại Public hoặc Private sau Disabled, URL cũ có thể hoạt động lại theo mode được chọn. [Disable Widget Share URLs](https://docs.datadoghq.com/dashboards/sharing/widget_public_urls/#disable-widget-share-urls).

Đừng ghi “đã thu hồi vĩnh viễn” chỉ vì một cấu hình đang Disabled. Ghi đúng thao tác và kết quả đã kiểm tra.

Một phiếu kết thúc có thể ghi:

```text
Đường chia sẻ:
Thao tác đã thực hiện:
Thời điểm:
Kết quả mở link cũ:
Điều kiện có thể làm link hoạt động lại:
Đường phân phối khác đã kiểm tra:
Bản sao ngoài hệ thống còn biết:
Owner theo dõi:
```

Phiếu này giúp người trực sau không vô tình bật lại một cấu hình cũ mà không biết nó từng phục vụ ai.

## 18. Thay đổi nguồn có thể thay đổi nội dung đang chia sẻ

Shared Dashboard phản ánh thay đổi nội dung và layout của dashboard nguồn. Vì vậy, thêm một widget nội bộ sau khi chia sẻ có thể đưa nội dung đó vào phiên bản đang được chia sẻ. [Edit Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/#edit-shared-dashboards).

Một dashboard riêng cho mục đích chia sẻ giúp giảm việc trộn hai nhóm nhu cầu:

```text
Dashboard vận hành nội bộ:
Có thể cần điều tra chi tiết, nhiều góc nhìn và liên kết nội bộ.

Dashboard phục vụ phối hợp:
Chỉ chứa nội dung được chọn cho đúng đối tượng và nhiệm vụ.
```

Đây vẫn là hai tài sản phải duy trì. Không để bản phục vụ phối hợp bị bỏ quên, sai định nghĩa hoặc mất owner.

Khi sửa nguồn đang được chia sẻ, xem thay đổi như một lần thay đổi đầu ra:

- Widget mới có đưa thêm trường hoặc nhóm dữ liệu không?
- Query mới có mở rộng environment, service hoặc tenant không?
- Nội dung text mới có chứa nhận định chưa kiểm chứng không?
- Hình ảnh mới có phải bản đã chuẩn bị cho đối tượng này không?
- Các lịch báo cáo từ nguồn này có tiếp tục phù hợp không?

Đừng chỉ kiểm tra thay đổi có làm graph render thành công. Một widget render đúng nhưng sai phạm vi chia sẻ vẫn cần được xử lý.

Nếu phát hiện nội dung ngoài phạm vi trong lúc sửa, dùng cơ chế tạm dừng phù hợp để kiểm soát truy cập trong khi chỉnh. Sau đó kiểm tra lại đường người nhận sẽ mở.

## 19. Giữ một danh mục đường chia sẻ thay vì chỉ danh sách dashboard

Datadog cung cấp các danh sách quản lý Shared Dashboards và Shared Graphs trong phần chia sẻ tương ứng. [Dashboard Sharing](https://docs.datadoghq.com/dashboards/sharing/).

Một dashboard trong danh mục nội bộ có thể liên quan đến nhiều đầu ra:

```text
Dashboard nguồn
├── URL nội bộ
├── Shared Dashboard cho nhóm A
├── Shared Dashboard cho nhóm B
├── graph embed trong wiki
├── Widget Share URL đã dán
├── report định kỳ
└── PDF/ảnh đã xuất
```

Đây là mô hình kiểm kê, không có nghĩa mọi tổ chức đều sử dụng tất cả các nhánh.

Ghi đủ để tìm và xử lý đường chia sẻ, nhưng không tạo thêm một nơi phát tán share URL ngoài quyền:

| Trường | Ví dụ học tập |
| --- | --- |
| Tài sản nguồn | Checkout — Partner Investigation |
| Loại đầu ra | Invite-only Shared Dashboard |
| Mục đích | Điều tra lỗi API trong đợt mẫu |
| Đối tượng | Nhóm kỹ thuật đã xác định |
| Scope | Một service và route đã chuẩn hóa |
| Chủ sở hữu nội dung | Team checkout |
| Người quản lý chia sẻ | Người được phân công |
| Mốc xem lại | Khi cuộc điều tra kết thúc |
| Cách kết thúc | Thu hồi đúng share đã tạo |
| Đầu ra liên quan | PDF tổng hợp đã bàn giao |

Nếu có nhiều share cho cùng nguồn, đặt tên và ghi mục đích để phân biệt. Không thu hồi nhầm một share phục vụ công việc khác, cũng không bỏ sót share phụ vì chỉ nhớ link đầu tiên.

Danh mục phải được lưu ở nơi phù hợp với thông tin nó chứa. Nếu bản ghi có URL mang quyền đọc, quản lý nó như một phần của đường truy cập.

## 20. Kiểm chứng bằng ngữ cảnh người nhận phù hợp

Người tạo có quyền cao mở được một link chưa chứng minh người nhận có trải nghiệm đúng.

Một lần kiểm chứng nên xác định cả hai mặt:

```text
Người được phép:
Có xem được phần cần thiết không?

Người ngoài phạm vi:
Có bị chặn theo cơ chế đã chọn không?

Nội dung:
Có trường hoặc góc nhìn ngoài mục đích không?

Vòng đời:
Sau khi kết thúc chia sẻ, đường cũ có hành vi đúng không?
```

Chỉ thử bằng tài khoản, dữ liệu và ngữ cảnh mà tổ chức cho phép. Không dùng người nhận thật ngoài phạm vi như một cách kiểm tra ngẫu nhiên.

Đối với bài thực hành, có thể tạo dữ liệu giả với hai dấu hiệu dễ nhận:

```text
APPROVED_DEMO:
Nội dung được phép xuất hiện trong đầu ra.

INTERNAL_DEMO:
Nội dung chỉ được dùng để phát hiện scope sai.
Không chứa secret hay dữ liệu khách hàng thật.
```

Sau đó kiểm tra đúng đường đã tạo: URL nội bộ, shared URL, ảnh preview, embed hoặc file đầu ra.

Nếu không thấy INTERNAL_DEMO, vẫn cần biết dấu hiệu đó có tồn tại trong nguồn và trong cửa sổ đang kiểm tra. Không thể kết luận “đã chặn thành công” từ một truy vấn không có dữ liệu.

Tương tự, nếu mọi graph đều trống, kết quả chưa chứng minh phạm vi đúng. Nó có thể là lỗi query, time range, widget hoặc cấu hình. Trước hết xác minh APPROVED_DEMO xuất hiện như dự kiến.

Ghi giới hạn của lần thử. Một kết quả trên một giá trị variable chưa xác minh mọi giá trị khác có thể chọn.

## 21. Xử lý khi đã chia sẻ nhầm

Giả sử một ảnh có tên tenant đã được gửi vào đích rộng hơn dự kiến. Xóa graph nguồn không xử lý toàn bộ tình huống.

Trình tự cần dựa trên loại đường và quy trình của tổ chức:

1. Xác định nội dung đã xuất hiện và khoảng thời gian.
2. Ngừng các đường đang tiếp tục cho phép đọc hoặc tạo bản mới.
3. Xác định đúng share, embed, lịch báo cáo và file liên quan.
4. Ghi nơi đã biết nhận nội dung và preview.
5. Phối hợp với người phụ trách để xử lý bản đã phân phối.
6. Xác minh trạng thái sau xử lý.
7. Sửa cách chuẩn bị nội dung để tránh lặp lại.

Không sao chép lại nội dung nhạy cảm vào một kênh rộng hơn để báo rằng nó đã bị chia sẻ. Mô tả sự việc và chỉ dẫn tới nơi xử lý có phạm vi phù hợp.

Một báo cáo tình huống ngắn:

```text
Tài sản/đầu ra liên quan:
Loại đường chia sẻ:
Nội dung ngoài phạm vi:
Đối tượng có thể đã nhận:
Thời gian bắt đầu và phát hiện:
Biện pháp chặn truy cập mới:
Bản sao/preview còn cần xử lý:
Kết quả kiểm tra:
Owner và bước tiếp theo:
```

Không hứa rằng đã xóa được mọi bản sao nếu chỉ xác minh link nguồn bị chặn. Ghi đúng mức đã biết.

Nếu ảnh chứa credentials hoặc secret, xử lý secret theo quy trình liên quan; việc gỡ ảnh không tự làm giá trị đã lộ hết hiệu lực.

## 22. Phân công quyền theo công việc thực tế

Một người có thể cần đọc dashboard để trực hệ thống nhưng không cần tạo mọi loại chia sẻ ra ngoài.

Tách các trách nhiệm khi phù hợp với quy mô đội:

| Vai trò công việc | Trách nhiệm |
| --- | --- |
| Chủ sở hữu dữ liệu | Xác định nội dung được dùng cho mục đích nào |
| Chủ sở hữu tài sản | Duy trì queries, text và phạm vi |
| Người quản lý chia sẻ | Cấu hình đúng người nhận và vòng đời |
| Người nhận | Sử dụng đầu ra theo mục đích đã xác định |
| Người quản trị | Quản lý khả năng chia sẻ và quyền được cấp |

Không nhất thiết mỗi hàng là một người hoặc một role kỹ thuật riêng. Một đội nhỏ có thể kiêm nhiệm nhưng vẫn cần biết ai chịu trách nhiệm.

Dùng các khả năng quyền mà sản phẩm và organization thực sự có. Không biến một quy ước “chỉ team này được gửi” thành lời khẳng định rằng giao diện đã cưỡng chế quy ước đó.

Nếu công việc chia sẻ lặp lại thường xuyên, chuẩn bị sẵn cấu trúc nội dung và đích phù hợp. Điều này giúp đội phối hợp nhanh mà vẫn kiểm soát scope.

Ví dụ, một dashboard phục vụ đối tác chỉ có request count, error rate, latency và ghi chú chuẩn có thể giảm công sức đọc lại một dashboard nội bộ rất lớn mỗi lần cần trao đổi.

Mẫu sẵn vẫn phải được xem lại khi loại dữ liệu, người nhận hoặc nhu cầu thay đổi.

## 23. Tình huống hoàn chỉnh: phối hợp điều tra độ trễ API

Đội checkout thấy p95 của route mẫu tăng. Một đối tác cần biết thời điểm và nhóm lỗi liên quan để đối chiếu dữ liệu của họ.

### Xác định đầu ra

Nhu cầu được mô tả:

```text
Đối tượng:
Những người được xác định cho cuộc điều tra.

Câu hỏi:
Độ trễ và tỷ lệ lỗi thay đổi thế nào trong cửa sổ mẫu?

Mức chi tiết:
Tổng hợp theo route và region phù hợp.

Thời hạn:
Trong thời gian phối hợp; xem lại khi kết thúc.

Không cần:
Customer IDs, payload, doanh thu hoặc kiến trúc nội bộ.
```

Đội chọn một dashboard phục vụ phối hợp và một bản tổng hợp cố định để ghi lại phát hiện cuối cùng. Đó là lựa chọn của tình huống, không phải yêu cầu dùng đồng thời hai cơ chế cho mọi lần chia sẻ.

### Chuẩn bị dữ liệu và nội dung

Ba graph gồm request count, error rate và p95 dùng cùng phạm vi. Text ghi rõ lỗi được tính như thế nào và đơn vị latency là milliseconds.

Route đã chuẩn hóa được sử dụng thay vì path chứa định danh. Tên widget không dùng tên tenant. Không đưa raw logs từ dashboard nội bộ sang chỉ để người nhận có thêm chi tiết.

Đội kiểm tra tất cả giá trị variable có thể dùng. Nếu chỉ một region được phép chia sẻ, cấu hình và queries phải phản ánh phạm vi đó; không chỉ dựa vào region đang được chọn trên màn hình.

### Chọn và kiểm tra cơ chế

Nếu dùng Shared Dashboard, người quản lý kiểm tra người tạo và phạm vi dữ liệu theo cơ chế này, chọn loại chia sẻ phù hợp, cấu hình người nhận và mốc kết thúc.

Kết quả được thử trong ngữ cảnh người nhận đã được phép. Một ảnh preview, nếu có, cũng được kiểm tra. Không dùng quyền rộng của người tạo làm lần thử duy nhất.

Nếu người nhận chỉ cần thông tin cố định, đội có thể chuẩn bị một file tổng hợp phù hợp thay cho việc duy trì đường live. File được mở kiểm tra sau khi xuất, gồm graph, chú thích và mọi trang.

### Duy trì trong lúc điều tra

Người bổ sung bằng chứng dùng bản nội bộ cho raw logs và ghi chú chưa được kiểm chứng. Bản phục vụ phối hợp chỉ bổ sung nội dung cần thiết và đã xác định phạm vi.

Không thêm widget “top tenants” vào nguồn đang chia sẻ để tiện điều tra nội bộ. Nếu có thay đổi nguồn, người sửa kiểm tra đầu ra chia sẻ tương ứng.

Mỗi lần ghi nhận phát hiện đều phân biệt:

```text
Quan sát:
p95 tăng trong cửa sổ đã xác định.

Giả thuyết:
Một dependency có thể liên quan.

Chưa kết luận:
Nguyên nhân gốc và trách nhiệm của bên nào.
```

### Kết thúc

Khi việc phối hợp hoàn tất, người được phân công xử lý đường live và lịch báo cáo liên quan. Nếu mục đích là kết thúc link cũ, chọn thao tác có hiệu quả phù hợp và kiểm tra lại.

Bản tổng hợp cuối lưu tại nơi đã xác định. Hồ sơ bàn giao ghi bản nào vẫn tồn tại, ai quản lý và giới hạn thu hồi các bản đã gửi.

Kết quả mong muốn là người nhận hiểu và kiểm chứng được vấn đề cần phối hợp, trong khi dữ liệu ngoài nhiệm vụ không bị kéo theo.

## 24. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách kiểm tra đúng |
| --- | --- |
| “Read-only nghĩa là dữ liệu đã giới hạn” | Phân biệt quyền sửa với quyền đọc và nội dung tĩnh |
| “Cùng dashboard thì mọi link cùng quyền” | Nhận diện từng loại URL và cơ chế thực thi |
| “Default variable đã là một tenant” | Kiểm tra values được chọn và scope từng widget |
| “Link nguồn cần login nên thumbnail cũng vậy” | Kiểm tra mode của cơ chế preview |
| “Folder mang tên team là notebook riêng” | Kiểm tra quyền thật của notebook |
| “Đã pause nên không thể mở lại link cũ” | Xem điều kiện khôi phục và thao tác thu hồi tương ứng |
| “Đã đổi dashboard nên report đúng theo” | Kiểm tra cấu hình report riêng |
| “Xóa link sẽ xóa PDF đã gửi” | Quản lý bản sao như đầu ra riêng |
| “Ẩn bảng là không còn dữ liệu đó” | Kiểm tra tương tác và đầu ra thật |
| “Ảnh trông sạch trong editor là đủ” | Mở file cuối cùng sẽ gửi |
| “Không thấy nội dung hạn chế tức là quyền đúng” | Xác minh dữ liệu kiểm chứng tồn tại và phần được phép vẫn hiện |
| “Cần phối hợp nhanh nên gửi toàn bộ” | Chuẩn bị nội dung hẹp đủ trả lời câu hỏi |

Những kiểm tra này phục vụ một mục tiêu cụ thể: trao đúng thông tin cho đúng nhiệm vụ và biết cách kết thúc việc chia sẻ.

## 25. Bài thực hành với dữ liệu giả

Thực hiện trong môi trường học tập hoặc phạm vi đã được phép. Không cần công khai dữ liệu thật để hoàn thành bài này.

### Phần A — Chuẩn bị hai mức nội dung

Tạo hoặc mô tả một dashboard mẫu có:

- Request count.
- Error rate.
- p95 latency.
- Một bảng chứa INTERNAL_DEMO.
- Ghi chú nội bộ có dữ liệu giả.

Xác định người nhận chỉ cần ba tín hiệu tổng hợp. Chuẩn bị nội dung phục vụ đối tượng đó, ghi rõ scope, đơn vị và time range.

### Phần B — Chọn cơ chế

So sánh ba lựa chọn cho cùng nhiệm vụ:

| Lựa chọn | Cần giải thích |
| --- | --- |
| URL nội bộ | Danh tính người mở và tập dữ liệu có thể xem |
| Shared Dashboard | Quyền theo cơ chế chia sẻ, người nhận và vòng đời |
| PDF/ảnh | Nội dung cố định, nơi nhận và giới hạn thu hồi |

Không cần tạo mọi loại share. Chọn một loại phù hợp khả năng của môi trường; nếu chưa được phép tạo, ghi cấu hình dự kiến và các bước sẽ kiểm chứng.

### Phần C — Kiểm tra đầu ra

Lập kết quả:

```text
APPROVED_DEMO có xuất hiện đúng không?
INTERNAL_DEMO có còn ở đâu không?
Title/legend/text/link có vượt phạm vi không?
Time range và variables có đúng không?
Đầu ra thực tế có đủ ngữ cảnh để đọc không?
Có preview hoặc bản sao nào khác cần tính đến không?
```

Chỉ kết luận các mặt đã thử. Nếu môi trường không hỗ trợ thử ngữ cảnh người nhận, ghi đó là phần chưa kiểm chứng.

### Phần D — Kết thúc và bàn giao

Mô tả thao tác để chặn truy cập mới, điều kiện có thể khôi phục, cách xử lý lịch gửi nếu có và nơi giữ bản tổng hợp.

Một hồ sơ đạt yêu cầu có thể ngắn:

```text
Tài sản:
Loại chia sẻ:
Mục đích/người nhận:
Scope và nội dung:
Người tạo/owner:
Kết quả kiểm tra:
Mốc kết thúc:
Thao tác kết thúc:
Đầu ra đã sao chép:
Giới hạn và phần chưa kiểm chứng:
```

Bài thực hành hoàn thành khi có đầu ra đúng phạm vi, kết quả kiểm tra rõ và cách quản lý vòng đời tương ứng với loại chia sẻ đã chọn.
