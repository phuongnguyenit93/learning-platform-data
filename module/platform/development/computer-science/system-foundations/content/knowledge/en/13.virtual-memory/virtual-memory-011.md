# Swap, áp lực bộ nhớ, cạn bộ nhớ và hành vi OOM

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, người học tìm hiểu cách hệ thống máy tính biểu diễn dữ liệu, thực thi chương trình, quản lý bộ nhớ và phối hợp các tài nguyên để duy trì hiệu năng, độ tin cậy. Bài này thuộc chương **Bộ nhớ ảo** và tập trung vào điều xảy ra khi các tiến trình cần nhiều bộ nhớ hơn lượng RAM hiện có: hệ điều hành thu hồi trang, chuyển một số trang sang vùng swap, chịu áp lực bộ nhớ và xử lý tình trạng cạn bộ nhớ (out of memory, OOM).

## 1. Vì sao máy tính cần swap?

Mỗi tiến trình thường làm việc với một không gian địa chỉ ảo. Không gian này tạo cảm giác rằng tiến trình có một vùng địa chỉ riêng, liên tục và có thể lớn hơn phần RAM đang được cấp cho nó. Hệ điều hành cùng đơn vị quản lý bộ nhớ (MMU) ánh xạ các trang địa chỉ ảo sang khung trang vật lý, hoặc xác định rằng nội dung của một trang hiện không nằm trong RAM và cần được nạp lại.

RAM có dung lượng hữu hạn, trong khi nhiều tiến trình có thể đồng thời tạo ra vùng nhớ, giữ dữ liệu, ánh xạ tệp và sử dụng bộ đệm. Khi nhu cầu tăng, hệ điều hành phải quyết định trang nào nên tiếp tục ở RAM, trang nào có thể thu hồi và trang nào cần được giữ lại ở một nơi khác để dùng về sau.

**Swap** là vùng lưu trữ phụ mà hệ điều hành có thể dùng để giữ nội dung của một số trang bộ nhớ, thường là các trang ẩn danh (anonymous pages) không thể đơn giản đọc lại từ một tệp gốc. Swap có thể là phân vùng hoặc tệp trên thiết bị lưu trữ. Trên Linux, swap còn có thể được cung cấp bởi zram, nơi các trang được nén và lưu trong RAM thay vì ghi trực tiếp xuống ổ đĩa.

Swap tạo thêm không gian để hệ điều hành quản lý các trang ít được sử dụng gần đây. Nó không biến ổ SSD hay HDD thành RAM có cùng tốc độ: truy cập thiết bị lưu trữ thường có độ trễ cao hơn RAM nhiều bậc. Nếu chương trình liên tục cần những trang đã bị chuyển ra swap, hệ thống phải đọc chúng trở lại, làm tăng độ trễ và giảm thông lượng.

## 2. Trang bộ nhớ nào có thể được thu hồi?

Không phải mọi vùng nhớ đều được xử lý giống nhau. Một khác biệt quan trọng là trang gắn với tệp (file-backed page) và trang ẩn danh (anonymous page).

| Loại trang | Ví dụ | Cách hệ điều hành có thể thu hồi |
|---|---|---|
| File-backed, sạch (clean) | Trang của tệp thực thi, thư viện dùng chung, tệp được ánh xạ chỉ đọc | Có thể bỏ khỏi RAM; khi cần lại, đọc nội dung từ tệp gốc |
| File-backed, bẩn (dirty) | Trang bộ đệm tệp đã bị sửa đổi nhưng chưa ghi xuống thiết bị | Cần ghi lại (write back) trước khi loại bỏ hoặc xử lý theo cơ chế lưu trữ tương ứng |
| Anonymous | Heap, stack, dữ liệu riêng của tiến trình không có tệp gốc | Có thể giữ trong RAM hoặc ghi nội dung sang swap để khôi phục sau |

Trang sạch có thể được nạp lại từ nguồn ban đầu, nên không nhất thiết phải chiếm chỗ trong swap. Trang ẩn danh thường không có bản sao bền vững tương đương trong một tệp; nếu hệ điều hành muốn giải phóng khung trang vật lý mà vẫn bảo toàn nội dung, nó cần một nơi lưu nội dung đó, chẳng hạn swap.

Hệ điều hành cũng tận dụng RAM nhàn rỗi làm page cache để lưu dữ liệu tệp vừa đọc hoặc sắp ghi. Vì vậy, nhìn thấy RAM được sử dụng gần hết không tự động có nghĩa là máy đang thiếu bộ nhớ nghiêm trọng. Một phần lớn có thể đang được dùng làm cache và có thể thu hồi khi ứng dụng cần RAM. Cần phân biệt bộ nhớ đang được tiến trình sử dụng, bộ nhớ có thể thu hồi, bộ nhớ không thể thu hồi ngay và mức độ hoạt động swap.

## 3. Swap hoạt động như thế nào?

Một trang ẩn danh có thể trải qua chu trình đơn giản sau:

```mermaid
flowchart TD
    A[Trang đang ở RAM] --> B[Áp lực bộ nhớ tăng]
    B --> C{Trang có cần giữ trong RAM?}
    C -->|Ít được dùng, có thể hoán đổi| D[Ghi nội dung trang ra swap]
    C -->|Có thể đọc lại từ tệp| E[Thu hồi khung trang]
    C -->|Đang hoạt động| F[Tiếp tục giữ trong RAM]
    D --> G[Khung trang RAM được giải phóng]
    G --> H[Tiến trình truy cập lại trang]
    H --> I[Page fault vì trang chưa có trong RAM]
    I --> J[Đọc trang từ swap vào khung trang]
    J --> K[Cập nhật ánh xạ và tiếp tục thực thi]
```

Diễn biến chi tiết thường gồm các bước:

1. Tiến trình truy cập dữ liệu trong một trang đang nằm ở RAM. Hệ điều hành ghi nhận mẫu truy cập để ước lượng trang nào có khả năng còn được sử dụng.
2. Khi cần khung trang, bộ quản lý bộ nhớ tìm trang có thể thu hồi. Trang sạch gắn với tệp có thể bị loại bỏ để đọc lại khi cần; trang ẩn danh có thể được ghi ra swap.
3. Sau khi nội dung được lưu an toàn và ánh xạ được cập nhật, khung trang vật lý có thể được dùng cho mục đích khác.
4. Nếu tiến trình truy cập lại trang đã chuyển ra swap, CPU phát sinh page fault. Bộ xử lý lỗi trang của hệ điều hành xác định trang nằm trong swap, cấp khung trang, đọc nội dung vào RAM và cập nhật bảng trang.
5. Tiến trình tiếp tục từ lệnh truy cập sau khi trang đã sẵn sàng.

Page fault không đồng nghĩa với lỗi chương trình. Một lỗi trang có thể là hợp lệ và được hệ điều hành xử lý bình thường. Lỗi trang nhẹ (minor page fault) thường được xử lý mà không cần đọc dữ liệu từ thiết bị lưu trữ, ví dụ khi ánh xạ đã có thể thiết lập từ dữ liệu đang ở RAM. Lỗi trang nặng (major page fault) cần thao tác I/O, chẳng hạn đọc trang từ tệp hoặc swap, nên thường tốn thời gian hơn.

Việc chọn trang để thu hồi không chỉ dựa vào một quy tắc “trang cũ nhất”. Các hệ điều hành dùng những biến thể của thuật toán thay thế trang, thông tin truy cập gần đây, trạng thái dirty, chi phí I/O và các mục tiêu khác. Một số trang có thể bị thu hồi rồi nạp lại nhiều lần nếu mẫu truy cập thay đổi liên tục.

## 4. Áp lực bộ nhớ là gì?

**Áp lực bộ nhớ (memory pressure)** xuất hiện khi nhu cầu sử dụng bộ nhớ có thể cấp phát vượt quá lượng tài nguyên mà hệ thống có thể cung cấp một cách thoải mái. Khi đó, hệ điều hành phải làm việc nhiều hơn để thu hồi cache, ghi trang bẩn, chuyển trang ẩn danh sang swap hoặc từ chối một yêu cầu cấp phát.

Áp lực bộ nhớ có thể xuất hiện trước khi RAM được dùng hết hoàn toàn. Chẳng hạn, hệ thống còn một ít RAM trống nhưng phần lớn trang còn lại đang hoạt động mạnh, khó thu hồi; hoặc một nhóm tiến trình trong container đã chạm giới hạn bộ nhớ riêng dù máy chủ vẫn còn RAM. Vì vậy, đánh giá tình trạng bộ nhớ cần xét cả lượng RAM khả dụng, tốc độ cấp phát, hoạt động reclaim, swap I/O và giới hạn của nhóm tiến trình.

Các dấu hiệu thường gặp gồm:

- Ứng dụng phản hồi chậm, thời gian chờ tăng dù CPU không bận tương ứng.
- Hoạt động đọc/ghi swap tăng; thiết bị lưu trữ có thể bận vì page-in và page-out.
- Hệ điều hành liên tục thu hồi cache hoặc quét trang để tìm khung trang có thể sử dụng.
- Các page fault cần I/O tăng, khiến tiến trình thường xuyên phải chờ dữ liệu.
- Một số yêu cầu cấp phát bộ nhớ thất bại hoặc tiến trình bị hệ thống kết thúc.
- Thông lượng giảm dù số lượng công việc được gửi vào hệ thống không đổi.

Không có một chỉ số đơn lẻ nào đủ để kết luận máy đang chịu áp lực bộ nhớ. Ví dụ, swap đã dùng nhiều có thể chỉ phản ánh những trang ít hoạt động đã được chuyển ra từ trước; nếu swap-in và swap-out hiện tại thấp, hệ thống vẫn có thể hoạt động ổn định. Ngược lại, một máy gần như chưa dùng swap vẫn có thể chịu áp lực nghiêm trọng nếu giới hạn cấp phát bị chạm hoặc RAM khả dụng giảm đột ngột.

## 5. Working set và hiện tượng thrashing

**Working set** của một tiến trình là tập các trang mà tiến trình đang cần trong một khoảng thời gian quan sát. Nếu tổng working set của các tiến trình hoạt động vượt quá lượng RAM có thể cấp, hệ điều hành phải liên tục chuyển trang ra rồi nạp lại trang khác.

Khi hiện tượng này xảy ra ở mức nghiêm trọng, hệ thống rơi vào **thrashing**: phần lớn thời gian và I/O được dùng để chuyển trang thay vì thực hiện công việc hữu ích. Tiến trình bị chậm, hoàn thành ít công việc hơn, trong khi hoạt động bộ nhớ và thiết bị lưu trữ tăng mạnh.

Ví dụ, một máy có thể chạy đồng thời nhiều tiến trình phân tích dữ liệu, mỗi tiến trình liên tục quét một tập dữ liệu lớn. Nếu tổng tập trang được truy cập thường xuyên lớn hơn RAM, các trang của tiến trình A có thể bị đẩy ra khi tiến trình B chạy; đến lượt A tiếp tục, hệ thống lại phải nạp các trang của A và có thể đẩy trang của B ra. Vòng lặp đó làm máy chậm dù các tiến trình vẫn đang hoạt động.

Thrashing khác với việc chỉ có swap được sử dụng. Một hệ thống dùng swap nhưng các trang được chuyển ra ít khi cần lại có thể vẫn ổn định. Dấu hiệu quan trọng của thrashing là hoạt động chuyển trang liên tục đi kèm độ trễ tăng và lượng công việc hoàn thành giảm.

Các cách giảm thrashing gồm giảm số tác vụ đồng thời, giới hạn mức sử dụng bộ nhớ, tăng RAM, điều chỉnh kích thước dữ liệu xử lý theo lô, cải thiện tính cục bộ truy cập và tránh để nhiều tiến trình có working set lớn tranh chấp cùng lúc. Chỉ tăng dung lượng swap thường không giải quyết nguyên nhân: nó có thể trì hoãn thời điểm cạn không gian lưu trang nhưng không làm tăng tốc độ truy cập RAM.

## 6. Cạn bộ nhớ và OOM

**Out of memory (OOM)** mô tả tình trạng hệ điều hành không thể đáp ứng một yêu cầu bộ nhớ trong các giới hạn và chính sách hiện tại. OOM không nhất thiết có nghĩa toàn bộ RAM và swap đều bằng 0. Một yêu cầu có thể thất bại vì tiến trình vượt giới hạn riêng, không gian địa chỉ không đủ, chính sách overcommit từ chối cam kết bộ nhớ hoặc hệ thống không tìm được tài nguyên phù hợp.

Một số tình huống cần phân biệt:

| Tình huống | Điều gì xảy ra | Hệ quả có thể thấy |
|---|---|---|
| Hết RAM có thể cấp | Không còn đủ khung trang có thể cấp sau khi thu hồi | Reclaim mạnh, swap hoặc OOM |
| Hết swap hoặc không thể dùng swap | Không còn nơi phù hợp để giữ thêm trang ẩn danh bị thu hồi | Áp lực tăng và nguy cơ OOM cao hơn |
| Chạm giới hạn container/cgroup | Nhóm tiến trình vượt mức bộ nhớ được cấu hình | Một tiến trình trong nhóm có thể bị OOM kill dù máy chủ còn RAM |
| Giới hạn tiến trình hoặc không gian địa chỉ | Yêu cầu vượt giới hạn như `RLIMIT_AS` hoặc không gian địa chỉ khả dụng | Hàm cấp phát có thể thất bại với lỗi như `ENOMEM` |
| Chính sách overcommit từ chối | Hệ điều hành không chấp nhận cam kết thêm bộ nhớ theo chính sách | Yêu cầu cấp phát có thể bị từ chối trước khi RAM vật lý cạn |

Ứng dụng cần xử lý khả năng cấp phát thất bại. Ví dụ với C, `malloc` trả về con trỏ null khi không cấp phát được vùng nhớ:

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 1024;
    int *values = malloc(count * sizeof *values);

    if (values == NULL) {
        perror("malloc");
        return EXIT_FAILURE;
    }

    values[0] = 42;
    printf("%d\n", values[0]);
    free(values);
    return EXIT_SUCCESS;
}
```

Kiểm tra kết quả `malloc` là cần thiết, nhưng không phải lúc nào cũng chứng minh rằng toàn bộ bộ nhớ vật lý đã sẵn sàng. Trên hệ thống hỗ trợ overcommit, việc cấp phát vùng địa chỉ có thể được chấp nhận trước; các trang vật lý chỉ được cần đến khi chương trình thực sự chạm vào chúng. Vì vậy, một lần cấp phát thành công không bảo đảm mọi lần truy cập về sau chắc chắn thành công nếu hệ thống rơi vào áp lực bộ nhớ.

## 7. Overcommit và thời điểm lỗi xuất hiện

Trong hệ thống có bộ nhớ ảo, việc dành một vùng địa chỉ cho tiến trình và việc bảo đảm có tài nguyên vật lý để chứa mọi trang của vùng đó là hai việc khác nhau. Hệ điều hành có thể cho phép tiến trình tạo ánh xạ hoặc yêu cầu cấp phát trước, sau đó chỉ cấp trang vật lý khi tiến trình chạm tới từng trang. Cách quản lý này giúp sử dụng RAM hiệu quả vì không phải mọi vùng đã yêu cầu đều được truy cập.

**Memory overcommit** là chính sách cho phép tổng lượng bộ nhớ mà các tiến trình cam kết vượt quá lượng RAM và swap có thể hỗ trợ trong một số điều kiện. Nó tận dụng thực tế rằng nhiều tiến trình không sử dụng đồng thời toàn bộ bộ nhớ đã yêu cầu. Tuy nhiên, nếu nhiều tiến trình thực sự chạm tới phần bộ nhớ đã cam kết cùng lúc, hệ thống có thể không đáp ứng được và phải từ chối cấp phát hoặc xử lý OOM.

Trên Linux, `vm.overcommit_memory` điều khiển chính sách overcommit ở mức hệ thống. Giá trị `0` dùng cơ chế ước lượng; `1` cho phép overcommit rộng rãi; `2` áp dụng giới hạn cam kết chặt hơn dựa trên tài nguyên được tính theo chính sách. Cách tính cụ thể còn phụ thuộc `vm.overcommit_ratio` hoặc `vm.overcommit_kbytes` và cấu hình swap. Đây là thiết lập hệ thống có ảnh hưởng rộng, không nên thay đổi tùy tiện chỉ để xử lý một ứng dụng đang dùng quá nhiều bộ nhớ.

Do cấp phát có thể được trì hoãn, lỗi có thể xuất hiện ở thời điểm khác với lời gọi `malloc`: tiến trình có thể được chấp nhận cấp phát, nhưng sau đó gặp lỗi khi chạm tới trang và hệ thống không thể cung cấp tài nguyên. Tùy hệ điều hành, chính sách và loại ánh xạ, yêu cầu có thể thất bại đồng bộ, tiến trình có thể nhận tín hiệu hoặc kernel có thể kích hoạt cơ chế OOM.

## 8. OOM killer trên Linux

Khi Linux không thể thu hồi đủ bộ nhớ để tiếp tục đáp ứng nhu cầu, kernel có thể kích hoạt **OOM killer** để chọn và kết thúc một hoặc nhiều tiến trình, qua đó giải phóng tài nguyên. Mục đích là bảo vệ khả năng hoạt động của hệ thống khi không thể tiếp tục cấp phát bình thường.

OOM killer xem xét nhiều yếu tố để chọn tiến trình, trong đó có lượng bộ nhớ đang sử dụng và điểm ưu tiên OOM. Vì vậy, không nên hiểu đơn giản rằng kernel luôn giết tiến trình lớn nhất. Giá trị `oom_score` thể hiện điểm đánh giá tương đối; `oom_score_adj` cho phép điều chỉnh mức độ ưu tiên bị chọn. Giá trị điều chỉnh thấp hơn có thể làm tiến trình ít có khả năng bị chọn hơn, còn giá trị cao hơn làm khả năng bị chọn tăng. Việc bảo vệ một tiến trình quan trọng bằng cách điều chỉnh điểm cần cân nhắc vì nếu tiến trình đó không bị chọn, một tiến trình khác có thể bị kết thúc thay thế.

OOM có thể xảy ra trên toàn hệ thống hoặc trong một giới hạn tài nguyên cụ thể. Với cgroup, kernel có thể xử lý OOM trong phạm vi nhóm bị giới hạn. Chẳng hạn, một container có `memory.max` thấp có thể chạm giới hạn và bị OOM kill trong khi máy chủ vẫn còn RAM khả dụng. Điều này giải thích vì sao chỉ xem mức RAM tổng của máy chủ chưa đủ để chẩn đoán OOM trong container.

Trên một số hệ thống Linux, `systemd-oomd` là dịch vụ ở không gian người dùng theo dõi áp lực bộ nhớ và có thể chủ động kết thúc một cgroup trước khi kernel rơi vào tình huống OOM nghiêm trọng. Cơ chế này khác với OOM killer của kernel, dù mục tiêu đều là giúp hệ thống phục hồi khi tài nguyên bộ nhớ không đủ.

OOM kill thường làm tiến trình kết thúc bất thường. Ứng dụng có thể mất dữ liệu chưa lưu, tác vụ đang chạy bị gián đoạn hoặc dịch vụ cần được bộ quản lý tiến trình khởi động lại. Vì vậy, xử lý OOM không chỉ là tăng swap; cần thiết kế ứng dụng để giới hạn mức sử dụng, xử lý lỗi cấp phát, lưu trạng thái có thể khôi phục và đặt giới hạn tài nguyên phù hợp.

## 9. Theo dõi áp lực bộ nhớ trên Linux

Khi điều tra một máy Linux chậm hoặc có dấu hiệu OOM, nên quan sát nhiều chỉ số trong cùng khoảng thời gian. Các lệnh sau là điểm bắt đầu:

```bash
# Tóm tắt RAM và swap
free -h

# Liệt kê thiết bị swap đang hoạt động
swapon --show

# Quan sát hoạt động bộ nhớ và swap theo chu kỳ một giây
vmstat 1

# Đọc các chỉ số bộ nhớ chi tiết
cat /proc/meminfo

# Đọc thông tin áp lực tài nguyên (PSI) nếu kernel hỗ trợ
cat /proc/pressure/memory

# Tìm thông báo OOM trong nhật ký kernel (quyền truy cập có thể bị giới hạn)
dmesg -T | grep -i -E 'oom|killed process'
```

Một số trường và cột đáng chú ý:

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| `MemAvailable` trong `/proc/meminfo` | Ước lượng lượng RAM có thể cấp cho ứng dụng mà không cần swap đáng kể | Thường hữu ích hơn chỉ số RAM trống thuần túy |
| `SwapTotal`, `SwapFree` | Tổng swap và phần còn trống | Cho biết dung lượng swap còn lại, không cho biết tốc độ swap hiện tại |
| `si`, `so` trong `vmstat` | Lượng dữ liệu swap-in và swap-out mỗi chu kỳ | Giá trị tăng liên tục cùng độ trễ cao là dấu hiệu cần điều tra |
| `r` và `b` trong `vmstat` | Tiến trình runnable và tiến trình đang chờ I/O | Chờ I/O tăng có thể đi kèm hoạt động swap hoặc lưu trữ khác |
| `pgmajfault` trong `/proc/vmstat` | Số lỗi trang nặng tích lũy | Cần so sánh mức tăng theo thời gian, không chỉ nhìn tổng số |
| `some` và `full` trong PSI memory | Thời gian tác vụ bị trì hoãn do tranh chấp bộ nhớ | Mức tăng cho thấy áp lực đang ảnh hưởng tới tiến trình |

PSI (Pressure Stall Information) giúp quan sát thời gian tác vụ bị đình trệ do thiếu tài nguyên. Với memory PSI, `some` phản ánh khoảng thời gian ít nhất một tác vụ bị trì hoãn vì áp lực bộ nhớ; `full` phản ánh khoảng thời gian tất cả tác vụ không-idle bị đình trệ cùng lúc. Không phải mọi kernel đều cung cấp đầy đủ các tệp PSI, nên cần kiểm tra khả năng hỗ trợ của hệ thống.

Để kiểm tra giới hạn bộ nhớ cgroup v2, có thể đọc các tệp tương ứng trong thư mục cgroup của tiến trình hoặc container:

```bash
cat memory.current
cat memory.max
cat memory.events
```

`memory.current` cho biết mức sử dụng hiện tại của cgroup; `memory.max` là giới hạn cứng, trong đó giá trị `max` biểu thị không đặt giới hạn tại cấp đó; `memory.events` ghi nhận các sự kiện như chạm ngưỡng `high`, `max`, OOM và OOM kill. Đường dẫn thực tế phụ thuộc cách hệ thống gắn và tổ chức cgroup, vì vậy cần xác định đúng cgroup trước khi đọc các tệp này. Cgroup v1 có giao diện và tên chỉ số khác.

Không nên kết luận OOM chỉ từ `free -h` hoặc phần trăm RAM đang dùng. Hãy ghép mức sử dụng với tốc độ swap, page fault, PSI, giới hạn cgroup và log kernel. Dữ liệu theo thời gian thường hữu ích hơn một ảnh chụp tại một thời điểm.

## 10. Quy trình điều tra một sự cố OOM

Khi một dịch vụ bị chậm, cấp phát thất bại hoặc bất ngờ khởi động lại, có thể lần lượt thực hiện các bước sau:

1. **Xác định phạm vi:** sự cố ảnh hưởng toàn máy, một tiến trình hay một container/cgroup? Ghi lại thời điểm bắt đầu và tiến trình bị ảnh hưởng.
2. **Kiểm tra mức sử dụng:** xem RAM khả dụng, swap còn trống, bộ nhớ của tiến trình và giới hạn cgroup. Xác định liệu mức dùng tăng dần hay tăng đột ngột.
3. **Kiểm tra áp lực:** quan sát `si`/`so`, page fault nặng, PSI và thời gian chờ I/O. Hoạt động swap cao kéo dài cùng độ trễ tăng gợi ý working set vượt quá RAM khả dụng.
4. **Đọc log:** tìm thông báo kernel OOM, tên tiến trình bị chọn, giới hạn cgroup và các sự kiện OOM. Xác định đây là OOM toàn hệ thống hay OOM trong một nhóm bị giới hạn.
5. **Tìm nguyên nhân cấp phát:** kiểm tra rò rỉ bộ nhớ, cache không giới hạn, dữ liệu đầu vào tăng, số tác vụ đồng thời, kích thước batch và cấu hình giới hạn.
6. **Chọn biện pháp:** giảm đồng thời, giới hạn mức sử dụng, sửa rò rỉ, xử lý dữ liệu theo lô, tăng RAM hoặc điều chỉnh swap khi phù hợp. Thay đổi overcommit hay OOM priority cần hiểu tác động trước khi áp dụng.
7. **Xác minh sau điều chỉnh:** theo dõi cùng nhóm chỉ số trong tải tương tự và so sánh độ trễ, thông lượng, swap I/O, PSI cùng số sự kiện OOM.

Ví dụ: một dịch vụ xử lý ảnh chạy trong container bị kết thúc, nhưng máy chủ vẫn báo còn nhiều RAM. Nếu `memory.events` của cgroup ghi nhận `oom_kill` tăng và `memory.current` tiến sát `memory.max`, nguyên nhân trực tiếp có thể là container chạm giới hạn bộ nhớ. Tăng RAM máy chủ có thể không thay đổi kết quả nếu giới hạn cgroup vẫn giữ nguyên. Cần xem lại giới hạn, mức sử dụng thực tế và khả năng xử lý ảnh theo lô của dịch vụ.

## 11. Những cách xử lý thường dùng và giới hạn của chúng

| Biện pháp | Khi hữu ích | Giới hạn hoặc đánh đổi |
|---|---|---|
| Tăng RAM | Working set của tải hợp lệ lớn hơn khả năng RAM hiện tại | Tăng chi phí; không khắc phục rò rỉ hoặc mức dùng không giới hạn |
| Bổ sung swap | Tạo thêm nơi giữ trang ít hoạt động và giúp hệ thống có thêm dư địa | Chậm hơn RAM; swap liên tục có thể làm hệ thống rất chậm |
| Giảm tác vụ đồng thời | Nhiều tiến trình có working set lớn tranh chấp RAM | Có thể giảm thông lượng tối đa nếu giới hạn quá thấp |
| Đặt giới hạn bộ nhớ | Ngăn một dịch vụ chiếm hết tài nguyên của máy hoặc cụm | Giới hạn quá thấp gây OOM trong nhóm dù máy chủ còn RAM |
| Sửa rò rỉ và giới hạn cache | Mức dùng tăng dần theo thời gian hoặc không giảm sau khi tải kết thúc | Cần đo và xác định đúng nguồn giữ tham chiếu |
| Xử lý dữ liệu theo lô | Tập dữ liệu hoặc working set tạm thời quá lớn | Có thể tăng số lượt I/O hoặc thời gian xử lý tổng thể |
| Dùng zram | Muốn tận dụng nén để tăng hiệu quả vùng nhớ dành cho swap trên một số thiết bị | Tốn CPU cho nén/giải nén và vẫn bị giới hạn bởi RAM |

Swap là một cơ chế hỗ trợ quản lý bộ nhớ, không phải giải pháp thay thế cho việc kiểm soát working set. Nếu một ứng dụng liên tục truy cập toàn bộ dữ liệu lớn hơn RAM, thêm swap có thể chỉ kéo dài thời gian trước khi hệ thống chậm nghiêm trọng. Nếu nguyên nhân là rò rỉ, dữ liệu tăng không giới hạn hoặc số tác vụ đồng thời quá cao, cần xử lý nguyên nhân ở ứng dụng hoặc cách triển khai.

## 12. Tự kiểm tra

**Tình huống 1:** Một máy có 32 GB RAM, `free -h` cho thấy RAM trống thấp nhưng `MemAvailable` vẫn khá lớn, swap đã dùng 2 GB và `vmstat` cho thấy `si`/`so` gần bằng 0 trong nhiều phút. Có thể kết luận máy đang thrashing không?

**Gợi ý:** Chưa đủ cơ sở. RAM có thể đang được dùng làm cache có thể thu hồi; swap đã dùng không chứng minh đang swap liên tục. Cần theo dõi thêm độ trễ, PSI và mức tăng swap-in/swap-out.

**Tình huống 2:** Một container bị OOM kill trong khi máy chủ còn nhiều RAM khả dụng. Điều gì có thể giải thích hiện tượng này?

**Gợi ý:** Container có thể đã chạm giới hạn bộ nhớ cgroup. Kiểm tra `memory.current`, `memory.max`, `memory.events` và log để xác định phạm vi OOM.

**Tình huống 3:** Một dịch vụ chạy bình thường sau khi khởi động nhưng chậm dần trong nhiều giờ, sau đó bị OOM kill. Những nguyên nhân nào cần được kiểm tra?

**Gợi ý:** Xem xu hướng mức sử dụng theo thời gian, rò rỉ bộ nhớ, cache không giới hạn, hàng đợi tăng, số tác vụ đồng thời và working set. Đối chiếu log OOM cùng giới hạn bộ nhớ để phân biệt nguyên nhân trong ứng dụng với giới hạn triển khai.

**Tình huống 4:** Một nhóm tiến trình có working set lớn hơn RAM khả dụng và hệ thống liên tục đọc trang từ swap rồi ghi các trang khác ra swap. Vì sao tăng dung lượng swap có thể không cải thiện tốc độ?

**Gợi ý:** Nút thắt là các trang đang hoạt động không vừa RAM, khiến hệ thống thrashing. Thêm swap tăng dung lượng lưu trang nhưng không giảm chi phí I/O hoặc làm RAM nhanh hơn.

Khi hiểu được quan hệ giữa trang ảo, RAM, swap, working set, giới hạn cấp phát và OOM, người học có thể giải thích vì sao một máy vẫn có swap trống nhưng ứng dụng đã bị OOM, vì sao swap được dùng mà hệ thống chưa chắc gặp sự cố, và vì sao tăng swap đôi khi không cải thiện hiệu năng. Đây là nền tảng để phân tích hiệu năng và độ tin cậy của hệ điều hành, ứng dụng và container.
