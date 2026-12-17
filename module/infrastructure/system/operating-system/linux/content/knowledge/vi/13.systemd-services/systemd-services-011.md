# Chẩn đoán lỗi phụ thuộc và dịch vụ không khởi động

Khi một service báo “dependency failed”, lỗi có thể nằm ở một mount hoặc helper khác chứ chương trình chính chưa từng được thực thi. Khi service hiện activating quá lâu, nó có thể đang chờ một job đứng trước, đang chờ readiness hoặc mắc lỗi ngay trong bước chuẩn bị.

Muốn sửa đúng, cần xác định **thao tác nào thất bại, unit nào gây ra nó và bước thực thi đã đi đến đâu**. Không phải mọi trường hợp đều được giải quyết bằng enable, restart liên tục hoặc tăng timeout.

Bài học dùng Ubuntu với systemd. Các tên dịch vụ, tài khoản và đường dẫn tình huống là dữ liệu minh họa. Phần thực hành tạo ba user unit riêng chạy phép kiểm tra một marker tạm, không làm lỗi dịch vụ hệ thống.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lỗi nạp định nghĩa, lỗi dependency, lỗi thiết lập tiến trình và lỗi ứng dụng.
- Đọc quan hệ requirement khác ordering.
- Hiểu các trường hợp Requires, Wants, After, BindsTo và PartOf thường gặp.
- Lần từ unit báo lỗi đến dependency gây lỗi thực tế.
- Phân biệt condition bị bỏ qua, assertion/job lỗi và service failed.
- Dùng status, show, journal, list-jobs và công cụ phân tích đúng mục đích.
- Nhận biết lỗi readiness, timeout và start rate limit.
- Chọn một thay đổi dựa trên bằng chứng rồi kiểm chứng từ dependency đến chức năng cuối.

## 1. “Không khởi động” là một triệu chứng có nhiều tầng

Một yêu cầu start đi qua nhiều lớp:

```text
Tìm manager và unit
        |
Nạp định nghĩa cùng các drop-in
        |
Dựng transaction và các job liên quan
        |
Chờ ordering / dependency cần thiết
        |
Kiểm tra condition và các bước chuẩn bị
        |
Thực thi chương trình
        |
Đạt mốc startup theo Type
        |
Ứng dụng thực hiện chức năng
```

Một lỗi ở lớp đầu có thể khiến những lớp sau chưa hề xảy ra.

### Các nhóm cần phân biệt

| Nhóm | Dấu hiệu gợi ý | Câu hỏi tiếp theo |
|---|---|---|
| Sai manager hoặc unit | Không kết nối được manager, not-found | Đúng host, system/user scope và tên chưa? |
| Định nghĩa không nạp được | bad-setting, lỗi cú pháp | Tệp và drop-in nào có vấn đề? |
| Start job bị chặn/hủy | dependency, ordering cycle, conflict | Unit/job nào đứng trước hoặc xung đột? |
| Bị skip theo thiết kế | Condition không đạt | Điều kiện có phù hợp môi trường không? |
| Chuẩn bị tiến trình lỗi | CHDIR, USER, EXEC | Cwd, danh tính hoặc binary có dùng được không? |
| Ứng dụng trả lỗi | exit-code và log ứng dụng | Đối số, config, tài nguyên hoặc backend lỗi gì? |
| Startup không hoàn tất | timeout, chờ READY | Type và giao thức readiness có đúng không? |
| Bị chặn do thử quá nhiều | start-limit-hit | Lỗi trước đó là gì và nguồn retry nào còn hoạt động? |

Đừng chỉ nhìn dòng cuối. “Start request repeated too quickly” thường là hậu quả của những lần lỗi trước, không phải nguyên nhân khởi đầu.

## 2. Start job khác trạng thái service

Manager xếp một **job** để thực hiện yêu cầu như start hoặc stop. Job có kết quả của nó, trong khi unit có trạng thái vòng đời và dữ kiện thực thi riêng.

Ví dụ:

```text
A.service yêu cầu B.service khởi động trước.
B.service lỗi.
Start job của A bị kết thúc do dependency.
ExecStart của A chưa được chạy.
```

Trong tình huống này, không thể đọc mã tiến trình chính cũ của A như thể đó là mã lỗi của lần start vừa bị dependency chặn.

A có thể vẫn inactive thay vì tự chuyển sang failed do chương trình của nó, bởi chương trình chưa bắt đầu. Cần xem thông báo job, journal và trạng thái của B.

### Tại sao cần thời điểm?

Một unit có thể:

1. Đã chạy thành công trước đó.
2. Được dừng.
3. Có một yêu cầu start mới bị dependency chặn.
4. Vẫn còn một số dữ kiện lịch sử của lần thực thi trước.

Vì vậy, Result, ExecMainStatus, PID hoặc một dòng log phải được gắn với đúng thời điểm/lần thực thi.

Không lấy mọi giá trị trên màn hình hiện tại ghép thành một câu chuyện nếu chúng không thuộc cùng lần start.

### Trạng thái manager không phải sức khỏe nghiệp vụ

Ngay cả khi start job thành công và unit active, API vẫn có thể lỗi hoặc worker chưa xử lý được queue. Đó là tầng kiểm chứng cuối cần giữ riêng.

Mục tiêu chẩn đoán gồm:

```text
Manager đã chấp nhận và thực hiện start đúng?
                    |
Chương trình có chạy với đúng môi trường?
                    |
Chức năng ứng dụng có đạt yêu cầu?
```

## 3. Thu thập bằng chứng trước khi thay đổi

Với service giả định:

```bash
hostname
systemctl status report-api.service --no-pager --full
systemctl show report-api.service \
  -p Id -p LoadState -p ActiveState -p SubState \
  -p Result -p MainPID -p InvocationID \
  -p FragmentPath -p DropInPaths
```

Ở user scope, thêm `--user` nhất quán cho systemctl và dùng journalctl tương ứng.

Ghi:

- Host và phạm vi manager.
- Tên unit đầy đủ, gồm instance nếu có.
- Thời điểm start có vấn đề.
- Thông báo lệnh đã trả.
- Định nghĩa và những thay đổi vừa được áp dụng.
- Những unit phụ thuộc được nhắc đến.
- Những thao tác đã thử, nếu có.

### Xem những lỗi đang được giữ

```bash
systemctl --failed --no-pager
```

Danh sách giúp tìm manh mối nhưng không tự chỉ thứ tự nguyên nhân. Một lỗi mount có thể làm nhiều service khác bị ảnh hưởng; không phải mọi dòng là một sự cố độc lập cần restart.

Ngược lại, một start job thất bại do dependency hoặc một condition skip không nhất thiết làm service đích xuất hiện như một service failed.

### Lấy journal đúng boot và khoảng thời gian

```bash
journalctl -b -u report-api.service \
  --since "2026-12-15 09:00:00" \
  --until "2026-12-15 09:10:00" \
  -o short-monotonic --no-pager
```

Mốc thời gian trong lệnh là ví dụ. Thay bằng khoảng thực tế của sự cố.

`short-monotonic` hữu ích để đọc thứ tự tương đối trong một boot. Khi điều tra lỗi boot trước, chọn boot tương ứng thay vì mặc định chỉ nhìn boot hiện tại.

Có thể xem các boot mà journal đang có:

```bash
journalctl --list-boots
```

Không có log trong khoảng lọc có thể do quyền, dữ liệu đã bị xoay hoặc chọn sai boot. Nó chưa chứng minh chương trình không từng được start.

### Chưa reset-failed ngay

Reset-failed là thao tác thay trạng thái và các bộ đếm phù hợp, không phải truy vấn chỉ đọc. Trước hết giữ lại thông báo, log và timeline cần thiết.

Nó không xóa mọi journal, nhưng nếu dùng ngay rồi thử liên tục, bạn có thể làm khó việc xác định điều gì đã xảy ra trước tiên.

Không reboot chỉ để “xem có hết lỗi không” khi chưa hiểu một dependency cục bộ; reboot thay cả vòng đời và có thể làm mất những manh mối hiện tại.

## 4. Requirement và ordering là hai trục khác nhau

### Wants và Requires: kéo unit nào vào?

Giả định A có:

```ini
[Unit]
Wants=B.service
```

Khi A được start, manager cố kéo B vào cùng giao dịch phù hợp. B lỗi không tự làm mọi start của A thất bại theo nghĩa một dependency bắt buộc.

Nếu thay bằng:

```ini
[Unit]
Requires=B.service
```

quan hệ mạnh hơn. Tuy vậy, riêng Requires không tự định nghĩa đầy đủ thứ tự start.

### After và Before: sắp thứ tự job thế nào?

```ini
[Unit]
After=B.service
```

nói về ordering nếu các job liên quan xuất hiện. Nó không tự start B chỉ vì A có dòng này.

Vì vậy:

```text
After=B.service
        không tự đồng nghĩa
“B luôn được khởi động bởi A”
```

Tương tự, Requires không tự đồng nghĩa “A luôn đợi B xong startup”.

### Một bộ đôi phổ biến

Nếu A thực sự cần B start thành công trước:

```ini
[Unit]
Requires=B.service
After=B.service
```

Trong trường hợp B activation thất bại và ordering tương ứng có hiệu lực, A không được start theo giao dịch đó.

Nếu B chỉ là một thành phần hỗ trợ có thể thiếu:

```ini
[Unit]
Wants=B.service
After=B.service
```

A đợi startup của B được xử lý theo thứ tự, nhưng lỗi của B không tự mang cùng ràng buộc như Requires.

### Bảng suy luận nhanh

| Cấu hình trong A | Có kéo B vào khi start A? | Có đặt A sau B? |
|---|---|---|
| `After=B.service` | Không chỉ nhờ dòng này | Có, khi job liên quan tồn tại |
| `Wants=B.service` | Có ý định kéo B | Không chỉ nhờ dòng này |
| `Requires=B.service` | Có requirement mạnh | Không chỉ nhờ dòng này |
| `Wants=B.service` + `After=B.service` | Có | Có |
| `Requires=B.service` + `After=B.service` | Có | Có |

Những quan hệ này được định nghĩa trong [systemd.unit — dependency settings](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Wants=).

### Đọc đúng chiều

Nếu cấu hình ở A ghi:

```ini
Requires=B.service
After=B.service
```

thì A yêu cầu B và A được xếp sau B. Không đảo chiều thành B yêu cầu A.

Khi show B, bạn có thể thấy thuộc tính ngược như RequiredBy hoặc Before trỏ về A. Đó là góc nhìn ngược của quan hệ, không nhất thiết là dòng được viết trực tiếp trong tệp B.

Để tránh sơ đồ mơ hồ, ghi nhãn trên cạnh:

```text
A.service --Requires--> B.service
A.service --After-----> B.service
```

Hai cạnh có ý nghĩa khác nhau dù cùng nối hai unit.

## 5. Requires không tự là một giao thức health check

Giả sử B có Type=simple và chương trình được thực thi rồi cần thêm 20 giây để phục vụ request. Mốc startup manager sử dụng không tự bao gồm việc mọi backend đã sẵn sàng.

A được xếp sau B vẫn có thể gặp connection refused hoặc lỗi ứng dụng nếu B chưa thực sự cung cấp chức năng mà A cần.

### Mốc readiness phụ thuộc Type

| Type hoặc cơ chế | Cần kiểm tra |
|---|---|
| `simple` | Chương trình có thể được coi start rất sớm, trước readiness ứng dụng |
| `exec` | Đã exec thành công chưa, nhưng chưa tự kiểm tra mọi chức năng |
| `notify` | Chương trình có gửi thông báo READY đúng giao thức không? |
| `oneshot` | Những lệnh startup đã hoàn tất chưa? |
| `forking` | Tiến trình cha/con và việc xác định main process có đúng thiết kế không? |

After chờ mốc startup theo manager, không tự thêm một request kiểm tra DB hoặc API.

### Requires không bảo đảm B luôn active khi A còn chạy

Một dependency có thể bị skip do condition, tự hoàn tất hoặc đổi trạng thái theo kiểu unit của nó. Không đọc Requires như một lời khẳng định liên tục “B phải luôn chạy”.

Nếu thiết kế cần ràng buộc vòng đời mạnh hơn, phải xem quan hệ như BindsTo kết hợp ordering và hành vi ứng dụng. Đừng thay đổi loại dependency trước khi xác định đúng yêu cầu.

### Ứng dụng vẫn cần xử lý mất kết nối sau startup

Dù startup đã được xếp đúng, backend có thể mất sau đó. Ordering lúc boot không thay thế timeout, retry có giới hạn, backoff hoặc xử lý lỗi ở ứng dụng.

Thêm một sleep cố định có thể che đua trên máy thử rồi lại lỗi trên máy chậm. Ưu tiên một mốc readiness hoặc kiểm tra điều kiện phù hợp với thiết kế thay vì dựa vào số giây đoán.

## 6. Những quan hệ khác thường xuất hiện khi chẩn đoán

| Quan hệ trong A | Ý nghĩa cần nhớ |
|---|---|
| `Requisite=B` | Yêu cầu B đã sẵn ở trạng thái phù hợp; không tự start B như Requires |
| `BindsTo=B` | Ràng buộc vòng đời mạnh hơn; thường xem cùng After |
| `PartOf=B` | Truyền một số thao tác stop/restart từ B đến A theo một chiều |
| `Conflicts=B` | Hai unit có quan hệ loại trừ theo quy tắc giao dịch |
| `RequiresMountsFor=/path` | Thêm requirement và ordering với các mount cần cho đường dẫn |

Chỉ dùng các mô tả này như bản đồ đọc. Các ngoại lệ và propagation chi tiết phải được đối chiếu theo tài liệu khi thay đổi cấu hình.

### PartOf không tự kéo B vào

Nếu A PartOf B, không suy rằng start A sẽ start B hoặc start B luôn start A. Cơ chế này hướng tới truyền stop/restart theo chiều quy định, khác một requirement startup.

### Conflicts có thể tạo một stop có chủ đích

Nếu một unit dừng ngay khi một unit khác start, xem Conflicts và dependency ngược. Không mặc định đó là crash của ứng dụng.

Xem cả ordering: quan hệ xung đột và thứ tự stop/start cũng là những khía cạnh khác nhau.

### Dependency không chỉ đến từ dòng bạn vừa viết

Nguồn quan hệ có thể gồm:

- Unit chính.
- Drop-in.
- Những liên kết .wants hoặc .requires.
- Dependency tự động từ kiểu unit.
- Cấu hình đường dẫn tạo quan hệ với mount.
- Các unit generated hoặc cấu hình của manager.

Một service dùng WorkingDirectory trên một mount riêng có thể chịu dependency mount ngay cả khi tệp chính không có một dòng Requires mount rõ ràng.

Đọc cấu hình hợp nhất cùng thuộc tính manager để hiểu đồ thị thực tế.

## 7. Lần ngược từ thông báo dependency

Giả định:

```text
report-api.service
    Requires=report-prepare.service
    After=report-prepare.service

report-prepare.service
    RequiresMountsFor=/srv/report
```

Khi report-api không start, cần đi theo chuỗi thay vì chỉ đọc log API.

### Bước 1: đọc dependency của đích

```bash
systemctl show report-api.service \
  -p Requires -p Wants -p Requisite -p BindsTo \
  -p After -p Before -p Conflicts
systemctl list-dependencies report-api.service --all
```

List-dependencies giúp xem quan hệ kéo/ràng buộc theo nhóm được công cụ hỗ trợ. Nó không thay một phép xem mọi ordering edge.

Đọc ordering riêng khi cần:

```bash
systemctl list-dependencies report-api.service --after --all
```

Lệnh này nhìn theo những unit được xếp trước thông qua After. Không đổi nghĩa thành “những unit A sẽ start sau khi A chạy”.

### Bước 2: hỏi unit được nhắc đến

```bash
systemctl status report-prepare.service --no-pager --full
systemctl show report-prepare.service \
  -p LoadState -p ActiveState -p SubState -p Result \
  -p ExecMainCode -p ExecMainStatus \
  -p ConditionResult -p AssertResult
```

Nếu helper lại có dependency, tiếp tục lần đến chỗ có bằng chứng lỗi thực tế.

Không dừng ở một dòng “dependency failed” thứ hai rồi gọi đó là nguyên nhân gốc. Nó có thể tiếp tục là hậu quả của một mount/device nằm trước.

### Bước 3: ghép timeline của các unit liên quan

```bash
journalctl -b -u report-api.service \
  -u report-prepare.service -u srv-report.mount \
  -o short-monotonic --no-pager
```

Tên mount trong lệnh là ví dụ cho chuỗi giả định. Thay bằng unit thật đã xác nhận.

Một timeline minh họa:

```text
+30.000  srv-report.mount bắt đầu
+60.000  srv-report.mount lỗi do nguồn mount không dùng được
+60.010  start job của report-prepare.service kết thúc vì dependency
+60.020  start job của report-api.service kết thúc vì dependency
```

Ba thông báo không có cùng vai trò:

- Lỗi mount là nơi cần tiếp tục điều tra tài nguyên.
- Lỗi helper và API là propagation của giao dịch trong tình huống.
- Binary API có thể chưa hề được thực thi.

### Bước 4: xem tác động theo chiều ngược

```bash
systemctl list-dependencies srv-report.mount --reverse --all
```

Chiều ngược giúp hiểu những unit nào đang được manager biết có quan hệ phụ thuộc với mount.

Danh sách không phải một kiểm kê hoàn chỉnh mọi phần mềm trong hệ thống. Một số unit chưa được nạp hoặc những phụ thuộc ở cấp ứng dụng không thể hiện đầy đủ ở đó.

Dùng kết quả để xác định phạm vi thay đổi, không làm lý do restart mọi dòng xuất hiện.

### Bước 5: nêu nguyên nhân có bằng chứng

Một kết luận có thể kiểm chứng:

> Trong lần start lúc 09:05, API chưa chạy ExecStart. Mount dữ liệu không hoàn tất; helper bị chặn bởi dependency và API bị chặn sau helper. Cần xác định nguyên nhân nguồn mount không dùng được trước khi thử lại API.

Kết luận này cụ thể hơn “systemd không start được API” và định hướng đúng bước tiếp theo.

Các lựa chọn xem quan hệ và job được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 8. Khi job vẫn đang chờ

Nếu lệnh start chưa hoàn tất hoặc service đang activating, xem những job hiện có:

```bash
systemctl list-jobs --no-pager
systemctl list-jobs --after --before --no-pager
```

Tùy phiên bản, đầu ra có thể cho thêm các job đang chờ nhau.

Các khả năng khác nhau:

| Quan sát | Hướng xác minh |
|---|---|
| Job API đợi mount | Mount có chờ thiết bị, mạng hoặc thao tác nào? |
| Job đợi helper | Helper có tiến độ và deadline phù hợp không? |
| Service đã có process nhưng activating | Type có đợi notify, bus name hoặc bước post-start không? |
| Nhiều job xung đột hoặc bị thay | Có tác nhân khác đang start/stop cùng nhóm unit không? |
| Giao dịch báo cycle | Những ordering edge nào tạo vòng? |

Không suy mọi trạng thái chờ là deadlock. Một mount hoặc initialization có thể đang hoạt động bình thường trong deadline.

### Mã thoát của client không kể hết vòng đời job

Nếu công cụ được gọi với tùy chọn không chờ, việc client trả về không có nghĩa service đã active.

Ngược lại, mất kết nối SSH khi một start đang được manager xử lý cũng không tự cho biết job đã bị hủy. Khi quay lại, đọc manager và log thay vì phát lệnh start/restart mới theo phản xạ.

### Hủy job khác dừng unit

Một thao tác hủy job đang chờ không đồng nghĩa hoàn tác mọi phần đã được giao dịch thực hiện. Những dependency đã start có thể vẫn còn, và ứng dụng có thể đã tạo dữ liệu.

Trước khi can thiệp, xem hiện trạng và ảnh hưởng. Bài không dùng hủy toàn bộ hàng job như một phép thử chẩn đoán.

## 9. Condition, assertion và ExecCondition

### Condition không đạt có thể là skip bình thường

Ví dụ:

```ini
[Unit]
ConditionPathExists=/etc/report/feature-enabled
```

Nếu đường dẫn không có, unit có thể được bỏ qua. Đây có thể là hành vi chủ đích cho một tính năng tùy môi trường, không phải chương trình crash.

Một condition không đạt không tự làm unit chuyển sang failed. Cần đọc ConditionResult và log đúng lần yêu cầu.

Nếu A Requires B và B bị skip do Condition không đạt, không coi đó luôn giống B ExecStart trả lỗi. Chỉ Requires không tự làm điều kiện của B thành một health gate bắt buộc cho A.

### Assertion làm start job lỗi, vẫn khác service process crash

Một Assert không đạt có thể làm start job thất bại và có thông báo rõ hơn, nhưng không tự có nghĩa unit đã chạy chương trình rồi chuyển failed.

Vì vậy, phân biệt:

```text
Condition không đạt -> skip theo điều kiện
Assert không đạt    -> start job bị lỗi theo assertion
Chương trình lỗi    -> có bằng chứng bước thực thi tương ứng
```

Hành vi condition/assert và ảnh hưởng đến unit state được mô tả trong [systemd.unit — Conditions and Asserts](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html#Conditions%20and%20Asserts).

### Đừng tạo file giả chỉ để condition thành true

Nếu một condition kiểm tra thiết bị, cấu hình hoặc dữ liệu bắt buộc, tạo một file rỗng cho qua có thể làm ứng dụng chạy với giả định sai.

Cần hỏi:

- Điều kiện đại diện yêu cầu gì?
- Dữ kiện thực tế có đáp ứng không?
- Tính năng có nên bị skip ở máy này không?
- Điều kiện trong unit có sai đường dẫn hoặc sai môi trường không?

Sửa biểu thức hoặc chuẩn bị đúng tài nguyên khi có căn cứ, không chỉ làm phép kiểm tra trả true.

### ExecCondition chạy một lệnh, có quy tắc riêng

ExecCondition có thể dùng một chương trình kiểm tra trước các bước start. Một số mã trả về làm phần start còn lại bị bỏ qua mà không đánh dấu failed; mã hoặc kiểu kết thúc khác có thể làm unit failed.

Không gộp mọi kết quả khác 0 của ExecCondition thành cùng ý nghĩa với ExecStartPre lỗi.

Nếu gặp nó trong cấu hình, đọc lệnh, mã kết thúc và tài liệu theo phiên bản. Đừng thay bằng dấu bỏ qua lỗi để ép chương trình chính chạy khi chưa hiểu điều kiện.

## 10. Định nghĩa có nạp được không?

Đọc:

```bash
systemctl cat report-api.service
systemctl show report-api.service \
  -p LoadState -p FragmentPath -p DropInPaths
```

Phân biệt:

| Dữ kiện | Điều cần xác minh |
|---|---|
| `not-found` | Tên, instance, scope và nơi cài unit |
| `masked` | Unit có đang bị chặn kích hoạt theo chủ đích không? |
| `bad-setting` hoặc cảnh báo parse | Dòng nào sai, sai section hay không được phiên bản hỗ trợ? |
| Tệp trên đĩa mới hơn cấu hình manager | Đã daemon-reload sau thay định nghĩa chưa? |
| Cấu hình hiện tại khác tệp chính | Drop-in, alias hoặc nguồn generated nào có hiệu lực? |

Một số option không được hỗ trợ có thể bị cảnh báo rồi bỏ qua, thay vì làm toàn bộ unit không nạp. Cần đọc warning, không chỉ xem LoadState=loaded.

### Verify giúp phát hiện một số lỗi trước start

Với đúng unit file đang xét:

```bash
systemd-analyze verify /etc/systemd/system/report-api.service
```

Nếu unit nằm ở nguồn khác, dùng đúng tệp hoặc tập tệp cần kiểm tra.

Verify có thể phát hiện một số lỗi parser, dependency, ordering hoặc executable. Nó không thực hiện một giao dịch nghiệp vụ của ứng dụng, không chứng minh quyền và remote backend sẽ đúng lúc start.

Không dùng kết quả “verify không báo lỗi” như một phép chứng nhận service chắc chắn hoạt động.

### Ordering cycle

Ví dụ logic:

```text
A After B
B After C
C After A
```

Nếu những job này cùng tham gia giao dịch phù hợp, thứ tự yêu cầu tạo vòng.

Systemd có thể báo ordering cycle, loại một job để phá vòng trong một số giao dịch hoặc từ chối giao dịch khi không thể giải quyết theo quy tắc.

Cần đọc log để biết cạnh và job nào thật sự tham gia, không chỉ vẽ vòng trên mọi unit đang cài.

Hướng xử lý:

1. Xác định thứ tự startup thật sự cần.
2. Tìm edge trực tiếp, ngầm hoặc drop-in tạo vòng.
3. Loại hoặc sửa quan hệ không đúng yêu cầu.
4. Kiểm tra lại giao dịch.
5. Xác minh chức năng sau khi startup.

Không dùng chế độ bỏ qua dependency làm cách sửa lâu dài. Nó làm mất những đảm bảo bạn đang cần kiểm chứng.

Các công cụ verify và giới hạn của phân tích startup có trong [systemd-analyze](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html).

## 11. Mount và mạng: dependency có thể đúng nhưng tài nguyên vẫn lỗi

### Mount: xem đúng filesystem cần cho ứng dụng

Khi log chỉ về một mount:

```bash
systemctl status srv-report.mount --no-pager --full
findmnt --target /srv/report
```

Lệnh findmnt cho biết filesystem đang bao phủ đường dẫn ở thời điểm đọc. Nếu mount dữ liệu dự kiến chưa xuất hiện, đường dẫn có thể đang nằm trên filesystem cha; điều đó không có nghĩa đúng volume dữ liệu đã sẵn sàng.

Cần đối chiếu:

- Mountpoint dự kiến.
- Nguồn mount hoặc định danh thiết bị.
- Cấu hình mount/fstab có hiệu lực.
- Thiết bị, mạng hoặc dịch vụ cung cấp nguồn.
- Log lỗi mount trong đúng khoảng thời gian.

Không chỉ mkdir một đường dẫn để làm service start nếu nó phải chứa dữ liệu của volume khác. Ứng dụng có thể ghi nhầm vào filesystem gốc khi mount thật chưa có.

### RequiresMountsFor không tạo dữ liệu nghiệp vụ

Nó biểu diễn dependency với các mount cần cho đường dẫn. Nó không kiểm tra schema dữ liệu, phiên bản file hoặc nội dung đúng nghiệp vụ.

Nếu cấu hình mount đã mất hoặc đường dẫn không trỏ tới volume dự kiến, phải giải quyết cấu hình tài nguyên thay vì gỡ dependency cho service chạy tiếp.

### Network target không phải phép kiểm tra Internet

After=network.target không bảo đảm mọi giao diện đã có địa chỉ, DNS dùng được hoặc database từ xa sẵn sàng.

Network-online.target là điểm đồng bộ startup liên quan “online” theo network manager và cơ chế wait-online thực tế. Nó cũng không phải một health monitor liên tục của mọi endpoint.

Nếu ứng dụng cần đồng bộ startup với mạng theo thiết kế, có thể cần các quan hệ tương ứng, nhưng vẫn phải xử lý mất kết nối và backend chưa sẵn sàng ở cấp ứng dụng.

### Không thêm network-online vào mọi service

Một service chỉ bind socket nghe có thể không cần chờ cùng điều kiện với một client bắt buộc truy cập tài nguyên mạng từ đầu.

Thêm chờ không cần thiết có thể làm boot chậm, còn thêm target sai vẫn không sửa được DNS hoặc credential của backend.

Đối chiếu vai trò của service và yêu cầu kết nối thật. Tài liệu về các mốc mạng giải thích sự khác biệt trong [Network Configuration Synchronization Points](https://systemd.io/NETWORK_ONLINE/).

## 12. Lỗi trước và sau khi exec

Nếu dependency đã qua nhưng service vẫn lỗi, xác định bước thực thi.

### Một số manh mối trước exec

| Dấu hiệu | Hướng xem |
|---|---|
| `200/CHDIR` | Cwd, quyền đi qua đường dẫn, mount và namespace |
| `203/EXEC` | Binary/interpreter, quyền thực thi, loader, định dạng |
| `216/GROUP` | Thiết lập group credentials |
| `217/USER` | Thiết lập user credentials hoặc yếu tố user namespace liên quan |
| Lỗi EnvironmentFile | Đường dẫn, nội dung và quyền manager đọc nguồn env |

Những mã này cần được đọc cùng “failed at step” và log. Một mã có thể có nhiều nguyên nhân; không đoán chỉ từ tên ngắn.

Nếu chương trình chưa exec, thay đổi timeout request của API không giải quyết đúng lớp lỗi.

### Ứng dụng đã chạy rồi lỗi

Nếu log có dòng của ứng dụng:

```text
unknown argument: --queue-name
configuration file could not be parsed
database authentication failed
address already in use
```

thì cần xem cấu hình/argv/tài nguyên tại lớp ứng dụng. Thêm Requires hoặc đổi After không tự sửa một đối số không hợp lệ.

Kiểm tra môi trường service khác terminal:

- User và supplementary groups.
- WorkingDirectory.
- Tệp env và những biến được ứng dụng dùng.
- Đường dẫn binary/interpreter.
- Cách quote đối số.
- Sandbox hoặc namespace.
- Quyền tệp, socket và mount.

Thông tin mã thiết lập tiến trình được mô tả trong [systemd.exec — Process Exit Codes](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Process%20Exit%20Codes).

### Các bước pre/post cũng có thể làm startup thất bại

ExecStartPre lỗi có thể ngăn ExecStart. ExecStartPost lỗi có thể làm quy trình startup không hoàn tất dù chương trình chính từng được gọi.

Đừng chỉ xem ExecMainStatus rồi bỏ qua các bước này. Đọc toàn bộ cấu hình và journal để biết lệnh nào thật sự trả lỗi.

Không đặt một daemon chạy nền lâu dài trong ExecStartPre rồi trông chờ nó tồn tại như dependency. Những bước chuẩn bị có vòng đời và quy tắc riêng.

## 13. Timeout, readiness và giới hạn retry

### Có process nhưng chưa đạt startup

Một service Type=notify có thể exec được và tiếp tục chạy nhưng không gửi READY đúng. Khi đó manager có thể còn chờ cho đến deadline.

Một service oneshot có thể mắc ở bước initialization. Một ExecStartPost có thể chờ tài nguyên ngoài.

Đọc:

```bash
systemctl show report-api.service \
  -p Type -p ActiveState -p SubState \
  -p TimeoutStartUSec -p MainPID
```

Kiểm tra process, log và giao thức ứng dụng trong cùng khoảng. Không coi mọi timeout là lỗi dependency.

### Tăng timeout chỉ khi hiểu công việc đang chờ

Nếu startup thật sự cần thời gian dài có tiến độ, deadline cũ có thể không phù hợp. Nhưng nếu chương trình không bao giờ gửi notify hoặc đang đợi một tài nguyên sai, tăng timeout chỉ kéo dài thời gian nhận lỗi.

Cần xác định:

- Bước nào đang chờ?
- Có tiến độ hay không?
- Điều kiện hoàn tất là gì?
- Chọn deadline mới dựa trên dữ kiện nào?
- Nếu đến hạn vẫn không hoàn tất thì xử lý ra sao?

### Start-limit-hit thường là lớp cuối

Ví dụ timeline:

```text
Lần 1: config thiếu -> chương trình thoát
Lần 2: restart -> cùng lỗi
Lần 3: restart -> cùng lỗi
...
Manager chặn start thêm theo rate limit
```

Sửa bằng cách tăng StartLimitBurst sẽ không tạo ra tệp cấu hình thiếu.

Rate limit có thể áp dụng cả các lần start thủ công, không chỉ những lần do Restart. Vì vậy, bấm start liên tục cũng làm dữ kiện khó đọc hơn.

Sau khi sửa nguyên nhân, nếu counter còn chặn một lần thử có mục đích, dùng reset-failed trên đúng unit liên quan trong phạm vi được phép. Sau đó thực hiện một lần start và đọc lại kết quả.

Không reset-failed toàn hệ thống như một bước mặc định của mọi sự cố.

### Retry có thể đến từ nhiều nguồn

Ngoài Restart còn có socket, path, timer, dependency hoặc tác nhân bên ngoài.

Nếu bạn cần giữ service dừng trong lúc sửa, xác định các nguồn đó. Dừng riêng main process không tự ngăn activation mới.

Quy tắc startup theo Type, các bước Exec và timeout có trong [systemd.service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html).

## 14. Thực hành dependency bằng ba user unit riêng

Bài tạo một dependency kiểm tra marker và hai consumer:

```text
required consumer --Requires + After--> check helper
wanted consumer   --Wants + After-----> check helper
```

Helper chỉ chạy test xem marker có tồn tại. Consumer chỉ in một dòng vào journal. Không mở cổng và không xử lý dữ liệu ứng dụng.

Mục tiêu là thấy:

1. Helper thực thi rồi trả lỗi.
2. Consumer bắt buộc có thể chưa thực thi.
3. Consumer muốn helper nhưng không bắt buộc vẫn có thể chạy.
4. Sau khi chuẩn bị đúng marker, chuỗi bắt buộc khởi động thành công.

Dùng Ubuntu có user manager đang hoạt động, cùng một Bash, không cần sudo.

### Bước A: xác nhận công cụ và tên chưa dùng

```bash
test -x /usr/bin/test
test -x /usr/bin/echo

systemctl --user list-unit-files \
  dep-diagnosis-lab-check.service \
  dep-diagnosis-lab-required.service \
  dep-diagnosis-lab-wanted.service

systemctl --user list-units --all 'dep-diagnosis-lab-*.service'
```

Chỉ tiếp tục khi ba tên chưa thuộc unit sẵn có. Nếu có, chọn một tiền tố riêng và thay nhất quán trong cấu hình cùng lệnh bài.

Không dừng hoặc ghi đè unit cũ chỉ để làm bài.

Chuẩn bị:

```bash
lab_dir=$(mktemp -d /tmp/dependency-diagnosis.XXXXXX)
lab_unit_dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
lab_check="$lab_unit_dir/dep-diagnosis-lab-check.service"
lab_required="$lab_unit_dir/dep-diagnosis-lab-required.service"
lab_wanted="$lab_unit_dir/dep-diagnosis-lab-wanted.service"
```

Nếu mktemp thất bại hoặc lab_dir rỗng, dừng trước khi ghi. In và đối chiếu:

```bash
printf 'Thu muc: %s\nHelper: %s\nRequired: %s\nWanted: %s\n' \
  "$lab_dir" "$lab_check" "$lab_required" "$lab_wanted"
```

### Bước B: tạo helper kiểm tra marker

```bash
mkdir -p -- "$lab_unit_dir"

(
    set -o noclobber
    cat > "$lab_check" <<EOF
[Unit]
Description=Practice prerequisite marker check
StartLimitIntervalSec=30s
StartLimitBurst=5

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/test -f $lab_dir/allow
EOF
)
```

Trong lần đầu, tệp allow chưa tồn tại. Chương trình test sẽ trả khác 0. Đây là lỗi được tạo có chủ đích chỉ trong unit thực hành.

RemainAfterExit=yes giữ helper active sau lần kiểm tra thành công, để trạng thái thể hiện “bước chuẩn bị đã hoàn tất” trong bài.

### Bước C: tạo hai consumer

Chỉ tiếp tục nếu helper được ghi thành công:

```bash
(
    set -o noclobber
    cat > "$lab_required" <<'EOF'
[Unit]
Description=Practice required consumer
Requires=dep-diagnosis-lab-check.service
After=dep-diagnosis-lab-check.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/echo required-consumer-ran
EOF
)
```

Consumer thứ hai:

```bash
(
    set -o noclobber
    cat > "$lab_wanted" <<'EOF'
[Unit]
Description=Practice wanted consumer
Wants=dep-diagnosis-lab-check.service
After=dep-diagnosis-lab-check.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/bin/echo wanted-consumer-ran
EOF
)
```

Không có Install vì bài start thủ công. Không cần enable các unit để kiểm tra dependency.

Nếu ghi bị từ chối do tệp tồn tại, dừng và xác minh; không bỏ noclobber để ghi đè.

Kiểm tra định nghĩa:

```bash
systemd-analyze --user verify \
  "$lab_check" "$lab_required" "$lab_wanted"

systemctl --user daemon-reload
```

Verify không chạy test marker. Việc tệp allow chưa tồn tại là dữ kiện cho lần thực thi sắp tới, không tự là lỗi parser của unit.

### Bước D: start consumer có Requires

```bash
if systemctl --user start dep-diagnosis-lab-required.service; then
    printf 'Start tra thanh cong; can doi chieu ket qua that\n'
else
    lab_start_status=$?
    printf 'Start that bai theo kich ban, exit=%s\n' "$lab_start_status"
fi
```

Sau đó quan sát:

```bash
systemctl --user status \
  dep-diagnosis-lab-check.service \
  dep-diagnosis-lab-required.service \
  --no-pager --full

journalctl --user -b \
  -u dep-diagnosis-lab-check.service \
  -u dep-diagnosis-lab-required.service \
  -o short-monotonic --no-pager
```

Bằng chứng cần tìm:

- Helper đã gọi test và trả lỗi do marker thiếu.
- Start job của required consumer bị ảnh hưởng bởi dependency.
- Chưa có dòng required-consumer-ran của lần thử này.
- Consumer có thể inactive, không nhất thiết tự có mã lỗi của một tiến trình main vừa chạy.

Không yêu cầu màn hình phải có cùng mọi chi tiết định dạng ở mọi phiên bản. Tập trung vào chuỗi thực thi và thông báo tương ứng.

### Bước E: start consumer chỉ Wants helper

```bash
systemctl --user start dep-diagnosis-lab-wanted.service

systemctl --user status \
  dep-diagnosis-lab-check.service \
  dep-diagnosis-lab-wanted.service \
  --no-pager --full
```

Xem log:

```bash
journalctl --user -b \
  -u dep-diagnosis-lab-check.service \
  -u dep-diagnosis-lab-wanted.service \
  -o short-monotonic --no-pager
```

Trong điều kiện bài, helper vẫn có thể lỗi nhưng wanted consumer có thể in wanted-consumer-ran và giữ active (exited).

Đây là phép so sánh ngữ nghĩa requirement, không phải khuyến nghị đổi mọi Requires thành Wants để service “chạy được”. Nếu consumer thật không hoạt động được khi thiếu helper, bỏ ràng buộc chỉ chuyển lỗi xuống cấp ứng dụng.

Nếu bạn thử lại quá nhiều lần, helper có thể chạm start limit thay vì tiếp tục gọi test. Khi đó log sẽ khác bước dự kiến; ghi nhận đúng nguyên nhân và không phát thêm start liên tục.

### Bước F: tạo đúng điều kiện rồi phục hồi chuỗi bắt buộc

Tạo marker riêng của bài:

```bash
printf 'ready for practice\n' > "$lab_dir/allow"
```

Nếu cần xóa failed state/rate counter của helper sau khi đã quan sát lỗi:

```bash
systemctl --user reset-failed dep-diagnosis-lab-check.service
```

Start lại đúng required consumer:

```bash
systemctl --user start dep-diagnosis-lab-required.service
systemctl --user status \
  dep-diagnosis-lab-check.service \
  dep-diagnosis-lab-required.service \
  --no-pager
```

Đọc journal của cùng các unit để tìm dòng required-consumer-ran sau thời điểm tạo marker.

Kỳ vọng:

- Test thấy marker và hoàn tất thành công.
- Helper active (exited) theo cấu hình.
- Consumer được thực thi và active (exited).
- Không cần enable hoặc thay Requires để đạt kết quả.

Sửa nguyên nhân trong tình huống là chuẩn bị marker đúng thiết kế, không phải reset-failed tự tạo ra thành công.

### Bước G: dọn đúng phạm vi bài

Dừng các consumer rồi helper:

```bash
systemctl --user stop \
  dep-diagnosis-lab-required.service \
  dep-diagnosis-lab-wanted.service

systemctl --user stop dep-diagnosis-lab-check.service
```

Nếu bài còn failed state đã ghi nhận, có thể reset đúng các unit thực hành trước khi gỡ. Không reset-failed toàn user manager để dọn một bài.

Xác nhận các biến trỏ đúng những tệp mới, rồi gỡ:

```bash
rm -- "$lab_check" "$lab_required" "$lab_wanted"
systemctl --user daemon-reload

rm -- "$lab_dir/allow"
rmdir -- "$lab_dir"

unset lab_dir lab_unit_dir lab_check lab_required lab_wanted lab_start_status
```

Không xóa cả thư mục user unit. Nếu rmdir báo không rỗng, xem nội dung thuộc bài trước khi quyết định xử lý.

### Tự đối chiếu thực hành

| Lần thử | Helper | Consumer và bằng chứng |
|---|---|---|
| Required, marker thiếu | Test lỗi | Start bị dependency chặn; chưa có dòng echo của lần này |
| Wanted, marker thiếu | Test vẫn có thể lỗi | Consumer vẫn có thể echo theo quan hệ tùy chọn |
| Required, marker đã có | Test thành công | Consumer thực thi sau helper |
| Sau stop | Không còn trạng thái active được giữ | Các unit chỉ còn định nghĩa cho đến khi gỡ |

Hãy giải thích kết quả bằng requirement và ordering, không chỉ chép các từ active/failed.

## 15. Tình huống phân tích chuỗi lỗi

### A. Mount là nguyên nhân, API là hậu quả

Dữ kiện giả định:

```text
report-api.service:
    Requires=report-prepare.service
    After=report-prepare.service

report-prepare.service:
    RequiresMountsFor=/srv/report

Timeline cùng một boot:
09:00:00  nguồn volume dự kiến chưa xuất hiện
09:00:01  srv-report.mount bắt đầu
09:00:31  srv-report.mount thất bại
09:00:31  job của report-prepare.service có kết quả dependency
09:00:31  job của report-api.service có kết quả dependency

Không có log ứng dụng API ở lần start này.
```

**Đề bài**

1. Unit nào cần được điều tra tiếp trước tiên?
2. Có đủ căn cứ sửa binary API không?
3. Vì sao tạo thư mục /srv/report rồi bỏ requirement mount có thể sai?
4. Sau khi nguồn volume được khôi phục, cần kiểm chứng những bước nào?

**Tự đối chiếu**

1. Đi vào mount và nguồn volume, dựa trên lỗi thực tế trong timeline.
2. Chưa. API chưa có bằng chứng được thực thi; hiện tượng ở nó là dependency failure.
3. Ứng dụng có thể chạy trên thư mục của filesystem cha và ghi vào nơi thiếu dữ liệu volume dự kiến.
4. Xác nhận đúng volume được mount, helper đạt yêu cầu, API start được và chức năng dùng dữ liệu đúng. Đọc lại trạng thái sau từng mức, không chỉ thấy mount active.

### B. Chỉ có After nhưng helper không được kéo vào

Dữ kiện:

```ini
[Unit]
After=cache-prepare.service
```

API được start riêng. Trong tình huống, không có dependency khác kéo cache-prepare vào và helper chưa active.

**Đề bài**

1. After có tự start helper không?
2. Vì sao API có thể chạy mà chưa có phần chuẩn bị?
3. Có nên mặc định thêm Requires trong mọi trường hợp không?
4. Cần hỏi gì trước khi chọn quan hệ mới?

**Tự đối chiếu**

1. Không.
2. Ordering chỉ có ý nghĩa với những job liên quan; nó không tự tạo requirement startup.
3. Không. Nếu helper tùy chọn, Wants có thể đúng hơn; nếu thật sự bắt buộc, cần quan hệ và mốc thành công phù hợp.
4. API có hoạt động đúng khi thiếu helper không, helper phải hoàn tất ở mốc nào, và vòng đời hai bên phải liên hệ ra sao.

### C. Ordered nhưng backend chưa phục vụ

Dữ kiện:

- A Requires B và After B.
- B dùng Type=simple.
- Process B được tạo rất nhanh nhưng 15 giây sau mới mở API.
- A start ngay sau mốc manager coi B đã được start và kết nối bị từ chối.

**Đề bài**

1. Đây có nhất thiết là After bị bỏ qua không?
2. Vì sao thêm sleep 15 không phải bảo đảm tổng quát?
3. Những hướng thiết kế nào cần xem?
4. Nếu B lỗi kết nối sau một giờ, ordering startup có tự sửa không?

**Tự đối chiếu**

1. Không. Mốc startup của Type=simple không phải mốc API sẵn sàng.
2. Thời gian readiness có thể thay đổi theo tải, máy và tài nguyên.
3. Xem giao thức readiness mà B hỗ trợ, Type phù hợp, cơ chế kiểm tra startup có deadline và khả năng retry của A.
4. Không. Ứng dụng vẫn cần xử lý mất kết nối ở runtime.

### D. Condition bị skip

Dữ kiện:

```ini
[Unit]
ConditionPathExists=/etc/report/optional-feature
```

Tệp không có, unit bị skip và không có main process. Tính năng này được mô tả là tùy chọn theo môi trường.

**Đề bài**

1. Không có process có tự là crash không?
2. Có nên tạo tệp rỗng chỉ để unit start?
3. Cần kiểm tra gì nếu một service khác trông chờ tính năng này?
4. Có thể dựa vào Requires để luôn biến skip thành cùng loại lỗi với ExecStart failure không?

**Tự đối chiếu**

1. Không. Theo dữ kiện, đó là skip trước activation phù hợp điều kiện.
2. Chưa. Cần biết nội dung và ý nghĩa điều kiện.
3. Xem thiết kế của consumer và cách xử lý việc tính năng không áp dụng; requirement/condition cần phản ánh đúng yêu cầu.
4. Không. Condition skip có semantics riêng; không đánh đồng với một process đã chạy rồi trả lỗi.

### E. Notify timeout

Dữ kiện:

```text
Type=notify
Binary đã exec thành công
Main process còn sống
Không có READY được ghi nhận
Sau deadline, start thất bại do timeout
Không có dependency failure trong lần này
```

**Đề bài**

1. Có đủ lý do thêm Requires=network-online.target không?
2. Những giả thuyết nào cần kiểm tra trước?
3. Khi nào tăng deadline có căn cứ?
4. Main process tồn tại có đủ kết luận startup hoàn tất không?

**Tự đối chiếu**

1. Chưa. Dữ kiện đang chỉ vào mốc readiness, không tự chỉ ra thiếu dependency mạng.
2. Chương trình có hỗ trợ notify, có đang dùng đúng chế độ, có gửi đúng từ process được chấp nhận và có bị mắc trong initialization không.
3. Khi biết chương trình thực sự có tiến độ, điều kiện hoàn tất và phân bố thời gian hợp lý cần dài hơn deadline hiện tại.
4. Không. Service được cấu hình chờ một mốc mà manager chưa nhận.

### F. Start-limit-hit che lỗi config

Dữ kiện:

```text
Lần 1..5: ứng dụng báo không đọc được config bắt buộc rồi thoát
Restart policy thử lại
Lần sau: manager báo start-limit-hit
Đường dẫn config vẫn chưa được sửa
```

**Đề bài**

1. Start-limit-hit có phải lỗi đầu tiên không?
2. Tắt rate limit có làm config dùng được không?
3. Reset-failed có tự sửa quyền/tệp không?
4. Một lần phục hồi có kiểm chứng cần thứ tự nào?

**Tự đối chiếu**

1. Không. Đây là kết quả của các lần lỗi startup trước đó.
2. Không.
3. Không.
4. Giữ bằng chứng, sửa đúng nguồn config/quyền, xác minh, xóa counter đúng unit nếu còn cần, rồi thử một lần và kiểm tra kết quả thực tế.

## 16. Chọn thay đổi từ nguyên nhân đã xác định

| Bằng chứng | Thay đổi cần xem xét |
|---|---|
| Sai tên hoặc sai scope | Hỏi đúng manager/unit, sửa tham chiếu sai |
| Drop-in tạo dependency không đúng | Sửa ở nguồn cấu hình phù hợp sau khi xác định yêu cầu |
| Mount bắt buộc không có | Khôi phục đúng nguồn và cấu hình mount |
| Chỉ có ordering nhưng thiếu pull-in cần thiết | Bổ sung requirement phù hợp thiết kế |
| B đã start nhưng chưa ready | Sửa readiness/giao thức startup và hành vi consumer |
| Lỗi CHDIR/USER/EXEC | Sửa môi trường thực thi ở đúng bước |
| Ứng dụng từ chối đối số/config | Sửa giao diện và dữ liệu cấu hình ứng dụng |
| Ordering cycle | Loại hoặc sửa edge trái yêu cầu startup thật |
| Retry tạo vòng lỗi | Sửa nguyên nhân rồi chọn policy có giới hạn |
| Trigger làm service chạy lại khi sửa | Quản lý nguồn kích hoạt trong phạm vi bảo trì |

Đây là ánh xạ hướng điều tra, không phải danh sách lệnh tự động áp vào mọi máy.

### Sửa ở nguồn cấu hình được quản lý

Nếu package cung cấp unit, dùng cơ chế override phù hợp thay vì sửa tùy ý tệp vendor. Nếu một orchestrator sinh cấu hình, xác định nguồn sinh.

Sau thay đổi unit/drop-in:

1. Kiểm tra cú pháp và quan hệ cần thiết.
2. Daemon-reload đúng manager.
3. Chọn start/restart đúng phạm vi.
4. Xác minh dependency và tiến trình.
5. Kiểm tra chức năng cuối.

Daemon-reload không tự restart ứng dụng hoặc bảo đảm graph đã đạt đúng nghiệp vụ. Start thành công cũng chưa tự chứng minh dữ liệu sau phục hồi đúng.

### Tránh những thay đổi chỉ che triệu chứng

Không dùng như bước mặc định:

- Enable để sửa một dependency failure runtime.
- Đổi mọi Requires thành Wants.
- Bỏ After cho giao dịch hết chờ.
- Thêm sleep dài không có điều kiện hoàn tất.
- Cho chạy root để bỏ qua quyền chưa hiểu.
- Bỏ các giới hạn retry để lệnh start được lặp vô hạn.
- Bỏ qua dependency trong một lần start rồi coi đó là cấu hình đã sửa.
- Reset mọi failed state trước khi ghi nhận lỗi.

Mỗi thay đổi trên có thể thay hành vi quan trọng mà không xử lý nguyên nhân.

## 17. Kiểm chứng phục hồi từ dưới lên

Một chuỗi phục hồi giả định:

```text
Nguồn volume sẵn sàng
        |
Mount đúng filesystem
        |
Helper hoàn tất đúng phần chuẩn bị
        |
Service chính đạt startup
        |
Endpoint hoặc worker hoạt động
        |
Kết quả công việc đạt yêu cầu
```

Không bắt buộc start mọi unit riêng từng cái nếu giao dịch được thiết kế để kéo chúng vào. Điều cần là kiểm chứng được từng mốc sau một lần khôi phục có mục đích.

Với dịch vụ có ảnh hưởng dữ liệu, còn cần xem:

- Phần việc dở dang có được phục hồi đúng không?
- Có phát sinh một lần chạy trùng không?
- Trigger nào đang được khôi phục?
- Có còn một vòng restart hoặc timeout âm thầm không?
- Tình trạng ổn định trong khoảng quan sát đủ ý nghĩa chưa?

Không chỉ chụp một lần active rồi bỏ qua log lặp lỗi.

### Một biên bản chẩn đoán ngắn

```text
Host, manager và phiên bản liên quan:
Unit/instance cần start:
Thời điểm, boot và lần thực thi:
Thông báo job:
LoadState / ActiveState / SubState:
Dependency và ordering liên quan:
Lỗi đầu tiên có bằng chứng:
Chương trình chính đã exec chưa:
Những bước thực thi hoặc resource bị lỗi:
Nguyên nhân đã xác định:
Thay đổi và nguồn cấu hình:
Kết quả sau daemon-reload/start:
Kiểm tra dependency, readiness và chức năng:
Dữ liệu hoặc giới hạn chưa xác minh:
```

Tách dữ kiện và giả thuyết. Nếu mới biết “mount timeout” nhưng chưa biết thiết bị vì sao chưa sẵn sàng, ghi đúng mức hiểu đó.

## 18. Tự kiểm tra kiến thức

1. Vì sao một job bị dependency chặn không đồng nghĩa main process vừa crash?
2. Wants/Requires khác After/Before ở câu hỏi nào?
3. Requires+After có tự bảo đảm một API nghiệp vụ luôn khỏe không?
4. Vì sao một condition skip khác một ExecStart trả mã lỗi?
5. Làm sao đi từ service bị ảnh hưởng đến unit lỗi đầu tiên?
6. List-dependencies thông thường khác góc nhìn --after thế nào?
7. Vì sao nguồn mount chưa có không nên sửa bằng tạo một thư mục rỗng tùy ý?
8. Network-online.target chưa bảo đảm điều gì về backend từ xa?
9. Khi start-limit-hit xuất hiện, cần đọc những lần nào trước đó?
10. Sau khi unit active, còn phải kiểm chứng gì để kết luận phục hồi?

Kỹ năng cốt lõi là giữ đúng chuỗi **yêu cầu start → đồ thị job → bước thiết lập → thực thi → readiness → chức năng**. Xác định chỗ đầu tiên không đạt trong chuỗi giúp bạn sửa đúng nguyên nhân thay vì tiếp tục thay đổi service ở cuối chuỗi lỗi.
