# Đọc chỉ số PSI của CPU, bộ nhớ và I/O để xác định thời gian tác vụ phải chờ tài nguyên

## Mục tiêu

Trong quản trị hiệu năng Linux, câu hỏi không chỉ là “máy đã dùng bao nhiêu tài nguyên?” mà còn là “công việc bị chậm vì chờ tài nguyên nào?”. Bài này dùng Ubuntu làm môi trường thực hành để:

- Đọc đúng các tệp PSI và phân biệt `some`, `full`, các giá trị `avg` và `total`.
- Tính phần thời gian bị đình trệ trong một khoảng đo riêng.
- Chọn hướng kiểm tra tiếp theo, thay vì kết luận thiếu CPU, RAM hay ổ đĩa chỉ từ một con số.

Các lệnh thực hành bên dưới chỉ đọc trạng thái. Không cần tạo tải, dừng dịch vụ, thay giới hạn tài nguyên hay sửa tham số khởi động.

## 1. PSI bổ sung điều gì cho số liệu sử dụng?

PSI là **Pressure Stall Information**, cơ chế của nhân Linux ghi nhận áp lực tài nguyên dưới dạng thời gian đình trệ của tác vụ. Giao diện toàn hệ thống gồm:

| Tài nguyên | Tệp |
|---|---|
| CPU | `/proc/pressure/cpu` |
| Bộ nhớ | `/proc/pressure/memory` |
| I/O | `/proc/pressure/io` |

Các tệp xuất hiện khi nhân hỗ trợ và bật PSI. Cấu hình liên quan là `CONFIG_PSI`; một nhân có `CONFIG_PSI_DEFAULT_DISABLED=y` cần bật PSI khi khởi động. Đây là cơ chế trong nhân, không phải một gói cần cài bằng APT hoặc Snap. Xem [cấu hình PSI trong mã nguồn Linux](https://github.com/torvalds/linux/blob/master/init/Kconfig).

Hãy tách hai góc nhìn khi điều tra:

- **Sử dụng:** CPU đang bận bao nhiêu, bộ nhớ đang chứa bao nhiêu dữ liệu, thiết bị đang chuyển bao nhiêu byte.
- **Ảnh hưởng lên công việc:** có áp lực làm tác vụ mất cơ hội tiến triển hay không.

Trong thực hành, CPU bận chưa đủ để quyết định mua thêm CPU. Ngược lại, CPU không bận cũng chưa đủ để nói máy khỏe: dịch vụ có thể đang chờ nơi khác. PSI là bằng chứng bổ sung cho việc đặt câu hỏi, không thay thế số liệu ứng dụng.

### Kiểm tra trước khi đọc

Chạy trong Bash trên máy Ubuntu mà bạn được phép quản trị:

```bash
uname -r

for r in cpu memory io; do
    f="/proc/pressure/$r"
    if [ -r "$f" ]; then
        printf '\n== %s ==\n' "$r"
        cat "$f"
    else
        printf 'Không đọc được: %s\n' "$f"
    fi
done
```

Nếu không đọc được tệp, đừng ghi kết quả thành “PSI bằng 0”. Có thể kiểm tra thêm:

```bash
grep -E '^CONFIG_PSI(=|_)|^# CONFIG_PSI ' "/boot/config-$(uname -r)"
cat /proc/cmdline
```

Tệp cấu hình có thể không được cung cấp trong container hoặc một ảnh hệ thống tối giản. Khi đó, kiểm tra ở máy chủ quản lý nhân. Tham số `psi=` điều khiển bật/tắt theo dõi PSI; xem [tài liệu tham số khởi động của Linux](https://docs.kernel.org/admin-guide/kernel-parameters.html). Việc đổi tham số và khởi động lại nằm ngoài bài thực hành chỉ đọc này.

## 2. Giải mã một dòng PSI

Dạng dữ liệu gồm tên trạng thái và các cặp khóa–giá trị:

```text
some avg10=24.00 avg60=9.00 avg300=3.00 total=120000000
full avg10=8.00 avg60=2.00 avg300=0.50 total=30000000
```

| Thành phần | Cách đọc |
|---|---|
| `some` | Có tác vụ bị đình trệ vì tài nguyên đang xét. |
| `full` | Theo mô hình PSI, mọi tác vụ không nhàn rỗi đều bị đình trệ vì tài nguyên đó. |
| `avg10`, `avg60`, `avg300` | Tỷ lệ phần trăm theo các thang xu hướng 10, 60 và 300 giây. |
| `total` | Bộ đếm thời gian đình trệ tích lũy, đơn vị microsecond, ký hiệu µs. |

`full` là phần nằm trong `some`, không phải lượng thời gian cộng thêm. Riêng **CPU `full` toàn hệ thống không có ý nghĩa chẩn đoán**: dòng này được báo bằng 0 trên các nhân cung cấp nó từ phiên bản 5.13. Xem [giao diện PSI chính thức](https://docs.kernel.org/accounting/psi.html).

Hai lưu ý giúp tránh diễn giải quá mức:

1. Trên máy nhiều CPU, nhân tổng hợp các khoảng đình trệ với trọng số theo hoạt động CPU. Không đọc PSI như đồng hồ xác nhận toàn bộ máy cùng đứng im trong từng microsecond.
2. Các giá trị `avg` được làm mượt theo hàm mũ. Chúng không phải phép chia chính xác trên một cửa sổ chữ nhật vừa kết thúc.

Cách tổng hợp và làm mượt được mô tả trong [mã nguồn triển khai PSI của Linux](https://raw.githubusercontent.com/torvalds/linux/master/kernel/sched/psi.c).

Với dữ liệu minh họa phía trên, cách báo cáo hữu ích là: “áp lực bộ nhớ gần đây cao hơn xu hướng dài hơn”. Không chuyển `avg10=24.00` thành “24% RAM bị dùng”, “24% tiến trình bị treo” hoặc “mỗi yêu cầu chậm thêm 24%”.

## 3. Một tình huống xuyên suốt: API chậm khi tác vụ nền chạy

### Đề bài

Bạn quản trị một máy chủ Ubuntu có dịch vụ `api.service`. Khi tác vụ nhập dữ liệu nền chạy, p95 thời gian phản hồi API tăng từ 180 ms lên 900 ms, trong khi lượng yêu cầu gần như không đổi.

Bạn muốn chọn hướng kiểm tra đầu tiên. Chưa có bằng chứng rằng tác vụ nền là nguyên nhân. Không thay cấu hình trong lúc thu thập dữ liệu.

Để lấy hai ảnh chụp, dùng:

```bash
for n in 1 2; do
    printf '\n--- snapshot %s ---\n' "$n"
    date --iso-8601=seconds
    awk '{printf "uptime_seconds=%s\n", $1}' /proc/uptime

    for r in cpu memory io; do
        printf '[%s]\n' "$r"
        cat "/proc/pressure/$r"
    done

    if [ "$n" -eq 1 ]; then
        sleep 10
    fi
done
```

Chỉ chạy sau khi cả ba tệp đọc được. `sleep 10` không bảo đảm hai lần đo cách nhau đúng 10,000 giây: còn thời gian chạy các lệnh và lập lịch. Dùng chênh lệch thời gian thực tế để tính. Các tệp được đọc lần lượt, không phải một ảnh chụp nguyên tử; tránh diễn giải chênh lệch rất nhỏ giữa các tài nguyên.

Trong **bộ dữ liệu giả lập duy nhất của bài**, hai lần đo cách nhau đúng 10,000 giây, máy không khởi động lại, không tạm ngưng và phạm vi đo không đổi. Tại lần thứ hai:

```text
[cpu]
some avg10=1.20 avg60=0.60 avg300=0.25 total=40000000
full avg10=0.00 avg60=0.00 avg300=0.00 total=0

[memory]
some avg10=24.00 avg60=9.00 avg300=3.00 total=120000000
full avg10=8.00 avg60=2.00 avg300=0.50 total=30000000

[io]
some avg10=12.00 avg60=5.00 avg300=1.80 total=90000000
full avg10=3.00 avg60=1.00 avg300=0.20 total=20000000
```

Các bộ đếm ở hai lần đo:

| Tài nguyên, trạng thái | `total` tại t0 (µs) | `total` tại t1 (µs) |
|---|---:|---:|
| CPU `some` | 39.800.000 | 40.000.000 |
| Bộ nhớ `some` | 117.000.000 | 120.000.000 |
| Bộ nhớ `full` | 29.000.000 | 30.000.000 |
| I/O `some` | 88.500.000 | 90.000.000 |
| I/O `full` | 19.700.000 | 20.000.000 |

Trước khi đọc phần đối chiếu, hãy tự trả lời:

1. Trong khoảng này, áp lực nào nổi bật nhất?
2. Bộ nhớ `some` và `full` tương ứng bao nhiêu giây, bao nhiêu phần trăm?
3. Có thể khẳng định API là tác vụ bị ảnh hưởng, hoặc thiết bị lưu trữ bị hỏng, hay chưa?

### Tính tỷ lệ bằng chênh lệch bộ đếm

Không chia trực tiếp `total` tại t1 cho 10 giây. Bộ đếm đó còn chứa lịch sử trước t0. Với cùng tài nguyên, trạng thái và phạm vi:

```text
delta_us = total_t1 - total_t0

stall_seconds = delta_us / 1.000.000

pressure_percent =
    100 × delta_us / (elapsed_seconds × 1.000.000)
```

Dựa trên dữ liệu đề bài:

| Tài nguyên, trạng thái | Chênh lệch (µs) | Thời gian PSI quy đổi | Tỷ lệ trong khoảng đo |
|---|---:|---:|---:|
| CPU `some` | 200.000 | 0,2 giây | 2% |
| Bộ nhớ `some` | 3.000.000 | 3,0 giây | 30% |
| Bộ nhớ `full` | 1.000.000 | 1,0 giây | 10% |
| I/O `some` | 1.500.000 | 1,5 giây | 15% |
| I/O `full` | 300.000 | 0,3 giây | 3% |

Đây là thời gian áp lực tổng hợp theo PSI, **không phải tổng số giây chờ của mọi luồng**, cũng không phải thời gian chờ của một yêu cầu API cụ thể.

Các kết quả không cần trùng với `avg10`. Một bên dùng hai đầu mút do bạn chọn; bên kia là xu hướng đã làm mượt.

### Tự đối chiếu và kết luận đúng mức

**Ưu tiên điều tra bộ nhớ**, đồng thời kiểm tra I/O liên quan. Trong khoảng đang xét, bộ nhớ có cả `some` và `full` nổi bật hơn hai nhóm còn lại. CPU `some` thấp hơn, nên dữ liệu chưa ủng hộ việc chọn thiếu CPU làm giả thuyết đầu tiên.

Tuy nhiên:

- 30% và 10% của bộ nhớ không cộng thành 40%; `full` đã nằm trong `some`.
- Không cộng 30% bộ nhớ với 15% I/O để suy ra máy “chậm 45%”. Các khoảng đình trệ có thể chồng lấn.
- Hai nhóm cùng tăng chưa chứng minh nhóm nào gây ra nhóm nào.
- PSI toàn máy chưa cho biết chính API hay tác vụ nền đang chịu ảnh hưởng.

Một bản ghi chẩn đoán tốt cho tình huống này:

> Trong khoảng đo 10 giây, PSI bộ nhớ some/full lần lượt là 30%/10%, I/O some/full là 15%/3%, CPU some là 2%. Cùng lúc, p95 API là 900 ms. Ưu tiên kiểm tra áp lực bộ nhớ và xác định phạm vi dịch vụ bị ảnh hưởng; chưa kết luận nguyên nhân gốc.

Đây là suy luận từ dữ liệu giả lập, không phải một ngưỡng chuẩn áp dụng cho mọi máy chủ.

## 4. Thu hẹp từ toàn máy xuống dịch vụ

Trên cgroup v2, các tệp `cpu.pressure`, `memory.pressure` và `io.pressure` ghi nhận áp lực của nhóm tác vụ. Phạm vi này giúp kiểm tra giả thuyết về API thay vì gán toàn bộ PSI của máy cho API. Giao diện theo cgroup được mô tả trong [tài liệu PSI](https://docs.kernel.org/accounting/psi.html#cgroup2-interface).

Vẫn với `api.service` trong tình huống trên, lấy đường dẫn bằng `systemctl show`. Tùy chọn `--property` chọn thuộc tính và `--value` chỉ in giá trị; xem [tài liệu systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

```bash
unit=api.service
cg=$(systemctl show "$unit" --property=ControlGroup --value)

if [ -r /sys/fs/cgroup/cgroup.controllers ] &&
   [ -n "$cg" ] && [ "$cg" != "/" ]; then
    for r in cpu memory io; do
        f="/sys/fs/cgroup${cg}/${r}.pressure"
        if [ -r "$f" ]; then
            printf '\n== %s: %s ==\n' "$unit" "$r"
            cat "$f"
        else
            printf 'Không đọc được: %s\n' "$f"
        fi
    done
else
    printf 'Chưa xác định được cgroup v2 riêng của dịch vụ.\n'
fi
```

Thay tên unit bằng dịch vụ thực tế mà bạn quản trị. Đo ở host và kiểm tra lại đường dẫn nếu dịch vụ khởi động lại; không lấy chênh lệch bộ đếm giữa hai cgroup có vòng đời khác nhau.

Một giới hạn cgroup cũng có thể ảnh hưởng khi máy chủ vẫn còn tài nguyên. Khi điều tra trường hợp bộ nhớ, đọc thêm `memory.current`, `memory.high`, `memory.max` và chênh lệch `memory.events` trong cùng cgroup. Đặc biệt, bộ đếm `high` tăng cho biết có sự kiện vượt ngưỡng cao dẫn tới điều tiết và thu hồi bộ nhớ trực tiếp. Xem [giao diện bộ nhớ của cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files).

Không bỏ qua CPU `full` ở phạm vi cgroup chỉ vì CPU `full` toàn máy không dùng được: hai phạm vi có ý nghĩa khác nhau. [Triển khai PSI](https://raw.githubusercontent.com/torvalds/linux/master/kernel/sched/psi.c) giải thích CPU `full` của cgroup có thể phản ánh việc các tác vụ trong nhóm không được chạy trong khi CPU dành cho bên ngoài, hoặc nhóm bị điều tiết bởi `cpu.max`.

## 5. Chọn bằng chứng bổ sung trước khi xử lý

Dùng bảng này để chọn câu hỏi tiếp theo, không dùng làm máy suy luận nguyên nhân tự động:

| Dấu hiệu quan sát | Câu hỏi nên kiểm tra |
|---|---|
| CPU `some` tăng cùng độ trễ | Có hàng đợi runnable, cạnh tranh CPU, giới hạn quota hoặc ràng buộc CPU của dịch vụ không? |
| Bộ nhớ `some/full` tăng | Phạm vi nào chịu áp lực? Có thu hồi trang, swap, hoặc sự kiện giới hạn bộ nhớ không? |
| I/O `some/full` tăng | Thiết bị, khối lượng truy cập hoặc giới hạn I/O nào liên quan đến dịch vụ? |
| PSI thấp nhưng API vẫn chậm | Có thời gian chờ mạng, khóa ứng dụng, hàng đợi nội bộ hoặc hệ thống phụ thuộc không? |

Trong tình huống API, bước tiếp theo nên là thu thập đồng thời:

- PSI toàn máy và cgroup của API trong cùng khoảng thời gian.
- Độ trễ, lưu lượng và lỗi API; thời điểm bắt đầu/kết thúc tác vụ nhập dữ liệu.
- Mức bộ nhớ, sự kiện giới hạn và hoạt động thu hồi/swap.
- Độ trễ thiết bị I/O nếu dữ liệu bộ nhớ chưa giải thích được hiện tượng.

Sau khi có bằng chứng, mới chọn một thay đổi nhỏ và có thể hoàn tác, rồi đo lại với tải tương đương. Không tự động tăng giới hạn bộ nhớ, tắt swap, xóa cache hoặc dừng dịch vụ chỉ vì PSI cao.

## 6. Đưa PSI vào giám sát

Không có một mức PSI “tốt/xấu” chung cho mọi ứng dụng. Với dịch vụ trong bài, hãy thu baseline khi p95 đạt mục tiêu, so sánh những đợt tải tương đương, rồi thử quy tắc cảnh báo dựa trên:

1. Phạm vi rõ ràng: host nào, cgroup nào.
2. Tài nguyên và trạng thái rõ ràng: không gộp tất cả thành một số.
3. Mức tăng kéo dài đủ lâu để đáng điều tra.
4. Bằng chứng tác động như p95 hoặc lỗi API.

Giữ các giá trị `avg` như tỷ lệ phần trăm. Với `total`, lưu đúng đơn vị rồi tính chênh lệch theo thời gian. Một số hệ giám sát chuyển counter sang giây; khi đó không chia thêm cho một triệu.

Nếu bộ đếm giảm hoặc phạm vi thay đổi, đánh dấu mẫu không hợp lệ và bắt đầu đường cơ sở mới. Không biến mẫu thiếu thành 0 và không tính ra “áp lực âm”. Bản ghi cần kèm thời điểm, thời lượng đo, phiên bản nhân và danh tính cgroup để có thể đối chiếu.

## 7. Những điều cần nhớ

- PSI mô tả đình trệ vì tài nguyên, không phải phần trăm sử dụng tài nguyên.
- Phân biệt `some` với `full`; không cộng hai dòng.
- Dùng `avg` để nhìn xu hướng, dùng chênh lệch `total` để xem khoảng đo riêng.
- Không suy từ PSI toàn máy ra thời gian chờ của từng tiến trình hoặc yêu cầu.
- Trong ví dụ API, áp lực bộ nhớ là hướng điều tra đầu tiên, chưa phải nguyên nhân đã được chứng minh.
- Kết luận đáng tin phải nối được ba phần: **áp lực ở đâu, công việc nào bị ảnh hưởng, và bằng chứng nào giải thích mối liên hệ**.

