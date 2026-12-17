# Lập báo cáo nguyên nhân gốc và biện pháp ngăn sự cố tái diễn

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt triệu chứng, tác nhân kích hoạt, nguyên nhân trực tiếp và điều kiện hệ thống khiến sự cố xảy ra.
- Dùng bằng chứng từ Ubuntu để dựng lại diễn biến, thay vì kết luận từ một dòng lỗi cuối cùng.
- Viết báo cáo nguyên nhân gốc có phạm vi ảnh hưởng, mức chắc chắn và danh sách việc cần làm kiểm chứng được.
- Phân biệt khôi phục dịch vụ với hoàn tất phòng ngừa tái diễn.

Bài thuộc chương **Chẩn đoán sự cố** của module quản trị Linux. Môi trường minh họa là Ubuntu Server 24.04 LTS dùng systemd. Phương pháp cũng dùng được trên máy trạm; tên dịch vụ, vị trí log và công cụ mạng có thể khác giữa các bản phân phối.

## 1. Báo cáo nguyên nhân gốc phải trả lời điều gì?

**RCA (Root Cause Analysis)** là quá trình tìm và kiểm chứng chuỗi điều kiện dẫn đến sự cố. **Báo cáo hậu sự cố (postmortem)** ghi lại ảnh hưởng, diễn biến, kết luận RCA và các thay đổi cần thực hiện.

Một báo cáo có ích trả lời năm câu hỏi:

1. Người dùng bị ảnh hưởng thế nào, trong khoảng nào?
2. Hệ thống đã chuyển từ bình thường sang hỏng qua những bước nào?
3. Bằng chứng nào hỗ trợ từng kết luận? Điều gì vẫn chưa biết?
4. Vì sao cơ chế kiểm thử, giới hạn tài nguyên hoặc giám sát không chặn được chuỗi đó?
5. Ai sẽ thay đổi điều gì, trước khi nào, và kiểm tra hiệu quả ra sao?

Không nhất thiết tồn tại một nguyên nhân duy nhất. Ví dụ, một thay đổi cấu hình có thể chỉ gây gián đoạn khi đồng thời có dung lượng thấp, không có giới hạn log và cảnh báo không tới đúng người.

Viết theo hướng **không quy kết cá nhân**: mô tả thông tin, quyền hạn và cơ chế kiểm soát tại thời điểm quyết định. Điều này không xóa trách nhiệm; trách nhiệm được thể hiện bằng chủ sở hữu hành động và việc theo dõi kết quả. Tinh thần học từ sự cố và thực hiện các hành động sau báo cáo được trình bày trong [Google SRE Workbook: Postmortem Culture](https://sre.google/workbook/postmortem-culture/).

### 1.1. Phân biệt các lớp nguyên nhân

| Khái niệm | Câu hỏi | Ví dụ Linux |
|---|---|---|
| Triệu chứng | Ta hoặc người dùng nhìn thấy gì? | API trả 5xx; unit ở trạng thái `failed` |
| Tác nhân kích hoạt | Điều gì làm chuỗi sự cố bắt đầu lần này? | Bật log gỡ lỗi khi triển khai cấu hình mới |
| Nguyên nhân trực tiếp | Cơ chế nào làm chức năng ngừng hoạt động? | Không còn block khả dụng để ứng dụng ghi trạng thái |
| Điều kiện góp phần | Điều gì làm sự cố dễ xảy ra hoặc nặng hơn? | Log dùng chung filesystem với dữ liệu ứng dụng |
| Khoảng trống phòng ngừa | Hàng rào nào thiếu hoặc không hiệu quả? | Không giới hạn dung lượng log; kiểm thử bỏ qua cấu hình debug |
| Khoảng trống phát hiện/ứng phó | Vì sao phát hiện hoặc phục hồi chậm? | Chỉ cảnh báo khi API đã lỗi; runbook không chỉ rõ mount cần kiểm tra |

“Ổ đĩa đầy” có thể giải thích bước hỏng trực tiếp nhưng chưa giải thích vì sao nó đầy và vì sao việc đầy ổ làm mất dịch vụ. “Quản trị viên thao tác sai” cũng chưa cho biết cần sửa hàng rào nào.

### 1.2. Không đồng nhất kết quả với nguyên nhân

Những câu sau không đủ làm kết luận RCA:

- “Khởi động lại thì hết”: chỉ ghi nhận kết quả của một can thiệp.
- “Lỗi xuất hiện sau nâng cấp”: cho thấy thứ tự thời gian, chưa chứng minh quan hệ nhân quả.
- “Không thấy log lỗi”: có thể do chọn sai boot, quyền đọc không đủ hoặc log đã mất.
- “systemd báo khởi động quá nhiều lần”: có thể là hệ quả của ứng dụng thoát liên tục.

Một kết luận mạnh cần kết nối **thay đổi → cơ chế → lỗi chức năng → ảnh hưởng**, với bằng chứng tại các mắt xích quan trọng.

## 2. Thu thập bằng chứng mà không làm tình hình tệ hơn

Ưu tiên khôi phục an toàn theo quy trình ứng phó. Nếu có thể, ghi nhanh trạng thái quan trọng trước can thiệp; không trì hoãn phục hồi chỉ để có một báo cáo đẹp.

Chỉ thực hiện trên hệ thống được phép quản trị. Các lệnh đọc vẫn có thể lộ dữ liệu hoặc tạo tải I/O. Chọn khoảng thời gian, unit và thư mục nhỏ nhất phục vụ giả thuyết đang kiểm tra.

### 2.1. Ghi bối cảnh và dấu thời gian

Tối thiểu cần có:

- Mã sự cố, người ghi nhận, máy/nhóm máy và môi trường.
- Bản Ubuntu, kernel, phiên bản ứng dụng và cấu hình liên quan.
- Thời điểm bắt đầu ảnh hưởng, phát hiện, bắt đầu xử lý và xác nhận phục hồi.
- Múi giờ, nguồn đồng hồ và khả năng sai lệch giữa các máy.
- Boot ID nếu sự cố đi qua lần khởi động lại.

Ví dụ các lệnh đọc bối cảnh:

```bash
date -u '+%Y-%m-%dT%H:%M:%SZ'
timedatectl status
cat /etc/os-release
uname -r
dpkg-query -W systemd coreutils
sudo journalctl --list-boots --no-pager
```

Trong báo cáo, thống nhất UTC hoặc ghi rõ offset, chẳng hạn `2026-09-15T09:12:00Z`. Không tự coi trạng thái đồng bộ đồng hồ **hiện tại** là bằng chứng rằng đồng hồ đã chính xác suốt sự cố. Khi có nghi ngờ, ghi khoảng sai số và đối chiếu với nguồn khác như bộ cân bằng tải.

### 2.2. Tách dữ kiện, giả thuyết và kết luận

Dùng mã bằng chứng để người đọc truy ngược:

| Mã | Nội dung | Nguồn và phạm vi | Hạn chế |
|---|---|---|---|
| E1 | Lỗi ghi trạng thái lúc 09:12 UTC | Journal của một unit, cửa sổ 08:50–09:30 | Không bao gồm log riêng của ứng dụng |
| E2 | Filesystem liên quan không còn dung lượng khả dụng lúc 09:15 | Kết quả `df` có thời điểm thu thập | Là ảnh chụp, không tự nói được thời điểm bắt đầu đầy |
| E3 | Cấu hình debug được triển khai lúc 08:55 | Bản chênh lệch cấu hình và nhật ký triển khai | Cần kiểm tra cấu hình thực sự được tiến trình sử dụng |

Phân loại phát biểu:

- **Quan sát:** E2 ghi `Avail=0` trên filesystem chứa đường dẫn bị lỗi.
- **Giả thuyết:** tệp log tăng nhanh đã làm cạn dung lượng.
- **Kết luận đã kiểm chứng:** chuỗi số đo dung lượng, cấu hình và kiểm thử cách ly cùng hỗ trợ giả thuyết trên.
- **Chưa biết:** không đủ log để xác định lần ghi thất bại đầu tiên chính xác đến giây.

Không sửa log gốc để “làm sạch” câu chuyện. Giữ bản gốc ở nơi kiểm soát truy cập và tạo bản đã che thông tin nhạy cảm để chia sẻ.

### 2.3. Bảo toàn và chia sẻ đúng phạm vi

Mỗi tệp bằng chứng nên đi kèm nguồn, lệnh thu thập, thời gian, người thu thập và vị trí lưu. Khi cần kiểm tra toàn vẹn, băm **bản sao đã chốt**, không băm một tệp log đang tiếp tục thay đổi rồi coi giá trị đó là định danh ổn định.

Không mặc định xuất bằng chứng vào filesystem đang đầy. Dùng nơi lưu đã được phê duyệt và xác nhận còn chỗ; tránh đưa token, mật khẩu, payload người dùng hoặc toàn bộ biến môi trường vào báo cáo chung. Bản báo cáo và kho bằng chứng có thể cần quyền truy cập khác nhau.

## 3. Bộ lệnh Ubuntu phục vụ lập luận RCA

Các lệnh dưới đây là ví dụ cho dịch vụ giả định `lesson-api.service`. Thay đúng tên unit, thời gian và đường dẫn của hệ thống. Không cần chạy tất cả cho mọi sự cố.

### 3.1. Dịch vụ đã hỏng như thế nào?

```bash
systemctl status lesson-api.service --no-pager --full

systemctl show lesson-api.service \
  -p ActiveState -p SubState -p Result \
  -p ExecMainCode -p ExecMainStatus

sudo journalctl -u lesson-api.service \
  --since '2026-09-15 08:50:00 UTC' \
  --until '2026-09-15 09:30:00 UTC' \
  --utc -o short-iso-precise --no-pager
```

`systemctl status` và `show` giúp ghi trạng thái tại thời điểm kiểm tra; không thay thế lịch sử sự cố. Cách dùng được mô tả trong [tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

Với `journalctl`, `-u` lọc theo unit, `--since/--until` giới hạn cửa sổ, `--utc` thống nhất cách hiển thị thời gian và `short-iso-precise` giữ dấu thời gian chi tiết. `--list-boots` giúp xác định các boot còn được lưu; nếu cần dùng `-b -1` để xem boot trước, phải kiểm tra đó thực sự là boot xảy ra sự cố. Xem [tài liệu journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

Đọc từ trước lỗi đầu tiên, không chỉ chép dòng cuối. Chẳng hạn `Start request repeated too quickly` có thể xuất hiện sau nhiều lần ứng dụng lỗi ghi tệp. Giới hạn `StartLimitIntervalSec=` và `StartLimitBurst=` kiểm soát tần suất khởi động unit; bỏ giới hạn không sửa lỗi ứng dụng. Xem [systemd.unit: start rate limiting](https://www.freedesktop.org/software/systemd/man/255/systemd.unit.html#StartLimitIntervalSec=).

Nếu không có dữ liệu của boot trước, ghi rõ thiếu bằng chứng. Journal lưu kiểu volatile có thể mất qua reboot; cấu hình `Storage=` quyết định cách lưu. Không suy ra rằng “boot trước không có lỗi” chỉ từ một truy vấn rỗng. Xem [journald.conf: Storage](https://www.freedesktop.org/software/systemd/man/255/journald.conf.html#Storage=).

### 3.2. Đường dẫn bị lỗi nằm trên filesystem nào?

Giả sử thông báo lỗi nêu `/var/cache/lesson-api/state.tmp` và thư mục cha vẫn tồn tại:

```bash
findmnt -T /var/cache/lesson-api
df -hT /var/cache/lesson-api
df -i /var/cache/lesson-api
sudo du -xhd1 /var/log/lesson-api
sudo du -h /var/log/lesson-api/request-debug.log
```

Cần trả lời riêng ba câu hỏi:

1. Đường dẫn bị lỗi có đúng nằm trên mount đang được kiểm tra không?
2. Filesystem còn dung lượng block khả dụng không?
3. Filesystem còn inode không?

`df` báo tình trạng của filesystem chứa đối số; `df -i` báo inode thay vì dung lượng block. Vì vậy còn nhiều GB không đồng nghĩa chắc chắn tạo được tệp mới. Xem [Ubuntu manual: df](https://manpages.ubuntu.com/manpages/noble/man1/df.1.html).

`du` giúp khoanh vùng dung lượng của các tệp/thư mục đang nhìn thấy; `-x` không đi sang filesystem khác khi duyệt thư mục. Nó không phải phép đo thay thế hoàn toàn cho `df`. Xem [GNU Coreutils, mục File space usage](https://www.gnu.org/software/coreutils/manual/coreutils.pdf#page=171).

Không bắt đầu bằng quét đệ quy toàn bộ `/` trên máy đang quá tải. Khi `df` và tổng `du` chênh lệch lớn, ghi đó là đầu mối cần điều tra thêm, không vội kết luận công cụ sai.

### 3.3. Kiểm tra đúng thay đổi, không thu thập tràn lan

Tùy giả thuyết, bổ sung bằng chứng tương ứng:

| Giả thuyết | Bằng chứng nên lấy | Kết luận không được nhảy cóc |
|---|---|---|
| Thay đổi unit gây lỗi | Unit/drop-in liên quan, bản cấu hình trước/sau, lịch sử triển khai | Tệp hiện tại không tự chứng minh cấu hình tiến trình đã dùng lúc xảy ra lỗi |
| Cập nhật APT làm thay đổi phụ thuộc | Lịch sử giao dịch APT/dpkg trong cửa sổ sự cố, phiên bản trước/sau, log ứng dụng | Gói được cập nhật gần đó chưa đủ chứng minh nó gây lỗi |
| Snap đổi revision | Revision ứng dụng và thay đổi Snap liên quan | Không dùng lịch sử APT để đại diện cho cập nhật Snap |
| Thay đổi Netplan gây mất kết nối | Chênh lệch cấu hình, renderer thực tế, địa chỉ/route/DNS và log mạng | “Ping được IP” chưa chứng minh DNS và truy cập ứng dụng đều tốt |
| Kernel thay đổi sau nâng cấp LTS | Kernel thực sự đang chạy, boot liên quan, lỗi kernel và cách tái hiện | Kernel đã cài không nhất thiết là kernel đang chạy |

Chỉ đọc các tệp và trường liên quan. Không đính kèm nguyên cấu hình có bí mật chỉ vì nó dễ lấy hơn bản trích đã che thông tin.

## 4. Từ timeline đến chuỗi nguyên nhân

### 4.1. Dựng timeline trước khi viết lời giải thích

Timeline cần cả sự kiện hệ thống lẫn thao tác xử lý:

| Thời gian | Sự kiện | Bằng chứng | Loại |
|---|---|---|---|
| 08:55 UTC | Áp dụng cấu hình mới | Nhật ký triển khai | Thay đổi |
| 09:12 UTC | Lỗi chức năng đầu tiên quan sát được | Log ứng dụng và bộ cân bằng tải | Ảnh hưởng |
| 09:14 UTC | Người trực nhận cảnh báo | Lịch sử cảnh báo | Phát hiện |
| 09:16 UTC | Bắt đầu biện pháp giảm tác động | Nhật ký ứng phó | Can thiệp |
| 09:24 UTC | Luồng người dùng hoạt động trở lại | Kiểm tra đầu cuối và số đo lỗi | Phục hồi |

Phân biệt “bắt đầu ảnh hưởng” với “được phát hiện”. Nếu log chỉ có số đo mỗi phút, không ghi độ chính xác đến mili giây. Nếu hai nguồn bất đồng, trình bày bất đồng đó trước khi chọn mốc.

### 4.2. Viết từng mắt xích có thể bị phản biện

Với mỗi liên kết A → B, tự hỏi:

- A xảy ra trước B không?
- Cơ chế kỹ thuật nào nối A với B?
- Có nguồn độc lập hỗ trợ không?
- Có cách giải thích khác phù hợp dữ kiện không?
- Nếu bỏ A trong môi trường thử nghiệm tương đương, B có còn xảy ra không?

Dùng bảng giả thuyết để tránh chỉ tìm bằng chứng xác nhận ý kiến đầu tiên:

| Giả thuyết | Dự đoán nếu đúng | Bằng chứng cần có | Trạng thái |
|---|---|---|---|
| Cạn block khả dụng | Ghi dữ liệu thất bại trên đúng filesystem | Log lỗi ghi, `df` đúng mount, phục hồi sau khi có chỗ | Được hỗ trợ / chưa đủ |
| Cạn inode | Tạo tệp mới thất bại dù còn dung lượng block | `df -i` trong cửa sổ lỗi | Được hỗ trợ / bị phản bác |
| Lỗi quyền truy cập | Người dùng chạy dịch vụ không được phép ghi | Lỗi truy cập, quyền/ACL và cấu hình bảo vệ liên quan | Chưa kiểm tra |

Bằng chứng “không thấy lỗi” chỉ có giá trị giới hạn nếu nguồn log, thời gian lưu hoặc quyền đọc không đầy đủ.

### 4.3. Dùng “vì sao” nhưng không ép thành một đường thẳng

Kỹ thuật hỏi “vì sao” nhiều lần có thể giúp đi sâu:

- Vì sao API lỗi? Ứng dụng không ghi được trạng thái.
- Vì sao không ghi được? Filesystem không còn block khả dụng cho dịch vụ.
- Vì sao hết dung lượng? Log debug tăng vượt ngân sách lưu trữ.
- Vì sao tăng không bị chặn? Cơ chế giới hạn không áp dụng cho đường dẫn log mới.
- Vì sao không phát hiện sớm? Cảnh báo chỉ theo dõi khả dụng API.

Tuy nhiên, nhánh **phòng ngừa** và nhánh **phát hiện** là hai nhánh khác nhau. Đừng viết “thiếu cảnh báo gây đầy ổ”: thiếu cảnh báo thường làm chậm phát hiện, không tạo ra dữ liệu log.

Điểm dừng hữu ích là một tập điều kiện đã có bằng chứng và có thể thay đổi, không phải đủ đúng năm câu “vì sao”.

## 5. Cấu trúc một báo cáo có thể sử dụng lại

Mẫu sau là khung thực hành, không thay thế biểu mẫu hoặc yêu cầu lưu trữ của đơn vị:

```markdown
# RCA: <mã sự cố> - <mô tả ngắn>

- Môi trường / dịch vụ:
- Chủ trì báo cáo:
- Trạng thái: Nháp / Đã rà soát
- Khoảng ảnh hưởng và múi giờ:
- Ngày rà soát:
- Người được quyền xem bằng chứng:

## 1. Tóm tắt
Chức năng nào hỏng, mức ảnh hưởng, cơ chế đã xác nhận và cách phục hồi.

## 2. Ảnh hưởng
Số yêu cầu/người dùng/máy bị ảnh hưởng; cách tính; dữ liệu chưa biết.
Phân biệt gián đoạn, suy giảm hiệu năng và rủi ro dữ liệu.

## 3. Timeline
Thời gian | Sự kiện | Nguồn bằng chứng

## 4. Phân tích nguyên nhân
Tác nhân kích hoạt, cơ chế trực tiếp, điều kiện góp phần.
Mỗi kết luận tham chiếu mã bằng chứng.
Giả thuyết đã loại trừ; điểm còn chưa chắc chắn.

## 5. Ứng phó và xác nhận phục hồi
Can thiệp nào đã làm, lúc nào, kết quả ra sao.
Thao tác nào chưa có bằng chứng về tác dụng riêng.

## 6. Điều làm tốt / điểm cần cải thiện
Mô tả cơ chế và quy trình, không quy kết cá nhân.

## 7. Hành động
Mã | Mắt xích cần sửa | Việc cụ thể | Chủ sở hữu | Hạn | Tiêu chí nghiệm thu | Trạng thái

## 8. Rủi ro còn lại và lần kiểm tra tiếp theo
Hạng mục chưa hoàn tất; biện pháp tạm; người chấp nhận rủi ro.

## 9. Danh mục bằng chứng
Mã | Mô tả | Nguồn | Thời gian | Vị trí lưu có kiểm soát
```

Một số quy tắc viết:

- Tóm tắt để người không trực tiếp ứng phó hiểu được, nhưng giữ nguyên mã lỗi cần thiết.
- Số liệu phải có mẫu số và phạm vi. “20% lỗi” cần nói 20% của yêu cầu nào, trong khoảng nào.
- Không coi mọi yêu cầu lỗi là số người dùng bị ảnh hưởng; một người có thể thử lại nhiều lần.
- “Chưa xác định mất dữ liệu” khác với “đã chứng minh không mất dữ liệu”.
- Gắn trạng thái riêng cho **dịch vụ đã phục hồi**, **báo cáo đã rà soát** và **hành động đã nghiệm thu**.

## 6. Ví dụ thực hành: log debug làm cạn dung lượng trên Ubuntu

### 6.1. Bối cảnh và dữ kiện

Đây là tình huống giả định để học lập báo cáo, không phải kết quả đo từ một máy thật.

- Máy `lab-api-01` chạy Ubuntu Server 24.04 LTS.
- `lesson-api.service` phục vụ API; bộ cân bằng tải bên ngoài máy ghi nhận kết quả HTTP.
- `/var` là filesystem ext4 riêng, dung lượng danh nghĩa 10 GiB.
- Log debug ở `/var/log/lesson-api/request-debug.log`; trạng thái ứng dụng ở `/var/cache/lesson-api/state.tmp`. Cả hai thuộc `/var`.
- Ngày 2026-09-15, cấu hình `CFG-217` bật debug và chuyển log debug sang đường dẫn mới.
- Số đo và thời điểm dưới đây đã thống nhất UTC.

Hồ sơ bằng chứng:

| Mã | Dữ kiện đã cung cấp |
|---|---|
| E1 | Bản chênh lệch `CFG-217` và nhật ký triển khai xác nhận cấu hình được ứng dụng nạp lúc 08:55 |
| E2 | Số đo lưu trữ: 09:12 dung lượng khả dụng trên `/var` về 0; lúc 09:15 `df` báo `Use%=100%`, `Avail=0`, còn `IUse%=22%` |
| E3 | Log ứng dụng: 09:12:08 ghi `state.tmp` thất bại với `No space left on device`; tiến trình thoát; các lần khởi động kế tiếp cũng lỗi ghi |
| E4 | Số đo tệp: log debug tăng từ 0,4 GiB lúc 08:55 lên 8,4 GiB lúc 09:11; kiểm tra phạm vi đường dẫn xác nhận tệp thuộc `/var` |
| E5 | Cấu hình xoay vòng hiện có chỉ áp dụng cho tên tệp cũ `/var/log/lesson-api/api.log`; đường dẫn debug mới không có giới hạn dung lượng ở ứng dụng hoặc cơ chế xoay vòng |
| E6 | Bộ cân bằng tải ghi nhận 6.000 yêu cầu trong khoảng 09:12–09:24, có 1.200 yêu cầu trả 5xx; cảnh báo khả dụng tới người trực lúc 09:14 |
| E7 | Nhật ký ứng phó: tắt debug lúc 09:16; dừng ứng dụng, sao lưu log đã đóng sang kho khác và xác minh bản sao, sau đó giải phóng tệp nguồn theo quy trình đã duyệt lúc 09:19; khởi động lại dịch vụ lúc 09:23 |
| E8 | Kiểm tra đầu cuối thành công từ 09:24; trong 15 phút tiếp theo không có 5xx ở luồng kiểm tra, số đo filesystem ổn định; trạng thái dịch vụ là `active` |
| E9 | Thử nghiệm trên VM dùng dữ liệu giả và cấu hình tương đương tái hiện log tăng rồi lỗi ghi trạng thái; bản có giới hạn log vượt qua cùng bài thử. Chi tiết tải, thời gian và kết quả được lưu cùng hồ sơ kiểm thử |

Trích log minh họa, đã rút gọn và không chứa dữ liệu người dùng:

```text
2026-09-15T09:12:08Z lesson-api: cannot write /var/cache/lesson-api/state.tmp: No space left on device
2026-09-15T09:12:08Z systemd: lesson-api.service: Main process exited, code=exited, status=1/FAILURE
2026-09-15T09:13:00Z systemd: lesson-api.service: Start request repeated too quickly.
```

Không dùng VM thực hành có chứa dữ liệu quan trọng để cố tình làm đầy ổ gốc. Việc tái hiện, nếu cần, phải giới hạn trong môi trường cách ly với filesystem dùng thử riêng và có điều kiện dừng.

### 6.2. Yêu cầu tự làm

Trước khi đọc phần đối chiếu, hãy viết:

1. Tóm tắt sự cố trong tối đa năm câu.
2. Khoảng ảnh hưởng, thời gian phát hiện và tỷ lệ yêu cầu lỗi.
3. Chuỗi nguyên nhân có tham chiếu E1–E9.
4. Hai nhận định không thể khẳng định chỉ từ dữ kiện trên.
5. Ba hành động: một ngăn tạo sự cố, một phát hiện sớm và một cải thiện phục hồi.

### 6.3. Đối chiếu: tóm tắt và số liệu

> Trong khoảng 09:12–09:24 UTC ngày 2026-09-15, API trên `lab-api-01` có 1.200/6.000 yêu cầu trả 5xx, tương đương 20%. Sau khi áp dụng `CFG-217`, log debug tăng nhanh trên cùng filesystem với trạng thái ứng dụng và không được giới hạn theo đường dẫn mới. `/var` không còn block khả dụng, khiến thao tác ghi trạng thái thất bại và tiến trình thoát. Nhóm ứng phó tắt debug, bảo toàn rồi giải phóng log theo quy trình và khởi động lại dịch vụ. Luồng đầu cuối phục hồi từ 09:24; các thay đổi phòng ngừa vẫn cần nghiệm thu riêng.

Các phép tính chỉ áp dụng cho tình huống này:

- Thời gian ảnh hưởng theo độ phân giải phút: `09:24 - 09:12 = 12 phút`.
- Độ trễ phát hiện: `09:14 - 09:12 = 2 phút`.
- Từ phát hiện đến phục hồi: `09:24 - 09:14 = 10 phút`.
- Tỷ lệ yêu cầu trả 5xx: `1.200 / 6.000 × 100% = 20%`.
- Mức tăng log trung bình trước lỗi: `(8,4 - 0,4) / 16 = 0,5 GiB/phút`.

Đây là số liệu của **một sự cố**, không tự gọi chúng là thời gian trung bình của nhiều sự cố. Tốc độ log trung bình cũng không chứng minh từng phút đều tăng đúng 0,5 GiB.

### 6.4. Đối chiếu: kết luận nguyên nhân

Chuỗi được hỗ trợ bởi hồ sơ:

```text
CFG-217 bật debug và đổi đường dẫn log [E1]
    ↓
Log tăng nhanh; đường dẫn mới không có giới hạn phù hợp [E4, E5]
    ↓
Cạn dung lượng block khả dụng trên /var [E2]
    ↓
Ứng dụng không ghi được trạng thái, thoát và khởi động lại thất bại [E3]
    ↓
Một phần yêu cầu API trả 5xx [E6]
```

Các nhánh góp phần:

- **Phạm vi ảnh hưởng:** log và trạng thái ứng dụng dùng chung filesystem.
- **Phòng ngừa:** cấu hình giới hạn chỉ bao phủ đường dẫn cũ, còn cấu hình debug mới không có hàng rào tương đương.
- **Phát hiện:** cảnh báo khả dụng chỉ tới sau khi yêu cầu đã lỗi; chưa có cảnh báo dung lượng/tốc độ tăng đủ sớm trong tình huống này.

`IUse%=22%` phản bác giả thuyết cạn inode tại thời điểm đo. Dòng giới hạn khởi động của systemd là hệ quả cần xử lý trong phục hồi, không phải lý do tạo ra log.

E7–E8 cho thấy phục hồi sau **một nhóm can thiệp**; riêng quan sát đó không chứng minh chỉ một thao tác là đủ. E1–E5 và thử nghiệm cách ly E9 làm tăng độ chắc chắn cho cơ chế cạn dung lượng do log, thay vì chỉ dựa vào “dọn log thì hết lỗi”.

Không kết luận thêm rằng:

- Có đúng 1.200 người dùng bị ảnh hưởng; E6 chỉ đếm yêu cầu.
- Toàn bộ giao dịch đều an toàn; E8 chưa phải bằng chứng đối soát dữ liệu.
- Mọi máy Ubuntu đều có cùng lỗi; tình huống gắn với ứng dụng, cấu hình và bố trí filesystem cụ thể.
- Xóa mọi log là biện pháp khắc phục phù hợp; việc đó có thể mất bằng chứng và dữ liệu cần lưu.

### 6.5. Đối chiếu: hành động và tiêu chí hoàn tất

Bảng dưới là kế hoạch đề xuất cho tình huống, **chưa phải những việc đã làm**. `T` là thời điểm hoàn tất rà soát báo cáo; mỗi vai trò cần được gán cho người cụ thể trong hệ thống theo dõi công việc.

| Mã / ưu tiên | Hành động | Chủ sở hữu / hạn | Tiêu chí nghiệm thu |
|---|---|---|---|
| A1 / P1 | Áp dụng xoay vòng theo kích thước và số bản giữ lại cho đúng đường dẫn debug; đặt ngân sách lưu trữ log đã tính cả tệp đang mở | Nhóm ứng dụng / T+1 ngày | Bài thử E9 với cấu hình mới không vượt ngân sách đã duyệt; ghi trạng thái và yêu cầu API tiếp tục thành công |
| A2 / P1 | Bổ sung kiểm tra cấu hình triển khai: mọi chế độ ghi log ra tệp phải có đường dẫn, giới hạn và thời hạn bật debug được khai báo | Nhóm triển khai / T+3 ngày | Kiểm thử tự động từ chối cấu hình giống CFG-217 chưa có giới hạn; cấu hình hợp lệ đi qua |
| A3 / P1 | Cảnh báo dung lượng block, inode và tốc độ tăng trên mount thực sự chứa dữ liệu dịch vụ | Nhóm vận hành / T+2 ngày | Mô phỏng ngưỡng trên môi trường thử; cảnh báo tới đúng ca trực trước điểm lỗi với thời gian đủ thực hiện runbook |
| A4 / P2 | Cập nhật runbook: nhận diện mount, bảo toàn log đã đóng, kiểm tra bản sao, giải phóng đúng phạm vi và kiểm tra đầu cuối | Nhóm vận hành / T+3 ngày | Người không tham gia sự cố thực hiện diễn tập thành công, không xóa dữ liệu ứng dụng hoặc bằng chứng bắt buộc |
| A5 / P2 | Đối soát giao dịch trong cửa sổ ảnh hưởng và đánh giá tách ngân sách log khỏi dữ liệu ứng dụng | Chủ dịch vụ / T+7 ngày | Có kết quả đối soát và quyết định kiến trúc; nếu còn rủi ro, nêu người chịu trách nhiệm và hạn xử lý |

Lưu ý khi triển khai A1: việc một tác vụ định kỳ kiểm tra kích thước tệp không tự tạo giới hạn cứng mọi thời điểm. Phải kiểm tra độ vượt ngưỡng giữa hai lần chạy, cách ứng dụng đóng/mở lại tệp và dung lượng cực đại của cả tập log.

A3 không chỉ kiểm tra “dashboard có biểu đồ”. Cần kiểm tra cả tuyến gửi, người nhận và thời gian phản hồi. Ví dụ, với tốc độ tăng trong bài, đợi dung lượng vượt 85% liên tục năm phút có thể là quá muộn. Ngưỡng phải dựa trên tốc độ tăng và thời gian cần để xử lý, không sao chép một con số chung.

Tăng dung lượng có thể tạo khoảng đệm để phục hồi nhưng không tự sửa cơ chế log tăng không giới hạn. Tách filesystem có thể thu hẹp phạm vi ảnh hưởng, nhưng vẫn cần xử lý trường hợp nơi lưu log bị đầy.

## 7. Kiểm chứng biện pháp và khép vòng học tập

### 7.1. Phân biệt ba trạng thái hoàn tất

| Trạng thái | Bằng chứng cần có |
|---|---|
| Dịch vụ phục hồi | Chức năng người dùng hoạt động; tỷ lệ lỗi/độ trễ và tài nguyên trở về mức chấp nhận trong cửa sổ quan sát |
| Biện pháp đã triển khai | Cấu hình hoặc bản sửa đã tới đúng máy, đúng phiên bản; có cách quay lại nếu gây lỗi |
| Biện pháp có hiệu quả | Bài kiểm tra đánh trúng cơ chế sự cố đạt yêu cầu; có bằng chứng theo dõi sau triển khai |

`systemctl is-active` trả thành công chỉ xác nhận trạng thái unit, không xác nhận API trả đúng dữ liệu hoặc giao dịch đã hoàn tất.

Để nghiệm thu, thiết kế bài kiểm tra từ mắt xích đã nêu:

- Nếu sửa giới hạn log, thử đúng chế độ debug và đúng đường dẫn mới.
- Nếu sửa cảnh báo, kiểm tra cả điều kiện kích hoạt lẫn việc cảnh báo tới người chịu trách nhiệm.
- Nếu sửa quy trình rollback, diễn tập với bản cấu hình và phiên bản ứng dụng tương thích.
- Nếu bổ sung sao lưu, kiểm tra khôi phục và đối soát, không chỉ kiểm tra tệp sao lưu tồn tại.

### 7.2. Rà soát hiệu quả sau một khoảng phù hợp

Chọn cửa sổ dựa trên chu kỳ gây lỗi: tải giờ cao điểm, tác vụ hằng đêm, lần xoay vòng log hoặc lần triển khai tiếp theo. “Không lỗi trong 15 phút” có thể đủ để xác nhận phục hồi ban đầu, nhưng không đủ chứng minh một tác vụ chạy mỗi ngày đã được sửa.

Nếu hành động quá hạn, giữ trạng thái mở, nêu rủi ro còn lại và biện pháp tạm. Không đóng sự cố về mặt phòng ngừa chỉ vì bản báo cáo đã được gửi.

## 8. Những lỗi thường làm báo cáo mất giá trị

| Lỗi | Vì sao chưa đủ | Cách cải thiện |
|---|---|---|
| Chỉ chép log cuối cùng | Có thể chỉ là hệ quả | Tìm lỗi đầu tiên và các sự kiện trước đó |
| Ghi “do con người” | Không chỉ ra cơ chế có thể sửa | Mô tả thông tin, công cụ và kiểm soát còn thiếu |
| Gộp phát hiện với bắt đầu ảnh hưởng | Làm sai thời lượng và tốc độ ứng phó | Lấy mốc từ nguồn người dùng và nguồn cảnh báo riêng |
| Dùng trạng thái sau reboot làm lịch sử | Trạng thái có thể đã đổi, log có thể mất | Ghi thời điểm thu thập, boot và giới hạn dữ liệu |
| Kết luận từ một can thiệp tổng hợp | Không biết tác dụng riêng của từng thao tác | Kết hợp bằng chứng cơ chế và kiểm thử cách ly |
| Ghi “tăng giám sát”, “cẩn thận hơn” | Không nghiệm thu được | Nêu tín hiệu, người nhận, hạn và bài thử cụ thể |
| Gửi toàn bộ log cho nhiều người | Dễ lộ dữ liệu ngoài phạm vi cần thiết | Chia sẻ bản trích đã che, giữ nguồn trong kho hạn chế |
| Đóng việc khi merge bản sửa | Chưa chứng minh triển khai và hiệu quả | Gắn kết quả triển khai, kiểm thử và theo dõi |

## 9. Checklist trước khi gửi báo cáo

- [ ] Phạm vi máy, dịch vụ, phiên bản và múi giờ đã rõ.
- [ ] Ảnh hưởng được đo bằng nguồn phù hợp và có mẫu số.
- [ ] Timeline phân biệt thay đổi, lỗi đầu tiên, phát hiện, xử lý và phục hồi.
- [ ] Quan sát, giả thuyết và kết luận không bị trộn lẫn.
- [ ] Mỗi kết luận quan trọng truy được về bằng chứng.
- [ ] Nêu giả thuyết thay thế và dữ liệu còn thiếu.
- [ ] Không quy kết cá nhân hoặc khẳng định vượt quá bằng chứng.
- [ ] Hành động sửa đúng mắt xích, có chủ sở hữu, hạn và tiêu chí nghiệm thu.
- [ ] Phân biệt phục hồi hiện tại với phòng ngừa dài hạn.
- [ ] Nội dung chia sẻ không làm lộ bí mật hoặc dữ liệu không cần thiết.

**Điểm cốt lõi:** RCA không kết thúc ở việc đặt tên lỗi. Nó kết thúc bằng một giải thích có thể kiểm tra và một tập thay đổi có người chịu trách nhiệm, giúp hệ thống khó hỏng lại theo cùng cơ chế hơn.
