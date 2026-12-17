# Quản lý dịch vụ Snap và xem nhật ký ứng dụng

Một snap có thể chứa ứng dụng dòng lệnh, ứng dụng đồ họa và nhiều dịch vụ nền. Việc snap đã được cài không có nghĩa mọi dịch vụ của nó đều đang chạy; một dịch vụ inactive cũng không tự là lỗi nếu nó chỉ được kích hoạt theo lịch hoặc khi có yêu cầu.

Để quản trị đúng, cần tách bốn câu hỏi:

```text
Đang xét snap nào và service nào?
                 |
Service thuộc hệ thống hay phiên người dùng?
                 |
Chính sách khởi động và trạng thái hiện tại là gì?
                 |
Log và phép kiểm tra chức năng cho biết nguyên nhân/kết quả nào?
```

Bài học dùng Ubuntu với snapd và systemd. Tên lab-stack, lab-desktop, service api/worker/cleanup, thời gian và đầu ra trong ví dụ là dữ liệu giả định. Trước khi dùng một lệnh ngoài phần thực hành, thay bằng đối tượng thật đã xác minh và hiểu tác động của thao tác.

Phần thực hành chỉ quan sát, đọc trạng thái và nhật ký. Không cài snap có daemon chỉ để thử, không restart dịch vụ đang phục vụ và không tạo lỗi cấu hình trên máy thật.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định dịch vụ do một snap cung cấp và chọn phạm vi một service thay vì cả snap khi phù hợp.
- Phân biệt Startup với Current và không đánh đồng inactive với failed.
- Phân biệt service hệ thống với service người dùng, cùng ngữ cảnh truy vấn.
- Chọn start, stop, restart, --enable, --disable theo mục tiêu cụ thể.
- Giải thích giới hạn của restart --reload và việc nó có thể thực hiện restart.
- Đọc snap logs theo số dòng, thời điểm và service.
- Chọn journal của ứng dụng, journal của snapd hoặc nguồn log riêng theo lỗi cần điều tra.
- Đối chiếu change/task với revision, log và chức năng sau thao tác.

## 1. Snap, ứng dụng và dịch vụ là những đối tượng khác nhau

Một snap giả định lab-stack chứa:

```text
lab-stack
  ├─ api       : dịch vụ nhận yêu cầu
  ├─ worker    : dịch vụ xử lý nền
  ├─ cleanup   : công việc chạy theo lịch
  └─ client    : lệnh tương tác do người dùng gọi
```

Ba thành phần đầu có thể là service. Client không bắt buộc là service dù được đóng gói trong cùng snap.

Công cụ quản trị service không phải cách chạy mọi ứng dụng. Nếu một tên app không xuất hiện như service, đừng suy nó thiếu systemd unit cần tự tạo.

### Ba lớp cần quan sát

| Lớp | Dữ kiện tiêu biểu | Công cụ khởi đầu |
|---|---|---|
| Package Snap | Tên, version, revision, tracking, snap có bị disable không | snap list, snap info |
| Vòng đời dịch vụ | Startup, Current, phạm vi hệ thống/người dùng | snap services |
| Chức năng ứng dụng | Sẵn sàng phục vụ, kết nối, dữ liệu, công việc nghiệp vụ | Log và phép kiểm tra của ứng dụng |

Một giao dịch refresh hoàn tất ở lớp package vẫn cần kiểm tra service và chức năng. Một service active cũng có thể đang trả lỗi cho mọi yêu cầu vì dependency bên ngoài chưa sẵn sàng.

### Snapd không phải chính daemon của ứng dụng

Snapd là thành phần quản lý snap. Lab-stack.api là daemon ứng dụng do snap cung cấp.

Journal snapd hữu ích khi lệnh quản trị không được xử lý, refresh/hook gặp lỗi hoặc change bị chặn. Nó không thay thế log lỗi của lab-stack.api khi API báo cấu hình sai.

Restart snapd cũng không phải cách chuẩn để restart riêng daemon ứng dụng. Cần chọn đúng đối tượng thay vì tác động bộ quản lý của toàn bộ snap trên máy.

Kiến trúc các thành phần được mô tả trong [Snap — System architecture](https://snapcraft.io/docs/reference/system-architecture/).

## 2. Liệt kê trước, chọn tên sau

Bắt đầu bằng:

```bash
snap version
snap list
snap services
```

Snap version giúp biết phiên bản công cụ/daemon và môi trường. Snap list giúp nối service với snap thực tế đã cài. Snap services liệt kê những service mà công cụ có thể quan sát trong ngữ cảnh hiện tại.

Không có service được liệt kê có thể là kết quả bình thường khi các snap đang cài chỉ cung cấp ứng dụng tương tác. Nếu có lỗi kết nối daemon hoặc thiếu quyền, đọc lỗi ấy; đừng biến mọi đầu ra trống thành “không có dịch vụ”.

### Lọc theo snap và theo service

Ví dụ tên giả định:

```bash
snap services lab-stack
snap services lab-stack.api
```

Tên snap chọn các service thuộc snap. Tên đầy đủ `snap.app` thu hẹp tới một service. Dùng tên thực do snap services trả về; không đoán app từ tên binary, desktop launcher hoặc cổng mạng.

Giả sử đầu ra:

```text
Service            Startup   Current   Notes
lab-stack.api      enabled   active    -
lab-stack.worker   disabled  active    -
lab-stack.cleanup  enabled   inactive  timer-activated
```

Bạn đã có ba trạng thái khác nhau cần giải thích, không phải ba mục phải “sửa thành active”.

Phạm vi lọc và các lệnh quản lý được giới thiệu trong [Snap — Control services](https://snapcraft.io/docs/how-to-guides/manage-snaps/control-services/).

### Một tên ngắn có thể tác động nhiều thành phần

`snap restart lab-stack` là yêu cầu ở phạm vi snap, không chỉ API. Với một stack có database, API và worker, phạm vi đó có thể rộng hơn nhu cầu.

Khi cần xử lý API, xác định `lab-stack.api` trước. Tuy vậy, service cụ thể vẫn có thể ảnh hưởng thành phần phụ thuộc hoặc có quy trình dừng riêng. Chọn hẹp không có nghĩa tác động bằng không.

Không dùng wildcard hoặc nhiều tên được ghép từ đầu ra chưa kiểm tra để restart hàng loạt trong lúc chỉ đang điều tra một lỗi.

### Đúng instance cũng quan trọng

Nếu môi trường dùng nhiều instance của cùng snap, tên trong danh sách có thể khác tên cơ sở bạn quen thuộc. Giữ đúng định danh mà máy báo.

Những ví dụ lab-stack trong bài không phải tên có sẵn trên Ubuntu. Trong bài thực hành, chọn một snap thật đã được cài; không chạy lệnh mutation với tên ví dụ.

## 3. Đọc Startup và Current độc lập

Startup thể hiện chính sách khởi động tương ứng của service. Current thể hiện trạng thái hoạt động tại thời điểm truy vấn.

Với service hệ thống chạy thường trực, có thể dùng bảng sau để định hướng:

| Startup | Current | Cách đọc ban đầu |
|---|---|---|
| enabled | active | Có chính sách khởi động tự động và hiện active |
| enabled | inactive | Có chính sách tự động nhưng hiện không active; cần xét loại service và sự kiện |
| disabled | active | Hiện chạy nhưng không có chính sách tự khởi động tương ứng |
| disabled | inactive | Hiện không chạy và đang tắt chính sách tự khởi động tương ứng |

Đây là điểm bắt đầu điều tra, không phải kết luận sức khỏe ứng dụng.

### Disabled không đồng nghĩa “không thể chạy”

Một service được start thủ công vẫn có thể active trong khi Startup disabled. Hai cột không mâu thuẫn.

Ngược lại, enabled không chứng minh service đã start thành công. Nếu một daemon thường trực phải phục vụ ngay mà đang inactive, cần đọc log, activation và trạng thái systemd chi tiết.

Đừng thay chính sách khởi động chỉ để làm hai cột “trông giống nhau”. Chính sách phải theo yêu cầu vận hành.

### Inactive không tự là failed

Một công việc theo timer có thể chạy xong rồi nghỉ đến lịch kế tiếp. Một service được kích hoạt qua socket hoặc D-Bus có thể đợi yêu cầu.

Cột Notes có thể gợi ý timer-activated, socket-activated, user hoặc thông tin khác. Đọc nó trước khi quyết định cần một process chạy liên tục.

Với systemd, active/inactive là trạng thái tổng quát phụ thuộc loại unit; failed thể hiện một kết quả lỗi thuộc vòng đời unit. Snap services là bảng tóm tắt, có thể cần systemctl để thấy Result, SubState hoặc lần thoát cụ thể. [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)

### Active chưa chắc sẵn sàng phục vụ

Một process có thể đã được khởi động nhưng còn nạp dữ liệu, chờ migration, mất kết nối database hoặc trả lỗi cho người dùng.

Sau start/restart, cần một phép kiểm tra đúng chức năng: endpoint nội bộ đã xác định, lệnh trạng thái của ứng dụng, một job mẫu không phá dữ liệu hoặc một kết quả được hệ thống giám sát chấp nhận.

Không tự phát sinh yêu cầu ghi dữ liệu để thử một service chưa hiểu; phép kiểm tra phải phù hợp môi trường và mục tiêu đã được phép.

## 4. Phạm vi hệ thống và phạm vi người dùng

Snapd có khả năng quản lý service hệ thống và service trong user manager ở những phiên bản/môi trường hỗ trợ. Không suy từ chữ Snap rằng mọi service đều thuộc PID 1 hoặc đều chạy với cùng danh tính.

Phần lớn ví dụ quản trị máy chủ trong bài dùng **system service**. Các ví dụ người dùng được ghi rõ riêng.

### Truy vấn service người dùng đúng phiên

Khi phiên bản công cụ hỗ trợ và snap thật có user service:

```bash
snap services --user lab-desktop
```

Chạy trong phiên của người dùng cần quan sát. Có thể xem trạng thái bật ở mức toàn cục của user service bằng tùy chọn phù hợp:

```bash
snap services --global lab-desktop
```

Không coi --global là “gom Current của mọi user thành một trạng thái khỏe”. Ý nghĩa bật ở mức toàn cục khác trạng thái đang chạy trong một phiên cụ thể.

Theo [snap(8)](https://manpages.debian.org/unstable/snapd/snap.8.en.html), cách hiển thị Startup/Current của user service còn phụ thuộc việc gọi bằng root hay user thường và tùy chọn --user/--global. Vì thế phải ghi danh tính/ngữ cảnh khi so hai kết quả.

### Sudo không tự chọn phiên người dùng bạn đang nghĩ tới

`sudo snap services --user` là truy vấn với danh tính root, không phải cách mặc định xem user manager của tài khoản desktop ban đầu.

Tương tự, `sudo systemctl --user` có thể cố liên hệ user manager của root hoặc gặp lỗi bus. Đừng thêm sudo vào mọi lệnh chỉ vì một truy vấn user service chưa có dữ liệu.

Với user service, ưu tiên đọc trong đúng phiên của user đích. Nếu cần quản trị nhiều user, xác định rõ phạm vi được giao, khả năng hỗ trợ của snapd và cách tương tác session manager.

### Đừng bật tính năng thử nghiệm chỉ để có đầu ra

Không phải image nào cũng có user service hoặc hỗ trợ giống nhau. Nếu tùy chọn không có trong phiên bản máy, đọc `snap help services` và ghi giới hạn.

Bài không yêu cầu bật experimental.user-daemons hay đổi policy để tạo service người dùng. Quản lý những service đã có là mục tiêu hiện tại.

### Chính sách enable của user service cần xem riêng

Không mặc định --enable/--disable sẽ đặt một policy riêng chỉ cho user đang hỏi. Tài liệu quản lý Snap nêu giới hạn rằng enable/disable user service có thể chỉ thực hiện ở mức toàn cục cho mọi user.

Vì vậy, trước khi thay chính sách user service phải đọc trợ giúp và khả năng hiện có, hiểu tác động tới các tài khoản khác. Không mở rộng phạm vi bằng --users=all chỉ để vượt một lỗi chọn scope. [Snap — User and root-level services](https://snapcraft.io/docs/how-to-guides/manage-snaps/control-services/#user-and-root-level-services)

## 5. Chọn thao tác theo mục tiêu

Các lệnh dưới đây có tác động thật. Chúng dùng **system service giả định** lab-stack.api để giải thích, không nằm trong bài thực hành chỉ đọc.

Trước thao tác thật, cần xác nhận đúng tên, scope, yêu cầu chức năng, ảnh hưởng dừng/chạy và không có change khác đang xử lý cùng snap.

### Start và stop: tác động trạng thái hiện tại

```bash
sudo snap start lab-stack.api
sudo snap stop lab-stack.api
```

Hai dòng minh họa hai hành động độc lập, không phải chuỗi cần chạy liên tiếp.

Start yêu cầu service bắt đầu hoạt động theo cách nó được khai báo. Stop yêu cầu dừng. Không có --enable hoặc --disable thì mục tiêu không phải thay chính sách khởi động tương lai.

Với service kích hoạt theo socket/timer, “start thành công” không nhất thiết tạo một daemon chạy liên tục ngay lúc đó. Cần kiểm tra activation và chức năng theo thiết kế.

Không stop một service quan trọng chỉ để xem nó có tự chạy lại hay không. Một lần dừng có thể ngắt kết nối, job hoặc công việc ghi dữ liệu.

### Thay chính sách cùng trạng thái

```bash
sudo snap start --enable lab-stack.api
sudo snap stop --disable lab-stack.api
```

--enable trong lệnh start vừa yêu cầu chạy, vừa bật chính sách khởi động tự động liên quan. --disable trong stop vừa yêu cầu dừng, vừa tắt chính sách tương ứng.

Đừng dùng stop --disable nếu chỉ muốn dừng tạm thời cho một đợt bảo trì. Ngược lại, stop đơn thuần chưa thể hiện yêu cầu giữ service không tự bắt đầu ở lần khởi động sau.

Sau lệnh, đọc lại Startup và Current; nếu thao tác thất bại, không giả định toàn bộ chính sách đã giữ nguyên hoặc đã đổi đúng ý.

Chức năng các cờ này được quy định trong [snap(8)](https://manpages.debian.org/unstable/snapd/snap.8.en.html).

### Không nhầm với snap disable

`snap disable ten-snap` tác động trạng thái snap ở phạm vi khác, không phải tên viết ngắn của stop --disable cho một service.

Nếu chỉ cần điều chỉnh lab-stack.api, không disable cả lab-stack mà chưa tính các app/service còn lại.

Cũng không remove snap để đạt mục tiêu “tạm ngừng daemon”. Gỡ package có ảnh hưởng dữ liệu và khả năng khôi phục, vượt ra ngoài việc quản lý vòng đời một service.

### Restart: một lần dừng và bắt đầu lại có thể ảnh hưởng người dùng

```bash
sudo snap restart lab-stack.api
```

Restart phù hợp khi có lý do cần tạo lại vòng đời service, chẳng hạn sau một thay đổi mà ứng dụng yêu cầu restart.

Không dùng restart làm bước chẩn đoán đầu tiên cho mọi lỗi. Nó có thể làm mất trạng thái tạm, thay PID, tạo thêm log và che triệu chứng trước khi bạn ghi nhận.

Khi restart là thao tác được phép, lưu mốc thời gian và trạng thái trước để phân biệt log cũ với kết quả mới. Sau đó kiểm tra cả service state và chức năng.

Restart cũng không mặc định làm policy Startup chuyển thành enabled. Nếu yêu cầu có cả khởi động hiện tại lẫn chính sách tương lai, cần chọn đúng thao tác cho hai mục tiêu ấy.

### Restart --reload có thể vẫn restart

```bash
sudo snap restart --reload lab-stack.api
```

Nếu app có reload-command phù hợp, Snap dùng cơ chế reload ấy. Khi không có, thao tác có thể thực hiện restart thay thế.

Do đó, **--reload không phải cam kết không gián đoạn**. Cần kiểm tra hỗ trợ của service và tài liệu publisher trước khi dùng trong tình huống không được phép ngắt kết nối. Hành vi fallback được mô tả trong [Snap — The snap format, reload-command](https://snapcraft.io/docs/reference/development/yaml-schemas/the-snap-format/).

Ngay cả một reload thật cũng có thể thay cách phục vụ hoặc bị từ chối vì cấu hình sai. Không dùng chữ reload để thay cho việc kiểm tra cấu hình.

### Bảng lựa chọn với system service

| Mục tiêu | Thao tác liên quan | Kiểm chứng sau đó |
|---|---|---|
| Chỉ quan sát | snap services, snap logs | Dữ kiện đủ và đúng phạm vi |
| Chạy service hiện tại | snap start snap.app | Current và chức năng |
| Dừng service hiện tại | snap stop snap.app | Trạng thái dừng, ảnh hưởng đã dự kiến |
| Chạy và bật khởi động tự động | snap start --enable snap.app | Cả Startup và Current |
| Dừng và tắt khởi động tự động | snap stop --disable snap.app | Cả Startup và Current |
| Tạo lại vòng đời service | snap restart snap.app | Log của lần mới, trạng thái và chức năng |
| Yêu cầu reload khi được hỗ trợ | snap restart --reload snap.app | Reload hay restart thực tế, cấu hình và chức năng |

Không sao chép bảng thành script chạy tất cả các dòng. Mỗi dòng ứng với một mục tiêu khác.

## 6. Scope của thao tác và công việc bất đồng bộ

### Chỉ rõ system khi cần tránh nhập nhằng

Trên phiên bản hỗ trợ, có thể chọn rõ phạm vi system:

```bash
sudo snap restart --system lab-stack.api
```

Phải dùng system cho service thuộc system manager, không phải cách ép một user service trở thành system service.

Với user service thật trong đúng phiên người dùng và phiên bản hỗ trợ:

```bash
snap restart --user lab-desktop.agent
```

Không thêm sudo như một thói quen. Nếu phạm vi yêu cầu là nhiều user, --users=all có ảnh hưởng rộng hơn một phiên và cần được đánh giá riêng.

Các cờ chọn scope tồn tại để diễn đạt chủ đích, không phải các cờ thử lần lượt đến khi lệnh hết báo lỗi.

### Không dùng --no-wait như bằng chứng service đã sẵn sàng

Tùy chọn --no-wait yêu cầu công cụ trả về change ID mà không chờ toàn bộ công việc hoàn tất.

Một ID được in ra chỉ cho biết đã có công việc để theo dõi, không chứng minh start/restart đã thành công.

Ví dụ sau một thao tác thật đã được phép, dùng ID **thực tế vừa nhận** để quan sát:

```bash
snap changes --abs-time
snap tasks 73 --abs-time
```

73 là số minh họa; không dùng nó trên máy khác nếu ID đó thuộc một change không liên quan.

Đọc Summary, Status, Spawn/Ready và từng task. Nếu có lỗi, lấy task lỗi cùng thông báo làm dữ kiện; không chọn change “gần nhất” chỉ vì thuận tiện khi máy có nhiều tác vụ song song.

Commands changes/tasks và ý nghĩa --no-wait được mô tả trong [snap(8)](https://manpages.debian.org/unstable/snapd/snap.8.en.html).

### Change Done chưa phải ứng dụng khỏe

Done thể hiện công việc quản lý đã hoàn tất theo snapd. Ứng dụng vẫn cần vượt qua phép kiểm tra chức năng phù hợp.

Ngược lại, nếu change đang Doing, không mở thêm stop/start/restart lặp lại để làm nó “nhanh hơn”. Trước tiên xem task đang làm gì và nguồn log liên quan.

Không abort change, sửa state.json hoặc kill process chỉ vì tác vụ chưa xong ngay. Quản lý change mắc kẹt cần chẩn đoán vòng đời và nguyên nhân riêng, không thuộc bước đọc service cơ bản.

### Giao dịch khác có thể giải thích một lần dừng

Refresh, hook hoặc thay đổi cấu hình có thể liên quan việc service được dừng/chạy lại. Khi thấy PID đổi hoặc một mốc downtime, đối chiếu change và thời gian.

Không quy mọi lần restart cho “service tự crash”. Cũng không quy mọi lỗi sau refresh cho revision mới khi chưa đọc lỗi cấu hình hoặc dependency bên ngoài.

## 7. Snap logs: bắt đầu với đúng service và lượng dữ liệu vừa đủ

Với system service giả định:

```bash
sudo snap logs --abs-time -n=80 lab-stack.api
```

Lệnh lấy các dòng log dịch vụ mà Snap cung cấp, trình bày theo thứ tự thời gian. -n điều chỉnh số dòng; --abs-time giúp giữ mốc tuyệt đối thay vì “vài phút trước”.

Nếu chỉ dùng:

```bash
sudo snap logs lab-stack.api
```

Mặc định công cụ chỉ hiện 10 dòng cuối, có thể không bao phủ nguyên nhân của sự cố. Tùy chọn -n nhận số dòng hoặc all; -f theo dõi dòng mới. [snap(8)](https://manpages.debian.org/unstable/snapd/snap.8.en.html)

### Một service hay cả snap?

```bash
sudo snap logs --abs-time -n=100 lab-stack
```

Tên snap lấy log các service thuộc phạm vi đó. Cách này hữu ích khi API chờ worker/database cùng snap và cần nối các sự kiện.

Nhưng nhiều service trộn chung có thể che mất chi tiết. Bắt đầu đủ hẹp để thấy lỗi, rồi mở rộng khi có bằng chứng cần liên hệ thành phần khác.

Không đưa all của một stack chạy nhiều tháng vào chat để nhờ hỗ trợ. Chọn service, khoảng thời gian và lượng log cần thiết.

### Theo dõi mới không dừng service

```bash
sudo snap logs --abs-time -n=40 -f lab-stack.api
```

Lệnh tiếp tục chờ log mới. Khi chỉ muốn dừng xem, nhấn Ctrl+C ở terminal đang theo dõi.

Thao tác đó kết thúc **chương trình xem log**, không phải stop lab-stack.api. Đây khác với gửi tín hiệu tới PID của service.

Không cần tạo một request hoặc restart để sinh log nếu mục tiêu chỉ là quan sát. Nếu thực sự cần tái hiện, dùng một phép thử được phép và biết tác động.

### Đọc một dòng log như dữ kiện có ngữ cảnh

Ví dụ giả định:

```text
2026-12-15T09:12:04Z lab-stack.api[8120]: configuration error: unknown key at line 18
2026-12-15T09:12:04Z systemd[1]: snap.lab-stack.api.service: Main process exited, code=exited, status=1/FAILURE
2026-12-15T09:12:04Z systemd[1]: snap.lab-stack.api.service: Failed with result 'exit-code'.
```

Các dòng cho biết:

- Thời điểm thuộc lần chạy cần xét.
- Định danh app/unit giúp nối sự kiện.
- Lỗi cấu hình của ứng dụng là dữ kiện nguyên nhân cụ thể.
- Các dòng systemd mô tả kết quả vòng đời.

Không chỉ sao chép “Failed with result exit-code” rồi bỏ dòng chỉ vị trí cấu hình. Một exit status cho biết thất bại nhưng thường không đủ để sửa.

PID trong log là lịch sử. Không dùng số 8120 từ ví dụ hoặc log cũ để gửi tín hiệu tới process hiện tại.

### Tìm lỗi đầu tiên của đúng lần chạy

Trong một chuỗi restart, log có thể lặp cùng lỗi nhiều lần. Xác định mốc bắt đầu, version/revision đang có và task liên quan.

Một thông báo “Started” ở thời điểm sau chưa phủ nhận việc app báo lỗi ngay sau đó. Ngược lại, một lỗi từ boot trước không đủ giải thích trạng thái tốt ở hiện tại.

Không lọc chỉ các dòng có chữ error ngay từ đầu. Dòng info trước đó có thể nêu file cấu hình, địa chỉ bind hoặc dependency đang dùng, giúp hiểu lỗi.

## 8. Khi log trống hoặc thiếu

Không có dòng được hiển thị không đồng nghĩa ứng dụng không từng có lỗi.

| Khả năng | Cách kiểm tra tiếp |
|---|---|
| Chọn sai snap/app hoặc sai scope | Đối chiếu snap services và unit/user thật |
| Số dòng quá ít | Tăng -n có giới hạn hoặc dùng journal theo thời gian |
| Service chưa từng chạy trong vùng log còn giữ | Xem trạng thái, boot và chính sách activation |
| Không đủ quyền đọc journal | Ghi nhận lỗi/quyền; dùng quy trình truy cập được cấp |
| Ứng dụng ghi file riêng | Đọc tài liệu/config để tìm đúng nguồn |
| Log đã rotate, bị xóa theo retention hoặc chỉ lưu tạm | Xác định khoảng lịch sử thực còn có |
| Rate limit/quota làm mất bớt log | Đọc cấu hình logging và dấu hiệu suppressed |
| Journal namespace riêng | Xác định namespace/công cụ truy vấn phù hợp |

Không thay quyền journal thành world-readable để tiện xem. Không bật debug toàn hệ thống vô thời hạn hoặc xóa log cũ để có “một lần chạy sạch”.

Cấu hình journal quyết định cách lưu tạm/lâu dài và giới hạn log; xem [journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html). Snap cũng có thể dùng journal quota/namespace qua [Use resource quotas](https://snapcraft.io/docs/how-to-guides/manage-snaps/use-resource-quotas/).

Không thêm quota để thử trong lúc mục tiêu chỉ là xem log; thay quota có thể tác động service và đường truy vấn nhật ký.

## 9. Dùng systemd để quan sát sâu hơn

Trên Ubuntu dùng systemd, snapd tạo các unit để quản lý daemon Snap. Tên system service thường theo dạng:

```text
snap.<snap-name>.<app-name>.service
```

Với service lab-stack.api giả định, unit thường tương ứng là snap.lab-stack.api.service. Đây là quy ước để định hướng, không thay bước xác nhận tên thật trên máy. [Advanced snap usage — Generated service files](https://forum.snapcraft.io/t/advanced-snap-usage/15412)

### Tìm unit thay vì đoán rồi sửa

Các truy vấn quan sát, với pattern tên giả định:

```bash
systemctl list-units --all 'snap.lab-stack.*'
systemctl list-unit-files 'snap.lab-stack.*'
```

list-units xem các unit systemd đang biết trong manager; list-unit-files giúp thấy định nghĩa unit đã có. Chúng không có cùng phạm vi hiển thị.

Khi đã xác nhận chính xác unit:

```bash
systemctl status snap.lab-stack.api.service --no-pager
systemctl show snap.lab-stack.api.service \
  -p LoadState -p ActiveState -p SubState -p Result \
  -p MainPID -p ExecMainCode -p ExecMainStatus
```

Đọc status và thuộc tính để hiểu trạng thái chi tiết. Nếu process đang có MainPID 0, không lấy số ấy đem dùng trong lệnh kill. 0 có thể đơn giản thể hiện không có main process đang hoạt động theo trạng thái này.

Status có thể trả mã khác 0 khi unit inactive/failed; điều đó không biến phép truy vấn thành thao tác sửa chữa. Không nối truy vấn với một restart tự động chỉ dựa trên một mã thoát.

### Unit do snapd quản lý vẫn nên được điều khiển qua giao diện Snap

Systemctl hữu ích để đọc trạng thái và journal. Với start/stop/enable thông thường của service Snap, ưu tiên snap start/stop/restart để thể hiện đúng đối tượng mà snapd quản lý.

Không chỉnh trực tiếp file unit được sinh chỉ để thay command, bỏ confinement hoặc đổi policy. Snapd có thể tái tạo unit khi thay đổi snap; sửa trực tiếp cũng có thể tạo trạng thái khác với cơ chế quản lý mong muốn.

Nếu có nhu cầu override đặc biệt, cần thiết kế và kiểm tra tương tác với snapd, không coi đó là bước cơ bản để service hết lỗi. Bài này không yêu cầu tạo drop-in, daemon-reload hoặc mask unit.

### Socket và timer cần đọc đúng unit kích hoạt

Nếu Notes cho biết socket-activated hoặc timer-activated, xem các unit liên quan thật có mặt:

```bash
systemctl list-sockets --all 'snap.lab-stack.*'
systemctl list-timers --all 'snap.lab-stack.*'
```

Một daemon nghỉ giữa các lần yêu cầu có thể là bình thường. Đối chiếu lịch chạy, lần kích hoạt gần nhất, listener và kết quả công việc.

Không giữ nó active bằng một vòng start lặp chỉ vì dashboard của bạn chỉ quen hai trạng thái xanh/đỏ. Phép kiểm tra phải phản ánh mô hình activation của ứng dụng.

Nếu mục tiêu là dừng một đường phục vụ có activation, cần biết trạng thái cả service lẫn cơ chế kích hoạt. Không kết luận chỉ từ việc một process vừa thoát rằng nó sẽ không được kích hoạt lại.

### Journal theo unit, boot và thời gian

Với system unit đã xác minh:

```bash
sudo journalctl -u snap.lab-stack.api.service \
  -b -n 100 --no-pager -o short-iso
```

-b giới hạn boot hiện tại. -n giới hạn số dòng. --no-pager tiện cho đầu ra không tương tác. -o short-iso giúp đọc timestamp nhất quán.

Nếu sự cố xảy ra ở khoảng cụ thể, dùng mốc thật của sự cố:

```bash
sudo journalctl -u snap.lab-stack.api.service \
  --since '2026-12-15 09:10:00 UTC' \
  --until '2026-12-15 09:15:00 UTC' \
  --utc --no-pager -o short-iso
```

Hai timestamp trên là ví dụ; thay đúng mốc. Không thêm -b vào truy vấn sự cố boot trước rồi kết luận lịch sử trống.

Khi cần biết những boot còn có trong journal:

```bash
journalctl --list-boots
```

Bộ lọc không tạo lại log đã mất. Quyền đọc, retention và nguồn journal quyết định dữ liệu thực có thể xem. Cách kết hợp unit/boot/thời gian được mô tả trong [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

### User unit cần user manager và user journal phù hợp

Với user service thật, trong đúng phiên người dùng:

```bash
systemctl --user status snap.lab-desktop.agent.service --no-pager
journalctl --user -u snap.lab-desktop.agent.service \
  -b -n 80 --no-pager -o short-iso
```

Đây là ví dụ quan sát, vẫn cần xác nhận tên user unit. Không suy unit không tồn tại trong system manager nghĩa là user service không có.

Snap logs có tập tùy chọn riêng; không tự thêm --user từ snap services vào logs nếu help của logs không hỗ trợ. Khi cần lọc service người dùng mà giao diện Snap chưa đáp ứng, chọn journal đúng user/context theo hệ thống thực tế.

Đừng đổi logind/linger hoặc khởi động user manager chỉ để có đầu ra cho bài học. Những thay đổi đó ảnh hưởng vòng đời phiên, là công việc khác.

## 10. Chọn đúng nguồn nhật ký

| Câu hỏi đang điều tra | Nguồn khởi đầu phù hợp |
|---|---|
| Daemon ứng dụng báo lỗi gì khi start? | snap logs snap.app; journal của app unit |
| Một service vừa exit hay đang restart loop? | App journal cùng systemctl status/show |
| Snap refresh/hook/change thất bại ở task nào? | snap changes và snap tasks |
| Snap CLI không liên hệ/không được snapd xử lý? | Trạng thái snapd và journal snapd |
| App bị confinement từ chối tài nguyên? | App log, kernel/audit log phù hợp, connections |
| Ứng dụng GUI/CLI không khai báo service? | Đầu ra của lần chạy và log riêng theo ứng dụng |
| Có lỗi HTTP/database/nghiệp vụ cụ thể? | Log thành phần ứng dụng tương ứng và tài nguyên liên quan |

Bảng giúp chọn lớp điều tra; một sự cố có thể cần nối nhiều nguồn.

### Journal snapd

Khi có bằng chứng cần điều tra bộ quản lý:

```bash
systemctl status snapd.service --no-pager
sudo journalctl -u snapd.service -b -n 100 --no-pager -o short-iso
```

Nếu unit/surface của image khác, ghi nhận môi trường thay vì tự cài hay restart. Một số cách kích hoạt của snapd có thể liên quan socket; đọc các unit thật có trên máy.

Log của snapd và cách xem change/task được hướng dẫn trong [Snap — Fix common issues](https://snapcraft.io/docs/how-to-guides/manage-snaps/fix-common-issues/).

Không lấy một lỗi mạng của Store làm lời giải cho việc app đọc cấu hình sai, trừ khi có bằng chứng nối hai sự kiện. Cũng không lấy journal snapd trống làm kết luận app không lỗi.

### Ứng dụng không phải service

Snap logs tập trung vào service, không tự thu toàn bộ stdout/stderr của mọi app GUI hoặc CLI.

Một app tương tác có thể in lỗi ở terminal, ghi file riêng hoặc dùng cơ chế nhật ký của desktop. Đọc tài liệu publisher và xem app thật được khởi chạy theo cách nào.

Nếu cần chạy app từ terminal để tái hiện, hiểu rằng `snap run ten-snap.ten-app` **thực sự khởi chạy ứng dụng**, có thể mở cửa sổ, kết nối mạng hoặc thay dữ liệu. Nó không phải truy vấn chỉ đọc mặc định và không thuộc phần thực hành quan sát của bài.

Không chạy bản GUI bằng root chỉ để vượt lỗi quyền. Danh tính khác có thể tạo file sở hữu root trong dữ liệu người dùng và làm hiện tượng khó hiểu hơn.

### File log riêng của ứng dụng

Một daemon có thể ghi log vào vùng dữ liệu của snap hoặc vị trí được cấu hình. Các vùng thường cần biết gồm:

```text
/var/snap/<snap-name>/<revision>/
/var/snap/<snap-name>/common/
~/snap/<snap-name>/<revision>/
~/snap/<snap-name>/common/
```

Đây là các vùng dữ liệu, không phải lời hứa rằng có file app.log trong tất cả snap. Theo [Snap — Data locations](https://snapcraft.io/docs/reference/administration/data-locations/), dữ liệu theo revision và dữ liệu dùng chung có vai trò riêng; vị trí người dùng còn phụ thuộc user và cấu hình môi trường.

Chỉ sau khi xác định file log thật qua tài liệu/cấu hình, đọc phần cần thiết. Ví dụ nếu đã xác nhận đúng file của ca:

```bash
sudo tail -n 80 /var/snap/lab-stack/common/log/api.log
```

Đường dẫn này giả định. Không tạo file/folder để làm lệnh chạy, không đệ quy toàn bộ dữ liệu để tìm mọi file có thể chứa bí mật.

Nếu log đã rotate, tail file hiện tại không bao phủ mọi sự kiện trước đó. Ghi tên file/mốc thời gian và định dạng của đúng nguồn.

### Confinement và kết nối interface

Nếu app log có Permission denied, chưa đủ để kết luận cần chmod hoặc tắt confinement.

Quan sát:

```bash
snap connections lab-stack
```

Xem plug/slot liên quan và tài nguyên thực tế mà ứng dụng cần. Nếu có thông báo AppArmor/seccomp, đối chiếu đúng timestamp, snap, app và thao tác bị từ chối trong log hệ thống thích hợp.

Không tự connect mọi interface hoặc cài lại bằng devmode/classic để làm lỗi biến mất. Quyền filesystem, mount, danh tính, interface và policy confinement là những lớp khác nhau. [Snap — Connect interfaces](https://snapcraft.io/docs/how-to-guides/manage-snaps/connect-interfaces/), [Debug snaps](https://snapcraft.io/docs/how-to-guides/snap-development/debug-snaps/)

## 11. Điều tra trước khi restart lại

Một quy trình có phạm vi:

```text
Ghi hiện tượng và thời điểm
          |
Xác định snap.app, scope, revision/channel
          |
Đọc Startup/Current/Notes và change đang liên quan
          |
Đọc log của đúng lần chạy trong khoảng thời gian phù hợp
          |
Xác định điều kiện lỗi cụ thể
          |
Sửa nguyên nhân hoặc chọn thao tác có mục tiêu
          |
Kiểm chứng service và chức năng
```

### Các nhóm lỗi thường gặp

| Bằng chứng | Hướng điều tra | Tránh kết luận vội |
|---|---|---|
| Cấu hình sai dòng/tùy chọn | Công cụ kiểm tra cấu hình và tài liệu đúng version | Restart nhiều lần sẽ tự sửa |
| Address already in use | Listener/process thực đang dùng địa chỉ/cổng | Phải kill mọi process cùng tên |
| Không đọc/ghi được file | Đường dẫn, user, quyền, mount, confinement | Chmod 777 giải quyết đúng mọi lớp |
| Database/endpoint không sẵn sàng | Chính tài nguyên và đường kết nối liên quan | App active nên dependency chắc khỏe |
| No space left on device | Block/inode/filesystem chứa dữ liệu và log | Xóa log bất kỳ là đủ |
| Lặp exit/start với cùng lỗi | Lỗi đầu tiên và policy restart | Số lần restart là nguyên nhân gốc |
| Xảy ra sau refresh | Revision trước/sau, change/task, thay đổi cấu hình | Thời điểm gần nhau đủ chứng minh bug |
| User service không thấy trạng thái | Đúng user manager, scope và phiên | Cần sudo mọi lệnh |

Không phải bảng này cấp phép thay firewall, sửa quyền hoặc thay cấu hình ngay. Nó giúp chọn dữ kiện kế tiếp để một hành động thật có căn cứ.

### Giữ lỗi đầu tiên và bối cảnh revision

Với snap thật:

```bash
snap list lab-stack
snap info lab-stack
snap changes --abs-time
```

Tên giả định cần thay. Nếu Store không truy cập được, snap list vẫn cung cấp phần trạng thái cục bộ phù hợp; ghi giới hạn của info.

Ghi Version, Rev và Tracking cùng thời điểm lỗi. Channel có thể chuyển bản theo thời gian, nên chỉ ghi stable không đủ chỉ đúng artifact.

Nếu restart đã làm triệu chứng tạm biến mất, vẫn giữ log trước và sau để biết đây là phục hồi tạm thời hay đã sửa nguyên nhân. Không ghi “đã sửa” chỉ vì một lần start mới chưa kịp lỗi.

## 12. Kiểm chứng sau thao tác được phép

Sau một start/stop/restart thật, xác nhận theo ba lớp.

### Lớp 1: Công việc quản lý

Nếu công cụ chờ hoàn tất, đọc thông báo và mã thoát. Nếu dùng --no-wait, theo change ID đến trạng thái kết thúc rồi đọc task lỗi nếu có.

Không lặp mutation trong khi một change vẫn đang xử lý cùng snap.

### Lớp 2: Trạng thái service và chính sách

Đọc lại service đúng scope:

```bash
snap services lab-stack.api
```

So với mục tiêu:

- Chỉ restart thì Startup có còn như trước không?
- Start --enable đã đạt cả policy và trạng thái cần có chưa?
- Stop --disable có đạt mục tiêu dừng và tắt tự khởi động không?
- Với timer/socket, trạng thái activation có đúng thiết kế không?

Nếu xuất hiện trạng thái ngoài dự kiến, báo đúng kết quả rồi điều tra. Không sửa thêm policy chỉ để báo cáo thành công.

### Lớp 3: Chức năng và log của lần mới

Đọc khoảng log sau mốc thao tác, kiểm tra không lặp lỗi cũ và thực hiện phép kiểm tra chức năng đã chọn.

Ví dụ với API, có thể là endpoint chỉ đọc đã được cấu hình; với worker, là trạng thái hàng đợi hoặc job kiểm thử được phép; với công việc theo timer, là lần chạy và kết quả theo lịch. Không dùng một phép thử chung cho mọi service.

Một process tồn tại không chứng minh sẵn sàng. Một endpoint phản hồi cũng chưa chứng minh toàn bộ đường ghi dữ liệu đúng; hãy giới hạn kết luận theo phép kiểm tra đã làm.

Không reboot máy chỉ để kiểm chứng --enable trong một bài thực hành quan sát. Khi quy trình vận hành cần kiểm tra qua boot thật, việc đó có lịch và phạm vi riêng.

## 13. Thực hành chỉ đọc trên máy Ubuntu

Mục tiêu là xác định service, đọc hai trục trạng thái và chọn đúng nguồn log. Không cần máy có lỗi để thực hành thành công.

Dùng máy mà bạn được phép quan sát. Nếu có người khác vận hành hoặc một giao dịch package đang chạy, không can thiệp vào công việc ấy.

### Bước 1: Ghi môi trường và danh sách

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
snap version
snap list
snap services
```

Ghi user/ngữ cảnh thực hiện. Không cần đưa hostname nội bộ hoặc toàn bộ danh sách package vào báo cáo chia sẻ.

Nếu không có service nào, ghi “không thấy service trong ngữ cảnh khảo sát” cùng thông báo công cụ. Chuyển sang bài tình huống; không cài một daemon để sinh dữ liệu.

### Bước 2: Chọn đúng snap và service thật

Từ danh sách, chọn một service hệ thống đã có mà bạn được phép đọc. Gán hai biến theo **tên thực nhìn thấy**, ví dụ khung:

```bash
snap_name='ten-snap-thuc-te'
service_name='ten-snap-thuc-te.ten-service-thuc-te'
snap services "$snap_name"
snap services "$service_name"
snap list "$snap_name"
```

Thay các chuỗi trước khi chạy. Không dùng service_name bằng tên cả snap nếu bài đang yêu cầu tập trung một service.

Trả lời:

1. Snap có bao nhiêu service được thấy?
2. Service chọn có Startup và Current thế nào?
3. Notes gợi ý activation hoặc scope gì?
4. Trạng thái này đã đủ kết luận lỗi chưa?
5. Nếu dừng cả snap thay vì service, phạm vi nào có thể bị ảnh hưởng?

### Bước 3: Đọc log có giới hạn

Với system service đã chọn và quyền được cấp:

```bash
sudo snap logs --abs-time -n=60 "$service_name"
```

Nếu bạn đã có quyền đọc không cần sudo thì dùng ngữ cảnh được phép. Không sửa quyền file/journal khi bị từ chối.

Ghi:

- Khoảng thời gian thực được hiển thị.
- Thành phần phát log và sự kiện chính.
- Có đủ dữ liệu cho câu hỏi đang xét không.
- Có dấu hiệu lỗi hay chỉ có thông tin vòng đời bình thường.
- Những dữ kiện nhạy cảm cần bỏ trước khi chia sẻ.

Không có lỗi trong 60 dòng không có nghĩa lịch sử ứng dụng chưa từng lỗi.

### Bước 4: Theo dõi ngắn rồi dừng xem

Nếu cần làm quen với -f:

```bash
sudo snap logs --abs-time -n=10 -f "$service_name"
```

Quan sát trong một khoảng ngắn, rồi Ctrl+C để dừng chương trình xem log. Không tạo tải hoặc restart để buộc log mới xuất hiện.

Sau khi dừng xem, đọc lại snap services cho service để thấy bạn chỉ kết thúc việc theo dõi. Không biến bước này thành phép thử stop/start.

Nếu không có dòng mới, ghi “không có dòng mới quan sát được trong khoảng này”, không ghi “service đã ngừng”.

### Bước 5: Nối với unit khi cần

Chỉ khi bạn đã xác định unit tương ứng thật, dùng systemctl status và một truy vấn journal có giới hạn như phần trước.

Không xây một tên unit từ suy đoán rồi sửa unit đó. Không dùng systemctl restart/enable/disable trong phần thực hành này.

Với user service, thay bằng quy trình đọc đúng user manager và user journal. Nếu máy không có user service, không bật tính năng thử nghiệm để tạo một service mẫu.

### Bước 6: Đọc change để có bối cảnh

```bash
snap changes --abs-time
```

Nếu có change liên quan về thời gian và đúng snap, đọc tasks bằng ID thực tế:

```bash
snap tasks 73 --abs-time
```

73 chỉ là minh họa. Nếu không có change phù hợp, ghi điều đó; không chạy restart hoặc refresh để tạo một change mới cho bài.

Phân biệt log vận hành của app với tiến trình thực hiện change. Một task Done không chứng minh app khỏe, nhưng task lỗi có thể giúp giải thích vì sao yêu cầu quản trị chưa đạt.

### Bước 7: Viết kết quả

Mẫu:

```text
Phạm vi quan sát:
Snap và service:
System hay user service, ngữ cảnh user:
Version/Rev/Tracking:
Startup / Current / Notes:
Nguồn log đã đọc và khoảng thời gian:
Dữ kiện chính:
Change/task liên quan nếu có:
Kết luận trong phạm vi bằng chứng:
Điều chưa kiểm chứng:
Thao tác thay đổi hệ thống: không thực hiện
```

Ví dụ kết luận hợp lệ:

```text
Service được bật và đang active ở thời điểm quan sát.
Log gần nhất cho thấy khởi động xong, không có lỗi trong đoạn đã đọc.
Chưa kiểm tra endpoint ứng dụng hoặc toàn bộ đường dữ liệu.
Chưa thực hiện restart hay thay đổi policy.
```

Hoặc:

```text
Service timer-activated hiện inactive.
Chưa thấy bằng chứng thất bại; cần đối chiếu lịch và kết quả lần chạy
nếu câu hỏi vận hành yêu cầu công việc phải hoàn tất trong một mốc cụ thể.
```

Một bài thực hành đạt không cần biến mọi service thành enabled/active. Nó cần cách đọc có căn cứ và biết giới hạn.

## 14. Tình huống tổng hợp

Đây là dữ liệu giả định. Không tạo cấu hình lỗi hoặc restart một service thật để mô phỏng ca.

### Bối cảnh

Snap lab-stack trên một máy Ubuntu cung cấp ba system service:

```text
Service            Startup   Current   Notes
lab-stack.api      enabled   inactive  -
lab-stack.worker   disabled  active    -
lab-stack.cleanup  enabled   inactive  timer-activated
```

Nhóm vận hành yêu cầu:

- API phải phục vụ liên tục.
- Worker được start thủ công cho một đợt xử lý hiện tại và chưa được phép đổi policy khởi động.
- Cleanup chạy theo lịch; thời điểm khảo sát chưa tới lịch kế tiếp.

Snap đang ở version 6.0.4, revision 418, Tracking 6.0/stable.

Một change refresh đã Done lúc 09:10 UTC. Một người đã thử restart API lúc 09:12 UTC nhưng API lại thoát.

Log API trong khoảng 09:12:

```text
2026-12-15T09:12:04Z lab-stack.api[8120]: loading configuration
2026-12-15T09:12:04Z lab-stack.api[8120]: configuration error: unknown key at line 18
2026-12-15T09:12:04Z systemd[1]: snap.lab-stack.api.service: Main process exited, code=exited, status=1/FAILURE
2026-12-15T09:12:04Z systemd[1]: snap.lab-stack.api.service: Failed with result 'exit-code'.
```

Systemctl xác nhận unit API ở failed với Result=exit-code. Worker vẫn xử lý công việc theo log riêng.

Publisher cung cấp hướng dẫn sửa khóa cấu hình cũ ở dòng 18 cho version hiện tại. Không có bằng chứng lỗi interface, lỗi dung lượng hoặc lỗi kết nối Store trong ca này.

### Câu hỏi cần giải

1. Ba service nào cần được coi là có vấn đề chỉ từ dữ kiện đã cho?
2. Vì sao worker disabled nhưng active không mâu thuẫn?
3. Vì sao cleanup inactive chưa phải lý do restart?
4. Dòng nào là nguyên nhân cụ thể cần xử lý cho API?
5. Change refresh Done lúc 09:10 đã chứng minh API khỏe lúc 09:12 chưa?
6. Có nên restart cả lab-stack để xử lý API không?
7. Sau khi sửa cấu hình theo hướng dẫn, cần kiểm tra gì trước và sau một lần start/restart được phép?
8. Có lý do nào trong ca để đổi policy của worker, tắt confinement hoặc restart snapd không?
9. Nếu dùng --no-wait khi khởi động lại API, change ID trả về có đủ để báo thành công không?
10. Những trường nào cần có trong biên bản kết quả?

## 15. Tự đối chiếu tình huống tổng hợp

### Xét yêu cầu chức năng từng service

API không phục vụ dù phải chạy liên tục; kết hợp trạng thái failed và lỗi cấu hình, đây là sự cố có bằng chứng.

Worker đang active theo yêu cầu của đợt xử lý; Startup disabled phù hợp dữ kiện rằng nó được start thủ công và chưa được phép đổi policy. Không thêm --enable để “sửa” một trạng thái đúng chủ đích.

Cleanup đang inactive giữa các lịch chạy là điều có thể bình thường. Muốn đánh giá công việc đã đạt lịch trước hay chưa phải xem lịch và kết quả lần chạy, nhưng ca không cho bằng chứng cần giữ daemon active.

### Chọn lỗi gốc có thể hành động

Dòng unknown key at line 18 chỉ điều kiện cấu hình sai. Dòng exit-code là kết quả của lần chạy thất bại.

Hướng xử lý là đọc đúng hướng dẫn publisher cho version hiện tại, giữ bản cấu hình cần thiết theo quy trình vận hành, sửa đúng khóa và dùng phép kiểm tra cấu hình mà ứng dụng hỗ trợ nếu có.

Không có lệnh test cấu hình chung cho mọi snap, nên không tự sáng tạo một cờ --test rồi chạy trên app thật.

### Giữ phạm vi thao tác

Không có căn cứ restart worker hoặc cleanup. Restart cả snap có thể ngắt đợt xử lý worker mà không giúp giải quyết khóa cấu hình API.

Sau khi điều kiện cấu hình được sửa, một start/restart riêng lab-stack.api trong thời điểm đã được phép là phạm vi phù hợp cần đánh giá. Chọn thao tác cụ thể theo trạng thái và quy trình app.

Không tắt confinement hoặc restart snapd: ca không có bằng chứng nguyên nhân ở những lớp đó.

### Kiểm chứng qua ba lớp

Nếu thao tác trả change ID, theo task đến kết quả cuối. Sau đó đọc lại Startup/Current của API và trạng thái unit nếu cần.

Đọc log từ lần khởi động mới để xác nhận không còn lỗi dòng 18; tiếp tục kiểm tra API bằng endpoint hoặc công cụ trạng thái đã được quy định.

Không báo “đã sửa” chỉ từ Started hoặc một change Done. Báo kết quả thực tế và phạm vi kiểm tra, chẳng hạn API trả health đúng nhưng chưa chạy kiểm thử nghiệp vụ ghi dữ liệu.

Biên bản nên giữ version/revision, thời điểm, thay đổi cấu hình có ý nghĩa, thao tác đúng service, kết quả change, trạng thái sau cùng và chức năng đã kiểm chứng.

## 16. Các ca ngắn độc lập

### Ca A: Chỉ muốn dừng tạm nhưng dùng --disable

Một quản trị viên muốn dừng API trong đợt bảo trì, dự định khởi động lại theo policy cũ sau đó. Họ chọn stop --disable mà chưa có yêu cầu thay policy.

**Câu hỏi:** Tác động nào vượt mục tiêu tạm dừng?

**Tự đối chiếu:** --disable thay cả chính sách khởi động liên quan. Cần chọn thao tác theo mục tiêu và kiểm tra Startup sau cùng. Không coi mọi stop là tương đương.

### Ca B: Reload không được app hỗ trợ

Ứng dụng không khai báo reload-command. Nhóm dùng snap restart --reload vì tin nó tuyệt đối không ngắt process.

**Câu hỏi:** Niềm tin này đúng không?

**Tự đối chiếu:** Không. Thao tác có thể fallback restart. Cần hiểu hỗ trợ thực tế và tính tác động gián đoạn trước khi chạy.

### Ca C: Ctrl+C trong cửa sổ theo log

Người học đang chạy snap logs -f cho API, rồi Ctrl+C. Họ báo đã stop API.

**Câu hỏi:** Đã dừng cái gì?

**Tự đối chiếu:** Chương trình theo dõi log ở terminal. Không có yêu cầu stop service được gửi chỉ từ thao tác dừng viewer này. Đọc lại trạng thái nếu cần xác nhận.

### Ca D: Root và user nhìn hai trạng thái khác

User thường thấy user service active. Root dùng truy vấn mặc định lại thấy thông tin enablement khác và kết luận user nhầm.

**Câu hỏi:** Cần xác minh điều gì trước?

**Tự đối chiếu:** Danh tính gọi, scope và tùy chọn --user/--global. Không so trạng thái một phiên với policy toàn cục như cùng một đại lượng.

### Ca E: Không có log trong boot hiện tại

Sự cố xảy ra trước reboot. Lệnh journalctl -b của boot hiện tại không có lỗi tương ứng.

**Câu hỏi:** Có thể kết luận sự cố chưa từng xảy ra không?

**Tự đối chiếu:** Không. Cần xác định boot/thời điểm và dữ liệu journal còn lưu. -b hiện tại đã giới hạn phạm vi; retention có thể làm lịch sử không còn.

### Ca F: Tên app không phải service

Snap chứa một lệnh client tương tác. Snap logs cho tên app báo nó không phải service.

**Câu hỏi:** Có nên tạo unit thủ công để dùng snap logs không?

**Tự đối chiếu:** Không. Xác định cơ chế log/đầu ra của app. Chạy app để tái hiện là hành động thật cần hiểu tác dụng, không phải cách sửa truy vấn service.

### Ca G: Done nhưng endpoint còn lỗi

Change restart Done và service active, nhưng endpoint đã xác định vẫn trả lỗi kết nối database.

**Câu hỏi:** Mục tiêu phục hồi hoàn tất chưa?

**Tự đối chiếu:** Chưa. Lớp quản lý process đạt nhưng chức năng còn lỗi. Điều tra dependency/database và log ứng dụng, không lặp restart để thay kết luận chức năng.

### Ca H: Chỉ thấy 10 dòng

Snap logs mặc định chỉ có những dòng kết thúc tiến trình, không có dòng cấu hình lỗi trước đó.

**Câu hỏi:** Bước đọc hợp lý tiếp theo là gì?

**Tự đối chiếu:** Tăng số dòng có giới hạn hoặc truy vấn journal theo unit và khoảng thời gian của lần chạy. Không đoán nguyên nhân từ dòng tổng kết.

### Ca I: Dùng lệnh restart snapd để sửa một API

Snap CLI và daemon quản lý vẫn hoạt động, chỉ API có lỗi cú pháp cấu hình rõ ràng.

**Câu hỏi:** Vì sao restart snapd chưa phải bước đúng nguyên nhân?

**Tự đối chiếu:** Nó tác động bộ quản lý thay vì cấu hình API, có phạm vi rộng và không loại bỏ khóa cấu hình sai. Hướng điều tra đã có ở app log.

## 17. Mẫu biên bản vận hành

Một bản ghi đủ ngắn nhưng dùng lại được:

```text
Thời điểm và môi trường:
Snap/instance:
Version, revision, tracking:
Service đầy đủ:
System/user scope và user liên quan:
Yêu cầu chức năng:
Startup / Current / Notes trước thao tác:
Unit và kết quả chi tiết nếu đã đọc:
Nguồn log, boot và khoảng thời gian:
Thông báo nguyên nhân có căn cứ:
Change/task liên quan:
Thao tác và phạm vi thực tế:
Startup / Current sau thao tác:
Log của lần chạy mới:
Phép kiểm tra chức năng và kết quả:
Điều còn thiếu hoặc cần theo dõi:
```

Khi gửi log, giữ timestamp, service, version/revision và thông báo kỹ thuật cần thiết. Bỏ token, mật khẩu, cookie, payload người dùng và dữ liệu nội bộ không liên quan.

Không xóa log trước khi hoàn tất thu thập bằng chứng. Không bật mức debug có thể ghi bí mật rồi quên trả về chính sách phù hợp.

## 18. Câu hỏi tự kiểm tra

1. Vì sao snap đã cài không chứng minh mọi app của nó là service?
2. Vì sao nên đọc snap services trước khi chọn tên cho lệnh start/stop?
3. Startup disabled, Current active có thể xuất hiện trong tình huống hợp lệ nào?
4. Vì sao inactive của timer-activated service không tự là lỗi?
5. Start khác start --enable ở mục tiêu nào?
6. Vì sao stop --disable có thể vượt phạm vi một lần dừng tạm?
7. Restart --reload có cam kết không restart không?
8. Vì sao snap logs trống chưa đủ chứng minh ứng dụng không lỗi?
9. Khi nào cần journal của snapd thay vì chỉ journal app?
10. Vì sao change Done và process active vẫn cần phép kiểm tra chức năng?
11. Khi đọc user service, vì sao danh tính người gọi và --user/--global quan trọng?
12. Một báo cáo lỗi cần giữ những dữ kiện nào để người sau nối đúng lần chạy?

Quản lý service Snap hiệu quả bắt đầu từ **đúng đối tượng, đúng scope và đúng thời điểm**. Chọn thao tác theo mục tiêu, đọc log để hiểu nguyên nhân, rồi kiểm chứng chức năng mà hệ thống thực sự phải cung cấp.
