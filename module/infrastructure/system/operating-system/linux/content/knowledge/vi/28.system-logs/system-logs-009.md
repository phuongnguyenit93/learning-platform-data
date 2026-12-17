# Thu thập bằng chứng, mốc thời gian và thông tin hệ thống khi có sự cố

## Mục tiêu và phạm vi

Trong chương Nhật ký hệ thống của module OPERATING_SYSTEM_LINUX, bài này dùng Ubuntu làm môi trường thực hành để trả lời ba câu hỏi: **điều gì đã được quan sát, xảy ra vào lúc nào và trên hệ thống nào?** Kết quả cần là một hồ sơ nhỏ có thể kiểm tra lại, không phải một thư mục chứa mọi dữ liệu lấy được.

Sau bài học, bạn có thể:

- Chọn nguồn bằng chứng theo triệu chứng và khoảng thời gian được phép.
- Ghi nhận múi giờ, phiên khởi động, trạng thái đồng hồ và thông tin hệ thống tối thiểu.
- Xuất một tập nhật ký có giới hạn, giữ lại điều kiện truy vấn và lỗi thu thập.
- Lập dòng thời gian có nguồn tham chiếu, kiểm tra toàn vẹn bằng SHA-256 và bàn giao có kiểm soát.

> Chỉ áp dụng trên máy của bạn hoặc hệ thống được giao quyền xử lý sự cố. Các lệnh bên dưới là mẫu cho máy ảo thực hành được phép; bài viết không thu thập dữ liệu từ máy thật. Toàn bộ dữ kiện trong ví dụ phân tích là giả lập, không chứa nhật ký thật hay thông tin xác thực. Đây là thu thập phục vụ chẩn đoán vận hành, không thay thế quy trình giám định chuyên dụng.

## 1. Chốt phạm vi trước khi lấy dữ liệu

Một mô tả sự cố đủ dùng gồm:

| Mục | Cần ghi | Ví dụ giả lập |
| --- | --- | --- |
| Mã vụ việc | Khóa để nối các tệp và ghi chú | `LAB-LOG-009` |
| Tài sản | Nhãn tài sản trong phạm vi được phép | `ubuntu-lab-01` |
| Triệu chứng | Người dùng hoặc hệ thống giám sát thấy gì | Dịch vụ kiểm tra sức khỏe không trả lời |
| Mốc báo lỗi | Có ngày, giờ, múi giờ và nguồn báo | `2026-05-12T09:20:00+07:00`, người vận hành báo |
| Phạm vi | Máy, dịch vụ, thời gian, loại dữ liệu | Một VM, `lab-api.service`, 10 phút |
| Người thực hiện | Định danh công việc và cơ sở được phép | `analyst-lab`, bài thực hành được duyệt |
| Giới hạn | Dữ liệu không được lấy; việc chưa được làm | Không lấy môi trường tiến trình, dữ liệu ứng dụng hay bí mật |

Phân biệt ba lớp:

1. **Nguồn đang hoạt động:** journal, trạng thái dịch vụ, thông tin hệ thống. Chúng có thể thay đổi trong lúc đọc.
2. **Bản thu nhận:** đầu ra đã lưu cùng câu lệnh, thời điểm, mã thoát. Đây là ảnh chụp theo cách thu thập đã ghi, không mặc nhiên là toàn bộ nguồn.
3. **Sản phẩm phân tích:** bảng sự kiện, bản đã che dữ liệu, nhận định và giả thuyết. Không sửa bản thu nhận để làm đẹp báo cáo.

Tránh khởi động lại, khởi động lại dịch vụ, cài công cụ mới, cập nhật APT/Snap, nâng cấp LTS, đổi Netplan hay chỉnh đồng hồ chỉ để dễ thu thập. Những thao tác đó có thể làm trạng thái cần quan sát thay đổi. Nếu phải ưu tiên khôi phục dịch vụ theo quy trình ứng cứu, ghi rõ hành động nào đã làm trước, ai cho phép và lúc nào.

**Quan sát trực tiếp vẫn có dấu vết:** đăng nhập, dùng quyền quản trị và chạy lệnh có thể sinh nhật ký hoặc làm thay đổi trạng thái phụ. Ghi nhận chúng; không mô tả việc thu thập trên hệ thống đang chạy là hoàn toàn không tác động.

## 2. Thời gian: giữ cả giờ hiển thị và ngữ cảnh

### 2.1. Chuẩn hóa UTC mà không sửa đồng hồ nguồn

Trong ví dụ:

```text
Người vận hành báo: 2026-05-12T09:20:00+07:00
Quy đổi UTC:       2026-05-12T02:20:00Z
Cửa sổ thu thập:   2026-05-12 02:15:00 UTC đến 2026-05-12 02:25:00 UTC
```

Ghi đầy đủ ngày và múi giờ khi truy vấn. Không dùng `today` hoặc “10 phút trước” cho hồ sơ cần chạy lại sau đó. Trong cú pháp thời gian của systemd, bỏ múi giờ sẽ dùng múi giờ hiện hành; có thể ghi hậu tố `UTC` một cách tường minh. Xem [systemd.time](https://www.freedesktop.org/software/systemd/man/255/systemd.time.html).

Cần tách biệt:

- **Múi giờ:** cách biểu diễn cùng một thời điểm.
- **Độ lệch đồng hồ:** giờ máy có thể đi trước hoặc sau giờ tham chiếu.
- **Độ phân giải:** số chữ số sau giây trong đầu ra. Nhiều chữ số không chứng minh đồng hồ chính xác đến mức đó.

`timedatectl status` cho biết thiết lập đồng hồ và tình trạng đồng bộ hiện tại. `timedatectl timesync-status` dành cho `systemd-timesyncd`, không phải công cụ chung cho mọi dịch vụ NTP. Khi hệ thống dùng dịch vụ khác hoặc không có systemd đầy đủ, ghi rõ hạn chế thay vì tự đổi cấu hình. Xem [timedatectl](https://www.freedesktop.org/software/systemd/man/255/timedatectl.html).

Trạng thái “đã đồng bộ” tại lúc thu nhận không chứng minh đồng hồ luôn đúng trong khoảng xảy ra sự cố. Nếu chưa có nguồn tham chiếu độc lập, ghi `sai số đồng hồ: chưa xác định`; đừng tự cộng trừ một độ lệch phỏng đoán.

### 2.2. Không trộn các lần khởi động

| Thông tin journal | Ý nghĩa khi đối chiếu |
| --- | --- |
| `_BOOT_ID` | Định danh phiên khởi động; dùng để tách các phiên |
| `__REALTIME_TIMESTAMP` | Thời điểm journal nhận bản ghi theo đồng hồ lịch, microsecond từ epoch UTC |
| `__MONOTONIC_TIMESTAMP` | Mốc monotonic lúc nhận bản ghi; phải đi cùng Boot ID |
| `__CURSOR` | Tham chiếu vị trí bản ghi; giữ nguyên, không tự giải mã |

Các trường có hai dấu gạch dưới là metadata được biểu diễn khi xuất dữ liệu. Chúng giúp tham chiếu bản ghi, không nên bị nhầm với giờ do ứng dụng tự ghi trong `MESSAGE`. Xem [systemd.journal-fields](https://www.freedesktop.org/software/systemd/man/255/systemd.journal-fields.html).

Đồng hồ lịch có thể bị điều chỉnh; mốc monotonic giúp đối chiếu thứ tự nhận trong cùng một boot. Không lấy chênh lệch monotonic giữa hai Boot ID để suy ra thời lượng sự cố. Với nhiều máy, việc sắp theo UTC vẫn cần xét sai số đồng hồ và độ trễ chuyển nhật ký.

## 3. Chọn gói bằng chứng tối thiểu

| Câu hỏi | Thông tin nên lấy trước | Giới hạn cần nêu |
| --- | --- | --- |
| Đang xem máy và nền tảng nào? | Nhãn tài sản, phiên bản OS, kernel đang chạy, phiên bản công cụ | Không cần số sê-ri hoặc định danh phần cứng nếu không liên quan |
| Dịch vụ đang ở trạng thái gì? | Một số thuộc tính của đúng unit | Trạng thái hiện tại không tái tạo được toàn bộ quá khứ |
| Chuyện gì xảy ra quanh mốc lỗi? | Nhật ký của đúng unit, đúng boot, cửa sổ thời gian | Một bản trích không đại diện toàn bộ journal |
| Có dấu hiệu thiếu tài nguyên? | Dung lượng filesystem liên quan, bộ nhớ hiện tại | Ảnh chụp sau sự cố không chứng minh trạng thái lúc lỗi |
| Có liên quan thay đổi gói/cấu hình? | Mã phiếu thay đổi, phiên bản thành phần và lịch sử liên quan đã được phép | Không kéo toàn bộ cấu hình hoặc thư mục log chỉ để tìm một mốc |

`/etc/os-release` cung cấp nhận diện hệ điều hành; kernel đang chạy cần được ghi riêng, chẳng hạn bằng `uname -r`. Đừng suy kernel đang chạy từ tên một gói vừa cài. Tham khảo [os-release](https://www.freedesktop.org/software/systemd/man/255/os-release.html).

APT, Snap, Netplan hoặc một lần nâng cấp LTS chỉ là nhánh điều tra tiếp theo nếu có dữ kiện liên quan. Trong bài này chưa có bằng chứng về các thay đổi đó nên không mở rộng thu thập sang chúng.

Không mặc định lấy toàn bộ `/etc`, thư mục người dùng, biến môi trường, dòng lệnh của mọi tiến trình, core dump hay lưu lượng mạng. Chúng có thể chứa dữ liệu cá nhân và bí mật không cần cho câu hỏi đang xử lý. Bản thân nội dung `MESSAGE` cũng có thể nhạy cảm dù truy vấn đã lọc đúng dịch vụ.

## 4. Ví dụ có hướng dẫn: hồ sơ cho một dịch vụ lỗi

### 4.1. Đầu vào và điều kiện

- VM Ubuntu có systemd; nhãn tài sản giả lập `ubuntu-lab-01`.
- Dịch vụ giả định `lab-api.service`; bài này không cài đặt hay khởi chạy dịch vụ đó.
- Mốc báo lỗi và cửa sổ UTC như mục 2.1; cửa sổ đã kết thúc trước khi thu nhận.
- Người thực hiện được quyền đọc đúng nguồn cần thiết và có nơi lưu nội bộ được duyệt.
- Máy thực hành không có dữ liệu thật. Không đưa đầu ra từ máy sản xuất vào bài tập.

Các lệnh dùng Bash. Kiểm tra `man journalctl`, `man systemctl` trên máy để đối chiếu phiên bản thực tế; tài liệu tham chiếu systemd 255 không có nghĩa mọi bản Ubuntu đều dùng đúng phiên bản này. Nếu thiếu quyền hoặc tùy chọn không được hỗ trợ, ghi lỗi và dừng phần phụ thuộc, không tự cài công cụ hay thay quyền.

### 4.2. Tạo nơi lưu mới, không ghi đè hồ sơ cũ

Chọn đích đã được phép và còn đủ dung lượng. Mẫu dưới dùng thư mục riêng trong HOME của tài khoản thực hành; nếu filesystem nguồn đang đầy thì không dùng chính filesystem đó làm đích.

```bash
umask 077
export LC_ALL=C
export TZ=UTC

CASE_DIR=$(mktemp -d "$HOME/LAB-LOG-009.XXXXXXXX")
mkdir "$CASE_DIR/raw" "$CASE_DIR/notes" "$CASE_DIR/work"
printf 'Thư mục hồ sơ: %s\n' "$CASE_DIR"

UNIT='lab-api.service'
START='2026-05-12 02:15:00 UTC'
END='2026-05-12 02:25:00 UTC'
```

Chỉ tiếp tục khi tạo thư mục thành công. `LC_ALL` và `TZ` ở đây áp dụng cho phiên lệnh, không đặt lại múi giờ toàn hệ thống. Quyền truy cập hạn chế không đồng nghĩa dữ liệu đã được mã hóa hay được phép chia sẻ.

### 4.3. Giữ câu lệnh, đầu ra lỗi và mã thoát

Để tránh thấy một tệp được tạo rồi tưởng truy vấn thành công, dùng hàm nhỏ sau trong cùng phiên Bash. Nhãn `label` chỉ dùng các tên cố định trong ví dụ, không chứa dấu `/`.

```bash
capture() {
    local label="$1"
    shift
    local rc

    {
        printf 'started_utc='
        date -u '+%Y-%m-%dT%H:%M:%SZ'
        printf 'command='
        printf '%q ' "$@"
        printf '\n'
    } > "$CASE_DIR/raw/$label.meta"

    "$@" > "$CASE_DIR/raw/$label.out" \
           2> "$CASE_DIR/raw/$label.err"
    rc=$?

    {
        printf 'exit_code=%s\n' "$rc"
        printf 'ended_utc='
        date -u '+%Y-%m-%dT%H:%M:%SZ'
    } >> "$CASE_DIR/raw/$label.meta"

    return "$rc"
}
```

Đây không phải bộ thu thập pháp chứng đã được kiểm định. Hàm không tự kiểm tra đầy đủ lỗi ghi đĩa và không tạo ảnh chụp nguyên tử của hệ thống. Sau từng bước phải xem mã thoát, tệp `.err`, khả năng ghi và nội dung đầu ra; khi có lỗi ghi đích, dừng thu nhận.

Dấu thời gian của hàm vẫn lấy từ đồng hồ máy nguồn. Ghi nguồn giờ tham chiếu độc lập trong ghi chú nếu có, thay vì coi các trường này là xác nhận giờ tuyệt đối.

### 4.4. Ghi nhận thời gian và nền tảng

```bash
capture clock timedatectl status
capture os-release cat /etc/os-release
capture kernel uname -r
capture journalctl-version journalctl --version
capture uptime cat /proc/uptime
capture root-space df -h /
capture memory free -m
capture boots journalctl --system --utc --list-boots --no-pager
```

Ghi thêm mã vụ việc, nhãn tài sản, người thực hiện và phạm vi vào `notes/collection.txt`. Nếu cần kiểm tra nguồn đồng bộ và máy thực sự dùng `systemd-timesyncd`, có thể thu riêng `timedatectl timesync-status`; một lỗi ở lệnh này không chứng minh máy không đồng bộ bằng cơ chế khác.

Danh sách boot chỉ phản ánh những phiên còn có bản ghi mà tài khoản được phép đọc. Mốc đầu/cuối của một boot trong danh sách là mốc bản ghi còn thấy, không mặc nhiên là thời điểm bật/tắt máy chính xác.

### 4.5. Chọn Boot ID và xuất nhật ký giới hạn

Đọc `raw/boots.out`, đối chiếu cửa sổ sự cố rồi gán Boot ID đầy đủ. Không dùng mặc định `-b 0` nếu đã có khởi động lại sau sự cố. Nếu sự cố đi qua hai boot thì lập hai lần truy vấn và ghi riêng phạm vi, không ép mọi bản ghi vào một phiên.

```bash
# Thay giá trị này bằng Boot ID 32 ký tự hex đã đối chiếu.
BOOT_ID='THAY_BANG_BOOT_ID_DA_XAC_NHAN'

if [[ "$BOOT_ID" =~ ^[[:xdigit:]]{32}$ ]]; then
    capture service-state systemctl show "$UNIT" --all \
        --property=Id,LoadState,ActiveState,SubState,Result,MainPID,ExecMainCode,ExecMainStatus

    capture journal-export journalctl --system --boot="$BOOT_ID" \
        --unit="$UNIT" --since="$START" --until="$END" --no-pager \
        --output=export \
        --output-fields=_BOOT_ID,_SYSTEMD_UNIT,UNIT,_PID,PRIORITY,MESSAGE

    capture journal-readable journalctl --system --boot="$BOOT_ID" \
        --unit="$UNIT" --since="$START" --until="$END" --no-pager \
        --utc --output=short-iso-precise
else
    printf 'Chưa có Boot ID hợp lệ; chưa truy vấn journal.\n' >&2
fi
```

Bản export trên **cố ý giới hạn trường**, không phải bản đầy đủ của journal. `--since` và `--until` lấy cả hai mốc biên; `--unit` và `--boot` thu hẹp tập bản ghi. `--utc` định dạng giờ hiển thị; các biến đầu vào vẫn ghi `UTC` tường minh. Không thêm `-p err` hay `-n` vào lần thu nhận này để tránh bỏ mất ngữ cảnh. Xem [journalctl](https://www.freedesktop.org/software/systemd/man/255/journalctl.html).

`systemctl show` với danh sách thuộc tính giúp lưu trạng thái có cấu trúc mà không kéo toàn bộ cấu hình unit. Nó phản ánh trạng thái lúc hỏi, không phải trạng thái tại `START`. Xem [systemctl](https://www.freedesktop.org/software/systemd/man/255/systemctl.html).

Giữ `journal-export.out` như dữ liệu export dù đuôi tệp là `.out`. Định dạng export khác tệp journal nhị phân gốc, có thể chứa trường không thuần văn bản; không đổi đuôi thành `.journal` rồi đưa vào `journalctl --file`. Phân tích trên bản làm việc bằng công cụ phù hợp định dạng. Xem [Journal Export Format](https://systemd.io/JOURNAL_EXPORT_FORMATS/).

Hai lần truy vấn không tạo một snapshot chung. Nhật ký đến muộn hoặc bị xoay vòng giữa hai lần có thể làm kết quả khác nhau. Ghi sự khác biệt nếu thấy, không chỉnh hai tệp cho giống nhau.

### 4.6. Kiểm tra trước khi phân tích

Với từng nhãn, đối chiếu bộ ba `.meta`, `.out`, `.err`: lệnh có chạy đúng không, có lỗi quyền/tùy chọn không, có bản ghi đúng unit và thời gian dự kiến không? Không dùng số dòng làm số sự kiện của export vì một sự kiện có nhiều trường.

Tệp rỗng hoặc thông báo không có bản ghi **không chứng minh sự cố không xảy ra**. Kiểm tra lần lượt: Boot ID, UTC, tên unit, quyền đọc và việc nguồn còn được lưu hay không. Không tự mở rộng sang toàn bộ máy khi chưa có lý do và phạm vi phù hợp.

Journal có thể lưu tạm dưới `/run/log/journal` hoặc lâu dài dưới `/var/log/journal`, tùy cấu hình. Nhật ký cũ cũng có thể không còn do chính sách lưu giữ hoặc giới hạn lưu trữ. Việc đổi sang lưu lâu dài sau sự cố không khôi phục dữ liệu đã mất. Xem [journald.conf](https://www.freedesktop.org/software/systemd/man/255/journald.conf.html).

## 5. Từ dữ kiện giả lập đến dòng thời gian

Phần này là **bộ dữ kiện để tự đối chiếu**, không phải kết quả đã chạy các lệnh trên. Giả sử tất cả sự kiện journal thuộc cùng Boot ID giả lập `11111111222233334444555566667777`, và chưa xác định sai số đồng hồ lịch.

| ID | UTC do nguồn cung cấp | Monotonic, microsecond | Nguồn giả lập | Quan sát |
| --- | --- | ---: | --- | --- |
| E01 | `2026-05-12T02:19:58.200000Z` | 3598200000 | Bản trích ứng dụng | Ứng dụng báo cấu hình không hợp lệ |
| E02 | `2026-05-12T02:19:58.220000Z` | 3598220000 | Bản trích trình quản lý dịch vụ | Tiến trình chính kết thúc, mã thoát 1 |
| E03 | `2026-05-12T02:19:58.225000Z` | 3598225000 | Bản trích trình quản lý dịch vụ | Unit chuyển sang trạng thái lỗi |
| E04 | `2026-05-12T02:20:00Z` | Không có | Ghi nhận của người vận hành | Kiểm tra sức khỏe không trả lời |

### Tự làm

1. Tính khoảng cách giữa E01 và E03 từ mốc monotonic.
2. E04 có chứng minh dịch vụ bắt đầu ngừng hoạt động đúng lúc `02:20:00Z` không?
3. Có thể kết luận APT đã làm hỏng cấu hình không?
4. Nếu không thấy bản ghi trước E01, có thể khẳng định đó là lỗi đầu tiên không?

### Tự đối chiếu

- E03 − E01 = `3598225000 − 3598200000 = 25000` microsecond = **25 ms**, là chênh lệch thời điểm nhận hai bản ghi trong cùng boot. Không tự coi đó là toàn bộ thời gian ngừng dịch vụ.
- E04 là mốc phát hiện/báo lại, chưa phải mốc bắt đầu gián đoạn. Nguồn và độ chính xác của nó khác nguồn journal.
- Chưa có dữ kiện về APT hoặc một thay đổi cấu hình cụ thể. “Báo cấu hình không hợp lệ” là nội dung ứng dụng báo, chưa chứng minh ai thay đổi gì hay lỗi xuất hiện do đâu.
- Không thấy bản ghi cũ hơn có thể do cửa sổ lọc, giới hạn quyền hoặc thiếu dữ liệu. Chưa đủ để tuyên bố E01 là lỗi đầu tiên.

Một kết luận phù hợp:

> Trong tập dữ kiện giả lập đã giới hạn, ứng dụng báo cấu hình không hợp lệ trước khi tiến trình thoát và unit chuyển lỗi. Các bản ghi journal cùng boot cách nhau 25 ms từ E01 đến E03. Người vận hành phát hiện triệu chứng lúc 02:20 UTC. Chưa xác định thời điểm bắt đầu ảnh hưởng, sai số đồng hồ hoặc thay đổi gây lỗi.

Trong hồ sơ thực, mỗi dòng thời gian phải trỏ được đến tệp thu nhận và bản ghi cụ thể, chẳng hạn cursor hoặc định danh sự kiện do bộ phân tích gán. Ghi riêng **quan sát**, **diễn giải** và **việc cần kiểm tra tiếp**. Không chèn nhận định vào tệp raw.

## 6. Đóng gói, kiểm tra toàn vẹn và bàn giao

Chỉ băm sau khi các lệnh thu nhận đã kết thúc và bộ tệp raw đã được kiểm tra. Ví dụ sau băm tất cả các tệp trực tiếp trong `raw`, bao gồm cả metadata và lỗi; không băm thư mục ghi chú đang tiếp tục chỉnh sửa.

```bash
(
    cd "$CASE_DIR" || exit 1
    sha256sum raw/* > SHA256SUMS
    sha256sum --check SHA256SUMS
)
```

Phải kiểm tra cả lần tạo danh sách băm lẫn lần kiểm tra. Nếu có lỗi hoặc bất kỳ dòng nào không `OK`, chưa coi gói đã sẵn sàng. Khi chuyển sang đích khác đã được phê duyệt, kiểm tra lại từ thư mục chứa `SHA256SUMS` để các đường dẫn tương đối khớp. Cú pháp tạo/kiểm tra được mô tả trong [hướng dẫn sha256sum của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/sha256sum.1.html).

Giá trị băm cho biết dữ liệu khớp với danh sách băm đang dùng. Nó không chứng minh nội dung log đúng sự thật, nguồn chưa từng bị sửa trước thu nhận, hay danh sách băm có nguồn gốc đáng tin. Vì vậy cần bảo vệ cả gói và manifest, đồng thời lưu ghi nhận bàn giao tại nơi có kiểm soát truy cập.

Hồ sơ bàn giao nên ghi:

- Mã vụ việc, nguồn, người thu nhận, phạm vi và thời gian bắt đầu/kết thúc.
- Boot ID, múi giờ, tình trạng đồng hồ và sai số chưa biết.
- Danh sách tệp, bộ lọc/trường bị loại, phiên bản công cụ, lỗi và phần dữ liệu còn thiếu.
- Vị trí gói, kết quả kiểm tra SHA-256, người nhận, thời điểm và mục đích bàn giao.
- Các hành động khôi phục đã thực hiện, tách khỏi hoạt động thu nhận.

Giữ bản thu nhận trong vùng hạn chế; phân tích trên `work` hoặc bản sao được phép. Nếu cần gửi báo cáo ra ngoài nhóm được quyền xem, tạo bản dẫn xuất đã che dữ liệu, ghi rõ mục nào đã che và băm bản dẫn xuất riêng. Không sửa raw rồi giữ nguyên manifest cũ; không gửi gói chưa kiểm tra lên dịch vụ công cộng.

## 7. Checklist kết thúc

- [ ] Đúng máy, đúng quyền, đúng câu hỏi và không thu thừa dữ liệu nhạy cảm.
- [ ] Mốc sự cố có ngày, múi giờ; cửa sổ truy vấn ghi UTC rõ ràng.
- [ ] Boot ID đã đối chiếu; không trộn mốc monotonic giữa các boot.
- [ ] Thông tin OS, kernel và trạng thái hiện tại được tách khỏi lịch sử sự cố.
- [ ] Có câu lệnh, stdout, stderr, mã thoát và thời điểm thu nhận cho từng bước.
- [ ] Nêu rõ đây là bản trích có giới hạn trường và giới hạn thời gian.
- [ ] Phân biệt bằng chứng quan sát với suy luận nguyên nhân; ghi cả điều chưa biết.
- [ ] Raw không bị chỉnh sửa; danh sách SHA-256 đã được kiểm tra.
- [ ] Người nhận và kênh bàn giao phù hợp phạm vi dữ liệu được phép.

**Nguyên tắc cốt lõi:** thu vừa đủ để trả lời câu hỏi, giữ ngữ cảnh thời gian và nguồn, rồi làm cho người khác kiểm tra lại được.

