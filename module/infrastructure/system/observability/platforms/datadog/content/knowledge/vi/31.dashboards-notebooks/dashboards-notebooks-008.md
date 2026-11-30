# Quyền xem, quyền sửa và giới hạn chia sẻ

Dashboard và Notebook tập hợp nhiều tín hiệu Datadog vào cùng một nơi: metrics, logs, APM, nội dung điều tra và liên kết tới tài nguyên. Vì vậy, quản lý quyền cần trả lời cả ba câu hỏi: ai được mở tài liệu, ai được thay đổi nó và dữ liệu nào có thể đi tới người nhận qua từng đường chia sẻ.

Bài học thuộc chương **Dashboard và Notebook**, hướng dẫn phân biệt quyền tính năng, quyền từng tài nguyên, quyền telemetry và các hình thức chia sẻ. Tên nhóm, ứng dụng, danh tính và tình huống trong bài đều tự dựng cho lab. Bài viết không cấp quyền, gửi lời mời, tạo public URL, chỉnh cài đặt tổ chức hoặc thu hồi tài nguyên thật.

## 1. Một đường dẫn không mô tả đủ quyền truy cập

Một người có thể mở trang dashboard nhưng không thấy dữ liệu của một widget; một người khác có thể xem mà không sửa được. Bản chia sẻ bên ngoài lại có cơ chế truy cập riêng. Không suy quyền từ việc người nào đó biết URL.

| Câu hỏi | Lớp cần xem xét | Ví dụ lab |
|---|---|---|
| Người dùng có thể sử dụng Dashboard/Notebook không? | Quyền tính năng qua RBAC | Người trực có quyền đọc tài nguyên tương ứng |
| Người dùng có thể xem/sửa tài nguyên cụ thể không? | Granular Access Control | Nhóm checkout sửa dashboard checkout |
| Query có trả dữ liệu thuộc phạm vi đó không? | Quyền đọc telemetry và Data Access Control phù hợp | Nhóm chỉ được xem telemetry đã được cho phép |
| Người ngoài tổ chức truy cập bằng cách nào? | Cấu hình shared dashboard/embed/report | Đối tác xem một bản tổng hợp giới hạn |
| Bản sao đã tải hoặc gửi đi còn ở đâu? | Quy trình quản lý bản sao | PDF được lưu tại nơi có quyền riêng |

Datadog phân biệt các cơ chế này trong [Creating Access Policies](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/). Một cấu hình tài nguyên cần được kiểm tra cùng quyền dữ liệu và cách người nhận truy cập.

Mô hình đơn giản cho người dùng nội bộ:

```mermaid
flowchart TD
    A[Danh tính và quyền tính năng] --> B[Quyền của Dashboard hoặc Notebook cụ thể]
    B --> C[Quyền đọc dữ liệu được query]
    C --> D[Kết quả thực người dùng thấy]
    B --> E[Quyền thay đổi nội dung và cấu hình]
    D --> F{Có chia sẻ hoặc tạo bản sao?}
    F -->|Có| G[Xét cơ chế nhận, phạm vi dữ liệu và vòng đời riêng]
```

Sơ đồ dùng để đặt câu hỏi, không mô tả một thuật toán cấp quyền chung cho mọi sản phẩm. Điều kiện và tính năng cụ thể cần đối chiếu với tổ chức đang dùng.

## 2. Quyền tính năng và quyền đối với một tài nguyên

Các identifier cơ bản trong tài liệu Datadog gồm:

| Identifier | Mục đích chính |
|---|---|
| `dashboards_read` | Xem dashboard |
| `dashboards_write` | Tạo và thay đổi dashboard |
| `notebooks_read` | Xem notebook |
| `notebooks_write` | Tạo và thay đổi notebook |

Đối chiếu [Datadog Role Permissions](https://docs.datadoghq.com/account_management/rbac/permissions/) để xem mô tả hiện hành và quyền thực của role trong tổ chức. Đừng suy rằng mọi tài khoản mang tên “developer” hoặc “operator” đều có cùng bộ quyền.

Quyền tính năng trả lời người dùng được làm loại việc nào. Cấu hình granular của tài nguyên quyết định phạm vi áp dụng cho dashboard/notebook cụ thể khi cơ chế đó được hỗ trợ. Có quyền ghi tính năng không nên được hiểu đơn giản là được sửa mọi tài nguyên đang bị giới hạn.

Datadog hỗ trợ quản lý quyền theo team, role hoặc user cho các tài nguyên liên quan; xem [Granular Access Control](https://docs.datadoghq.com/account_management/rbac/granular_access/). Chọn principal theo cách đội vận hành thực quản lý thành viên:

- Team phù hợp cho nhóm chức năng như checkout hoặc platform.
- Role phù hợp cho nhóm trách nhiệm có cùng năng lực cần được cấp.
- User riêng lẻ phù hợp cho trường hợp có chủ đích, người sở hữu và thời hạn rà soát.

Một người có thể thuộc nhiều nhóm hoặc role. Khi kiểm chứng quyền, xem toàn bộ đường cấp quyền có liên quan thay vì chỉ nhìn một hàng trong danh sách. Không tạo một tài khoản thử mới rồi mặc định nó đại diện cho mọi người mang cùng chức danh.

## 3. Quyền xem giữ tài liệu đọc được; quyền sửa giữ cấu hình có trách nhiệm

Người vận hành thường cần đọc dashboard ổn định trong khi nhóm sở hữu cần sửa query, bố cục, đơn vị hoặc mô tả. Tách quyền này giúp tránh thay đổi không mong đợi và làm rõ ai chịu trách nhiệm khi số liệu trên màn hình đổi ý nghĩa.

Ví dụ nhu cầu lab:

| Nhóm tự dựng | Nhu cầu xem | Nhu cầu sửa | Trách nhiệm |
|---|---|---|---|
| checkout-maintainers | Dashboard và notebook của checkout | Cấu hình nội dung checkout | Giữ query và tài liệu điều tra đúng mục đích |
| checkout-oncall | Tín hiệu cần cho ca trực | Chỉ tài nguyên được giao sửa | Điều tra và ghi nhận sự cố |
| platform-reviewers | Nội dung được phép rà soát | Theo phạm vi quản lý cụ thể | Hỗ trợ thiết kế và vận hành |
| partner-lab | Bản tổng hợp riêng đã được chuẩn bị | Không có nhu cầu chỉnh tài nguyên nội bộ | Đọc phạm vi phục vụ hợp tác |

Đây là ma trận nhu cầu, chưa phải cấu hình đã triển khai. Nó không tự cấp quyền chỉ vì tên nhóm xuất hiện trong tài liệu.

Gắn một team làm chủ sở hữu hoặc thêm tag `team:checkout` giúp tổ chức và tìm kiếm. Muốn giới hạn truy cập, cần cấu hình cơ chế quyền tương ứng và xác minh kết quả. Một title có chữ “private” cũng không thực thi giới hạn nào.

Người xem có thể vẫn thu được thông tin qua số liệu, text, legend, tên service hoặc link. Việc không cho sửa không giải quyết mục đích giữ nội dung khỏi những người không được phép đọc.

## 4. Hạn chế sửa dashboard và điều kiện hạn chế xem

Trong dashboard, luồng tài liệu hiện hành dùng **Configure → Permissions → Restrict Access**, rồi chọn các principal được phép sửa. Tổ chức còn lại có Viewer trong cấu hình hạn chế sửa đó. Hạn chế **xem** từng dashboard có điều kiện riêng: tài liệu yêu cầu bật tính năng qua Datadog trên paid plan. Xem [Configure — Permissions](https://docs.datadoghq.com/dashboards/configure/#permissions).

Vì vậy, trước khi viết policy “chỉ checkout được thấy dashboard”, xác nhận tổ chức đã có cơ chế hạn chế xem phù hợp. Không dùng việc đã Restrict Access cho edit làm bằng chứng mọi người ngoài checkout không thể mở trang.

Trong lab đã có quyền cấu hình:

1. Chọn đúng dashboard và ghi ID/thông tin tham chiếu được phép.
2. Xác nhận mục tiêu đang là hạn chế sửa hay hạn chế xem.
3. Chọn team/role/user theo ma trận nhu cầu đã chuẩn bị.
4. Giữ đường quản trị và quyền sửa cần thiết của người chịu trách nhiệm trước khi lưu.
5. Kiểm chứng bằng danh tính đại diện sau khi cấu hình.

Datadog yêu cầu giữ ít nhất một role mà người chỉnh là thành viên để duy trì khả năng sửa khi lưu theo luồng được tài liệu mô tả. Không loại người sở hữu ra khỏi tất cả đường quyền rồi mặc định có thể khôi phục bằng URL cũ.

Nếu không có tùy chọn cần thiết, ghi đúng giới hạn và chuyển tới người quản lý quyền. Không chữa bằng cách chia sẻ công khai để người nhận mở được nội dung.

## 5. Notebook có cấu hình quyền riêng và có thể chứa nhiều hơn graph

Notebook có thể chứa diễn giải sự cố, đoạn text, hình và dữ liệu được trích vào nội dung. Trong **Share**, tài liệu mô tả `Private to me`, `Custom` và `My Org`. Với cấu hình chỉ nhóm được sửa, chọn `Custom`, để Organization là Viewer và thêm principal Editor phù hợp. Xem [Notebooks — Permissions](https://docs.datadoghq.com/notebooks/#permissions).

Dùng cấu hình riêng tư cho bản nháp cần phạm vi hẹp, rồi chuyển sang phạm vi phù hợp khi đã chuẩn bị nội dung cho người nhận. Trước khi lưu, giữ quyền sửa của người sở hữu theo yêu cầu giao diện và kiểm tra lại danh sách thực được cấp.

Chế độ Viewing/Editing trong trải nghiệm làm việc và quyền truy cập là hai thứ cần đọc riêng: đang xem ở chế độ không chỉnh sửa không chứng minh role đã bị thu hồi quyền ghi. Kiểm chứng theo quyền thực của danh tính.

Các folder giúp tổ chức notebook nhưng notebook giữ quyền riêng khi được đưa vào folder; folder được mô tả là public trong tổ chức. Không suy quyền từ vị trí thư mục. Tài liệu này cũng nằm tại [Notebooks](https://docs.datadoghq.com/notebooks/#organizing-notebooks-with-folders).

Ví dụ một notebook điều tra có tên “checkout-lab-incident” được đưa vào folder team. Người sở hữu vẫn cần kiểm tra notebook đó có phạm vi xem/sửa đúng mục đích hay không. Tên folder và tên notebook chỉ là thông tin tổ chức.

Nếu muốn gửi kết quả ra ngoài tổ chức, chọn một đường chia sẻ được hỗ trợ và xét dữ liệu của bản gửi. Không suy từ chữ Share trong notebook rằng mọi cơ chế Public/Invite-only của dashboard đều có cùng hành vi với notebook.

## 6. Quyền xem tài nguyên và quyền đọc telemetry

Khi Data Access Control được bật cho các loại dữ liệu được hỗ trợ, người dùng nội bộ chỉ thấy kết quả query trong phạm vi quyền dữ liệu của mình. Hai người có thể mở cùng dashboard/notebook và thấy dữ liệu khác nhau. Xem [Data Access Control — Access enforcement](https://docs.datadoghq.com/account_management/rbac/data_access/#access-enforcement).

Ví dụ lab, một widget query các service checkout và billing. Người A được phép đọc tập checkout, người B có phạm vi khác. Nếu kết quả họ thấy khác nhau, cần kiểm tra quyền, filter và nguồn dữ liệu trước khi kết luận query sai.

Datadog có phạm vi hỗ trợ theo telemetry type; chẳng hạn tài liệu phân biệt custom metrics với standard metrics trong cơ chế Restricted Dataset. Không viết cam kết “mọi loại metric đều bị chặn theo tag” chỉ từ việc đã tạo một policy cho một nguồn. Đối chiếu [Supported telemetry types](https://docs.datadoghq.com/account_management/rbac/data_access/#supported-telemetry).

Widget trống có thể là thiếu quyền, không có dữ liệu khớp, sai khoảng thời gian hoặc dữ liệu chưa đến. Người hỗ trợ không nên mở rộng quyền chỉ để hết ô trống mà chưa xác định mục đích và nguyên nhân.

Quyền dữ liệu cũng không tự xóa text mà người viết đã dán vào notebook. Nếu một đoạn điều tra chép raw log hoặc thông tin khách hàng thành văn bản, phải quản lý quyền và nội dung của đoạn đó như một bản sao đã tạo ra.

## 7. Shared Dashboard là một đường phân phối dữ liệu riêng

Với Shared Dashboard, tài liệu Datadog nêu người nhận thấy telemetry hiển thị theo quyền của người tạo bản chia sẻ. Đây là khác biệt cần xét so với người dùng đăng nhập nội bộ có Data Access Control riêng. Xem ghi chú tại [Data Access Control — Dashboards and Notebooks](https://docs.datadoghq.com/account_management/rbac/data_access/#dashboards-and-notebooks).

Vì vậy, trước khi chia sẻ, xác định tập dữ liệu mà cấu hình shared view thực hiển thị. Không dùng role hạn chế của một người xem nội bộ để suy rằng người ngoài mở shared URL cũng bị giới hạn đúng như role đó.

Ví dụ lab:

```text
Người sở hữu nội bộ:
  Được xem checkout và billing

Người nhận đối tác:
  Chỉ cần tổng hợp checkout lab

Thiết kế cần chuẩn bị:
  Một view riêng chỉ có dữ liệu được phép cho đối tác
  Kiểm tra mọi query, text, biến, legend và liên kết trong view đó
  Chọn cơ chế người nhận truy cập theo mục đích
```

View riêng giúp giảm khả năng thay đổi vô ý khi dashboard vận hành nội bộ tiếp tục phát triển. Nó vẫn cần quyền, dữ liệu và vòng đời rõ; việc clone một dashboard không tự làm nội dung của nó phù hợp để chia sẻ.

Đặt người chịu trách nhiệm cho bản chia sẻ và mục đích sử dụng. Khi người nhận chỉ cần báo cáo mức dịch vụ tổng hợp, có thể không cần giữ hostname, endpoint chi tiết, thông báo lỗi hoặc những dimensions phục vụ đội kỹ thuật nội bộ.

## 8. Chọn public, invite-only và embed theo cách người nhận cần truy cập

Datadog mô tả Public URL cho người có link, Invite-only theo email/domain và dashboard embed trong [Sharing Across Organizations](https://docs.datadoghq.com/getting_started/access_for_enterprises/sharing_across_organizations/).

| Hình thức | Phạm vi người nhận cần hiểu | Tình huống lab phù hợp |
|---|---|---|
| Link nội bộ tới tài nguyên | Người đăng nhập với quyền tương ứng | Nhóm trực mở dashboard trong tổ chức |
| Public shared dashboard | Người có public URL | Một view đã chuẩn bị cho phạm vi công khai |
| Invite-only shared dashboard | Địa chỉ email hoặc domain được cấu hình | Một nhóm đối tác có nhu cầu xác định |
| Embedded dashboard | Người truy cập qua cơ chế embed được thiết kế | Portal có yêu cầu tích hợp cụ thể |
| Report hoặc bản xuất | Người nhận bản đã gửi/tải | Báo cáo tại thời điểm với nơi lưu có quyền riêng |

Không coi tên gọi “read-only” là một giới hạn về việc người xem có được biết nội dung hay không. Nó chủ yếu mô tả khả năng chỉnh sửa trên view đó. Quyền đọc vẫn là một dạng cấp thông tin.

Với invite-only, cấu hình một domain có phạm vi rộng hơn chỉ định một email cá nhân. Chọn theo nhu cầu thực và kiểm tra quy trình người nhận được quyền truy cập/được gửi link. Dùng domain không có nghĩa mọi người trong domain đều cần cùng mức dữ liệu.

Lời mời cần có người sở hữu, danh sách người nhận và mốc rà soát phù hợp với công việc. Nếu có tùy chọn expiration trong tổ chức, chọn thời hạn gắn với mục đích. Phân biệt thời hạn lời mời, link đăng nhập và thời gian phiên truy cập; đừng suy một mốc trong giao diện là thời hạn chung của mọi loại link.

Các thao tác tạo share hoặc gửi invite là hành động phân phối dữ liệu. Trong bài này, chúng chỉ được mô tả để học cơ chế, không có email hoặc link thật được tạo.

## 9. Quyền tạo share và cài đặt tổ chức cần được xét riêng

Tài liệu quyền có các identifier tách biệt:

| Identifier | Loại thao tác |
|---|---|
| `dashboards_public_share` | Quản lý shared dashboard kiểu Public |
| `dashboards_invite_share` | Quản lý shared dashboard kiểu Invite-only |
| `dashboards_embed_share` | Quản lý shared dashboard kiểu Embed |
| `embeddable_graphs_share` | Tạo đường chia sẻ graph bên ngoài |
| `generate_dashboard_reports` | Lập lịch dashboard report |

Xem [Datadog Role Permissions — Dashboards](https://docs.datadoghq.com/account_management/rbac/permissions/#dashboards). Người cần sửa query chưa chắc cần mọi đường phân phối ra ngoài.

Trong thiết kế role lab, có thể để nhóm maintainers quản lý nội dung và một nhóm phụ trách xuất bản quản lý hình thức chia sẻ cần thiết. Đó là lựa chọn quản trị của lab; cần kiểm tra khả năng cấu hình và quyền thực, không suy nó đã được triển khai chỉ từ bảng này.

Cài đặt tổ chức cũng có thể cho phép hoặc giới hạn các hình thức chia sẻ. Khi một thao tác không hiện trong giao diện, kiểm tra quyền, cấu hình và tính năng được bật trước khi kết luận lỗi UI. Không tự nâng người dùng thành admin chỉ để họ tạo được một loại share.

Với tự động hóa/API, dùng danh tính và phạm vi key phù hợp công việc. Đừng nhúng credential của người có quyền rộng vào tài liệu hướng dẫn hoặc mã frontend để làm cho dashboard mở được. Tham khảo cơ chế application key scoping trong [Creating Access Policies](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/).

## 10. Biến, thời gian và nội dung ẩn trong cách đọc view

Shared Dashboard có cấu hình cho timeframe và tập giá trị template variables mà người nhận được chọn. Nội dung thay đổi ở dashboard gốc được phản ánh vào bản shared. Đối chiếu [Shared Dashboards](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/) khi thiết kế và thay đổi view.

Một biến mặc định hẹp chưa đủ để giải thích phạm vi dữ liệu. Người sở hữu cần kiểm tra các giá trị được phép chọn, wildcard, query không dùng biến và phần text/legend không phụ thuộc biến.

Ví dụ lab:

```text
Biến service:
  Mặc định: checkout
  Tập lựa chọn được thiết kế: chỉ checkout lab

Widget A:
  Query sử dụng service và env của phạm vi đã chuẩn bị

Widget B:
  Query được kiểm tra riêng để không vô tình lấy toàn tổ chức

Text/links:
  Không chứa dữ liệu điều tra nội bộ ngoài mục đích view
```

Đây là mô tả ý định, chưa phải bằng chứng rule hoặc filter đã hoạt động. Một widget có query hard-code toàn bộ service có thể không đổi theo biến đang nhìn trên đầu trang. Kiểm chứng từng đường dữ liệu có liên quan.

Timeframe ảnh hưởng lượng thông tin mà người xem có thể tiếp cận: một cửa sổ vài giờ và lịch sử dài có thể phục vụ mục đích khác nhau. Ghi phạm vi thời gian được chấp nhận và kiểm tra các lựa chọn của shared view thực tế.

Cũng xem nội dung ngoài số đo: title, note, tên series, tag, bảng, URL drill down, hình và iframe. Một view chỉ tổng hợp metrics vẫn có thể để lộ tên khách hàng hoặc cấu trúc hệ thống nếu các chuỗi đó đã nằm trong nhãn.

Vì nội dung shared phụ thuộc dashboard nguồn, thêm widget mới cần xét lại phạm vi người nhận. Hạn chế người sửa là một phần của quản lý chất lượng và phân phối nội dung, không chỉ việc bảo vệ bố cục.

## 11. Embed cần cơ chế xác thực của chính đường embed

Đưa iframe vào một portal nội bộ không tự chứng minh URL nguồn đã có cùng cơ chế xác thực với portal. Cần xác định loại embed, cách người xem được nhận diện và giới hạn nào được thực thi ở nguồn.

Datadog có Secure Embedded Dashboards dùng token được backend tạo cho mỗi lần tải; credential được giữ ở backend thay vì đưa tới browser. Xem [Secure Embedded Dashboards](https://docs.datadoghq.com/dashboards/sharing/secure_embedded_dashboards/). Chức năng này có các điều kiện cấu hình và quyền riêng được nêu trong tài liệu.

Đối với một thiết kế portal lab:

1. Xác định nhóm người dùng portal được phép thấy view.
2. Xác định dữ liệu của shared view đủ hẹp cho tất cả nhóm đó hay cần view riêng.
3. Giữ credential ở nơi được thiết kế cho backend và đúng người quản lý.
4. Kiểm tra tải trang, sao chép URL và kết thúc phiên theo cơ chế được tài liệu hỗ trợ.
5. Ghi rõ việc quản lý thành viên portal, credential và cấu hình shared view do ai chịu trách nhiệm.

Bài học không cung cấp credential, token thật hoặc code tạo URL để triển khai. Nếu cần tích hợp, đọc đầy đủ luồng hiện hành của loại embed và kiểm chứng trong phạm vi đã được cấp phép.

Cơ chế xác thực embed giải quyết người được tới view; nó không tự chọn dữ liệu phù hợp cho từng khách hàng. Nếu cần phân tách khách hàng, phải thiết kế phạm vi dữ liệu và view tương ứng, rồi chứng minh kết quả thực của từng nhóm nhận.

## 12. Graph chia sẻ, report và bản xuất có vòng đời riêng

Một graph có thể có embed riêng ngoài dashboard. Datadog liệt kê các shared graph và cho phép revoke từng graph tại Public Sharing; xem [Share Graphs](https://docs.datadoghq.com/dashboards/sharing/graphs/). Khi dừng chia sẻ dashboard, đừng bỏ sót một graph đã được chia sẻ bằng cấu hình khác.

Scheduled Reports có thể gửi PDF định kỳ tới email, Slack hoặc Microsoft Teams theo cấu hình. Timeframe và variables của report có thể khác lựa chọn đang dùng trên dashboard; xem [Scheduled Reports](https://docs.datadoghq.com/dashboards/sharing/scheduled_reports/).

Với report lab, ghi riêng:

- Người sở hữu lịch và lý do gửi.
- Nơi nhận thực tế, gồm thành viên của kênh hoặc hộp thư chung.
- Filter/variables và timeframe của bản gửi.
- Cách tạm dừng hoặc kết thúc lịch khi nhu cầu hết.
- Quy trình quản lý file tại nơi người nhận lưu bản sao.

Dừng lịch ngăn các lần gửi tiếp theo theo cơ chế lịch; nó không tự thu hồi PDF mà người nhận đã tải hoặc chuyển tiếp. Tương tự, đổi quyền của tài nguyên gốc không tự sửa ảnh chụp đã đính trong ticket.

Khi kiểm tra một report, xem nội dung bản gửi và tập người thực nhận. Việc người tạo có thể xem đầy đủ dashboard không phải bằng chứng mọi người ở một kênh chat rộng đều cần dữ liệu đó.

Tránh gửi thử tới người hoặc kênh bên ngoài phạm vi lab. Một nút “test” vẫn có thể tạo thông điệp và phân phối nội dung thật. Các bước thử trong bài là đề xuất học tập, chưa có thông điệp nào được gửi.

## 13. Pause, unshare và thu hồi người nhận không cùng ý nghĩa

Shared Dashboard có trạng thái Active/Paused. Paused chặn truy cập nhưng giữ cấu hình và URL; kích hoạt lại có thể khôi phục truy cập trước đó. Unsharing loại bỏ URL chia sẻ và cấu hình, làm các link cũ không còn hợp lệ. Xem [Shared Dashboards — Share states](https://docs.datadoghq.com/dashboards/sharing/shared_dashboards/#share-states).

Chọn hành động theo mục tiêu:

| Mục tiêu | Việc cần xác định |
|---|---|
| Tạm ngừng một view để kiểm tra | Có cần giữ cấu hình để tiếp tục sau đó không? |
| Kết thúc một hợp tác | Cần loại người nhận nào và chấm dứt những đường chia sẻ nào? |
| Ngừng dùng một URL | Cần vô hiệu hóa link cũ hay chỉ tạm ngừng? |
| Người phụ trách đổi vai trò | Ai tiếp nhận sở hữu và quản lý cấu hình còn được dùng? |
| Dừng nội dung gửi định kỳ | Những lịch report nào còn hoạt động? |

Một danh sách vòng đời nên bao gồm dashboard share, graph embed, lịch report và nơi lưu bản xuất. Thực hiện từng thao tác theo công cụ và quyền có thật; không giả định một nút dừng giải quyết mọi đường đã tạo trước đó.

Nếu chỉ bỏ một email khỏi một danh sách, kiểm tra còn đường cấp qua domain hoặc cấu hình khác hay không. Nếu chỉ chỉnh principal nội bộ, kiểm tra các shared view vẫn đang hoạt động. Mỗi kết luận thu hồi cần có đối tượng và đường truy cập cụ thể.

Khi khôi phục một bản chia sẻ đã tạm dừng, xem lại tập người nhận và nội dung hiện tại. Dashboard nguồn có thể đã được thêm widget trong thời gian đó. Khôi phục theo nhu cầu cũ mà không xem phạm vi hiện tại có thể mở nhiều thông tin hơn dự định ban đầu.

Các thao tác lifecycle thật có thể ảnh hưởng người đang dùng view. Bài này mô tả cơ chế và cách lập kế hoạch, không thực thi pause, unshare hoặc xóa lịch nào.

## 14. Kiểm chứng bằng danh tính đại diện và dữ liệu giả

Màn hình cấu hình thể hiện ý định; kiểm chứng từ phía người nhận cho biết kết quả thực. Dùng danh tính lab có phạm vi đã được cấp, không mượn credential hoặc session của người khác.

Chuẩn bị các vai trò thử phù hợp, chẳng hạn owner-lab, editor-lab, viewer-lab và một danh tính ngoài nhóm. Nếu có quyền dữ liệu khác nhau, ghi riêng phạm vi của từng danh tính.

| Ca thử | Điều cần quan sát |
|---|---|
| Editor mở tài nguyên lab | Có thể thực hiện thay đổi vô hại trong phạm vi được phép |
| Viewer mở cùng tài nguyên | Xem được nội dung được phép và không có năng lực ghi ngoài thiết kế |
| Người ngoài nhóm mở tài nguyên có hạn chế xem được bật | Kết quả phù hợp policy đã cấu hình |
| Hai danh tính khác quyền dữ liệu | Query trả về phạm vi phù hợp từng người |
| Người nhận shared view lab | Chỉ thấy nội dung đã chuẩn bị cho đường chia sẻ đó |
| Trường hợp ngoài danh sách người nhận được thử có phép | Không được cấp quyền ngoài dự kiến |
| Sau thay đổi lifecycle lab | Link hoặc danh tính có kết quả đúng mục tiêu thay đổi |

Trong test sửa, dùng thay đổi có thể khôi phục trên tài nguyên lab riêng và ghi kết quả. Không thử xóa một dashboard vận hành chỉ để chứng minh mình có quyền ghi.

Đối với view có template variables, thử các lựa chọn được thiết kế, kiểm tra widget không dùng biến và xem tên series/legend. Đối với nội dung text hoặc hình, kiểm tra trực tiếp phần đang xuất hiện thay vì chỉ nhìn query telemetry.

Nếu chính sách hoặc chức năng chưa cho phép một ca thử, ghi **chưa kiểm chứng** và nguyên nhân. Không biến việc chưa có danh tính đại diện thành kết luận rằng quyền chắc chắn đúng.

Một kết quả đủ cụ thể có dạng: “Viewer-lab mở dashboard X, xem được metric lab đã cho phép; không thực hiện được thao tác chỉnh query theo policy. Bản shared Y chưa được tạo nên chưa kiểm chứng.” Cách ghi này giữ rõ giữa thiết kế và điều đã quan sát.

## 15. Khi người dùng không mở được hoặc không thấy dữ liệu

Đi theo nguyên nhân có thể kiểm tra, từ danh tính đến nội dung:

1. **Đúng danh tính và tổ chức:** người nhận đang đăng nhập vào đâu, còn là thành viên nhóm/role nào?
2. **Đúng tài nguyên và đường truy cập:** link nội bộ, shared dashboard, embed hay file report?
3. **Quyền tính năng:** có quyền đọc/ghi phù hợp với thao tác đang làm không?
4. **Quyền tài nguyên:** cấu hình granular có đang cho phép nhóm đó không và tính năng hạn chế xem đã được bật chưa?
5. **Quyền dữ liệu:** tập telemetry có thuộc phạm vi được cấp cho danh tính đó không?
6. **Query và thời gian:** filter, variables và timeframe có dữ liệu khớp không?
7. **Vòng đời chia sẻ:** trạng thái, người nhận và thời hạn có còn phù hợp không?

Thứ tự này là một cách điều tra lab; tùy thông tin ban đầu có thể kiểm tra bước liên quan trước. Ghi lại bằng chứng tối thiểu thay vì xin quyền rộng để thử mọi thứ.

Nếu người dùng xem được dashboard nhưng không sửa được, kiểm tra mục tiêu có yêu cầu họ sửa tài nguyên đó không. Khi họ chỉ cần một con số phục vụ ca trực, quyền xem và đường điều tra đúng có thể đã đủ cho công việc.

Nếu dữ liệu bị hạn chế đúng policy, không sao chép raw log bằng tài khoản quyền rộng vào notebook chung để “giúp mọi người nhìn thấy”. Cách đó tạo một bản sao ngoài đường bảo vệ dữ liệu ban đầu. Chuẩn bị thông tin tổng hợp được phép hoặc chuyển tới người có trách nhiệm xác định phạm vi cần cấp.

Nếu shared view có widget trống, kiểm tra hỗ trợ widget và giới hạn của chế độ chia sẻ theo tài liệu hiện hành, cùng filter và dữ liệu. Một widget không hiện dữ liệu không chứng minh cả bản chia sẻ không thể để lộ thông tin khác.

## 16. Tình huống thực tế: dashboard nội bộ và bản cho đối tác

Giả sử checkout team có dashboard chứa CPU host, request rate, lỗi từ logs và latency APM. Notebook điều tra kèm raw error mẫu giả, giả thuyết và các link kỹ thuật. Một đối tác chỉ cần biết lưu lượng tổng hợp và tình trạng phục hồi của checkout lab.

**Bước đầu là ghi nhu cầu.** Checkout maintainers cần sửa cấu hình; người trực cần xem nội dung được phép; đối tác cần một phần thông tin phục vụ hợp tác. Không dùng một danh sách Viewer chung cho cả ba nhu cầu rồi xem đó là thiết kế hoàn chỉnh.

**Chuẩn bị tài nguyên theo mục đích.** Giữ dashboard điều tra cho phạm vi nội bộ phù hợp. Chuẩn bị một view đối tác riêng với count/rate tổng hợp và mô tả trạng thái được phép chia sẻ. Chỉ đưa dữ liệu cần thiết vào view đó và ghi nguồn/cửa sổ để người nhận hiểu số liệu.

**Xác định đường cấp quyền.** Với nội bộ, xét RBAC, quyền tài nguyên và telemetry. Với đối tác, chọn cơ chế chia sẻ phù hợp, danh sách người nhận, thời hạn và người sở hữu. Không suy rằng quyền dữ liệu hẹp của một viewer nội bộ sẽ bảo vệ bản shared tạo bởi một danh tính rộng hơn.

**Kiểm tra những chuỗi ngoài biểu đồ.** Tên host, nhãn customer, error string, note hoặc link có thể không cần thiết cho đối tác. Dùng dữ liệu giả và nội dung đã chuẩn bị thay cho việc dán mẫu thực vào view demo.

**Ghi bằng chứng và kết thúc.** Dùng ma trận ở mục 14 cho các ca thử thực được phép. Khi hợp tác kết thúc, quản lý từng share/report/embed liên quan và các bản sao theo quy trình đang dùng.

Kết quả mong muốn không chỉ là “link mở được”. Người nhận đúng phải thấy đủ thông tin phục vụ công việc, người chỉnh đúng phải quản lý được cấu hình và đường phân phối phải có chủ sở hữu rõ.

## 17. Bài thực hành trong lab

Bài thực hành sau không yêu cầu dùng dữ liệu production hoặc tạo lời mời tới bên ngoài. Chỉ thực hiện các thay đổi trong môi trường, tài nguyên và danh tính lab đã được cấp phép.

**Bước 1 — Lập danh mục.** Chọn một dashboard và một notebook lab chứa dữ liệu tự dựng. Ghi loại widget, text/hình, link và các nguồn telemetry liên quan. Nếu chưa có tài nguyên, có thể bắt đầu bằng bản thiết kế mà không tạo share.

**Bước 2 — Viết ma trận nhu cầu.** Chọn một nhóm sở hữu, một nhóm xem và một nhóm ngoài phạm vi. Ghi hành động cần có trên từng tài nguyên, không chỉ tên role.

**Bước 3 — Xác định chức năng được bật.** Kiểm tra tính năng hạn chế xem dashboard, granular edit và quyền notebook hiện có. Phần không có trong tổ chức phải được ghi như một giới hạn; không giả định tài liệu sản phẩm đồng nghĩa đã được bật.

**Bước 4 — Cấu hình trong phạm vi cho phép.** Nếu lab cho phép thao tác quyền, thực hiện trên đúng tài nguyên lab và giữ đường khôi phục của người sở hữu. Không thay cài đặt toàn tổ chức chỉ để hoàn thành bài tập.

**Bước 5 — Kiểm chứng từ phía người dùng.** Dùng danh tính đại diện để xem/sửa theo ma trận. Với dữ liệu, ghi phạm vi query thực thấy. Dùng thay đổi vô hại và khôi phục nếu cần.

**Bước 6 — Thiết kế chia sẻ.** Viết một kế hoạch shared view hoặc report: người nhận, nội dung, filter, thời gian, vòng đời. Nếu chưa có phạm vi cho phép gửi, dừng ở thiết kế; không bấm gửi thử hoặc tạo public URL.

**Bước 7 — Ghi điều đã làm.** Tách các ô **đã cấu hình**, **đã kiểm chứng**, **chưa thực hiện**. Ví dụ “policy edit đã thử bằng viewer-lab; hạn chế xem dashboard chưa bật; chia sẻ đối tác chỉ mới thiết kế” là một kết quả trung thực và có thể tiếp tục.

Mục tiêu bài thực hành là hiểu tác dụng và giới hạn của từng lớp quyền. Không cần mở thêm quyền hoặc phân phối dữ liệu thật để có một báo cáo trông đầy đủ.

## 18. Những cách hiểu dễ dẫn tới cấp quyền sai

| Cách hiểu | Điều cần kiểm tra lại |
|---|---|
| Đã chặn edit nghĩa là chỉ team đó được xem | Hạn chế xem có được hỗ trợ/bật và cấu hình riêng không? |
| Dashboard nằm trong team/folder nên đã riêng tư | Quyền tài nguyên thực được áp dụng ở đâu? |
| Viewer không được thay đổi nên nội dung có thể gửi cho bất kỳ ai | Người nhận có được biết dữ liệu đó không? |
| Tất cả người mở cùng dashboard sẽ thấy cùng dữ liệu | Quyền telemetry của từng danh tính có khác nhau không? |
| Shared view tuân theo role hẹp của mọi người nhận | Dữ liệu đang được cung cấp theo identity/cơ chế nào của bản shared? |
| Biến mặc định chỉ checkout bảo vệ mọi widget | Query nào không dùng biến và còn lựa chọn nào được phép? |
| Portal yêu cầu đăng nhập nên iframe nguồn cũng đã được bảo vệ tương đương | Loại embed và xác thực của nguồn hoạt động ra sao? |
| Pause là đã xóa URL và mọi cấu hình cũ | Cần tạm dừng hay cần kết thúc chia sẻ? |
| Đổi quyền gốc thu hồi cả PDF đã tải | Các bản sao hiện nằm ở đâu và ai quản lý? |
| Widget trống nghĩa là không có dữ liệu nhạy cảm | Có thiếu quyền, thiếu dữ liệu hoặc giới hạn widget không? |

Những câu hỏi này hỗ trợ người học thiết kế và diễn giải cấu hình. Chúng không ghi nhận việc đã kiểm chứng chính sách quyền thật hoặc chạy một vòng Content QA của module.

## 19. Bàn giao và rà soát quyền theo vòng đời công việc

Một tài nguyên được dùng lâu cần người sở hữu biết nó được đọc, sửa và phân phối qua những đường nào. Rà soát khi thành viên/đối tác đổi, dashboard có nội dung mới hoặc một đợt điều tra kết thúc.

Datadog mô tả Audit Trail cho các thay đổi quyền/cấu hình trong phần [Governance and auditing](https://docs.datadoghq.com/getting_started/access_for_enterprises/creating_access_policies/#governance-and-auditing). Nếu tổ chức có chức năng và quyền phù hợp, dùng bằng chứng thay đổi thực; không suy rằng mọi môi trường đều có cùng thời gian lưu hoặc độ phủ sự kiện.

Mẫu ghi nhận:

```text
Dashboard / Notebook và tham chiếu:
Người hoặc nhóm sở hữu:
Mục đích sử dụng:

Nhóm cần xem / nhóm cần sửa:
Quyền tính năng liên quan:
Cấu hình quyền tài nguyên:
Tính năng hạn chế xem có sẵn và đã bật:
Nguồn telemetry / phạm vi quyền dữ liệu:
Text, hình hoặc dữ liệu đã sao chép vào nội dung:

Đường chia sẻ nội bộ / shared dashboard / embed / report:
Danh tính tạo và quản lý bản chia sẻ:
Người nhận / domain / nơi nhận:
Filter, variables và timeframe được phép:
Thời hạn, mốc rà soát và cách kết thúc:
Graph share hoặc lịch report độc lập:
Bản xuất và nơi lưu bản sao:

Danh tính lab và ca kiểm chứng:
Kết quả quan sát:
Phần chưa thực hiện / giới hạn:
Người chịu trách nhiệm khi cần thay đổi hoặc thu hồi:
```

Một mô hình quyền rõ giúp nhóm giữ dashboard ổn định, cho phép đúng người tiếp tục điều tra và chia sẻ đủ thông tin cho công việc. Kiểm tra từng lớp từ tính năng, tài nguyên, telemetry tới đường phân phối; dùng kết quả quan sát từ danh tính phù hợp để xác nhận phạm vi thực đang được cấp.
