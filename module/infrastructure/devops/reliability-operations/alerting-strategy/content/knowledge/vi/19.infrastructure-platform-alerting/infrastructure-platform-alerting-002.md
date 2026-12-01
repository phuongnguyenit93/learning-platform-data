# Dự báo hết dung lượng đĩa dựa trên thời gian còn lại

Disk alert thường bắt đầu từ một ngưỡng phần trăm như “dung lượng còn trống dưới 10%”. Ngưỡng này hữu ích nhưng chưa trả lời được câu hỏi quan trọng khi vận hành: với tốc độ ghi hiện tại, filesystem còn bao lâu trước khi đầy? Một volume 90% có thể vẫn còn nhiều ngày nếu tốc độ tăng dữ liệu thấp; một volume mới dùng 65% có thể hết dung lượng trong vài giờ nếu log hoặc dữ liệu tăng đột biến.

Time-to-full (TTF) ước lượng thời gian còn lại trước khi dung lượng khả dụng chạm ngưỡng cạn, dựa trên xu hướng tiêu thụ trong một cửa sổ quan sát. Dự báo giúp đội trực ưu tiên theo mức khẩn cấp, chuẩn bị mở rộng volume hoặc dọn dữ liệu theo quy trình. Đây là phép ngoại suy từ dữ liệu quá khứ, không phải lời bảo đảm về tương lai: tốc độ ghi có thể thay đổi, workload có tính chu kỳ và một lần cleanup có thể làm xu hướng đảo chiều.

Sau bài học này, bạn có thể:

- Phân biệt dung lượng total, free, available và used của filesystem.
- Tính tốc độ giảm dung lượng khả dụng và ước lượng thời gian còn lại.
- Dùng PromQL deriv() và predict_linear() để tạo tín hiệu dự báo.
- Lọc filesystem cần giám sát và tránh cảnh báo từ pseudo-filesystem hoặc mount không liên quan.
- Kết hợp TTF với tỷ lệ dung lượng còn lại, inode, quota và telemetry health.
- Chọn cửa sổ quan sát, forecast horizon và ngưỡng cảnh báo phù hợp.
- Nhận diện dự báo không đáng tin khi dữ liệu thiếu, traffic có chu kỳ hoặc dung lượng thay đổi.
- Chuyển cảnh báo thành hành động mở rộng, dọn dẹp hoặc giảm tốc độ ghi có kiểm soát.

## 1. Vì sao phần trăm dung lượng chưa đủ?

Giả sử hai filesystem đều còn 20% dung lượng:

| Filesystem | Tổng dung lượng | Còn khả dụng | Tốc độ tiêu thụ | Thời gian cạn ước tính |
|---|---:|---:|---:|---:|
| /var/lib/app | 500 GiB | 100 GiB | 1 GiB/giờ | 100 giờ |
| /var/log | 500 GiB | 100 GiB | 20 GiB/giờ | 5 giờ |

Nếu chỉ cảnh báo khi available dưới 10%, cả hai filesystem đều có thể chưa cảnh báo. Nhưng /var/log cần được xử lý sớm vì tốc độ tăng dữ liệu rất cao. TTF bổ sung góc nhìn tốc độ và thời gian, giúp đội vận hành ưu tiên theo thời gian còn lại thay vì chỉ theo phần trăm đã dùng.

Ngược lại, một filesystem còn 2% nhưng tốc độ tiêu thụ gần bằng 0 vẫn cần cảnh báo dung lượng thấp. TTF không thay thế ngưỡng dung lượng tuyệt đối hoặc tỷ lệ; nên kết hợp các tín hiệu để tránh bỏ sót.

## 2. Hiểu đúng các đại lượng dung lượng

Trên Linux, filesystem thường có nhiều con số khác nhau:

- **Size / total:** tổng dung lượng filesystem báo cáo.
- **Free:** số block chưa được cấp phát, có thể bao gồm phần dành riêng cho superuser hoặc hệ thống.
- **Available:** dung lượng còn có thể cấp cho tiến trình thông thường; thường nhỏ hơn free do reserved blocks.
- **Used:** dung lượng đã sử dụng theo cách tính của filesystem.
- **Inodes:** số đối tượng filesystem còn có thể tạo, độc lập với dung lượng byte.

Với node_exporter, các metric thường dùng gồm:

| Metric | Ý nghĩa | Dùng khi |
|---|---|---|
| node_filesystem_size_bytes | Tổng dung lượng filesystem. | Tính tỷ lệ hoặc quy mô volume. |
| node_filesystem_free_bytes | Dung lượng free theo filesystem. | Điều tra reserved blocks hoặc khác biệt với available. |
| node_filesystem_avail_bytes | Dung lượng khả dụng cho user thông thường. | Tính thời gian còn lại trước khi workload không còn ghi được theo quyền thông thường. |
| node_filesystem_files | Tổng số inode. | Xác định giới hạn số file. |
| node_filesystem_files_free | Số inode còn trống. | Dự báo cạn inode. |
| node_filesystem_readonly | Filesystem có đang read-only hay không. | Phát hiện trạng thái mount không thể ghi. |

Đối với cảnh báo vận hành cho ứng dụng, node_filesystem_avail_bytes thường là đại lượng phù hợp để dự báo vì nó phản ánh dung lượng còn cấp được cho tiến trình không đặc quyền. Nếu ứng dụng chạy với quyền đặc biệt hoặc có chính sách quota riêng, cần xác minh metric này có phản ánh đúng giới hạn mà ứng dụng gặp phải hay không.

Không suy ra available chỉ bằng size trừ used nếu nguồn metric và filesystem có reserved blocks, metadata hoặc semantics khác nhau. Dùng metric được exporter cung cấp và xác minh theo loại filesystem.

### Byte capacity và inode capacity là hai giới hạn khác nhau

Filesystem có thể còn nhiều GiB nhưng hết inode vì tạo ra hàng triệu file nhỏ. Ngược lại, inode còn nhiều nhưng một vài file lớn làm cạn byte capacity. Cần có cảnh báo riêng cho:

- Dung lượng byte còn lại.
- Tốc độ tiêu thụ byte và time-to-full.
- Inode còn lại và tốc độ tiêu thụ inode.
- Filesystem chuyển sang read-only hoặc mount biến mất.

TTF dựa trên byte không dự báo được thời điểm hết inode.

## 3. Công thức time-to-full

Gọi:

- A(t): dung lượng khả dụng tại thời điểm t, tính bằng byte.
- r: tốc độ thay đổi của dung lượng khả dụng, tính bằng byte/giây.
- r < 0: dung lượng khả dụng đang giảm.

Nếu giả định tốc độ giảm gần như không đổi, thời gian còn lại trước khi available chạm 0 là:

\[
\text{TTF} \approx \frac{A(t)}{-r}
\]

Đơn vị của phép chia là giây vì byte chia cho byte/giây cho kết quả giây.

Ví dụ, filesystem còn 72 GiB và dung lượng khả dụng giảm trung bình 3 GiB mỗi giờ:

\[
\text{TTF} = \frac{72\ \text{GiB}}{3\ \text{GiB/giờ}}
= 24\ \text{giờ}
\]

Nếu dung lượng giảm 6 GiB mỗi giờ:

\[
\text{TTF} = \frac{72}{6} = 12\ \text{giờ}
\]

Nếu r lớn hơn hoặc bằng 0, filesystem không có xu hướng giảm dung lượng trong cửa sổ đo. Khi đó không thể tính TTF hữu hạn từ xu hướng hiện tại. Không diễn giải giá trị âm hoặc vô hạn như một dự báo chính xác; hãy coi đó là “chưa có xu hướng cạn theo cửa sổ này”.

### Tính bằng phần dung lượng còn lại và tốc độ tăng used

Có thể diễn đạt tương đương bằng tốc độ tăng dung lượng đã dùng:

\[
\text{TTF} \approx
\frac{\text{Available bytes}}
{\text{Growth rate of used bytes}}
\]

Chỉ dùng cách này khi tốc độ tăng used được đo trên cùng filesystem, cùng phạm vi và cùng đơn vị. Nếu available và used bị ảnh hưởng khác nhau bởi reserved blocks hoặc metadata, hãy ưu tiên tính trực tiếp từ available.

## 4. Ước lượng xu hướng bằng PromQL

Prometheus lưu node_filesystem_avail_bytes như một gauge: giá trị có thể tăng sau cleanup hoặc resize và giảm khi dữ liệu được ghi. Vì vậy, không dùng rate() hoặc increase() vốn dành cho counter. Với gauge, deriv() ước lượng độ dốc tuyến tính và predict_linear() ngoại suy giá trị trong tương lai.

### Dùng deriv() để tính tốc độ giảm

Ví dụ:

~~~promql
deriv(node_filesystem_avail_bytes[6h])
~~~

deriv() dùng hồi quy tuyến tính trên các mẫu trong cửa sổ 6 giờ và trả về độ dốc theo đơn vị byte/giây. Diễn giải:

- Kết quả âm: dung lượng khả dụng có xu hướng giảm.
- Kết quả dương: dung lượng khả dụng có xu hướng tăng.
- Gần 0: chưa thấy xu hướng thay đổi đáng kể trong cửa sổ.

Đây là slope của đường hồi quy qua các mẫu, không phải chênh lệch chính xác giữa hai lần scrape gần nhất. Một vài spike ngắn có thể ảnh hưởng tới kết quả; cửa sổ dài hơn thường ổn định hơn nhưng phản ứng chậm hơn.

### Tính thời gian còn lại trực tiếp

Nếu deriv() âm, TTF tính bằng available bytes chia cho trị tuyệt đối của slope:

~~~promql
node_filesystem_avail_bytes
/
(-deriv(node_filesystem_avail_bytes[6h]))
~~~

Kết quả là số giây còn lại theo giả định tốc độ giảm tuyến tính tiếp tục. Biểu thức này chỉ có ý nghĩa khi slope âm. Nếu slope dương, phép chia có thể cho giá trị âm và không được diễn giải là thời gian còn lại.

Một điều kiện alert cần kiểm tra slope âm riêng:

~~~promql
(
  node_filesystem_avail_bytes
  /
  (-deriv(node_filesystem_avail_bytes[6h]))
) < 4 * 3600
and
deriv(node_filesystem_avail_bytes[6h]) < 0
~~~

Điều kiện này phát hiện filesystem có TTF dưới 4 giờ. Hai vế phải khớp cùng tập labels của filesystem để and giữ đúng series. Trong rule thực tế, cần lọc filesystem, kiểm tra metric size và thêm ngưỡng available tối thiểu để tránh cảnh báo trên volume không thuộc phạm vi.

## 5. Dùng predict_linear() để dự báo chạm ngưỡng

predict_linear(v range-vector, t) dự báo giá trị của gauge sau t giây dựa trên hồi quy tuyến tính của các mẫu trong range vector. Với available bytes, có thể hỏi: “Nếu xu hướng 6 giờ gần nhất tiếp tục, 24 giờ nữa dung lượng khả dụng có xuống dưới 0 không?”.

~~~promql
predict_linear(node_filesystem_avail_bytes[6h], 24 * 3600) < 0
~~~

Nếu biểu thức đúng, mô hình tuyến tính dự báo available bytes sẽ âm trong vòng 24 giờ. Đây là tín hiệu cần điều tra, không phải khẳng định volume chắc chắn đầy trong 24 giờ.

### Vì sao dự báo âm?

Giả sử available hiện tại là 40 GiB và slope trong cửa sổ là -2 GiB/giờ. Sau 24 giờ, dự báo tuyến tính là:

\[
40 - (2 \times 24) = -8\ \text{GiB}
\]

Vì kết quả dự báo âm, xu hướng hiện tại có thể làm filesystem cạn trước khi hết 24 giờ.

### Kết hợp dự báo với tỷ lệ còn trống

Một dự báo tuyến tính có thể nhạy với xu hướng trong cửa sổ. Kết hợp nó với tỷ lệ available còn lại giúp tránh một số cảnh báo do slope nhỏ, dữ liệu nhiễu hoặc volume có dung lượng rất lớn:

~~~promql
(
  predict_linear(
    node_filesystem_avail_bytes{
      fstype!~"tmpfs|devtmpfs|overlay|squashfs"
    }[6h],
    24 * 3600
  ) < 0
)
and
(
  node_filesystem_avail_bytes{
    fstype!~"tmpfs|devtmpfs|overlay|squashfs"
  }
  /
  node_filesystem_size_bytes{
    fstype!~"tmpfs|devtmpfs|overlay|squashfs"
  } < 0.15
)
and
(
  deriv(
    node_filesystem_avail_bytes{
      fstype!~"tmpfs|devtmpfs|overlay|squashfs"
    }[6h]
  ) < 0
)
~~~

Ví dụ trên loại một số pseudo-filesystem phổ biến. Danh sách filesystem cần loại và mountpoint cần theo dõi phải được điều chỉnh theo hệ điều hành, container runtime và hạ tầng của tổ chức. Không sao chép nguyên bộ lọc mà chưa kiểm tra các filesystem quan trọng như volume dữ liệu, volume log hoặc persistent volume.

## 6. Lọc đúng filesystem trước khi dự báo

Node exporter có thể thu thập nhiều mount không phải filesystem dữ liệu mà đội vận hành cần page:

- tmpfs, devtmpfs và một số pseudo-filesystem.
- overlay hoặc mount nội bộ của container runtime.
- squashfs, nsfs hoặc filesystem phục vụ hệ thống.
- Mountpoint tạm, runtime socket hoặc volume được tạo cho từng pod.
- Filesystem không thuộc service hoặc workload đang được quản lý.

Nếu không lọc, một mount tạm có thể tạo hàng trăm alert không có hành động hữu ích. Ngược lại, lọc quá rộng có thể bỏ qua volume dữ liệu quan trọng.

### Chọn theo fstype và mountpoint

Ví dụ chỉ theo dõi root filesystem và một mount dữ liệu:

~~~promql
node_filesystem_avail_bytes{
  mountpoint=~"/|/var/lib/data",
  fstype!~"tmpfs|devtmpfs|overlay|squashfs"
}
~~~

Regex trong Prometheus được neo với toàn bộ giá trị label. Hãy xác minh tên mountpoint thực tế trên host. Với Kubernetes, mountpoint có thể chứa đường dẫn động; nên ưu tiên labels đã chuẩn hóa hoặc metric từ lớp quản lý volume thay vì viết regex quá phức tạp.

### Giữ labels đủ để định tuyến

Các labels thường cần để nhận diện filesystem:

- instance hoặc node.
- device.
- mountpoint.
- fstype.
- cluster, region hoặc environment nếu được gắn từ scrape/relabel.
- team hoặc service nếu có mapping ownership đáng tin cậy.

Đừng aggregation tất cả filesystem thành một con số toàn cluster. Alert phải chỉ ra volume nào sắp đầy để người trực biết nơi xử lý. Nếu nhiều filesystem thuộc cùng một nhóm, có thể dùng recording rule hoặc dashboard để tổng hợp, nhưng alert cấp filesystem vẫn cần labels nhận diện cụ thể.

### Cẩn thận với device và mount trùng

Một filesystem có thể được mount ở nhiều đường dẫn hoặc xuất hiện qua bind mount. Cần xác định liệu mỗi series là một filesystem độc lập hay nhiều cách nhìn cùng một dung lượng. Nếu alert cho cả hai, người trực có thể nhận cảnh báo trùng. Chuẩn hóa theo device, mountpoint và ownership để chọn series đại diện.

## 7. Chọn cửa sổ quan sát và forecast horizon

Hai khoảng thời gian cần chọn riêng:

- **Observation window:** khoảng lịch sử dùng để ước lượng xu hướng, ví dụ 6 giờ hoặc 24 giờ.
- **Forecast horizon:** khoảng thời gian tương lai cần dự báo, ví dụ 4 giờ hoặc 24 giờ.

Observation window quá ngắn dễ bị ảnh hưởng bởi burst ghi, cleanup hoặc scrape bất thường. Quá dài có thể trộn nhiều chế độ hoạt động và làm chậm phát hiện thay đổi mới.

Forecast horizon quá xa so với observation window làm giả định tuyến tính kém tin cậy. Nếu chỉ quan sát 30 phút rồi dự báo 30 ngày, mô hình có thể ngoại suy một xu hướng ngắn sang tương lai rất xa.

| Đặc điểm workload | Observation window khởi đầu | Forecast horizon |
|---|---|---|
| Log tăng tương đối đều | 6–12 giờ | 4–24 giờ |
| Database có chu kỳ ngày/đêm | 24–72 giờ hoặc dài hơn nếu dữ liệu ổn định | 12–48 giờ |
| Batch job ghi dữ liệu theo đợt | Bao phủ ít nhất một vài chu kỳ job | Trước chu kỳ kế tiếp hoặc trước thời hạn vận hành |
| Cache hoặc temporary data thường xuyên được cleanup | 12–24 giờ và xem chu kỳ cleanup | Chỉ dự báo ngắn; kết hợp ngưỡng tuyệt đối |
| Volume tăng theo đợt migration/backfill | Theo dõi riêng thời gian migration | Dự báo theo tiến độ và kế hoạch migration |

Đây là điểm khởi đầu để thử nghiệm, không phải giá trị mặc định cho mọi hệ thống. Dùng lịch sử thực tế để xem dự báo có sai lệch theo chu kỳ không.

### Tránh giả định tốc độ luôn tuyến tính

Dung lượng có thể:

- Tăng nhanh trong giờ cao điểm rồi ổn định.
- Giảm sau cleanup hoặc log rotation.
- Tăng theo batch job vào một thời điểm cố định.
- Thay đổi đột ngột khi volume được resize.
- Giảm nhanh trong migration hoặc backfill rồi trở lại bình thường.
- Bị ảnh hưởng bởi snapshot, copy-on-write hoặc thin provisioning.

Nếu workload có chu kỳ, so sánh với cùng thời điểm trong các ngày trước và kết hợp lịch job. Với một lần tăng đột biến, hãy xem raw time series và event thay đổi trước khi tin vào slope.

## 8. Thiết kế nhiều mức cảnh báo

Không nên chỉ có một ngưỡng “disk gần đầy”. Kết hợp TTF với available ratio và mức độ quan trọng của filesystem.

Một chính sách minh họa:

| Mức | Điều kiện gợi ý | Hành động |
|---|---|---|
| Informational | Available giảm đều nhưng TTF còn nhiều ngày. | Theo dõi dashboard và capacity trend. |
| Ticket / warning | TTF dưới 72 giờ hoặc available dưới 15%. | Tạo ticket cho owner, kiểm tra growth source và kế hoạch capacity. |
| Urgent | TTF dưới 24 giờ hoặc available dưới 10%. | Thông báo owner và chuẩn bị mở rộng/dọn dữ liệu. |
| Page | TTF dưới 4 giờ hoặc available dưới 5% trên filesystem trọng yếu. | Đánh thức đội trực, đánh giá tác động và thực hiện runbook. |

Các con số là ví dụ. Điều chỉnh theo tốc độ cấp phát storage, thời gian phê duyệt mở rộng, tốc độ tăng dữ liệu và mức độ ảnh hưởng khi filesystem đầy.

### Ví dụ alert rule dùng predict_linear()

~~~yaml
groups:
  - name: filesystem-capacity
    rules:
      - alert: FilesystemPredictedFullWithin24Hours
        expr: |
          (
            predict_linear(
              node_filesystem_avail_bytes{
                fstype!~"tmpfs|devtmpfs|overlay|squashfs"
              }[6h],
              24 * 3600
            ) < 0
          )
          and
          (
            node_filesystem_avail_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            }
            /
            node_filesystem_size_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            } < 0.15
          )
          and
          (
            deriv(
              node_filesystem_avail_bytes{
                fstype!~"tmpfs|devtmpfs|overlay|squashfs"
              }[6h]
            ) < 0
          )
        for: 15m
        labels:
          severity: warning
          team: platform
        annotations:
          summary: "Filesystem có nguy cơ đầy trong 24 giờ"
          description: "Node {{ $labels.instance }}, mount {{ $labels.mountpoint }} đang có xu hướng cạn dung lượng."
          runbook_url: "https://runbooks.example.internal/platform/filesystem-capacity"
~~~

Rule minh họa giả định node exporter cung cấp labels và metric size tương ứng. Trong cấu hình thực tế:

- Thêm lọc mountpoint để chỉ theo dõi filesystem cần quản lý.
- Bảo đảm numerator và denominator có cùng labels để vector matching đúng.
- Thêm cluster, region, env và owner theo schema của tổ chức.
- Xác minh for không làm trễ cảnh báo quá mức so với thời gian còn lại.
- Có rule riêng cho available thấp tuyệt đối và no-data.
- Dùng runbook URL đã được kiểm tra quyền truy cập.

### Ví dụ alert rule cho time-to-full dưới 4 giờ

~~~yaml
groups:
  - name: filesystem-capacity-critical
    rules:
      - alert: FilesystemTimeToFullUnderFourHours
        expr: |
          (
            node_filesystem_avail_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            }
            /
            (
              -deriv(
                node_filesystem_avail_bytes{
                  fstype!~"tmpfs|devtmpfs|overlay|squashfs"
                }[6h]
              )
            )
          ) < 4 * 3600
          and
          deriv(
            node_filesystem_avail_bytes{
              fstype!~"tmpfs|devtmpfs|overlay|squashfs"
            }[6h]
          ) < 0
        for: 10m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "Filesystem có thể đầy trong dưới 4 giờ"
          description: "Kiểm tra node {{ $labels.instance }}, device {{ $labels.device }}, mount {{ $labels.mountpoint }}."
          runbook_url: "https://runbooks.example.internal/platform/filesystem-capacity"
~~~

Điều kiện slope âm là bắt buộc. Nếu không, khi dung lượng khả dụng đang tăng, phép chia cho -deriv() có thể tạo giá trị âm và vô tình thỏa ngưỡng nhỏ hơn 4 giờ. Cần kiểm tra vector matching và labels thực tế trước khi triển khai.

## 9. Tính thử bằng số liệu

Giả sử một volume dữ liệu có:

- Size: 500 GiB.
- Available hiện tại: 60 GiB.
- Slope deriv() trong 6 giờ: -2.5 GiB/giờ.

Thời gian cạn:

\[
\text{TTF} = \frac{60}{2.5} = 24\ \text{giờ}
\]

Nếu tốc độ tăng thành 5 GiB/giờ:

\[
\text{TTF} = \frac{60}{5} = 12\ \text{giờ}
\]

Nếu sau cleanup slope đổi thành +1 GiB/giờ, xu hướng hiện tại không còn cho thấy filesystem đang tiến tới cạn. Không nên hiển thị TTF âm; hãy hiển thị trạng thái “không có xu hướng giảm” và tiếp tục theo dõi available ratio.

### Bảng ví dụ

| Available | Tốc độ giảm | TTF ước tính | Cách phản ứng |
|---:|---:|---:|---|
| 200 GiB | 1 GiB/giờ | 200 giờ | Theo dõi, lập kế hoạch capacity. |
| 60 GiB | 2.5 GiB/giờ | 24 giờ | Ticket/urgent tùy filesystem. |
| 24 GiB | 4 GiB/giờ | 6 giờ | Liên hệ owner và chuẩn bị hành động. |
| 8 GiB | 4 GiB/giờ | 2 giờ | Page nếu filesystem phục vụ workload trọng yếu. |
| 5 GiB | 0 GiB/giờ | Không tính được từ slope | Dựa vào ngưỡng tuyệt đối, kiểm tra metric và xu hướng dài hơn. |
| 80 GiB | Tăng 1 GiB/giờ | Không có xu hướng cạn | Không tạo TTF dương hữu hạn; vẫn theo dõi tỷ lệ và inode. |

## 10. Inode, quota và giới hạn của volume

TTF của filesystem không đại diện cho mọi giới hạn ghi dữ liệu.

### Dự báo inode

Có thể áp dụng cùng nguyên tắc cho node_filesystem_files_free:

~~~promql
predict_linear(node_filesystem_files_free[6h], 24 * 3600) < 0
~~~

Điều này dự báo số inode tự do có thể chạm 0 trong 24 giờ nếu xu hướng giảm tiếp tục. Cần lọc filesystem và kiểm tra slope âm tương tự như dự báo byte capacity.

### Quota và giới hạn storage khác

Một process hoặc user có thể hết quota dù filesystem còn nhiều dung lượng. Persistent volume claim có thể bị giới hạn bởi storage class hoặc quota của nền tảng. Với các trường hợp này, cần lấy metric từ quota manager, Kubernetes hoặc storage platform tương ứng.

Phân biệt:

- Filesystem capacity: giới hạn của filesystem đã mount.
- User/group/project quota: giới hạn dung lượng hoặc inode cho một đối tượng.
- PVC capacity: dung lượng volume được cấp cho workload.
- Backend storage capacity: dung lượng thực tế của pool hoặc thiết bị lưu trữ.
- Thin provisioning: dung lượng logic đã cấp có thể lớn hơn dung lượng vật lý backend.

Một filesystem báo còn trống không đảm bảo storage backend còn khả năng cấp phát. Nếu hạ tầng dùng thin provisioning, theo dõi cả pool capacity và overcommit.

## 11. Các trường hợp làm dự báo sai

### Dữ liệu thiếu hoặc scrape gián đoạn

deriv() và predict_linear() cần đủ mẫu trong range. Khi exporter mất dữ liệu, target bị scrape lỗi hoặc series biến mất, kết quả có thể không xuất hiện. Không coi absence là dung lượng ổn định. Cần alert riêng cho exporter down, scrape failure hoặc filesystem metric stale.

### Volume vừa được resize

Khi size tăng đột ngột, available cũng có thể tăng. Hồi quy qua cả trước và sau resize có thể tạo slope không đại diện cho trạng thái mới. Xem change event resize và bắt đầu đánh giá lại sau khi có đủ mẫu trong cửa sổ mới.

### Cleanup hoặc log rotation

Cleanup làm available tăng đột ngột. Nếu cửa sổ quan sát bao gồm cả giai đoạn tăng và giảm, slope có thể gần 0 dù xu hướng ghi mới đang tăng. Có thể dùng cửa sổ ngắn hơn sau cleanup hoặc phân tích theo chu kỳ, nhưng phải bảo đảm đủ mẫu.

### Batch job và workload có chu kỳ

Một batch job có thể ghi nhiều dữ liệu trong 30 phút rồi kết thúc. Dự báo tuyến tính từ khoảng đó có thể báo đầy trong vài giờ dù ngày thường volume ổn định. So sánh nhiều chu kỳ và thêm change/job context trước khi page.

### Tốc độ tăng thay đổi theo thời gian

Tốc độ ghi có thể tăng nhanh theo số người dùng hoặc số partition. Dự báo tuyến tính có thể đánh giá thấp tốc độ tiêu thụ trong tương lai. Với workload có tăng trưởng theo tải, xem thêm forecast dựa trên traffic hoặc mô hình capacity riêng.

### Dữ liệu đã đầy hoặc filesystem read-only

Khi available gần 0 hoặc filesystem chuyển read-only, TTF không còn là cảnh báo sớm. Cần alert trực tiếp cho available thấp, readonly, write error và mount failure. Không đợi mô hình dự báo mới phản ứng.

## 12. Quy trình điều tra khi TTF thấp

1. **Xác nhận đối tượng:** node, device, mountpoint, filesystem type và owner.
2. **Kiểm tra số liệu hiện tại:** size, available, free, used và inode.
3. **Xem xu hướng:** biểu đồ available bytes, used bytes và slope trong nhiều cửa sổ.
4. **Tìm nguồn tăng dữ liệu:** logs, database files, cache, temp files, snapshots, core dumps hoặc batch output.
5. **Kiểm tra change context:** deploy, migration, config, log level, retention policy, backup hoặc resize gần đây.
6. **Đánh giá blast radius:** volume ảnh hưởng service nào, node nào và dependency nào.
7. **Chọn hành động an toàn:** mở rộng volume, cleanup theo retention, nén/rotate, giảm log verbosity hoặc điều tiết workload.
8. **Xác minh sau hành động:** available tăng, slope đổi, ứng dụng ghi được và filesystem không chuyển read-only.
9. **Cập nhật dự báo:** chờ đủ mẫu mới để TTF phản ánh trạng thái sau thay đổi.
10. **Ghi nhận nguyên nhân:** lưu nguồn tăng dữ liệu, hành động và kết quả để cải thiện capacity planning.

### Không xóa dữ liệu tùy tiện

Không xóa file đang mở, file database, WAL, journal, snapshot hoặc dữ liệu chưa xác định chỉ để giải phóng dung lượng. Dùng runbook của service, retention policy và quyền phê duyệt. Nếu cần giải phóng khẩn cấp, ưu tiên dữ liệu tạm hoặc log đã hết retention theo chính sách và xác minh ảnh hưởng.

## 13. Hành động theo thời gian còn lại

TTF cần gắn với thời gian cần để thực hiện hành động. Nếu mở rộng volume mất 8 giờ phê duyệt và triển khai, cảnh báo ở mức TTF 4 giờ đã quá muộn. Ngưỡng nên dựa trên lead time thực tế.

| TTF dự báo | Hành động gợi ý |
|---|---|
| Trên 7 ngày | Theo dõi growth trend, cập nhật capacity forecast. |
| 3–7 ngày | Tạo ticket, xác định owner và phương án mở rộng hoặc cleanup. |
| 24–72 giờ | Ưu tiên xử lý trong ngày, kiểm tra batch job và retention. |
| 4–24 giờ | Báo đội trực/owner, chuẩn bị mở rộng hoặc giảm tốc độ ghi. |
| Dưới 4 giờ | Page theo chính sách; đánh giá ngay tác động và hành động có thể đảo ngược. |
| Available dưới ngưỡng nguy cấp hoặc write failure | Xử lý incident ngay cả khi TTF không tính được. |

Các mốc này là ví dụ. Tính ngược từ lead time của đội storage, quota approval, cloud volume modification và thời gian filesystem mở rộng.

## 14. Ví dụ cấu hình recording rule

Nếu nhiều alert và dashboard cùng cần slope hoặc TTF, có thể tạo recording rule để chuẩn hóa phép tính:

~~~yaml
groups:
  - name: filesystem-capacity-recording
    interval: 1m
    rules:
      - record: node_filesystem:avail_bytes:deriv6h
        expr: |
          deriv(node_filesystem_avail_bytes{
            fstype!~"tmpfs|devtmpfs|overlay|squashfs"
          }[6h])
      - record: node_filesystem:avail_seconds:time_to_full6h
        expr: |
          node_filesystem_avail_bytes{
            fstype!~"tmpfs|devtmpfs|overlay|squashfs"
          }
          /
          (-node_filesystem:avail_bytes:deriv6h)
~~~

Recording rule thứ hai cần được dùng cùng điều kiện slope âm khi alert:

~~~promql
node_filesystem:avail_seconds:time_to_full6h < 4 * 3600
and
node_filesystem:avail_bytes:deriv6h < 0
~~~

Tên recording rule là ví dụ theo quy ước level:metric:operations. Kiểm tra labels được giữ lại và đảm bảo hai recording series có cùng tập labels để phép toán ghép đúng. Nếu slope bằng 0 hoặc dương, phép chia không tạo một TTF hợp lệ; alert phải lọc riêng điều kiện này.

Recording rule không làm dự báo chính xác hơn. Nó chỉ lưu kết quả đã tính để tái sử dụng và giúp các rule khác nhất quán hơn.

## 15. Checklist trước khi đưa dự báo vào production

- [ ] Đã xác định đúng filesystem, mountpoint, device và owner.
- [ ] Dùng available bytes phù hợp với quyền ghi của workload.
- [ ] Có cảnh báo riêng cho available thấp tuyệt đối và tỷ lệ thấp.
- [ ] TTF chỉ được tính khi slope available âm.
- [ ] Đã chọn observation window theo scrape interval và chu kỳ workload.
- [ ] Forecast horizon không vượt quá mức ngoại suy có thể tin cậy.
- [ ] Đã kết hợp TTF với available ratio và ngưỡng byte tối thiểu.
- [ ] Đã lọc pseudo-filesystem nhưng không loại nhầm volume quan trọng.
- [ ] Đã kiểm tra vector matching và labels của size/available.
- [ ] Có cảnh báo riêng cho inode, quota, readonly và mount/exporter failure.
- [ ] Đã kiểm tra ảnh hưởng của resize, cleanup, rotation, batch job và migration.
- [ ] Có hành động và owner tương ứng với từng mức TTF.
- [ ] Runbook không khuyến khích xóa dữ liệu tùy tiện.
- [ ] Đã kiểm thử bằng lịch sử có known exhaustion hoặc mô phỏng tăng dữ liệu.
- [ ] Đã kiểm tra trạng thái no-data và series biến mất.
- [ ] Có theo dõi sai số dự báo để điều chỉnh window và horizon.

## Kết luận

Dự báo hết dung lượng đĩa dựa trên thời gian còn lại bằng cách so sánh dung lượng khả dụng hiện tại với tốc độ giảm của nó. deriv() ước lượng slope của gauge, còn predict_linear() dự báo dung lượng ở một thời điểm tương lai. Chỉ tin TTF khi có đủ dữ liệu, slope âm và filesystem được chọn đúng; kết hợp với available ratio, byte threshold, inode, quota và telemetry health. Cuối cùng, đặt ngưỡng theo lead time xử lý thực tế và gắn cảnh báo với runbook an toàn để đội trực có đủ thời gian hành động trước khi filesystem đầy.
