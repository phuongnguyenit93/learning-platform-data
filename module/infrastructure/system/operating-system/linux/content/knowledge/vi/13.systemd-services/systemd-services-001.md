# Unit types, vòng đời dịch vụ và quan hệ phụ thuộc

systemd quản lý công việc dưới dạng unit. Một dịch vụ, socket, bộ định thời hoặc điểm gắn hệ thống tệp có thể tham gia cùng một đồ thị khởi động. Muốn đọc đúng đồ thị đó, cần tách loại unit, trạng thái hiện tại, mốc hoàn tất khởi động và ý nghĩa từng quan hệ phụ thuộc.

Bài học thuộc phần **Dịch vụ systemd**, lấy Ubuntu làm môi trường minh họa. Phần lý thuyết áp dụng cho việc quan sát system manager và user manager; phần lab chỉ tạo các user unit riêng, không thay đổi dịch vụ hệ thống hoặc cấu hình khởi động của máy.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện các loại unit thông dụng theo hậu tố.
- Phân biệt trạng thái nạp, trạng thái hoạt động và trạng thái cài đặt.
- Đọc vòng đời service theo Type và RemainAfterExit.
- Phân biệt quan hệ kéo theo với quan hệ thứ tự.
- Giải thích giới hạn của After, Requires và các target liên quan mạng.
- Quan sát một giao dịch khởi động bằng systemctl và journal.
- Dựng, kiểm tra và dọn một nhóm user unit có phụ thuộc thành công/thất bại.

## 1. Unit là đối tượng quản lý, không chỉ là tiến trình

### 1.1. Các loại unit thông dụng

| Hậu tố | Vai trò chính | Ví dụ khái niệm |
|---|---|---|
| .service | Quản lý một công việc hoặc dịch vụ có tiến trình | Chương trình web, công việc chuẩn bị |
| .socket | Quản lý socket và có thể kích hoạt dịch vụ khi có hoạt động | Socket nhận kết nối |
| .target | Gom unit và tạo mốc đồng bộ theo đồ thị | Một nhóm chức năng |
| .timer | Lập thời điểm kích hoạt công việc | Tác vụ định kỳ |
| .path | Theo dõi điều kiện/hoạt động của đường dẫn để kích hoạt | Công việc khi dữ liệu xuất hiện |
| .mount | Quản lý một mount point | Gắn hệ thống tệp |
| .automount | Kích hoạt mount theo nhu cầu truy cập | Mount khi dùng đến |
| .device | Đại diện thiết bị mà hệ thống nhận diện | Thiết bị do môi trường quản lý |
| .swap | Quản lý vùng hoặc tệp swap | Kích hoạt swap |
| .slice | Tổ chức cây unit để quản lý tài nguyên | Nhánh chứa nhiều dịch vụ |
| .scope | Quản lý nhóm tiến trình được khởi tạo từ bên ngoài manager | Nhóm tiến trình của một phiên hoặc ứng dụng |

Không phải mọi unit đều có một MainPID. Một target có thể active mà không sở hữu một chương trình chạy liên tục.

Các loại và cấu trúc chung được mô tả trong [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html). Khả năng sử dụng từng loại còn phụ thuộc system/user manager và môi trường.

### 1.2. Phân biệt unit file với unit đang được manager giữ

Unit file là định nghĩa cấu hình. Unit trong bộ nhớ manager là đối tượng có trạng thái được nạp và xử lý theo vòng đời.

Vì vậy:

- Có tệp định nghĩa không có nghĩa unit đang active.
- Unit xuất hiện trong manager không bắt buộc phải đến từ một tệp cấu hình do bạn tự viết.
- Một unit có thể được tạo tạm thời hoặc được sinh từ nguồn cấu hình khác.
- Một template chưa có instance không được đọc giống một dịch vụ đang chạy.

Khi quan sát, cần biết bạn đang hỏi về định nghĩa hay trạng thái runtime.

### 1.3. Tên đầy đủ giúp tránh nhầm loại

Trong hướng dẫn và báo cáo, nên dùng hậu tố đầy đủ, chẳng hạn report.service hoặc report.timer. Chúng là hai unit khác nhau dù cùng phần tên.

Một template có dạng worker@.service; worker@alpha.service là một instance sử dụng mẫu đó. Dấu @ không có nghĩa một tiến trình bắt buộc đã được tạo.

Tên .mount và một số loại khác có quy tắc gắn với đối tượng quản lý. Không đổi tên tự do như một tệp văn bản thông thường rồi kỳ vọng manager hiểu đúng mount point.

## 2. System manager và user manager

### 2.1. Cùng công cụ, khác phạm vi

| Cách gọi | Đối tượng quản lý |
|---|---|
| systemctl ... | System manager |
| systemctl --user ... | User manager của người dùng hiện tại |

User unit không tự trở thành system unit vì có cùng tên. Khi một tên không được tìm thấy, kiểm tra manager trước khi tạo hoặc sửa cấu hình.

Các vị trí quản trị thường gặp:

| Phạm vi | Vị trí thường dùng cho cấu hình do người quản trị/người dùng thêm |
|---|---|
| Hệ thống | /etc/systemd/system |
| Người dùng, cấu hình mặc định | ~/.config/systemd/user |

Đường dẫn thực tế còn phụ thuộc môi trường và cấu hình XDG. Có thể xem các đường tìm kiếm mà công cụ hỗ trợ bằng systemd-analyze unit-paths ở đúng phạm vi.

Không sửa trực tiếp unit do gói cung cấp chỉ để thử khái niệm. Lab sẽ dùng tên mới và các tệp riêng.

### 2.2. Nạp lại định nghĩa khác với khởi động lại công việc

daemon-reload yêu cầu manager nạp lại định nghĩa và đồ thị liên quan. Nó không tự có nghĩa mọi dịch vụ đã được restart hoặc chương trình đã đọc lại cấu hình ứng dụng.

reload của một service là yêu cầu tải lại cấu hình theo cơ chế service đó hỗ trợ. restart là một vòng dừng/khởi động. Ba thao tác trả lời ba nhu cầu khác nhau.

Trong lab, daemon-reload dùng sau khi thêm hoặc bỏ các tệp định nghĩa. Việc chạy công việc được yêu cầu riêng bằng start.

## 3. Đọc đúng các lớp trạng thái

### 3.1. Bốn trường thường gặp

~~~bash
systemctl show "example.service" \
  -p LoadState -p ActiveState -p SubState -p UnitFileState
~~~

example.service chỉ là tên minh họa. Với user unit, thêm --user và dùng tên thực tế trong manager đó.

| Trường | Câu hỏi được trả lời |
|---|---|
| LoadState | Manager có nạp được định nghĩa không? |
| ActiveState | Unit đang ở trạng thái hoạt động mức cao nào? |
| SubState | Trạng thái chi tiết theo loại unit là gì? |
| UnitFileState | Unit được cài đặt/enable/mask theo trạng thái nào? |

Những trường này không thay thế nhau. Unit loaded nhưng inactive là bình thường; unit enabled nhưng failed cũng có thể xảy ra.

### 3.2. Các ví dụ về hoạt động

| Trạng thái | Cách diễn giải phù hợp |
|---|---|
| active (running) của service | Công việc được manager xem đang hoạt động với tiến trình theo mô hình đó |
| active (exited) của oneshot có RemainAfterExit | Công việc khởi tạo đã kết thúc, trạng thái active được giữ |
| inactive (dead) | Unit hiện không hoạt động theo vòng đời của nó |
| activating | Manager đang thực hiện quá trình khởi động |
| deactivating | Manager đang thực hiện quá trình dừng |
| failed | Unit đã đi vào trạng thái lỗi theo cơ chế quản lý |

active không tự chứng minh ứng dụng trả lời mọi yêu cầu nghiệp vụ. Cần phép kiểm tra chức năng phù hợp nếu câu hỏi là sức khỏe ứng dụng.

### 3.3. Enabled, disabled, static và masked

| Giá trị thường gặp | Ý nghĩa trọng tâm |
|---|---|
| enabled | Có các liên kết cài đặt theo cơ chế enable |
| disabled | Chưa được enable theo cơ chế tương ứng; vẫn có thể được start hoặc kéo vào bằng phụ thuộc |
| static | Không có phần cài đặt thích hợp để enable theo cách thông thường; vẫn có thể được dùng |
| masked | Kích hoạt bị chặn theo cơ chế mask; không đồng nghĩa một tiến trình đang chạy đã tự bị dừng |

enable không tự start nếu không yêu cầu thêm --now. disable không tự stop nếu không yêu cầu thao tác dừng tương ứng.

Các trạng thái và lệnh được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Không dùng enabled như một từ đồng nghĩa với running. Cũng không kết luận static là “tệp không hợp lệ”.

### 3.4. Hai lệnh liệt kê không cùng tập dữ liệu

~~~bash
systemctl list-units --type=service --all --no-pager
systemctl list-unit-files --type=service --no-pager
~~~

list-units tập trung vào các unit manager đang giữ; list-unit-files tập trung vào các định nghĩa và trạng thái cài đặt có thể liệt kê. Các bộ lọc mặc định cũng khác nhau.

Một tên không có trong một danh sách không phải luôn là bằng chứng nó không thể được nạp.

## 4. Vòng đời service phụ thuộc Type

### 4.1. Mô hình vòng đời giản lược

~~~text
inactive
   ↓ yêu cầu start
activating
   ↓ hoàn tất khởi động theo Type và các lệnh liên quan
active
   ↓ yêu cầu stop hoặc sự kiện vòng đời
deactivating
   ↓ hoàn tất dừng
inactive
~~~

Lỗi có thể xảy ra ở các bước và dẫn tới failed hoặc một nhánh restart theo cấu hình. Không phải mọi service đều đi qua active trong thời gian dài.

Các lệnh chuẩn bị/sau khởi động và dừng cũng là một phần của vòng đời. Không chỉ nhìn ExecStart rồi bỏ qua những bước còn lại.

### 4.2. Mốc khởi động hoàn tất khác nhau theo Type

| Type | Mốc mà manager dùng để xét khởi động theo mô hình đó |
|---|---|
| simple | Rất sớm sau khi tạo tiến trình; chưa đợi xác nhận exec thành công theo cách của exec |
| exec | Đã thực hiện exec chương trình thành công; chưa tự xác nhận ứng dụng sẵn sàng phục vụ |
| oneshot | Lệnh công việc hoàn tất theo quá trình khởi động |
| notify | Chờ thông báo sẵn sàng phù hợp từ ứng dụng |
| forking | Theo mô hình chương trình cha tách tiến trình nền và kết thúc |
| dbus | Gắn với việc có tên D-Bus được cấu hình |
| idle | Trì hoãn việc thực thi theo cơ chế phân phối job; không phải một chính sách ưu tiên CPU chung |

Đọc quy tắc chi tiết của phiên bản đang dùng trong [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

Không đổi Type=notify cho một chương trình không gửi thông báo rồi kỳ vọng systemd tự biết lúc sẵn sàng. Type=exec cũng không có nghĩa cổng mạng đã nghe hoặc dữ liệu đã nạp xong.

### 4.3. oneshot và RemainAfterExit

Một oneshot thành công nhưng không giữ trạng thái có thể trở về inactive ngay sau công việc. Điều đó không tự có nghĩa thất bại.

Với RemainAfterExit=yes, manager giữ active (exited) sau khi lệnh đã hoàn tất. Nó hữu ích khi một công việc biểu diễn trạng thái đã thiết lập, nhưng cần hiểu đây là trạng thái quản lý, không phải một tiến trình nền còn chạy.

Nếu oneshot đang active (exited), yêu cầu start lại không mặc định chạy lại toàn bộ ExecStart. Khi cần chạy lại, phải chọn vòng đời phù hợp như stop/start hoặc restart trong phạm vi đã xác định.

### 4.4. Không dùng nohup hoặc dấu & để thay mô hình service

ExecStart không tự là một dòng lệnh shell tùy ý. Các toán tử như |, > hoặc & không được hiểu như Bash chỉ vì chúng xuất hiện trong tệp unit.

Nếu thực sự cần cú pháp shell, phải gọi shell hoặc script phù hợp. Với chương trình được systemd quản lý, nên để manager theo dõi vòng đời đúng mô hình của chương trình, thay vì tự thêm nohup và chạy tách nền theo thói quen terminal.

### 4.5. Restart và reset-failed khác nhau

Restart= điều khiển một số hành vi tự chạy lại khi có sự kiện kết thúc. Nó không tự đảm bảo ứng dụng có dữ liệu đúng hoặc luôn khỏe.

Một yêu cầu stop có chủ đích qua manager không phải luôn bị Restart= biến thành chạy lại ngay.

reset-failed xóa trạng thái lỗi/bộ đếm liên quan theo chức năng của công cụ; nó không sửa chương trình đang trả mã lỗi và không tự thay thế start. Lab có một unit cố ý trả mã 7 để quan sát điều này.

## 5. Hai trục phụ thuộc: kéo theo và thứ tự

### 5.1. Kéo unit nào vào giao dịch?

| Quan hệ trong A | Ý nghĩa trọng tâm |
|---|---|
| Wants=B | Khi A được kích hoạt, yêu cầu kích hoạt B; thất bại của B không tự trở thành yêu cầu cứng chặn A |
| Requires=B | Quan hệ yêu cầu mạnh hơn; kết hợp After=B sẽ chặn A khi B thất bại khởi động theo cơ chế đó |
| Requisite=B | Yêu cầu B đã được khởi động phù hợp, không tự kéo B lên như Requires |
| BindsTo=B | Ràng buộc vòng đời mạnh hơn Requires; thường cần xét cùng After |
| PartOf=B | Lan truyền thao tác dừng/khởi động lại từ B tới A theo quan hệ một chiều |
| Conflicts=B | Không cho hai unit cùng hoạt động theo quan hệ xung đột; vẫn cần xét thứ tự |

Các quan hệ chi tiết được mô tả trong [systemd.unit, dependencies](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

Đừng dùng một quan hệ mạnh chỉ để “cho chắc”. Chọn theo việc B có thực sự bắt buộc, cần đi cùng vòng đời hay chỉ là chức năng hỗ trợ.

### 5.2. Unit nào được xử lý trước?

After=B trong A quy định A bắt đầu sau khi công việc khởi động của B hoàn tất, khi cả hai được đưa vào quá trình liên quan. Before là chiều ngược lại.

Bản thân After không kéo B lên. Nếu chỉ có:

~~~ini
[Unit]
After=database.service
~~~

thì chưa có yêu cầu khởi động database.service cùng A.

Ngược lại, chỉ có Requires mà thiếu quan hệ thứ tự chưa đủ để nói A phải đợi B xong. Hai job có thể được bắt đầu song song nếu không có ordering khác.

### 5.3. Mẫu kết hợp thường gặp

Nếu A thực sự cần B và cần đợi mốc khởi động của B:

~~~ini
[Unit]
Requires=prepare.service
After=prepare.service
~~~

Có hai cạnh với hai ý nghĩa:

~~~text
Khai báo yêu cầu:
A ──Requires──> prepare

Thứ tự khởi động trong giao dịch:
prepare hoàn tất bước khởi động ──> A bắt đầu
~~~

Nếu B là chức năng hỗ trợ và A vẫn có ý nghĩa khi B thất bại, có thể là:

~~~ini
[Unit]
Wants=optional-helper.service
After=optional-helper.service
~~~

Mẫu này đợi lần thử khởi động helper hoàn tất nhưng không biến thành công của helper thành một yêu cầu cứng như mẫu Requires cùng After.

### 5.4. Thứ tự dừng và kích hoạt không đối xứng hoàn toàn

Nếu A After=B và cả hai cùng được dừng, thứ tự dừng được đảo lại: A dừng trước B.

Tuy nhiên, After không tự tạo yêu cầu dừng một unit khác. Nó chỉ quy định thứ tự của các job có mặt.

Tương tự, dừng A không mặc định dừng mọi B mà A Requires. Khi B bị dừng rõ ràng qua manager, Requires có quy tắc lan truyền tới A; chiều ngược lại không tự có cùng nghĩa.

Với PartOf, B dừng/restart có thể lan sang A, nhưng khai báo PartOf trong A không tự tạo quy tắc “start B thì start A”. Nếu cần kéo A lên, phải thiết kế quan hệ kích hoạt riêng.

### 5.5. Requires không phải giám sát sức khỏe liên tục

Requires không bảo đảm B luôn active trong mọi tình huống trong suốt thời gian A hoạt động.

Ví dụ, một oneshot có thể hoàn tất rồi tự về inactive; một điều kiện của B không thỏa có thể làm B bị bỏ qua mà không phải lỗi khởi động theo nghĩa chặn mọi Requires.

Nếu cần ràng buộc chặt với việc B còn active, xem BindsTo kết hợp After và ngữ cảnh cụ thể. Ngay cả ràng buộc trạng thái đó cũng không đo được sức khỏe nghiệp vụ của một chương trình vẫn báo active.

Không dùng một unit active nhưng ngừng phục vụ như bằng chứng rằng đồ thị phụ thuộc đã phát hiện được mọi lỗi.

### 5.6. Đồ thị thực tế còn có phụ thuộc tự động

systemd bổ sung một số quan hệ theo loại unit, cấu hình và default dependencies. Vì vậy, danh sách After thực tế có thể dài hơn những dòng bạn tự viết.

Target có quy tắc mặc định bổ sung ordering cho một số Wants/Requires của nó. Điều này không biến mọi Wants trong mọi service thành After tự động. Xem [systemd.target](https://www.freedesktop.org/software/systemd/man/latest/systemd.target.html).

Khi hai unit dường như được xếp thứ tự dù bạn không viết After, hãy đọc cấu hình hiệu lực và các quan hệ mà manager báo, thay vì suy ra một quy tắc chung sai.

## 6. Thứ tự không tự giải quyết readiness

### 6.1. After chờ đúng mốc mà Type cung cấp

Giả sử api.service After=database.service và Requires=database.service. Nếu database dùng Type=exec, việc exec thành công chưa tự chứng minh cơ sở dữ liệu đã nghe kết nối hoặc nạp dữ liệu xong.

Do đó, A có thể cần:

- Cơ chế readiness mà B thực sự hỗ trợ.
- Một bước chuẩn bị hoặc kiểm chứng phù hợp.
- Cách ứng dụng xử lý phụ thuộc chưa sẵn sàng và phục hồi hợp lý.

Thêm một sleep cố định không tự tạo một hợp đồng readiness đáng tin cậy. Hãy hiểu mốc mà manager đang chờ.

### 6.2. Target mạng có phạm vi riêng

network.target không tự bảo đảm đã có địa chỉ, tuyến, DNS hoặc truy cập tới một máy chủ cụ thể.

network-online.target có thể được dùng như mốc đồng bộ ban đầu với cơ chế wait-online phù hợp của môi trường. Nó không phải bộ giám sát liên tục đường mạng hoặc bằng chứng dịch vụ ở xa đang hoạt động. Xem [systemd.special](https://www.freedesktop.org/software/systemd/man/latest/systemd.special.html).

Không thêm network-online.target vào mọi service theo thói quen. Trước hết xác định yêu cầu thực sự và thành phần nào cung cấp mốc đó.

### 6.3. WantedBy thuộc cơ chế cài đặt

Ví dụ:

~~~ini
[Install]
WantedBy=multi-user.target
~~~

Dòng này được enable sử dụng để tạo quan hệ cài đặt tương ứng. Chỉ viết nó trong tệp không tự khởi động service hoặc tự làm service đang chạy.

Với user unit, một WantedBy như default.target liên quan vòng đời user manager. Nó không tự có nghĩa tác vụ chạy từ lúc host boot trong mọi chính sách đăng nhập.

Lab không enable unit và không đổi linger. Các công việc được start có chủ đích qua user manager.

## 7. Quan sát đồ thị và vòng đời

### 7.1. Xem định nghĩa và thuộc tính

Với tên unit đã xác nhận trong đúng manager:

~~~bash
systemctl --user cat "$app_unit"

systemctl --user show "$app_unit" \
  -p LoadState -p ActiveState -p SubState -p UnitFileState \
  -p Type -p RemainAfterExit -p MainPID \
  -p Requires -p Wants -p After -p Before \
  -p Result -p ExecMainStatus -p ExecMainStartTimestamp
~~~

app_unit sẽ được đặt thành tên thật trong lab. Với system unit, dùng đúng phạm vi thay vì giữ --user theo quán tính.

Một Result hoặc ExecMainStatus phải được đọc cùng việc chương trình đã thực sự được chạy hay chưa. Job bị chặn bởi phụ thuộc không nhất thiết tạo cùng trạng thái với một ExecStart đã chạy rồi thoát lỗi.

### 7.2. Đọc danh sách phụ thuộc theo loại câu hỏi

~~~bash
systemctl --user list-dependencies --all "$app_unit"
systemctl --user list-dependencies --after "$app_unit"
systemctl --user list-jobs
~~~

Danh sách phụ thuộc và danh sách ordering không phải cùng một phép xem. list-jobs chỉ phản ánh các job còn đang được xử lý tại lúc đọc; sau khi giao dịch hoàn tất nó có thể rỗng.

Các công cụ chỉ hiển thị trong phạm vi và dữ liệu chúng có. Không coi một sơ đồ nhìn được là mọi quan hệ có thể xuất hiện động trong toàn hệ thống.

### 7.3. Kiểm tra định nghĩa không thay thế chạy thử

systemd-analyze verify giúp phát hiện nhiều lỗi định nghĩa hoặc đồ thị. Nó không chứng minh ứng dụng có dữ liệu đúng, có đủ quyền lúc chạy hoặc phụ thuộc từ xa luôn hoạt động.

Tài liệu công cụ là [systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

Khi cần phân tích lỗi, kết hợp thông báo giao dịch, trạng thái unit, thời điểm ExecStart và journal. Không chỉ nhìn một ô active.

## 8. Lab: năm user unit có đồ thị rõ ràng

### 8.1. Mục tiêu và điều kiện

Lab tạo:

| Unit trong lab | Hành vi |
|---|---|
| prep | oneshot chuẩn bị tệp dấu, giữ active sau hoàn tất |
| app | Requires và After prep; kiểm tra tệp dấu |
| optional | oneshot cố ý trả mã 7 |
| soft | Wants và After optional; vẫn có thể hoàn tất |
| hard | Requires và After optional; bị chặn khi optional thất bại |

Không dùng tên của dịch vụ thật. Các unit không có phần [Install], nên không cần enable và không tạo móc khởi động mặc định.

Cần Bash, user manager hoạt động, quyền ghi vào đường dẫn user unit của chính mình và các công cụ systemctl, systemd-analyze, journalctl, mktemp. Không dùng sudo trong lab.

~~~bash
systemctl --user show --property=Version
systemd-analyze --user unit-paths
command -v systemctl systemd-analyze journalctl mktemp
~~~

Nếu không có user manager hoặc môi trường không cho tạo user unit, thực hiện phần đọc và tình huống. Không chuyển sang sửa system unit để thay thế.

### 8.2. Tạo phạm vi và tên mới

~~~bash
if lab_dir=$(mktemp -d /tmp/systemd-unit-lab.XXXXXX); then
    printf 'Thu muc lab: %s\n' "$lab_dir"
else
    printf 'Khong tao duoc thu muc; dung tai day.\n' >&2
fi
~~~

Chỉ tiếp tục khi thành công. Đặt các tên từ thư mục riêng:

~~~bash
unit_prefix=$(basename -- "$lab_dir")
prep_unit="$unit_prefix-prep.service"
app_unit="$unit_prefix-app.service"
optional_unit="$unit_prefix-optional.service"
soft_unit="$unit_prefix-soft.service"
hard_unit="$unit_prefix-hard.service"

unit_dir="$HOME/.config/systemd/user"
marker_path="$lab_dir/ready.flag"
~~~

Lab giả định đường dẫn cấu hình user mặc định ở trên nằm trong danh sách tìm kiếm đã xem. Nếu môi trường XDG dùng vị trí khác, xác nhận đúng vị trí trước khi viết; không tạo tệp vào một nơi manager không đọc.

Kiểm tra không trùng tệp hoặc liên kết có sẵn:

~~~bash
unit_conflict=0
for unit_name in "$prep_unit" "$app_unit" "$optional_unit" "$soft_unit" "$hard_unit"; do
    if [ -e "$unit_dir/$unit_name" ] || [ -L "$unit_dir/$unit_name" ]; then
        printf 'Da ton tai, khong ghi de: %s\n' "$unit_dir/$unit_name"
        unit_conflict=1
    fi
done
printf 'unit_conflict=%s\n' "$unit_conflict"
~~~

Chỉ tiếp tục nếu unit_conflict bằng 0. Nếu trùng, giữ nguyên các tệp đó và chọn phạm vi mới; không xóa hoặc ghi đè để chạy lab.

### 8.3. Tạo một script hành động dùng dữ liệu giả

~~~bash
cat > "$lab_dir/unit-action.sh" <<'EOF'
#!/usr/bin/env bash
action=$1
marker=$2

case "$action" in
    prepare)
        sleep 2 || exit 1
        printf '%s\n' 'ready' > "$marker" || exit 1
        printf '%s\n' 'PREP_DONE'
        ;;
    app)
        if [ ! -f "$marker" ]; then
            printf '%s\n' 'MISSING_MARKER' >&2
            exit 3
        fi
        printf '%s\n' 'APP_DONE'
        ;;
    optional)
        printf '%s\n' 'OPTIONAL_FAILED_AS_DESIGNED' >&2
        exit 7
        ;;
    soft)
        printf '%s\n' 'SOFT_DONE'
        ;;
    hard)
        printf '%s\n' 'HARD_STARTED'
        ;;
    stop)
        printf '%s\n' 'APP_STOPPED'
        ;;
    *)
        printf '%s\n' 'UNKNOWN_ACTION' >&2
        exit 2
        ;;
esac
EOF
~~~

Script được gọi bằng /bin/bash, không cần cấp x. Nó chỉ ghi tệp dấu trong thư mục lab và thông điệp quan sát, không sửa dữ liệu hệ thống.

### 8.4. Tạo các định nghĩa

Sau khi đã xác nhận không trùng và đúng đường dẫn:

~~~bash
mkdir -p -- "$unit_dir"

cat > "$unit_dir/$prep_unit" <<EOF
[Unit]
Description=Unit lab preparation

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash "$lab_dir/unit-action.sh" prepare "$marker_path"
EOF

cat > "$unit_dir/$app_unit" <<EOF
[Unit]
Description=Unit lab application
Requires=$prep_unit
After=$prep_unit

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash "$lab_dir/unit-action.sh" app "$marker_path"
ExecStop=/bin/bash "$lab_dir/unit-action.sh" stop "$marker_path"
EOF

cat > "$unit_dir/$optional_unit" <<EOF
[Unit]
Description=Unit lab optional failure

[Service]
Type=oneshot
ExecStart=/bin/bash "$lab_dir/unit-action.sh" optional "$marker_path"
EOF

cat > "$unit_dir/$soft_unit" <<EOF
[Unit]
Description=Unit lab soft dependency
Wants=$optional_unit
After=$optional_unit

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash "$lab_dir/unit-action.sh" soft "$marker_path"
EOF

cat > "$unit_dir/$hard_unit" <<EOF
[Unit]
Description=Unit lab hard dependency
Requires=$optional_unit
After=$optional_unit

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/bash "$lab_dir/unit-action.sh" hard "$marker_path"
EOF
~~~

Ở các khối tạo unit, shell điền các biến đường dẫn và tên thật. Nội dung script ở bước trước dùng heredoc có nháy để giữ các biến cho lúc script thực thi.

Đây là hai lớp phân tích khác nhau. Sau khi viết, xem lại bằng cat hoặc systemctl cat khi manager đã nạp để bảo đảm đường dẫn đúng.

### 8.5. Kiểm tra và nạp định nghĩa

~~~bash
systemd-analyze --user verify \
  "$unit_dir/$prep_unit" "$unit_dir/$app_unit" \
  "$unit_dir/$optional_unit" "$unit_dir/$soft_unit" "$unit_dir/$hard_unit"
~~~

Đọc lỗi và xử lý đúng tệp lab trước khi chạy. Không coi mọi cảnh báo của môi trường là cùng một lỗi.

Sau khi định nghĩa phù hợp:

~~~bash
systemctl --user daemon-reload
systemctl --user cat "$app_unit"
systemctl --user show "$app_unit" -p LoadState -p UnitFileState -p Requires -p After
~~~

Dự kiến unit nạp được và UnitFileState là static vì không có phần cài đặt để enable. Điều đó không ngăn thao tác start hoặc việc được kéo vào bằng phụ thuộc.

## 9. Lab: quan sát giao dịch và vòng đời

### 9.1. Khởi động app kéo theo prep

~~~bash
systemctl --user start "$app_unit"

systemctl --user show "$prep_unit" "$app_unit" \
  -p Id -p ActiveState -p SubState -p MainPID \
  -p Result -p ExecMainStatus
~~~

Dự kiến:

| Unit | Trạng thái sau công việc |
|---|---|
| prep | active (exited), kết thúc công việc thành công |
| app | active (exited), kiểm tra được tệp dấu và hoàn tất |

MainPID có thể bằng 0 vì không có tiến trình chính tiếp tục chạy. RemainAfterExit giữ trạng thái active, không giữ một tiến trình giả.

Đọc log:

~~~bash
journalctl --user -u "$prep_unit" -u "$app_unit" \
  --since '-5min' -o short-iso --no-pager
~~~

Tìm PREP_DONE và APP_DONE cùng các thông báo vòng đời. Giải thích kết quả bằng cả đồ thị và Type=oneshot, không chỉ bằng thứ tự vài dòng log.

Tệp ready.flag là dữ liệu giả của bài, không phải cơ chế readiness chung cho mọi dịch vụ.

### 9.2. Xem yêu cầu và thứ tự riêng

~~~bash
systemctl --user show "$app_unit" -p Requires -p After
systemctl --user list-dependencies --all "$app_unit"
systemctl --user list-dependencies --after "$app_unit"
~~~

Trong các quan hệ manager bổ sung, xác định riêng tên prep thuộc lab. Đừng yêu cầu toàn bộ danh sách chỉ có một unit; default dependencies có thể tạo thêm các cạnh hợp lệ.

Nếu start app lần nữa khi nó còn active (exited), đừng kỳ vọng script tự chạy lại chỉ vì bạn gõ start. Ghi trạng thái này để phân biệt start với restart.

### 9.3. Dừng rõ ràng unit được yêu cầu

Trong khi app và prep đang active (exited):

~~~bash
systemctl --user stop "$prep_unit"

systemctl --user show "$prep_unit" "$app_unit" \
  -p Id -p ActiveState -p SubState
~~~

Dự kiến app cũng được dừng do quan hệ Requires đối với prep. Nếu cả hai cùng được dừng, ordering After đặt app dừng trước prep theo cơ chế thứ tự ngược.

Có thể xem APP_STOPPED:

~~~bash
journalctl --user -u "$app_unit" --since '-5min' \
  -o short-iso --no-pager
~~~

Tệp dấu có thể vẫn còn vì script không xóa nó khi dừng. Sự tồn tại của tệp không có nghĩa unit vẫn active. Đây là khác biệt giữa dữ liệu công việc và trạng thái manager.

Không suy ngược rằng dừng app sẽ mặc định dừng prep. Quan hệ không đối xứng theo cách đó.

### 9.4. Wants cùng After: helper thất bại nhưng công việc mềm vẫn chạy

~~~bash
if systemctl --user start "$soft_unit"; then
    soft_start_rc=0
else
    soft_start_rc=$?
fi

printf 'Ma cua yeu cau start soft: %s\n' "$soft_start_rc"

systemctl --user show "$optional_unit" "$soft_unit" \
  -p Id -p ActiveState -p SubState -p Result -p ExecMainStatus
~~~

Dự kiến optional đã chạy rồi thất bại với mã chương trình 7. soft vẫn có thể hoàn tất thành công và giữ active (exited).

~~~bash
journalctl --user -u "$optional_unit" -u "$soft_unit" \
  --since '-5min' -o short-iso --no-pager
~~~

Tìm OPTIONAL_FAILED_AS_DESIGNED và SOFT_DONE. After khiến soft đợi lần thử khởi động optional hoàn tất; Wants không biến thành công của optional thành điều kiện cứng.

Mã trả về của yêu cầu start soft không phải bản tổng hợp “mọi unit hỗ trợ đều khỏe”. Nó phản ánh job được yêu cầu theo ngữ cảnh lệnh.

### 9.5. Requires cùng After: công việc cứng bị chặn

Sau khi đã ghi lại lỗi optional của phần trước, reset trạng thái lỗi của chính unit thử để lần so sánh tiếp không bị nhầm với giới hạn số lần khởi động:

~~~bash
systemctl --user reset-failed "$optional_unit"
~~~

Lệnh đó không sửa script: lần gọi optional tiếp theo vẫn cố ý trả 7.

~~~bash
if systemctl --user start "$hard_unit"; then
    hard_start_rc=0
else
    hard_start_rc=$?
fi

printf 'Ma cua yeu cau start hard: %s\n' "$hard_start_rc"

systemctl --user show "$optional_unit" "$hard_unit" \
  -p Id -p ActiveState -p SubState -p Result \
  -p ExecMainStatus -p ExecMainStartTimestamp
~~~

Dự kiến yêu cầu start hard thất bại do phụ thuộc bắt buộc không khởi động thành công. HARD_STARTED không được thực hiện theo đồ thị đã đặt.

Một điểm cần quan sát: hard có thể vẫn inactive vì ExecStart chưa chạy. Không bắt nó phải có cùng trạng thái failed hoặc cùng mã 7 như optional.

ExecMainStatus bằng 0 hoặc chưa có dữ liệu ở một unit chưa được chạy không chứng minh công việc hard đã hoàn tất thành công. Đọc thông báo job, timestamp thực thi và trạng thái liên quan.

~~~bash
journalctl --user -u "$optional_unit" -u "$hard_unit" \
  --since '-5min' -o short-iso --no-pager
~~~

Nếu user journal không đọc được hoặc dữ liệu không được giữ, ghi giới hạn và dùng những bằng chứng giao dịch/trạng thái có sẵn. Không lấy riêng việc thiếu một dòng log làm toàn bộ bằng chứng “chưa từng chạy”.

### 9.6. Ghi kết quả

| Phép thử | Kết quả cần đối chiếu |
|---|---|
| start app | prep được kéo vào, app chạy sau mốc oneshot của prep |
| Hai oneshot có RemainAfterExit | active (exited) không đòi một MainPID đang sống |
| stop prep | app bị dừng theo quan hệ Requires của lab |
| start soft | optional lỗi, soft vẫn hoàn tất |
| start hard | job hard bị chặn bởi optional lỗi, không đồng nhất mã CLI với mã chương trình |
| UnitFileState | static vẫn dùng được qua start/phụ thuộc |
| daemon-reload | Nạp định nghĩa, không tự thay thế thao tác chạy công việc |

Nếu kết quả khác, ghi đúng thông báo và kiểm tra tệp, đường dẫn, manager, các quan hệ hiệu lực hoặc giới hạn khởi động. Không sửa dịch vụ bên ngoài lab để làm kết quả khớp.

### 9.7. Dọn đúng phạm vi

Ghi lại dữ kiện trước, rồi dừng các unit thử:

~~~bash
systemctl --user stop "$app_unit" "$prep_unit" \
  "$soft_unit" "$hard_unit" "$optional_unit"

systemctl --user reset-failed "$optional_unit" "$hard_unit"
~~~

Kiểm tra các biến và những tệp đã tạo. Chỉ xóa đúng các định nghĩa mang tên riêng của lab:

~~~bash
printf 'Unit dir: %s\nLab dir: %s\n' "$unit_dir" "$lab_dir"

rm -- "$unit_dir/$prep_unit" "$unit_dir/$app_unit" \
  "$unit_dir/$optional_unit" "$unit_dir/$soft_unit" "$unit_dir/$hard_unit"

systemctl --user daemon-reload
~~~

Lab không enable unit nên không cần xóa liên kết cài đặt hoặc disable các unit khác.

Sau khi tất cả công việc đã dừng:

~~~bash
if [ -f "$marker_path" ]; then
    rm -- "$marker_path"
fi
rm -- "$lab_dir/unit-action.sh"
rmdir -- "$lab_dir"
~~~

Không xóa thư mục user unit vì nó có thể chứa công việc khác. Không xóa đệ quy thư mục lab nếu có dữ liệu ngoài dự kiến; xem lại từng đối tượng trước.

## 10. Bài tập tình huống

Các ca độc lập, dùng định nghĩa giả định. Không chạy các tên minh họa lên dịch vụ thật.

### Ca A — After có kéo unit lên không?

alpha.service chỉ có:

~~~ini
[Unit]
After=beta.service
~~~

beta đang inactive và không được kéo vào bởi quan hệ nào khác trong tình huống. Người dùng start alpha.

1. Có đủ để nói beta sẽ được khởi động cùng alpha không?
2. Nếu alpha thật sự cần beta và muốn đợi mốc khởi động của beta, cần phân biệt hai loại khai báo nào?
3. Nếu cả hai đã được đưa vào giao dịch, After trả lời câu hỏi gì?

### Ca B — Cứng, mềm và ordering

Các service đều Type=oneshot trong giả định. helper.service được yêu cầu khởi động và thất bại thực sự với exit code 7, không phải bị bỏ qua bởi Condition.

| Service | Khai báo liên quan |
|---|---|
| soft.service | Wants=helper.service và After=helper.service |
| hard.service | Requires=helper.service và After=helper.service |
| parallel.service | Requires=helper.service nhưng không có ordering liên quan khác |

1. soft có thể tiếp tục bước khởi động không?
2. hard có bị chặn trước ExecStart theo dữ kiện không?
3. Có thể khẳng định parallel luôn đợi helper hoàn tất trước khi bắt đầu không?
4. Mã lỗi 7 của helper có bắt buộc là mã trả về của mọi lệnh systemctl start liên quan không?

### Ca C — Active, enabled và oneshot

Có các quan sát:

| Unit | Type/cài đặt | Trạng thái hiện tại |
|---|---|---|
| prepare.service | oneshot, RemainAfterExit=yes, static | active (exited), MainPID=0 |
| batch.service | oneshot, không giữ active, mã kết thúc 0 | inactive (dead) |
| web.service | enabled | failed |
| cache.service | disabled | active (running) |

1. prepare có bắt buộc đang giữ một tiến trình chạy không?
2. batch inactive có tự chứng minh thất bại không?
3. web enabled có phủ định trạng thái failed không?
4. cache disabled có làm trạng thái active trở thành mâu thuẫn không?
5. Nếu start prepare khi nó vẫn active (exited), có mặc định chạy lại ExecStart không?

### Ca D — Thứ tự khác readiness

api.service có Requires=database.service và After=database.service. database là Type=exec. Chương trình database cần thêm vài giây sau exec mới nghe kết nối.

1. Sau khi ordering được đáp ứng, có bảo đảm api kết nối ngay thành công không?
2. Cần xem lại phần nào của hợp đồng khởi động?
3. Chỉ thêm network.target có chứng minh database ở xa luôn truy cập được không?

### Ca E — Lan truyền vòng đời

Trong a.service có:

~~~ini
[Unit]
PartOf=group.target
After=group.target
~~~

Chưa có Wants/Requires nào khác của group.target kéo a lên.

1. Start group.target có tự chắc chắn start a chỉ nhờ PartOf không?
2. Dừng hoặc restart group.target có thể lan sang a theo chiều quan hệ nào?
3. Dừng a có mặc định dừng group.target theo cùng quan hệ không?

## 11. Hướng dẫn tự đối chiếu

Hãy hoàn thành câu trả lời trước khi đọc phần này.

### 11.1. Ca A

1. Không. After là ordering, không tự kéo beta vào giao dịch.
2. Phân biệt quan hệ yêu cầu/kéo theo với quan hệ thứ tự. Một mẫu cho phụ thuộc bắt buộc là Requires=beta.service cùng After=beta.service.
3. Nó quy định alpha khởi động sau mốc hoàn tất khởi động của beta trong quá trình có cả hai job, theo các quy tắc liên quan.

### 11.2. Ca B

1. Có thể tiếp tục. Wants không tự làm thất bại helper trở thành điều kiện cứng chặn soft.
2. Có. Requires kết hợp After với helper thất bại khởi động theo dữ kiện sẽ chặn hard bắt đầu.
3. Không. Requires riêng không tạo ordering; các job có thể bắt đầu song song khi không có cạnh thứ tự khác.
4. Không. Exit code của chương trình helper và mã kết quả lệnh systemctl là hai lớp dữ liệu khác nhau. Phải đọc đúng trường và đúng job.

### 11.3. Ca C

1. Không. Active (exited) là trạng thái được giữ sau oneshot; MainPID=0 phù hợp trong tình huống.
2. Không. Oneshot thành công không giữ active có thể về inactive.
3. Không. Enabled là trạng thái cài đặt, failed là trạng thái vòng đời.
4. Không. Disabled không cấm manual start hoặc được kéo lên bằng quan hệ khác.
5. Không. Start trên unit đã active không mặc định chạy lại công việc. Cần chọn vòng đời chạy lại có chủ đích.

### 11.4. Ca D

1. Không bảo đảm. Type=exec xác nhận bước exec, chưa xác nhận ứng dụng nghe kết nối.
2. Cần readiness mà database hỗ trợ và cách api xử lý phụ thuộc chưa sẵn sàng. Không dùng ordering như một thay thế cho hợp đồng readiness của ứng dụng.
3. Không. network.target không chứng minh địa chỉ, tuyến, DNS hay một dịch vụ từ xa luôn sẵn sàng.

### 11.5. Ca E

1. Không. PartOf không tự kéo a lên khi start group.target.
2. Từ group.target tới a theo khai báo PartOf trong a.
3. Không. Quan hệ lan truyền này có chiều; không tự có chiều ngược lại.

## 12. Các lỗi diễn giải thường gặp

| Cách hiểu vội | Điều cần đọc đúng |
|---|---|
| Mọi unit đều là một tiến trình nền | Target, timer, mount và các loại khác có vai trò riêng |
| Loaded nghĩa là đang chạy | LoadState khác ActiveState |
| Enabled nghĩa là healthy | UnitFileState khác trạng thái và sức khỏe ứng dụng |
| Static là không chạy được | Unit có thể được start hoặc kéo vào bằng phụ thuộc |
| Inactive luôn là lỗi | Oneshot thành công có thể về inactive |
| Active (exited) là một tiến trình bị treo | Có thể là lựa chọn RemainAfterExit |
| After tự khởi động phụ thuộc | Ordering không tự tạo quan hệ kéo theo |
| Requires tự đảm bảo thứ tự | Cần After/Before hoặc ordering liên quan |
| Requires là kiểm tra sức khỏe liên tục | Có giới hạn vòng đời, điều kiện và readiness cần xét |
| Thứ tự start giống thứ tự stop | Khi cả hai được dừng, ordering thường được đảo |
| WantedBy trong tệp tự làm service chạy lúc boot | Cần xét cơ chế enable và target/manager thực tế |
| daemon-reload là restart ứng dụng | Nạp định nghĩa khác với vòng đời chương trình |
| reset-failed sửa được chương trình exit 7 | Nó không đổi mã ứng dụng |
| Không có dòng lỗi ở một unit chưa chạy nghĩa là đã thành công | Phải kiểm tra job và thời điểm ExecStart |

## 13. Mẫu ghi chép khi phân tích một unit

~~~text
Máy, phiên bản và system/user manager:
Tên đầy đủ, loại unit:
Nguồn định nghĩa và drop-in liên quan:
LoadState:
UnitFileState:
ActiveState/SubState:
Type, RemainAfterExit và mốc readiness:
Yêu cầu start/stop đã thực hiện:
Requires/Wants/BindsTo/PartOf cần xét:
After/Before cần xét:
Job nào thực sự được tạo hoặc bị chặn:
ExecStart có chạy không, mã và thời điểm:
Log liên quan cùng khoảng:
Kết luận trong phạm vi dữ kiện:
Điều còn cần kiểm chứng:
~~~

Giữ riêng câu hỏi “unit nào được kéo vào”, “job nào chạy trước” và “ứng dụng đã sẵn sàng theo nghĩa nào”. Ba câu hỏi này giúp đọc đồ thị và vòng đời dịch vụ mà không suy từ một trường trạng thái sang một bảo đảm mà manager chưa cung cấp.
