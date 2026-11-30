# Trang lớn, ghim bộ nhớ và các đánh đổi về hiệu năng

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, bộ nhớ ảo giúp mỗi tiến trình làm việc với không gian địa chỉ riêng, còn hệ điều hành ánh xạ các trang ảo sang khung trang vật lý. Kích thước trang và khả năng giữ trang trong RAM ảnh hưởng trực tiếp đến chi phí dịch địa chỉ, quản lý bộ nhớ và độ trễ của chương trình. Hai kỹ thuật thường được dùng để tối ưu các workload đặc thù là **trang lớn (huge pages)** và **ghim bộ nhớ (memory pinning)**.

Trang lớn gom nhiều trang nhỏ thành một đơn vị ánh xạ lớn hơn, qua đó có thể giảm áp lực lên TLB và bảng trang. Ghim bộ nhớ giữ các trang quan trọng trong RAM hoặc giữ ổn định vị trí vật lý của chúng để phục vụ những thao tác cần độ trễ ổn định hay DMA. Cả hai kỹ thuật đều có chi phí: chúng có thể làm tăng mức sử dụng bộ nhớ, giảm tính linh hoạt của hệ điều hành và khiến việc cấp phát khó khăn hơn. Vì vậy, chỉ nên áp dụng sau khi hiểu đặc điểm truy cập và đo được nút thắt thực tế.

## 1. Ôn lại trang bộ nhớ và TLB

CPU thường phát sinh địa chỉ ảo. Bộ phận quản lý bộ nhớ (MMU) dịch địa chỉ ảo thành địa chỉ vật lý dựa trên các bảng trang do hệ điều hành thiết lập. Không gian địa chỉ được chia thành các trang; RAM vật lý được chia thành các khung trang có kích thước tương ứng. Bảng trang lưu thông tin ánh xạ và quyền truy cập như đọc, ghi, thực thi.

Việc tra cứu bảng trang có thể cần nhiều lần đọc bộ nhớ. CPU dùng **Translation Lookaside Buffer (TLB)** để lưu tạm các ánh xạ địa chỉ gần đây, nhờ đó tránh phải đi qua toàn bộ cấu trúc bảng trang ở mỗi lần truy cập.

- **TLB hit:** ánh xạ cần thiết đã có trong TLB, CPU có thể tiếp tục nhanh chóng.
- **TLB miss:** ánh xạ không có trong TLB; phần cứng phải thực hiện page-table walk hoặc cần hỗ trợ của hệ điều hành trong một số kiến trúc.
- **TLB reach:** tổng dung lượng không gian địa chỉ có thể được TLB bao phủ tại một thời điểm, xấp xỉ số mục TLB nhân với kích thước trang tương ứng.

Ví dụ, nếu một TLB có 64 mục dành cho một loại trang, với trang 4 KiB nó bao phủ khoảng 256 KiB địa chỉ; nếu dùng trang 2 MiB, cùng số mục có thể bao phủ khoảng 128 MiB. Đây là phép tính minh họa, vì CPU thường có nhiều TLB với số mục, cấp và loại trang khác nhau.

Khi ứng dụng truy cập một tập dữ liệu lớn và thường xuyên thay đổi giữa nhiều trang, TLB miss có thể trở thành một phần đáng kể của chi phí truy cập. Trang lớn giúp một mục TLB đại diện cho vùng địa chỉ rộng hơn.

## 2. Trang lớn là gì?

**Trang lớn** là trang bộ nhớ có kích thước lớn hơn kích thước trang cơ sở của hệ thống. Trên nhiều hệ thống Linux x86-64, trang cơ sở thường là 4 KiB và các kích thước trang lớn phổ biến gồm 2 MiB hoặc 1 GiB. Kích thước thực tế phụ thuộc kiến trúc CPU, cấu hình kernel và phần cứng; không phải máy nào cũng hỗ trợ mọi kích thước.

Trên kiến trúc hỗ trợ ánh xạ trang lớn, MMU có thể ánh xạ một vùng địa chỉ lớn bằng một mục ở cấp cao hơn trong cấu trúc bảng trang. Chẳng hạn, một trang 2 MiB tương đương 512 trang 4 KiB. Thay vì cần 512 ánh xạ trang nhỏ, hệ thống có thể biểu diễn vùng đó bằng một ánh xạ trang lớn.

```mermaid
flowchart TB
  subgraph Small["Ánh xạ bằng trang 4 KiB"]
    A["Vùng địa chỉ 2 MiB"] --> B["512 ánh xạ trang 4 KiB"]
  end
  subgraph Huge["Ánh xạ bằng trang 2 MiB"]
    C["Vùng địa chỉ 2 MiB"] --> D["1 ánh xạ trang lớn 2 MiB"]
  end
  B --> E["Nhiều mục dịch địa chỉ hơn"]
  D --> F["Ít mục dịch địa chỉ hơn"]
```

Trang lớn không làm cho RAM nhanh hơn về mặt vật lý và cũng không tự động làm giảm mọi loại cache miss. Lợi ích chính là giảm số lượng ánh xạ cần quản lý và tăng vùng địa chỉ được TLB bao phủ. Với workload phù hợp, điều này có thể giảm TLB miss, giảm chi phí page-table walk và giảm bộ nhớ dành cho bảng trang.

## 3. Các loại trang lớn trên Linux

Linux cung cấp hai cơ chế thường gặp: Transparent Huge Pages (THP) và HugeTLB. Chúng có mục tiêu gần nhau nhưng khác cách cấp phát và mức độ kiểm soát.

### Transparent Huge Pages (THP)

THP cho phép kernel tự động sử dụng trang lớn cho những vùng nhớ phù hợp mà ứng dụng không cần thay đổi cách cấp phát thông thường. Kernel có thể cấp phát trang lớn khi tạo trang, hoặc gộp các trang nhỏ liền kề thành trang lớn khi điều kiện cho phép.

Đặc điểm của THP:

- Dễ thử nghiệm vì ứng dụng thường không cần gọi API riêng.
- Kernel có thể tự chọn vùng nhớ phù hợp và có thể tách trang lớn trở lại thành trang nhỏ khi cần.
- Việc tìm vùng vật lý đủ lớn, compaction hoặc gộp trang có thể phát sinh công việc bổ sung.
- Hành vi và các chế độ cấu hình thay đổi theo phiên bản kernel; một số hệ thống hỗ trợ nhiều kích thước THP (multi-size THP).

Trên Linux, trạng thái THP thường được xem tại:

```bash
cat /sys/kernel/mm/transparent_hugepage/enabled
cat /sys/kernel/mm/transparent_hugepage/defrag
```

Tệp `enabled` cho biết chế độ áp dụng THP, ví dụ `always`, `madvise` hoặc `never` tùy kernel. Chế độ `madvise` thường cho phép ứng dụng chủ động đề nghị dùng THP cho một vùng nhớ. Tệp `defrag` mô tả cách kernel xử lý việc tạo vùng trang lớn khi cần thu xếp bộ nhớ. Không nên thay đổi các thiết lập toàn hệ thống khi chưa hiểu tác động đến những workload khác.

Ứng dụng có thể dùng `madvise()` với `MADV_HUGEPAGE` để khuyến nghị kernel ưu tiên THP cho vùng địa chỉ, hoặc `MADV_NOHUGEPAGE` để đề nghị không dùng THP cho vùng đó. Đây là lời khuyên cho kernel, không phải cam kết rằng trang lớn chắc chắn sẽ được cấp.

### HugeTLB (explicit huge pages)

HugeTLB cung cấp trang lớn được quản lý qua một pool riêng. Quản trị viên hoặc ứng dụng có thể cấu hình số lượng trang lớn cần dành trước, rồi ánh xạ chúng vào tiến trình. Trên Linux, ứng dụng thường dùng `mmap()` với cờ `MAP_HUGETLB`, hoặc dùng filesystem hugetlbfs để truy cập pool.

Đặc điểm của HugeTLB:

- Ứng dụng và quản trị viên kiểm soát rõ hơn việc dùng trang lớn.
- Có thể dành trước một lượng trang để giảm rủi ro không cấp phát được vào thời điểm tải cao.
- Bộ nhớ đã dành cho pool có thể không còn sẵn cho các cấp phát thông thường, kể cả khi ứng dụng chưa sử dụng hết.
- Cần xử lý kích thước, căn chỉnh và lỗi cấp phát; cấu hình pool có thể làm giảm dung lượng RAM linh hoạt dành cho hệ thống.

THP phù hợp để thử lợi ích với ít thay đổi ứng dụng. HugeTLB phù hợp khi workload cần kiểm soát rõ lượng trang lớn và chấp nhận quản lý pool. Cả hai đều cần được kiểm tra trên kernel và phần cứng mục tiêu.

| Tiêu chí | THP | HugeTLB |
|---|---|---|
| Cách dùng | Kernel tự động hoặc theo gợi ý của ứng dụng | Ứng dụng yêu cầu trang từ pool HugeTLB |
| Thay đổi ứng dụng | Thường ít hoặc không cần | Thường cần API/cấu hình ánh xạ tương ứng |
| Quản lý dung lượng | Kernel quyết định theo trạng thái và chính sách | Pool được cấu hình và theo dõi rõ ràng |
| Tính linh hoạt | Có thể gộp hoặc tách trang tùy điều kiện | Trang thuộc pool riêng, ít linh hoạt hơn |
| Rủi ro chính | Compaction, độ trễ cấp phát, phân mảnh | Dành trước quá nhiều RAM hoặc thiếu trang trong pool |

## 4. Lợi ích hiệu năng và những đánh đổi của trang lớn

Trang lớn có thể cải thiện hiệu năng khi chương trình truy cập một vùng dữ liệu lớn, thường xuyên và có tính cục bộ đủ tốt. Những lợi ích chính gồm:

1. **Tăng TLB reach:** mỗi mục TLB bao phủ vùng địa chỉ lớn hơn, có thể giảm TLB miss.
2. **Giảm chi phí page-table walk:** số lượng ánh xạ cần tra cứu có thể giảm, nhờ đó giảm số lần đọc cấu trúc bảng trang.
3. **Giảm bộ nhớ bảng trang:** ít mục ánh xạ hơn có thể làm giảm RAM dùng cho bảng trang.
4. **Có thể cải thiện thông lượng:** workload bị giới hạn bởi dịch địa chỉ có thể xử lý nhiều dữ liệu hơn trong cùng khoảng thời gian.

Tuy nhiên, trang lớn không phải lúc nào cũng tốt:

- **Lãng phí do cấp phát thô:** nếu ứng dụng chỉ dùng một phần nhỏ của trang 2 MiB, phần còn lại vẫn chiếm vùng vật lý đó. Mức lãng phí phụ thuộc cách bố trí và sử dụng dữ liệu.
- **Áp lực tìm vùng vật lý phù hợp:** trang lớn thường cần vùng RAM vật lý liên tục theo kích thước tương ứng. Phân mảnh bộ nhớ có thể khiến cấp phát khó hơn.
- **Compaction gây độ trễ:** kernel có thể phải di chuyển trang để tạo vùng đủ lớn. Công việc này có thể làm tăng độ trễ cấp phát hoặc ảnh hưởng tiến trình khác.
- **Copy-on-write có thể đắt hơn:** sau `fork()`, khi một tiến trình ghi vào vùng đang dùng chung, việc tách một trang lớn có thể phát sinh chi phí sao chép hoặc chia nhỏ ánh xạ; chi tiết phụ thuộc kernel.
- **Ít linh hoạt hơn với dữ liệu thưa:** một vùng có nhiều khoảng trống hoặc truy cập rải rác có thể không tận dụng tốt kích thước lớn.
- **Tương tác với NUMA:** trang được cấp trên node không gần CPU sử dụng có thể làm tăng truy cập bộ nhớ từ xa. Trang lớn không tự giải quyết vị trí NUMA.

Vì thế, workload quét tuần tự hoặc truy cập dày đặc vào tập dữ liệu lớn có thể hưởng lợi, trong khi workload cấp phát nhiều vùng nhỏ, dữ liệu thưa hoặc nhạy với độ trễ cấp phát có thể không phù hợp.

## 5. Ghim bộ nhớ là gì?

**Ghim bộ nhớ (memory pinning)** là thuật ngữ được dùng cho các cơ chế giữ trang bộ nhớ trong trạng thái ổn định để phục vụ một mục tiêu cụ thể. Trong thực tế cần phân biệt ít nhất hai cách dùng:

- **Khóa trang trong RAM (memory locking):** yêu cầu hệ điều hành giữ các trang thuộc vùng nhớ trong RAM, tránh bị đẩy ra swap. Trên Linux, ứng dụng có thể dùng `mlock()`, `mlockall()` và mở khóa bằng `munlock()` hoặc `munlockall()`.
- **Ghim trang vật lý (page pinning):** giữ tham chiếu đến các trang vật lý và hạn chế việc di chuyển hoặc giải phóng chúng trong thời gian một thiết bị hay thành phần kernel đang sử dụng. Cơ chế này thường xuất hiện trong đường đi DMA, GPU hoặc RDMA; kernel Linux cung cấp các API như `pin_user_pages()` cho trường hợp cần ghim trang người dùng.

Hai cơ chế có liên quan nhưng không đồng nghĩa. Khóa trang bằng `mlock()` tập trung vào tính cư trú trong RAM. Ghim trang vật lý phục vụ yêu cầu giữ trang ổn định để một thành phần khác có thể tiếp tục tham chiếu đến đúng trang vật lý. Không nên suy luận rằng mọi vùng được `mlock()` đều đã được ghim vật lý theo nghĩa mà driver DMA yêu cầu.

### Vì sao cần ghim bộ nhớ?

Một số workload cần dữ liệu luôn sẵn trong RAM hoặc cần địa chỉ vật lý ổn định trong lúc thiết bị thực hiện truyền dữ liệu:

- **Ứng dụng thời gian thực:** tránh độ trễ bất ngờ do trang bị đưa ra swap rồi phải nạp lại.
- **Thiết bị DMA:** thiết bị đọc hoặc ghi dữ liệu trực tiếp vào RAM mà không cần CPU sao chép từng byte. Kernel/driver cần thiết lập ánh xạ DMA hợp lệ và giữ các trang liên quan ổn định trong suốt giao dịch.
- **GPU và tăng tốc phần cứng:** bộ nhớ host được ghim có thể hỗ trợ truyền dữ liệu giữa RAM và thiết bị hiệu quả hơn trong một số API và cấu hình.
- **RDMA và mạng tốc độ cao:** thiết bị mạng có thể truy cập vùng nhớ đã đăng ký để truyền dữ liệu trực tiếp theo cơ chế được hỗ trợ.

Ghim bộ nhớ không tự động làm CPU xử lý nhanh hơn. Nó giải quyết một yêu cầu về tính cư trú hoặc tính ổn định của trang; hiệu năng tổng thể chỉ cải thiện nếu yêu cầu đó nằm trên đường đi quan trọng của ứng dụng.

## 6. Chi phí và rủi ro khi ghim bộ nhớ

RAM là tài nguyên hữu hạn. Khi tiến trình khóa hoặc ghim nhiều trang, hệ điều hành có ít lựa chọn hơn để thu hồi, di chuyển hoặc tái sử dụng các trang đó.

- **Giảm RAM có thể thu hồi:** trang bị khóa không thể được thu hồi theo cách thông thường trong thời gian khóa. Nếu nhiều tiến trình khóa quá nhiều bộ nhớ, hệ thống có thể thiếu RAM cho cache và ứng dụng khác.
- **Tăng áp lực bộ nhớ:** hệ điều hành có thể phải reclaim hoặc swap các trang khác, khiến phần còn lại của hệ thống chậm đi.
- **Tăng phân mảnh và cản trở di chuyển:** các trang bị ghim vật lý có thể làm khó việc compaction, cân bằng NUMA hoặc tạo vùng vật lý liên tục.
- **Giới hạn cấp phát:** Linux áp dụng giới hạn như `RLIMIT_MEMLOCK`; một số thao tác cần quyền `CAP_IPC_LOCK`. `mlock()` có thể thất bại nếu vượt giới hạn hoặc không đủ tài nguyên.
- **Rủi ro vận hành và bảo mật:** một tiến trình lỗi hoặc cấu hình sai có thể giữ lượng RAM quá lớn, làm suy giảm toàn hệ thống. Dữ liệu nhạy cảm khóa trong RAM cũng cần được bảo vệ theo vòng đời và quyền truy cập phù hợp.
- **Chi phí quản lý:** đăng ký, hủy đăng ký và quản lý buffer ghim cũng tiêu tốn thời gian và tài nguyên.

Do đó, nên ghim vùng dữ liệu nhỏ, có vòng đời rõ ràng và có giới hạn. Tránh khóa toàn bộ không gian địa chỉ của một tiến trình lớn nếu không có lý do đo đạc cụ thể.

## 7. Trang lớn và ghim bộ nhớ: khác nhau và có thể kết hợp

Hai kỹ thuật tác động vào hai khía cạnh khác nhau của bộ nhớ ảo:

| Khía cạnh | Trang lớn | Ghim bộ nhớ |
|---|---|---|
| Mục tiêu chính | Giảm số lượng ánh xạ và tăng TLB reach | Giữ trang trong RAM hoặc giữ ổn định trang vật lý |
| Tác động chính | Kích thước đơn vị ánh xạ | Khả năng thu hồi/di chuyển và thời gian cư trú |
| Lợi ích có thể có | Ít TLB miss, ít page-table walk | Tránh swap hoặc đáp ứng yêu cầu DMA/thiết bị |
| Chi phí điển hình | Phân mảnh, lãng phí phần chưa dùng, compaction | RAM bị giữ lại, giảm khả năng reclaim, giới hạn pin |
| Câu hỏi cần đo | Ứng dụng có bị giới hạn bởi TLB/page walk không? | Độ trễ swap hay yêu cầu ổn định trang có thực sự quan trọng không? |

Một vùng nhớ có thể vừa dùng trang lớn vừa được khóa hoặc ghim, nếu hệ điều hành, API và thiết bị hỗ trợ. Nhưng kết hợp hai kỹ thuật có thể làm giảm mạnh tính linh hoạt: hệ thống vừa cần vùng vật lý phù hợp cho trang lớn, vừa phải giữ các trang đó khỏi một số cơ chế quản lý thông thường. Việc tách trang lớn, di chuyển trang hoặc thu hồi bộ nhớ cũng có thể bị hạn chế trong khi trang đang được ghim. Hành vi cụ thể phụ thuộc loại trang, kernel và API sử dụng.

## 8. Quan sát trạng thái và đo hiệu năng trên Linux

Trước khi thay đổi cấu hình, hãy ghi lại trạng thái bộ nhớ và thiết lập đường cơ sở để so sánh.

Một số lệnh quan sát:

```bash
# Tổng quan về trang lớn và bộ nhớ HugeTLB
grep -E 'HugePages|Hugepagesize|Hugetlb|AnonHugePages' /proc/meminfo

# Chế độ Transparent Huge Pages
cat /sys/kernel/mm/transparent_hugepage/enabled

# Thông tin bộ nhớ khóa của một tiến trình
grep -E 'VmLck|VmRSS|VmSwap' /proc/<PID>/status

# Thông tin một số ánh xạ của tiến trình
grep -E '^(Size|KernelPageSize|MMUPageSize|Rss|AnonHugePages|Locked):' /proc/<PID>/smaps
```

Các chỉ số cần hiểu:

- `HugePages_Total`, `HugePages_Free` và `HugePages_Rsvd` mô tả pool HugeTLB; `Hugepagesize` cho biết kích thước trang HugeTLB mặc định được báo cáo.
- `AnonHugePages` cho biết lượng bộ nhớ ẩn danh đang được ánh xạ bằng trang lớn theo cách kernel báo cáo.
- `VmLck` cho biết lượng bộ nhớ của tiến trình đang bị khóa.
- Trong `smaps`, `KernelPageSize`, `MMUPageSize`, `AnonHugePages` và `Locked` giúp xem chi tiết theo từng vùng ánh xạ. Cách diễn giải trường có thể khác theo loại ánh xạ và phiên bản kernel.

Để đánh giá tác động lên CPU, có thể dùng `perf stat` và những bộ đếm TLB mà CPU hỗ trợ. Ví dụ:

```bash
perf list | grep -i tlb
perf stat -e dTLB-loads,dTLB-load-misses ./app
```

Tên sự kiện không giống nhau trên mọi bộ xử lý; hãy kiểm tra `perf list` và tài liệu CPU trước khi dùng. Nếu bộ đếm không được hỗ trợ hoặc bị giới hạn quyền, hãy chọn sự kiện tương đương mà hệ thống cung cấp. Không nên chỉ nhìn vào TLB miss: cần đo cả thời gian chạy, thông lượng, độ trễ phân vị, mức sử dụng RAM, page fault và tải nền.

Một phép so sánh có ý nghĩa nên giữ nguyên dữ liệu đầu vào, số luồng, affinity, chính sách NUMA, phiên bản ứng dụng và mức tải nền. Chạy nhiều lần để giảm ảnh hưởng của nhiễu. Thử từng thay đổi một, chẳng hạn bật THP trước, rồi mới thử ghim buffer, để xác định kỹ thuật nào tạo ra khác biệt.

## 9. Ví dụ lựa chọn kỹ thuật

Một dịch vụ phân tích dữ liệu giữ một chỉ mục lớn trong RAM và truy vấn liên tục trên hàng chục gigabyte dữ liệu. Khi đo, nhóm phát triển nhận thấy thời gian CPU bị ảnh hưởng đáng kể bởi TLB miss và page-table walk.

Trong tình huống này, có thể thử THP trên vùng dữ liệu phù hợp hoặc thử HugeTLB nếu ứng dụng có thể quản lý pool. Nhóm cần kiểm tra phân bố trang, TLB miss, thời gian truy vấn và tác động đến độ trễ cấp phát. Nếu dữ liệu được chia cho nhiều CPU hoặc NUMA node, cần đồng thời giữ vị trí trang gần CPU sử dụng.

Một dịch vụ khác nhận dữ liệu từ thiết bị tăng tốc qua DMA. Driver cần giữ buffer ổn định trong khi thiết bị đọc hoặc ghi dữ liệu. Trường hợp này cần cơ chế ghim trang phù hợp với driver và API thiết bị. Dùng `mlock()` đơn thuần không thay thế quy trình ghim và ánh xạ DMA của kernel. Buffer nên được tái sử dụng thay vì liên tục đăng ký và hủy đăng ký, đồng thời giới hạn tổng dung lượng đã ghim.

Nếu một ứng dụng chỉ xử lý các cấu trúc dữ liệu nhỏ, ít bị TLB miss và không có yêu cầu DMA hay độ trễ do swap, cả hai kỹ thuật có thể không mang lại lợi ích đủ lớn để bù chi phí vận hành.

## 10. Quy trình ra quyết định

Có thể đi theo các bước sau khi cân nhắc trang lớn hoặc ghim bộ nhớ:

1. **Đo trước:** xác định ứng dụng bị giới hạn bởi TLB, page-table walk, swap, độ trễ cấp phát hay truyền dữ liệu thiết bị.
2. **Chọn đúng cơ chế:** thử THP khi muốn kernel tự quản lý; cân nhắc HugeTLB khi cần pool rõ ràng; dùng memory locking cho yêu cầu cư trú; dùng page pinning qua API phù hợp khi cần giữ trang vật lý ổn định.
3. **Giới hạn phạm vi:** chỉ áp dụng cho vùng dữ liệu nóng hoặc buffer có yêu cầu cụ thể.
4. **Kiểm tra NUMA và quyền:** xác nhận node được phép cấp phát, giới hạn `RLIMIT_MEMLOCK`, quyền cần thiết và tài nguyên còn lại.
5. **Đo sau thay đổi:** so sánh thời gian chạy, thông lượng, độ trễ, TLB miss, page fault, RAM bị khóa và tác động lên workload khác.
6. **Có phương án phục hồi:** ghi lại cấu hình cũ và cách tắt hoặc thu hồi vùng cấp phát nếu hiệu năng hay độ ổn định giảm.

Không có kích thước trang hoặc mức pinning tối ưu cho mọi chương trình. Quyết định đúng phụ thuộc vào kiểu truy cập, kích thước working set, độ nhạy độ trễ, cấu trúc NUMA và yêu cầu của thiết bị.

## 11. Ghi nhớ

Trang lớn thay đổi kích thước đơn vị ánh xạ để tăng TLB reach và có thể giảm chi phí dịch địa chỉ. Ghim bộ nhớ thay đổi cách hệ điều hành quản lý vòng đời của trang, nhằm giữ dữ liệu trong RAM hoặc bảo đảm trang vật lý ổn định cho thiết bị. Cả hai đều có thể cải thiện workload phù hợp, nhưng cũng có thể làm tăng phân mảnh, lãng phí RAM, áp lực bộ nhớ và độ phức tạp vận hành.

Khi tối ưu bộ nhớ ảo, hãy bắt đầu từ phép đo và nguyên nhân cụ thể. Chọn cơ chế hẹp nhất đáp ứng yêu cầu, giới hạn dung lượng và thời gian áp dụng, rồi kiểm tra lại cả ứng dụng lẫn toàn hệ thống.

## Câu hỏi tự kiểm tra

1. Vì sao trang lớn có thể giảm TLB miss và chi phí page-table walk?
2. THP và HugeTLB khác nhau như thế nào về cách cấp phát và mức độ kiểm soát?
3. Vì sao dùng trang lớn có thể làm tăng lãng phí bộ nhớ hoặc độ trễ cấp phát?
4. `mlock()` khác gì với ghim trang vật lý phục vụ DMA?
5. Vì sao ghim quá nhiều bộ nhớ có thể làm giảm hiệu năng của toàn hệ thống?
6. Những chỉ số nào nên được theo dõi để xác định trang lớn hoặc memory pinning thực sự có ích?

