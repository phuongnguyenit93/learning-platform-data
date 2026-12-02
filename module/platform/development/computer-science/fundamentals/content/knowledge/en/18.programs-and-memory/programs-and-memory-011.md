# Đo mức sử dụng bộ nhớ và giải thích sự khác nhau giữa các chỉ số

Một chương trình Python tạo danh sách một triệu phần tử. Công cụ A báo **bộ nhớ cấp phát cho đối tượng Python** là 35 MiB; công cụ B báo tiến trình có **RSS** 58 MiB; công cụ C báo **VMS** tới vài trăm MiB. Sau khi xóa danh sách và gọi bộ thu gom rác, số đối tượng sống giảm mạnh nhưng RSS vẫn gần như không đổi. Có phải công cụ nào đó sai? Chưa chắc: chúng có thể đang đo **những đại lượng khác nhau**, tại **những thời điểm khác nhau** và theo **những quy tắc kế toán khác nhau**.

Muốn phân tích bộ nhớ, trước tiên phải trả lời: **“Bộ nhớ của cái gì, tính theo định nghĩa nào, trong phạm vi nào và ở thời điểm nào?”** Một giá trị duy nhất như “ứng dụng đang dùng 500 MB” không đủ để kết luận ứng dụng rò rỉ, thiếu RAM, vượt giới hạn container hay có thuật toán dùng quá nhiều bộ nhớ.

Bài thuộc chương **Chương trình và bộ nhớ** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Theo phạm vi module, người học xây dựng nền tảng khoa học máy tính từ tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; đồng thời liên hệ tới cách chương trình vận hành trên hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Bài tập trung vào **phép đo, cách diễn giải số liệu và các quyết định kỹ thuật dựa trên số liệu**, không đồng nhất mọi khái niệm dưới một chữ “RAM”.

Ví dụ sử dụng Python 3.10+ và hệ điều hành Linux ở một số phần; ký hiệu và công cụ dành cho Windows/macOS được trình bày riêng. **Các con số minh họa không phải số liệu đã đo trên máy người học**. Kết quả thực tế phụ thuộc phiên bản runtime, kiến trúc máy, cấu hình hệ điều hành và tải hệ thống.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **không gian địa chỉ ảo**, vùng nhớ được ánh xạ, trang vật lý, heap, stack, bộ đệm I/O và cache.
2. Giải thích các chỉ số **VMS/VSZ**, **RSS**, **USS**, **PSS**, **shared/private**, **current/peak** mà không coi chúng là đồng nghĩa.
3. Hiểu vì sao **RSS của hai tiến trình không nên cộng thẳng** để suy ra tổng RAM thật mà ứng dụng dùng chung.
4. Phân biệt số **byte mà profiler Python theo dõi** với **bộ nhớ tiến trình** do hệ điều hành báo.
5. Đọc và so sánh những số liệu thường gặp trên Linux (`/proc`, `ps`, `top`, `free`, `smaps_rollup`), Windows và macOS trong đúng ngữ cảnh.
6. Phân biệt **RAM đã sử dụng**, **RAM có thể thu hồi**, **swap**, **memory pressure** và **giới hạn cgroup/container**.
7. Viết thí nghiệm đo bộ nhớ có **baseline**, thời điểm lấy mẫu, vòng lặp đo lặp lại, kiểm soát đầu vào và diễn giải giới hạn đo.
8. Nhận ra các nguồn chênh lệch: **copy-on-write**, phân trang theo yêu cầu, allocator giữ arena, phân mảnh, cache, native allocations và nhiều tiến trình.
9. Phân biệt **mức dùng bộ nhớ đang sống**, **đỉnh sử dụng**, **lượng cấp phát tích lũy**, **độ phức tạp không gian** của thuật toán và **rò rỉ bộ nhớ**.
10. Lập quy trình chẩn đoán “RSS tăng”, “container bị OOM”, “máy báo hết RAM” và “tracemalloc thấp nhưng tiến trình vẫn lớn”.

## 2. Định nghĩa phép đo trước khi nhìn số

Để một phép đo có thể diễn giải được, nên ghi:

```text
Measurement = (
    target,       # đối tượng đo: object/heap/process/container/host
    metric,       # đại lượng: RSS/PSS/USS/current/peak/...
    unit,         # byte, KiB, MiB, ...
    timestamp,    # thời điểm hoặc khoảng đo
    scope,        # PID, cgroup, nhóm worker, toàn máy
    method,       # API/công cụ/kernel/runtime
    environment   # OS, runtime, tải, cấu hình...
)
```

Ví dụ:

> “RSS của tiến trình PID 4312, đọc qua `/proc/4312/status` trên Linux lúc 09:00:00, đơn vị KiB.”

Câu này chính xác hơn nhiều so với “Python dùng 200 MB”, vì nêu rõ **mức quan sát**, **định nghĩa** và **thời điểm**.

### 2.1. Các lớp đo không cùng phạm vi

| Phạm vi | Câu hỏi | Công cụ/nguồn có thể dùng |
| --- | --- | --- |
| **Object** | Một giá trị/đối tượng có kích thước nông bao nhiêu? | `sys.getsizeof` (CPython) |
| **Python allocations** | Những khối cấp phát được Python tracing ghi nhận đang sống bao nhiêu? | `tracemalloc` |
| **Native heap / allocator** | Mã native, thư viện hay allocator giữ bao nhiêu? | Native profiler, heap profiler, API allocator |
| **Process** | Bao nhiêu trang đang resident, private, mapped? | RSS, USS, PSS, VSZ; `/proc`; API OS |
| **Container / cgroup** | Tài nguyên nào đang bị tính vào giới hạn nhóm? | `memory.current`, `memory.stat`, `memory.peak` |
| **Host** | Máy còn bao nhiêu RAM có thể cấp cho tải mới? | `MemAvailable`, memory pressure, swap |

Không nên lấy chỉ số ở lớp thấp và tự cho rằng nó bằng chỉ số ở lớp cao. Ví dụ **tổng kích thước các đối tượng Python** không bao gồm toàn bộ interpreter, thư viện native, vùng mapped hay page cache; **RSS của process** không nói toàn bộ bộ nhớ host còn khả dụng.

### 2.2. Câu hỏi nào cần chỉ số nào?

| Cần trả lời | Ưu tiên |
| --- | --- |
| Tiến trình nào chiếm nhiều trang vật lý hiện đang resident? | RSS; kèm PSS/USS để xét chia sẻ |
| Nếu dừng tiến trình này, lượng bộ nhớ có thể thu hồi riêng xấp xỉ bao nhiêu? | USS là gợi ý, nhưng còn kernel/cache/shared và tác động sau khi thoát |
| Nhiều worker chia sẻ thư viện/mapping, tổng quy đổi công bằng ra sao? | PSS và thông tin chia sẻ |
| Vì sao tiến trình ánh xạ vùng địa chỉ lớn nhưng RAM không tăng tương ứng? | VMS/VSZ, RSS và kiểu mapping |
| Dữ liệu Python nào đang sống/tăng? | `tracemalloc` snapshot/diff, kết hợp đo process |
| Có vượt giới hạn container không? | Cgroup `memory.current`, `memory.peak`, `memory.max` và `memory.events` |
| Thuật toán cần bao nhiêu chỗ khi kích thước n tăng? | Phân tích độ phức tạp không gian + thực nghiệm |
| Vì sao hệ thống bị giật dù còn “free memory” thấp? | Available memory, swap/page fault, reclaim/pressure, I/O |

## 3. Địa chỉ ảo không phải trang RAM vật lý

Hầu hết tiến trình hiện đại làm việc với **không gian địa chỉ ảo**. CPU và hệ điều hành ánh xạ các địa chỉ ảo sang trang vật lý hoặc trạng thái khác thông qua cơ chế quản lý bộ nhớ. Một vùng địa chỉ có thể đã được **dành chỗ** hoặc **ánh xạ** mà chưa có toàn bộ trang RAM vật lý tương ứng.

```text
Không gian địa chỉ ảo của process
┌─────────────────────────────────┐
│ Code, thư viện, vùng ánh xạ file │
│ Heap, stack, dữ liệu tĩnh        │
│ Vùng reserve chưa chạm tới       │
└─────────────────────────────────┘
             |
      Bảng trang / mapping
             v
┌──────────────┬──────────────┬─────────────────┐
│ Trang RAM A  │ Trang RAM B  │ Chưa resident   │
│ (private)    │ (shared)     │ / sẽ fault khi  │
│              │              │ truy cập        │
└──────────────┴──────────────┴─────────────────┘
```

Một mapping có thể trỏ đến trang file trong cache; trang khác đang ở swap; một số mapping chưa được cấp trang cho tới khi tiến trình truy cập. Do đó:

**Dung lượng vùng địa chỉ ảo được ánh xạ ≠ số byte đang hiện diện trong RAM.**

### 3.1. Reserve, commit và resident: đừng đồng nhất

- **Reserve/map:** dành một vùng địa chỉ ảo hoặc tạo ánh xạ; có thể chưa dùng RAM vật lý tương ứng.
- **Commit/committed memory:** khái niệm cam kết tài nguyên cho bộ nhớ ảo, phụ thuộc cơ chế hệ điều hành. Windows có chỉ số **Commit Size/Private Bytes**, Linux có các chính sách overcommit và chỉ số `Committed_AS` ở phạm vi host; không có ánh xạ một-một đơn giản.
- **Resident:** các trang tương ứng đang có mặt trong RAM ở thời điểm đo.

Một chương trình có thể tạo vùng virtual mapping lớn, nhưng chỉ chạm một phần. Khi đó **VMS lớn, RSS thấp** là hành vi có thể hoàn toàn bình thường.

### 3.2. Stack, heap và các vùng khác

| Vùng khái niệm | Công dụng điển hình | Ghi chú đo |
| --- | --- | --- |
| Stack | Khung gọi hàm, biến cục bộ theo ABI/runtime | Có giới hạn riêng; không đồng nghĩa mọi đối tượng cục bộ nằm trọn trên stack |
| Heap | Đối tượng có vòng đời động, allocator quản lý | Trong Python phần lớn object sống trong vùng cấp phát do runtime quản lý |
| Text/code | Mã máy của chương trình/thư viện | Có thể chia sẻ các trang file-backed |
| Data/BSS | Dữ liệu tĩnh, toàn cục theo mô hình executable native | Có thể phát sinh trang private khi ghi |
| Memory-mapped file | Ánh xạ tệp vào không gian địa chỉ | Có thể không resident toàn bộ; có thể chia sẻ |
| JIT/code cache | Mã runtime biên dịch động tạo | Có thể làm tăng VMS/RSS ngoài đối tượng Python |
| Native allocator | Thư viện C/C++/database/ML cấp phát | Không nhất thiết được `tracemalloc` theo dõi đầy đủ |

Đây là sơ đồ khái niệm: bố cục và thuật toán cấp phát cụ thể khác nhau giữa **CPython, JVM, trình duyệt, ngôn ngữ native và hệ điều hành**.

## 4. VMS/VSZ: kích thước không gian địa chỉ ảo

**Virtual Memory Size (VMS)** hoặc **VSZ** thường biểu thị tổng kích thước những vùng địa chỉ ảo được tính cho tiến trình theo API/công cụ đang dùng. Nó có thể bao gồm:

- Vùng chứa mã và dữ liệu của chương trình.
- Thư viện chia sẻ và file mapping.
- Stack, heap và những vùng reserve.
- Những vùng được ánh xạ nhưng chưa resident.

Ví dụ minh họa:

```text
VMS = 2.0 GiB
RSS = 120 MiB
```

Điều này **không** nói tiến trình đã tiêu thụ 2.0 GiB RAM vật lý. Một runtime có thể giữ không gian ảo lớn để dùng dần; một file 1 GiB được `mmap` cũng có thể làm tăng VMS đáng kể dù chương trình mới đọc vài trang.

### 4.1. Những việc VMS hữu ích

- Phát hiện tiến trình **reserve/map vùng ảo quá lớn**.
- Phân tích thất bại cấp phát vì **giới hạn không gian địa chỉ**, nhất là môi trường 32-bit.
- So sánh mapping của các runtime hoặc chế độ khởi động.
- Điều tra vùng địa chỉ tăng mạnh do ánh xạ mới hoặc allocator.

VMS **không** là lựa chọn duy nhất để trả lời “tiến trình đang chiếm bao nhiêu RAM?” và không nên dùng trực tiếp làm thước đo OOM do RAM trong mọi môi trường.

## 5. RSS: trang bộ nhớ resident của tiến trình

**Resident Set Size (RSS)** là kích thước các trang thuộc không gian địa chỉ tiến trình đang **resident trong RAM** theo cách OS tính, tại một thời điểm.

RSS thường gồm:

- Trang heap/stack đang resident.
- Trang mã và thư viện dùng chung.
- Trang file mapping đang resident.
- Các trang shared memory mà tiến trình đang ánh xạ và sử dụng.

RSS thường **không** tính vùng chỉ reserve mà chưa có trang resident hoặc những trang đã bị đưa ra khỏi RAM. Nó cũng **không cộng tất cả page cache của hệ thống** nếu cache đó không được ánh xạ vào tiến trình tương ứng.

### 5.1. RSS có thể tính trang chia sẻ nhiều lần

Giả sử ba tiến trình dùng chung trang thư viện 40 MiB, mỗi tiến trình có 60 MiB private resident:

```text
Process A: 60 MiB private + 40 MiB shared -> RSS 100 MiB
Process B: 60 MiB private + 40 MiB shared -> RSS 100 MiB
Process C: 60 MiB private + 40 MiB shared -> RSS 100 MiB

Tổng RSS ba tiến trình = 300 MiB
Số trang RAM khác nhau trong ví dụ lý tưởng = 3×60 + 40 = 220 MiB
```

**Cộng RSS có thể đếm trùng trang chia sẻ.** Ở đây, nói “ba worker dùng 300 MiB RAM riêng biệt” sẽ sai. Tuy nhiên, phép tính 220 MiB chỉ đúng khi các giả định chia sẻ 100% và không có các nguồn bộ nhớ khác giữ nguyên như mô tả.

### 5.2. Đếm một trang resident thế nào?

Hệ điều hành quản lý theo **trang** (*page*). Một đối tượng 30 byte không nhất thiết làm RSS tăng đúng 30 byte; allocator có thể dùng chỗ trống sẵn có trong trang đã resident. Ngược lại, chạm vào một trang mới có thể làm RSS tăng gần kích thước trang dù mới ghi một byte.

Kích thước trang phổ biến trên nhiều môi trường là **4 KiB**, nhưng không phải mọi hệ thống đều như vậy; có thể có trang lớn (*huge pages*) và cơ chế khác. Không nên hard-code 4096 cho mọi phép đo.

### 5.3. RSS hiện tại khác RSS đỉnh

- **RSS hiện tại:** số resident tại thời điểm lấy mẫu.
- **Peak RSS / High-water mark:** mức RSS lớn nhất trong phạm vi mà hệ điều hành/công cụ đã ghi nhận, thường từ khi tiến trình bắt đầu hoặc từ mốc đo được xác định.

Nếu thuật toán đã tăng lên 1.2 GiB rồi giải phóng còn 150 MiB, một lần đọc RSS cuối chỉ thấy khoảng 150 MiB. **Peak RSS** mới phản ánh đỉnh mà thuật toán đã đi qua, nếu công cụ theo dõi đúng khoảng thời gian.

## 6. USS: phần resident riêng của một tiến trình

**Unique Set Size (USS)** thường được mô tả là lượng bộ nhớ **resident không được chia sẻ** với tiến trình khác, và do đó có thể là chỉ số gần với lượng bộ nhớ riêng có khả năng được giải phóng khi tiến trình thoát.

Ví dụ lý tưởng với 60 MiB private + 40 MiB shared:

```text
RSS ≈ 100 MiB
USS ≈ 60 MiB
```

USS có thể hữu ích khi:

- So sánh **chi phí riêng** của một worker.
- Ước lượng các trang resident chỉ thuộc về một process.
- Theo dõi sự gia tăng vùng **private** do tiến trình làm bẩn trang copy-on-write.

**Cần thận trọng:** không có phép đồng nhất “USS = chính xác toàn bộ RAM sẽ được trả về hệ thống khi kill process”. Kernel allocations, page cache, shared mappings, tài nguyên thuộc cgroup và chính sách thu hồi còn có các quy tắc riêng.

### 6.1. Private không đồng nghĩa mọi vùng malloc/heap

Trong kết quả `/proc/.../smaps`, `Private_Clean` và `Private_Dirty` phản ánh các trang thuộc mapping theo cách chia sẻ. Chúng không nói rằng tất cả trang private đều đến từ một đối tượng Python hay cùng một allocator.

Tương tự, một thư viện native có thể cấp phát bộ nhớ private nhưng `sys.getsizeof` không hề biết đối tượng đó đang giữ bao nhiêu byte.

## 7. PSS: phân bổ trang shared theo tỷ lệ

**Proportional Set Size (PSS)** chia phần chi phí của một trang resident **được ánh xạ bởi nhiều tiến trình** theo số tiến trình chia sẻ trang đó trong phép kế toán của kernel.

Nếu một trang chỉ thuộc một tiến trình, toàn bộ kích thước trang được tính cho PSS của tiến trình đó. Nếu một trang được ba tiến trình ánh xạ, mỗi tiến trình được phân bổ xấp xỉ một phần ba trang.

Trong ví dụ ba worker:

```text
Mỗi worker:
  private = 60 MiB
  shared = 40 MiB giữa 3 worker

PSS mỗi worker ≈ 60 + 40/3 ≈ 73.33 MiB

Tổng PSS 3 worker ≈ 220 MiB
```

Do phần shared đã được phân bổ theo tỷ lệ, tổng PSS của các tiến trình được xét có thể gần với **số trang resident duy nhất mà nhóm đang ánh xạ**, khi đã bao gồm mọi process thực sự chia sẻ và dùng cùng phương pháp kế toán.

### 7.1. Vì sao PSS hữu ích?

Nếu web server dùng **một process master và nhiều worker**, mỗi worker có RSS cao vì cùng ánh xạ mã và thư viện. PSS giúp tránh kết luận sai rằng mỗi worker dùng toàn bộ phần shared một cách độc lập.

### 7.2. Hạn chế của PSS

- Việc tính PSS cần thông tin ánh xạ và mức độ chia sẻ; **tốn công hơn đọc RSS**, đặc biệt khi process có nhiều mapping.
- PSS thay đổi khi số process cùng dùng một trang thay đổi.
- PSS là **phép phân bổ chi phí**, không phải số byte riêng có thể thu hồi ngay khi một process đơn lẻ thoát.
- Tổng PSS chỉ có nghĩa khi biết **nhóm process đang cộng** và nguồn thu thập.

Không nên nhầm PSS với **số byte được phân bổ bởi ngôn ngữ** hoặc **giới hạn memory.max của container**.

## 8. So sánh trực quan VMS, RSS, USS và PSS

Giả sử một process ánh xạ tổng cộng 900 MiB vùng ảo, có 150 MiB trang resident, trong đó 90 MiB private và 60 MiB shared được hai process ánh xạ như nhau. Trong mô hình lý tưởng:

```text
VMS = 900 MiB   (vùng địa chỉ ảo)
RSS = 150 MiB   (90 private + 60 shared)
USS =  90 MiB   (private resident)
PSS = 120 MiB   (90 private + 60/2 shared)
```

| Chỉ số | Tính trang chưa resident? | Tính trang shared như thế nào? | Dùng cho |
| --- | --- | --- | --- |
| **VMS/VSZ** | Có thể bao gồm vùng ảo chưa resident | Theo kích thước mapping trong process | Địa chỉ ảo, reserve/map |
| **RSS** | Không | Tính đủ phần shared trong từng process | Working set resident của process |
| **USS** | Không | Không tính phần shared | Phần resident riêng theo phép đo |
| **PSS** | Không | Chia theo số process chia sẻ | Phân bổ chi phí RAM có chia sẻ |

Không phải trên mọi hệ điều hành hoặc mọi phiên bản công cụ đều có **đúng cùng cách định nghĩa và quyền truy cập** để lấy đủ bốn số. Khi so sánh chéo hệ thống, ghi lại API cụ thể.

### 8.1. Bảng suy luận nhanh

| Quan sát | Khả năng hợp lý | Điều chưa thể kết luận |
| --- | --- | --- |
| VMS rất lớn, RSS nhỏ | Reserve/mmap nhiều vùng chưa resident | Chưa chắc process “ăn nhiều RAM” |
| RSS lớn, USS nhỏ | Nhiều trang shared | Chưa chắc một process đơn lẻ gây áp lực bằng RSS |
| USS tăng liên tục | Private resident tăng | Chưa chắc rò rỉ: có thể cache, allocator, workload |
| PSS tăng khi worker bị giảm số lượng | Phần shared được chia cho ít process hơn | Không có nghĩa toàn host mất thêm đúng mức tăng PSS |
| RSS không giảm sau `del` | Allocator giữ vùng đã cấp hoặc còn trang resident | Chưa đủ chứng cứ đối tượng còn sống |
| RSS giảm, peak không giảm | Đã thu hồi một phần resident | Peak thường là high-water mark nên không “quay về 0” |

## 9. Shared memory, copy-on-write và nhiều tiến trình

Hai tiến trình có thể cùng ánh xạ một thư viện hoặc tệp, hoặc dùng cơ chế **shared memory**. Trang được chia sẻ thường chỉ cần tồn tại một bản vật lý cho nhiều ánh xạ; tuy nhiên mỗi process có thể thấy nó trong RSS.

### 9.1. Copy-on-write (COW)

Trong nhiều hệ thống Unix-like, sau một lần `fork`, parent và child có thể chia sẻ các trang vật lý **cho đến khi một bên ghi vào trang**.

```text
Ban đầu sau fork:
  Parent --\
            -> Trang vật lý P (shared)
  Child ----/

Khi child sửa nội dung P:
  Parent ------> Trang P cũ
  Child  ------> Bản sao P' riêng
```

COW có thể làm:

- **RSS mỗi process** vốn bao gồm trang shared.
- **USS** ban đầu nhỏ hơn nhiều so với RSS.
- Khi child ghi và làm bẩn thêm trang, **private/USS tăng** vì phát sinh bản sao.

### 9.2. Khi nào COW dễ bị mất lợi ích?

- Worker sửa nhiều cấu trúc dữ liệu đã có từ trước khi fork.
- Runtime hoặc bộ thu gom rác ghi metadata vào các trang.
- Ứng dụng cập nhật cache/dict shared về mặt nguồn gốc fork.

Vì vậy, kết luận “n process worker sẽ tốn gần bằng một process” chỉ từ RSS ngay sau fork là thiếu căn cứ; cần đo **sau warm-up và tải thực tế**.

### 9.3. Không phải mọi cách tạo process đều chia sẻ theo COW

Một số runtime hoặc cấu hình dùng **spawn** hoặc cơ chế khác thay vì fork. Với process tạo mới, nhiều đối tượng của parent có thể không được thừa hưởng theo cách trên. Điều này ảnh hưởng mạnh tới quyết định **preload ứng dụng** và cách bố trí dữ liệu trong multi-process server.

## 10. Bộ nhớ cấp phát, bộ nhớ đang sống và vùng được allocator giữ

Một runtime thường không yêu cầu hệ điều hành cấp đúng số byte cho từng đối tượng nhỏ rồi trả lại ngay khi đối tượng biến mất. Nó dùng **allocator**, các **arena/pool/slab**, vùng đệm và chiến lược tái sử dụng.

```text
Ứng dụng tạo object
        |
        v
Allocator cấp khối trong pool/arena
        |
        v
Pool/arena ánh xạ và sử dụng các trang RAM
        |
        v
OS có thể quan sát các trang là resident (RSS)
```

Khi ứng dụng xóa một object:

1. Object có thể không còn được tham chiếu.
2. Khối cấp phát có thể trở lại **free list/pool của allocator**.
3. Allocator có thể giữ pool để tái sử dụng cho object sau.
4. OS **chưa chắc** được trả các trang, nên RSS có thể chưa giảm.

Từ đó suy ra:

**Số byte đối tượng đang sống giảm ≠ RSS bắt buộc giảm ngay.**

### 10.1. Fragmentation (phân mảnh)

Một vùng nhớ có thể chứa những khối đã rảnh xen kẽ với khối vẫn sống. Dù tổng chỗ rảnh lớn, allocator có thể chưa trả được cả một vùng/trang cho OS.

Phân mảnh có thể là:

- **Nội bộ:** cấp khối lớn hơn yêu cầu hoặc có metadata/padding.
- **Bên ngoài:** nhiều lỗ trống nhỏ không ghép lại được cho yêu cầu mới theo chính sách allocator.

Phân mảnh là một nguyên nhân có thể của **RSS cao hơn live object bytes**, nhưng cần công cụ phù hợp để xác định, không nên gán mọi RSS cao cho phân mảnh.

### 10.2. Rò rỉ bộ nhớ khác giữ cache

- **Rò rỉ thực sự** theo mục tiêu chương trình: vùng nhớ tiếp tục được giữ mà **không còn cần cho chức năng**, hoặc không thể giải phóng do lỗi sở hữu/tham chiếu.
- **Cache có chủ đích:** giữ dữ liệu để truy cập nhanh hơn, có chính sách dung lượng/thu hồi.
- **Allocator reserve:** giữ vùng đã được cấp để tái sử dụng.

Ba trường hợp có thể đều làm RSS ổn định ở mức cao. Cần quan sát **tập đối tượng sống**, **chính sách cache** và **xu hướng theo khối lượng công việc lặp lại**.

## 11. Phạm vi bộ nhớ của ứng dụng không chỉ là một PID

Ứng dụng web có thể gồm:

```text
web-app
├── master PID
├── worker PID 1
├── worker PID 2
├── worker PID 3
└── subprocess để xử lý tác vụ nền
```

Nếu công cụ chỉ đọc RSS của master, nó có thể bỏ sót lượng bộ nhớ đáng kể ở worker. Nếu cộng mọi RSS, lại có thể **đếm trùng trang shared**. Nên xác định:

- **Những process nào thuộc ứng dụng?**
- Có container/cgroup gom được toàn bộ tiến trình không?
- Các process có shared memory hoặc COW không?
- Có bộ nhớ file cache hoặc kernel được tính vào giới hạn nhóm không?
- Có dependency ngoài như DB server chạy **process riêng, container riêng hoặc máy khác** không?

### 11.1. So sánh đúng phạm vi

| Mục tiêu | Phạm vi đo phù hợp |
| --- | --- |
| Một thuật toán trong process Python | Allocation profiler + RSS/PSS của process |
| Chi phí thêm một web worker | Delta cgroup, PSS/USS và tải khi worker hoạt động |
| Toàn pod/container | Cgroup của pod/container và giới hạn được cấu hình |
| Toàn dịch vụ nhiều container | Các nhóm container liên quan, tránh cộng trùng và thiếu phần ngoài |
| Máy đang thiếu RAM | Chỉ số host, pressure, swap và các process/cgroup gây tải |

Không thể lấy RSS của một process rồi khẳng định “dịch vụ gồm 20 worker chiếm đúng 20×RSS”, cũng không thể kết luận host OOM chỉ từ đồ thị heap của một worker.

## 12. Đọc bộ nhớ tiến trình trên Linux

Linux cung cấp nhiều số liệu qua hệ thống tệp ảo `/proc`. Các trường khác nhau có thể xuất hiện hoặc vắng mặt tùy kernel, quyền truy cập và cấu hình. Ví dụ dưới đây là **câu lệnh tham khảo**, không phải kết quả đã chạy trong bài này.

### 12.1. `/proc/<pid>/status`

```bash
# Thay 12345 bằng PID thực của tiến trình cần xem.
grep -E '^(Name|Pid|VmSize|VmRSS|VmHWM|VmPeak|RssAnon|RssFile|RssShmem|VmSwap):' /proc/12345/status
```

Những trường quan trọng:

| Trường | Cách hiểu khái quát |
| --- | --- |
| `VmSize` | Tổng kích thước không gian ảo của tiến trình |
| `VmRSS` | RSS hiện tại theo thống kê của kernel |
| `VmHWM` | High-water mark của RSS |
| `VmPeak` | Đỉnh kích thước không gian ảo |
| `RssAnon` | Phần RSS loại anonymous |
| `RssFile` | Phần RSS liên quan file mappings |
| `RssShmem` | Phần RSS liên quan shared memory |
| `VmSwap` | Phần bộ nhớ anonymous private bị swap theo cách kernel thống kê |

Các chỉ số `VmRSS` và thành phần `RssAnon/RssFile/RssShmem` ở `/proc/.../status` có thể **không hoàn toàn chính xác tại cùng một thời điểm** vì cơ chế thống kê có tính tối ưu. Nếu cần độ chính xác cao hơn và được phép truy cập, có thể đọc `smaps`/`smaps_rollup`, đổi lại chi phí thu thập lớn hơn.

### 12.2. Lệnh `ps` và `top`

```bash
ps -p 12345 -o pid,comm,rss,vsz,%mem
top -p 12345
```

Trong nhiều bản `ps` trên Linux, `rss` và `vsz` được hiển thị theo **KiB**, nhưng phải xác nhận định nghĩa và đơn vị theo phiên bản công cụ. `%MEM` thường là tỷ lệ RSS so với RAM vật lý host; nó **không nhất thiết được chuẩn hóa theo giới hạn RAM của container**.

`top` thường có các cột như `VIRT`, `RES`, `SHR`. Tuy nhiên `SHR` trong `top` không tự bằng “chỉ những trang đang đồng thời được process khác dùng” theo mọi hoàn cảnh; cách tính phụ thuộc công cụ/kernel. Không lấy `RES - SHR` và tuyên bố đó luôn là USS chính xác.

### 12.3. `/proc/<pid>/statm`

```bash
cat /proc/12345/statm
```

Một số trường trong `statm` biểu diễn số **trang** (không phải byte); phải nhân với kích thước trang thực của hệ thống. Không trộn thẳng chỉ số dạng trang và số byte của công cụ khác.

### 12.4. Đơn vị `kB` trong các tệp `/proc`

Nhiều trường Linux `/proc` hiển thị hậu tố `kB` nhưng theo quy ước kernel thường biểu diễn **đơn vị 1024 byte** trong các thống kê bộ nhớ đó. Để tránh hiểu nhầm khi báo cáo, hãy chuyển rõ ràng sang **KiB/MiB**, đồng thời ghi nguồn gốc/định nghĩa thay vì giả định mọi “kB” ở mọi API đều giống nhau.

## 13. `smaps` và `smaps_rollup`: đọc PSS và trang private/shared

`/proc/<pid>/smaps` cho thông tin chi tiết **theo từng mapping** của tiến trình. `/proc/<pid>/smaps_rollup` tổng hợp nhiều chỉ số này thành một bản, thuận tiện nếu chỉ cần tổng.

```bash
# Trên Linux có hỗ trợ và người đọc đủ quyền:
cat /proc/12345/smaps_rollup
```

Các trường thường gặp:

- `Rss`: tổng RSS được tính từ mapping.
- `Pss`: tổng PSS, phần shared được phân chia.
- `Shared_Clean` và `Shared_Dirty`: trang shared phân theo trạng thái dirty.
- `Private_Clean` và `Private_Dirty`: trang private phân theo trạng thái dirty.
- `Swap` và có thể `SwapPss`: chỉ số liên quan trang bị swap, **không cộng thẳng với RSS để tự suy RAM**.

### 13.1. USS xấp xỉ bằng gì?

Trong những công cụ sử dụng `smaps`, một ước lượng USS thường dựa trên:

```text
USS ≈ Private_Clean + Private_Dirty
```

Đây là cách diễn giải phổ biến cho **resident private pages** của tiến trình, nhưng không tự bao trùm mọi định nghĩa về “unique/private” trên tất cả hệ điều hành hoặc phiên bản công cụ. Nếu cần độ chuẩn xác, hãy nêu **chỉ số nguồn và cách tính**.

### 13.2. Shared pages và trạng thái dirty

- **Clean:** nội dung trang khớp nguồn hoặc có thể được tái tạo mà không cần ghi thay đổi của trang đó ra nguồn theo cơ chế tương ứng.
- **Dirty:** trang đã bị sửa và có thể cần thao tác ghi/đối xử riêng trước khi thu hồi, tùy kiểu mapping.

`Shared_Dirty` **không phải** tổng “dữ liệu bẩn trong cache host” và `Private_Clean` **không** có nghĩa dữ liệu không thuộc về tiến trình. Đây là các cách phân loại **trang của mapping**.

### 13.3. Tại sao `smaps` có thể đắt?

Với nhiều vùng ánh xạ, OS phải đi qua thông tin quản lý trang và mapping để thu thập PSS/private/shared. Lấy mẫu quá dày có thể tăng overhead và ảnh hưởng chính quá trình đang đo.

Đề xuất thực hành:

1. Dùng **RSS rẻ hơn** để quan sát thường xuyên.
2. Dùng **smaps_rollup/PSS/USS** ở một số mốc quan trọng để điều tra.
3. Ghi độ trễ thu thập và tránh lấy mẫu quá dày trong benchmark nhạy cảm.
4. Không đánh đồng phép đo nhiều PID ở những thời điểm khác nhau thành một **ảnh chụp nguyên tử toàn hệ thống**.

## 14. RAM của host: `free`, `available`, cache và swap

Ở cấp máy, `free -h` hoặc `/proc/meminfo` có thể cho:

```bash
free -h
grep -E '^(MemTotal|MemFree|MemAvailable|Cached|Buffers|SwapTotal|SwapFree):' /proc/meminfo
```

**MemFree** là phần RAM chưa dùng theo định nghĩa kernel. **MemAvailable** trên Linux là một ước lượng lượng bộ nhớ có thể cấp cho ứng dụng mới **mà không cần swap đáng kể**, có xét tới khả năng thu hồi cache/slab và các yếu tố kernel khác. `MemAvailable` thường hữu ích hơn chỉ nhìn `MemFree` khi hỏi “máy còn đủ RAM cho công việc mới không?”.

### 14.1. Vì sao free thấp nhưng máy vẫn khỏe?

Hệ điều hành tận dụng RAM nhàn rỗi làm **page cache** để tăng tốc đọc file. Cache có thể được thu hồi khi ứng dụng cần thêm bộ nhớ. Vì vậy một máy có:

```text
MemFree      = 400 MiB
MemAvailable = 6 GiB
```

không đồng nghĩa đang gần hết RAM theo nghĩa không thể mở ứng dụng mới. Đó chỉ là ví dụ minh họa; cần xét **pressure, swap và yêu cầu phân bổ cụ thể** để chẩn đoán.

### 14.2. Bộ nhớ cache có thể vừa hữu ích vừa được tính phí

File-backed pages có thể resident để phục vụ đọc nhanh. Chúng tiêu thụ RAM vật lý ở thời điểm đó nhưng thường **dễ thu hồi hơn anonymous memory đang hoạt động**. Tuy nhiên khả năng thu hồi thực tế còn phụ thuộc trạng thái dirty, mapping, giới hạn cgroup và workload.

Không nên:

- Coi mọi `Cached` là “RAM hoàn toàn rảnh”.
- Coi mọi `Cached` là “ứng dụng bị rò rỉ”.
- Cộng `Cached` với mọi RSS rồi suy tổng RAM đã sử dụng: có thể **đếm trùng các trang file-backed**.

### 14.3. Swap là gì?

**Swap** là cơ chế đưa một số trang bộ nhớ có thể swap từ RAM sang vùng lưu trữ hoán đổi hoặc các cơ chế liên quan; trên một số hệ thống có thể có nén bộ nhớ. Mục tiêu là mở rộng khả năng quản lý trang dưới áp lực bộ nhớ, đổi lại có chi phí truy cập.

Nếu `VmSwap` cao, không nên tự kết luận có bao nhiêu byte đang resident: **swap và RSS phản ánh hai trạng thái khác nhau của trang**.

Đo swap cần xét:

- Tổng swap đang dùng và mức thay đổi theo thời gian.
- Tần suất swap-in/swap-out hoặc page fault lớn.
- Latency và I/O.
- Cgroup có giới hạn swap riêng hay không.

**Swap-used > 0 không tự là sự cố**; vấn đề là hệ thống có bị pressure/thrashing và tăng độ trễ hay không.

## 15. Page fault: tại sao truy cập bộ nhớ có thể kéo theo I/O?

**Page fault** xảy ra khi CPU truy cập trang ảo mà trạng thái ánh xạ hiện tại chưa đáp ứng truy cập và cần kernel xử lý. Nó **không tự đồng nghĩa lỗi chương trình**.

Hai nhóm hay được công cụ hệ điều hành báo:

- **Minor/soft page fault:** có thể xử lý mà không cần tải trang từ thiết bị lưu trữ vào RAM, ví dụ tạo ánh xạ đến trang có sẵn hoặc cấp trang zero-fill.
- **Major/hard page fault:** cần hoạt động I/O thích hợp để đưa dữ liệu vào bộ nhớ (khái niệm chi tiết có thể khác giữa hệ điều hành và công cụ).

### 15.1. Đọc một file đã được mmap

```text
1. Ứng dụng mmap file 1 GiB.
2. VMS có thể tăng gần 1 GiB.
3. Chưa đọc nội dung -> RSS có thể chỉ tăng ít.
4. Đọc từng trang -> phát sinh fault và resident pages tăng.
5. Sau đó kernel có thể thu hồi trang clean khi cần RAM.
```

Kết quả phụ thuộc **prefetch, read-ahead, huge pages, cache, policy và cách ánh xạ**; ví dụ chỉ cho thấy lý do VMS không bằng RSS.

### 15.2. Page fault không phải luôn lỗi nghiêm trọng

Trang mới được cấp ở lần ghi đầu có thể gây **minor fault** như một phần hoạt động bình thường. Những dấu hiệu đáng quan tâm hơn là:

- Major faults tăng mạnh cùng thời gian đáp ứng tăng.
- Swap I/O kéo dài.
- Memory pressure cao.
- Tác vụ bị OOM kill hoặc allocation thất bại.

Cần ghép **tốc độ sự kiện và độ trễ** với số fault, tránh đọc tổng fault tăng từ đầu tiến trình rồi kết luận bất thường.

## 16. Bộ nhớ container/cgroup: phạm vi khác RSS process

Khi ứng dụng chạy trong container, hệ điều hành có thể dùng **cgroup** để tính và giới hạn mức tiêu thụ tài nguyên của **một nhóm process**. Với Linux cgroup v2, các tệp thường gặp tại cgroup tương ứng:

```text
memory.current
memory.peak
memory.max
memory.high
memory.stat
memory.events
memory.swap.current
```

**Đường dẫn thực tế phụ thuộc mount và vị trí cgroup; không nên mặc định tệp của root cgroup chính là cgroup ứng dụng.**

### 16.1. Các chỉ số v2 chính

| Tệp/khái niệm | Ý nghĩa khái quát |
| --- | --- |
| `memory.current` | Dung lượng bộ nhớ đang bị charge vào cgroup và con cháu theo kế toán kernel |
| `memory.peak` | Đỉnh mức dùng được ghi nhận của cgroup trong phạm vi kernel quy định |
| `memory.max` | Giới hạn bộ nhớ cứng; có thể là `max` khi không giới hạn |
| `memory.high` | Ngưỡng điều tiết/reclaim; vượt ngưỡng có thể bị throttle, không đồng nghĩa OOM ngay |
| `memory.stat` | Phân rã các loại bộ nhớ, như anonymous/file/kernel/slab theo trường phiên bản |
| `memory.events` | Bộ đếm sự kiện về áp lực/ngưỡng/OOM, có các trường theo kernel |
| `memory.swap.current` | Mức swap được charge theo cơ chế cgroup v2, nếu được hỗ trợ/cấu hình |

**Cgroup usage không đơn giản là tổng RSS của các process.** Nó có thể tính **file cache, bộ nhớ kernel và các hạng mục khác** được charge cho cgroup theo quy tắc của kernel.

### 16.2. Ví dụ đọc cgroup v2 (tham khảo)

```bash
# Chỉ đúng nếu /sys/fs/cgroup tại môi trường này trỏ tới cgroup cần đo.
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

Giá trị trong `memory.current` thường tính bằng **byte**, khác nhiều trường `/proc/PID/status` được in theo KiB. Đây là lý do phải chuẩn hóa đơn vị trước khi lập bảng.

### 16.3. Container OOM và host OOM khác nhau

Một container có thể bị OOM kill vì **vượt memory.max** dù host còn RAM có thể cấp. Ngược lại, host có thể bị pressure/OOM vì nhiều nhóm cộng lại hoặc tải ngoài container, trong khi một container cụ thể chưa chạm giới hạn riêng.

Nếu một pod bị dừng do OOM, cần kiểm tra:

1. Cấu hình memory limit của workload.
2. cgroup nào thực sự bị charge, có nhiều process không.
3. Đỉnh `memory.peak` trong khoảng liên quan.
4. Bộ đếm `memory.events`, đặc biệt sự kiện OOM/OOM kill phù hợp.
5. Loại bộ nhớ trong `memory.stat`: anonymous, file, kernel...
6. Hành vi spike theo thời điểm tải và trạng thái restart.

**Một biểu đồ heap của một process không đủ giải thích mọi lần container OOM.**

## 17. Docker/Kubernetes memory charts và khái niệm “working set”

Các dashboard container thường trình bày các chỉ số như “memory usage”, “working set”, “RSS”, “cache” hoặc “utilization”. Chúng không nhất thiết lấy từ cùng một phép đo.

### 17.1. Working set thường là chỉ số suy diễn

Trong một số hệ công cụ container, **working set** được ước lượng bằng cách trừ một phần **inactive file cache** khỏi mức sử dụng cgroup. Đây là phép xấp xỉ phần **ít dễ thu hồi hơn** theo cách công cụ định nghĩa, **không đồng nghĩa USS, RSS hoặc “bộ nhớ ứng dụng không thể giải phóng”**.

Ví dụ:

```text
Giả định minh họa:
  cgroup usage          = 800 MiB
  inactive_file cache   = 250 MiB
  computed working set  = 550 MiB

Không suy ra:
  RSS của process = 550 MiB
  USS = 550 MiB
  toàn bộ 250 MiB chắc chắn thu hồi tức thì.
```

**Lưu ý:** công thức cụ thể của metric phụ thuộc version cAdvisor/runtime/container exporter và cấu hình môi trường. Luôn tra định nghĩa của **tên metric thực tế trên dashboard**.

### 17.2. Vì sao dashboard có thể khác `ps`?

| Quan sát | Khả năng |
| --- | --- |
| Container usage lớn hơn RSS của process chính | Các worker, file cache, kernel memory, subprocess |
| Working set nhỏ hơn usage | Đang loại bớt inactive file cache |
| Tổng RSS worker lớn hơn cgroup usage | Trang shared bị tính trùng trong RSS |
| Đỉnh container cao hơn mẫu RSS 5 phút/lần | Spike ngắn bị mẫu RSS bỏ qua |
| Memory limit có vẻ đủ nhưng vẫn OOM | Spike, thành phần memory khác, số process hoặc giới hạn bị hiểu sai |

Không nên kết luận exporter sai chỉ vì hai biểu đồ khác nhau. **Trước hết đối chiếu định nghĩa, phạm vi, đơn vị và tần suất lấy mẫu.**

## 18. Windows: Working Set, Private Bytes và Commit

Windows dùng các thuật ngữ quản lý bộ nhớ có phần tương đồng nhưng không hoàn toàn đồng nhất với Linux:

- **Working Set:** các trang vật lý đang thuộc working set của process theo cơ chế Windows; có thể gồm shared.
- **Private Working Set:** phần trang resident không chia sẻ theo cách Windows đo.
- **Private Bytes:** lượng bộ nhớ private committed mà process đã cấp phát theo kế toán Windows; **không đồng nghĩa số private resident**.
- **Commit Size:** giá trị committed memory của process theo công cụ/API; liên quan cam kết bộ nhớ ảo, **không phải mọi byte đều resident**.
- **Peak Working Set:** đỉnh working set trong phạm vi đo.

### 18.1. Bảng tránh đồng nhất sai

| Linux (gần về ý nghĩa) | Windows (gần về ý nghĩa) | Vì sao không thể lấy dấu bằng tuyệt đối |
| --- | --- | --- |
| RSS | Working Set | Cách tính, thời điểm trimming và API khác |
| USS/private resident | Private Working Set | Quy tắc private/shared khác theo OS |
| Private virtual committed | Private Bytes/Commit Size | Linux overcommit và accounting không tương đương hoàn toàn |
| Peak RSS | Peak Working Set | Hệ điều hành có chu kỳ quản lý resident khác |

Windows Task Manager có thể cho người dùng chọn các cột memory khác nhau. Khi báo cáo phải ghi rõ **tên cột**, **đơn vị**, **phiên bản Windows** và **công cụ**, không nói chung “Task Manager báo 1 GB” như một kết luận đầy đủ.

### 18.2. Working Set không phải bộ nhớ tối thiểu vĩnh viễn

Hệ điều hành có thể **trim working set**, đưa trang ra khỏi tập resident của process mà không có thay đổi về lượng đối tượng sống trong runtime. Ngược lại, process có thể tăng working set khi truy cập lại các trang.

Do đó chỉ số resident **phụ thuộc hoạt động gần đây** chứ không chỉ số lượng biến còn tham chiếu.

## 19. macOS: footprint, real memory, compressed memory và pressure

macOS cũng có các chỉ số về bộ nhớ **vật lý, ảo, private/shared**, và cơ chế **memory compression**. Activity Monitor có thể hiển thị những khái niệm như **Memory Used**, **Cached Files**, **Swap Used**, **Memory Pressure**, hoặc bộ nhớ của từng process.

### 19.1. Footprint không nhất thiết là RSS

Các API/công cụ macOS có chỉ số **physical footprint** theo chính sách kế toán của hệ điều hành, có thể bao gồm/điều chỉnh các hạng mục khác với RSS thông thường. Không nên xem số “Memory” ở một giao diện macOS là RSS Linux nếu không xác minh công cụ đang dùng.

### 19.2. Memory pressure mới là một tín hiệu quan trọng

Máy có thể sử dụng phần lớn RAM cho file cache mà vẫn hoạt động tốt. Ngược lại, **memory pressure kéo dài** cùng nén/swap và latency tăng có thể báo vấn đề dù cách hiển thị “free” không quá thấp.

Nếu so sánh benchmark giữa Windows, Linux và macOS, nên:

1. Chọn metric gần nhất theo mục đích.
2. Nêu **khác biệt định nghĩa**.
3. Không trộn các số trong một bảng như thể cùng một đại lượng chính xác.
4. Đối chiếu **tải, thời gian, kiến trúc CPU, page size, runtime và bộ nhớ host**.

## 20. Đơn vị byte, KB, KiB, MB, MiB, GB, GiB

Đơn vị cũng gây sai lệch lớn khi giải thích số liệu:

| Ký hiệu | Số byte theo quy ước |
| --- | --- |
| 1 B | 1 byte |
| 1 kB | 1.000 byte |
| 1 KiB | 1.024 byte |
| 1 MB | 1.000.000 byte |
| 1 MiB | 1.048.576 byte |
| 1 GB | 1.000.000.000 byte |
| 1 GiB | 1.073.741.824 byte |

**GB khác GiB**. Ví dụ một giới hạn 1.000.000.000 byte tương đương khoảng **953,7 MiB**, không phải 1.024 MiB.

### 20.1. Hàm Python để chuyển đơn vị

```python
def bytes_to_mib(num_bytes: int) -> float:
    if num_bytes < 0:
        raise ValueError("Số byte phải không âm")
    return num_bytes / (1024 ** 2)


assert bytes_to_mib(1024 * 1024) == 1.0
assert bytes_to_mib(0) == 0.0
assert round(bytes_to_mib(1_000_000_000), 1) == 953.7
```

Khi báo cáo số từ công cụ:

- Lưu **giá trị raw và đơn vị nguồn** nếu có thể.
- Chuyển về **byte** trước khi cộng/trừ.
- Hiển thị MiB/GiB hoặc MB/GB với ký hiệu chính xác.
- Không so sánh “MiB từ `/proc`” với “MB từ API khác” mà bỏ qua hệ số chuyển đổi.

### 20.2. Dấu phẩy và làm tròn

Một biểu đồ hiển thị 0,1 GiB có thể che chênh lệch hàng chục MiB. Khi điều tra spike ngắn hoặc tác vụ nhỏ, nên lưu số liệu **không làm tròn quá sớm**, đồng thời thể hiện được độ phân giải/thời gian lấy mẫu.

## 21. Mức hiện tại, đỉnh, delta và tổng cấp phát

Bốn nhóm số sau trả lời những câu hỏi khác nhau:

1. **Current:** đang giữ bao nhiêu tại thời điểm đo?
2. **Peak:** mức lớn nhất được ghi nhận trong một khoảng hoặc vòng đời?
3. **Delta:** khác biệt giữa hai mốc là bao nhiêu?
4. **Cumulative allocations:** tổng lượng đã cấp phát qua thời gian, kể cả đã giải phóng?

Ví dụ:

```text
Thời gian         t0      t1      t2      t3
RSS (MiB)        100     400     160     150
Live heap (MiB)   50     350      60      55

RSS cuối          = 150 MiB
Delta RSS t3-t0   =  50 MiB
RSS đỉnh          = 400 MiB
Live heap cuối    =  55 MiB
```

Không thể lấy **delta RSS cuối** để kết luận “thuật toán chỉ cần thêm 50 MiB” vì tại t1 đã có **đỉnh thêm 300 MiB**. Ngược lại, tổng các allocation được thực hiện trong toàn bộ công việc có thể vượt xa peak nếu cùng vùng nhớ được cấp phát/giải phóng nhiều lần.

### 21.1. Đỉnh có thể bị bỏ sót do sampling

Giả sử một chương trình tạo vùng đệm 2 GiB trong 80 ms rồi giải phóng. Nếu dashboard lấy mẫu **mỗi 15 giây**, hoàn toàn có thể **không có điểm mẫu nào** rơi đúng vào thời gian spike.

Muốn biết đỉnh:

- Sử dụng high-water mark hoặc công cụ ghi peak ở tầng phù hợp.
- Lấy mẫu đủ nhanh khi kiểm thử trong điều kiện kiểm soát.
- Phân tích ngay trong runtime nếu muốn peak allocations theo loại đối tượng.
- Ghi rõ “đỉnh **được quan sát**” khác với “đỉnh **thật** của toàn bộ thực thi”.

### 21.2. Peak là của cái gì?

**Peak RSS**, **peak heap bytes** và **cgroup memory.peak** có thể xuất hiện ở những thời điểm khác nhau vì chúng đo **phạm vi và đại lượng khác nhau**. Không thể thay một peak bằng peak khác chỉ vì cùng có chữ “peak”.

## 22. `sys.getsizeof`: kích thước nông của một đối tượng Python

Python có hàm `sys.getsizeof(object)` cho một số byte liên quan đến **đối tượng được hỏi** theo cách interpreter thực hiện. Trong **CPython**, kết quả thường gồm cấu trúc đối tượng, metadata và bộ nhớ được đối tượng trực tiếp quản lý theo `__sizeof__`, đồng thời có thể gồm overhead thu gom rác theo runtime.

```python
import sys

numbers = [10, 20, 30]
shallow_list = sys.getsizeof(numbers)
shallow_first_int = sys.getsizeof(numbers[0])

assert shallow_list > 0
assert shallow_first_int > 0
print("list nông:", shallow_list, "byte")
print("int đầu:", shallow_first_int, "byte")
```

### 22.1. Vấn đề của `getsizeof(list)`

Một `list` Python lưu các **tham chiếu** đến phần tử. Khi gọi `sys.getsizeof(numbers)`, không nên giả định nó đã cộng toàn bộ các object `int` mà các tham chiếu đó trỏ tới.

```text
Danh sách:
┌───────────┬───────────┬───────────┐
│ ref 0     │ ref 1     │ ref 2     │  <-- list và mảng tham chiếu
└─────┬─────┴─────┬─────┴─────┬─────┘
      v           v           v
     int 10      int 20      int 30 <-- các đối tượng được tham chiếu
```

Nếu chỉ lấy kích thước nông, ta có thể bỏ sót **đối tượng con**. Nếu cộng ngây thơ kích thước đệ quy, ta lại có thể **đếm trùng các đối tượng dùng chung**.

### 22.2. Chia sẻ tham chiếu gây bẫy đếm đôi

```python
import sys

shared = bytearray(1024)
a = [shared, shared]

assert a[0] is a[1]
assert sys.getsizeof(a) > 0
```

Nếu “đệ quy cộng kích thước” tính `shared` hai lần vì nó xuất hiện hai vị trí, kết quả không phản ánh **hai bản sao vật lý độc lập**; thực tế cả hai là cùng một object. Đồ thị đối tượng còn có thể chứa **chu trình** (`a` trỏ đến chính `a`), đòi hỏi cơ chế ghi nhận object đã thăm.

### 22.3. Đừng xem shallow size là RAM đã tăng do tạo object

Một đối tượng mới có thể được cấp trong **pool đã resident**, nên RSS không tăng đúng bằng `getsizeof`. Ngược lại, allocator có thể cấp thêm trang hoặc metadata, khiến RSS tăng khác kích thước object. Đây là **hai lớp phép đo**.

## 23. `tracemalloc`: đo các khối cấp phát được Python theo dõi

`tracemalloc` là công cụ chuẩn của Python để theo dõi những **khối bộ nhớ được hệ thống tracing của Python ghi nhận**, và truy nguồn tới vị trí code cấp phát. Nó hữu ích khi muốn biết:

- Code Python nào liên quan nhiều khối cấp phát đang sống.
- Số byte theo dõi ở thời điểm hiện tại và đỉnh.
- Snapshot trước/sau tác vụ khác nhau như thế nào.

**Điểm giới hạn:** `tracemalloc` không phải phép đo RSS, VMS, mọi malloc của native library hoặc GPU VRAM. Những allocation native không tích hợp với cơ chế tracing có thể nằm ngoài nó.

### 23.1. Đo current và peak traced memory

```python
import tracemalloc


def demo_traced_memory() -> None:
    tracemalloc.start()
    try:
        before_current, _ = tracemalloc.get_traced_memory()

        # Các bytearray là dữ liệu được giữ sống trong scope.
        blocks = [bytearray(1024) for _ in range(5_000)]
        during_current, during_peak = tracemalloc.get_traced_memory()

        assert len(blocks) == 5_000
        assert during_peak >= during_current
        print("Baseline traced:", before_current)
        print("Current traced:", during_current)
        print("Peak traced:", during_peak)

        del blocks
        after_current, after_peak = tracemalloc.get_traced_memory()
        print("After delete current:", after_current)
        print("High water traced:", after_peak)
    finally:
        tracemalloc.stop()


if __name__ == "__main__":
    demo_traced_memory()
```

Không gán một con số byte cố định cho ví dụ này: overhead đối tượng, allocation do interpreter/đo đạc và phiên bản CPython có thể khác nhau. Không được tự kết luận `after_current` bằng đúng `before_current` vì bản thân code theo dõi, output và runtime cũng phát sinh allocation.

### 23.2. `reset_peak` để đo một giai đoạn

Trên Python hỗ trợ `tracemalloc.reset_peak()`, có thể đặt lại mốc **đỉnh traced** trước một công việc mà không làm mất mọi thông tin allocation đang được theo dõi.

```python
import tracemalloc

tracemalloc.start()
try:
    tracemalloc.reset_peak()
    temporary = [bytearray(512) for _ in range(1_000)]
    current_bytes, peak_bytes = tracemalloc.get_traced_memory()
    assert peak_bytes >= current_bytes
    print(current_bytes, peak_bytes)
    del temporary
finally:
    tracemalloc.stop()
```

**Reset peak traced không reset peak RSS của kernel.** Nếu cần đỉnh RSS cho mỗi thí nghiệm độc lập, một phương án là chạy **process mới** cho từng lần đo.

### 23.3. Snapshot để tìm nơi cấp phát

```python
import tracemalloc

tracemalloc.start(10)
try:
    before = tracemalloc.take_snapshot()

    kept = [str(i).zfill(20) for i in range(20_000)]

    after = tracemalloc.take_snapshot()
    changes = after.compare_to(before, "lineno")

    for stat in changes[:10]:
        print(stat)

    assert len(kept) == 20_000
finally:
    tracemalloc.stop()
```

`compare_to` báo **chênh lệch các khối được trace theo vị trí cấp phát**, không phải “số byte RSS tăng” và không tự nói allocation đó là rò rỉ.

### 23.4. Bắt đầu tracing đúng thời điểm

Nếu bật `tracemalloc` **sau khi** đối tượng lớn đã được cấp phát, công cụ có thể không có đầy đủ dấu vết của các allocation trước đó. Với phân tích toàn thời gian sống ứng dụng, nên khởi động tracing **từ sớm**, chấp nhận overhead đo và lựa chọn số frame phù hợp.

## 24. Đo bộ nhớ process Python bằng `psutil`

`psutil` là thư viện bên thứ ba giúp đọc thông tin hệ thống/process trên nhiều nền tảng. Nó **không phải thành phần chuẩn bắt buộc của Python**; cần cài đặt phù hợp môi trường nếu muốn chạy ví dụ.

```python
# Yêu cầu psutil đã được cài trong môi trường Python.
import os
import psutil

process = psutil.Process(os.getpid())
info = process.memory_info()

print("rss bytes:", info.rss)
print("vms bytes:", info.vms)

try:
    full = process.memory_full_info()
    print("uss bytes:", getattr(full, "uss", None))
    print("pss bytes:", getattr(full, "pss", None))
except (psutil.AccessDenied, NotImplementedError):
    print("Không có quyền hoặc nền tảng không hỗ trợ đủ.")
```

### 24.1. Vì sao dùng `memory_full_info` có thể tốn hơn?

Trên Linux, một số trường full info cần đọc dữ liệu về mapping và tỷ lệ trang chia sẻ (như `smaps`). Nó có thể chậm và cần quyền mà phép đọc RSS thông thường không yêu cầu.

Nếu chương trình giám sát nhiều nghìn process liên tục, cần đánh đổi giữa:

- Tần suất lấy mẫu RSS.
- Tần suất lấy mẫu PSS/USS chi tiết.
- Chi phí thu thập và permission.
- Tính đồng nhất thời điểm lấy mẫu.

### 24.2. Một ví dụ delta RSS có baseline

```python
import os
import psutil

process = psutil.Process(os.getpid())
before_rss = process.memory_info().rss

payload = [bytearray(1_024) for _ in range(10_000)]

after_rss = process.memory_info().rss
delta_mib = (after_rss - before_rss) / (1024 ** 2)

print("RSS trước:", before_rss)
print("RSS sau:", after_rss)
print("Delta MiB:", delta_mib)
assert len(payload) == 10_000
```

**Không cam kết delta sẽ bằng 10.000×1.024 byte.** Allocator, metadata, mức resident cũ và hệ thống lấy mẫu quyết định số quan sát. Đo sau khi `del payload` cũng **không bảo đảm RSS về ngay baseline**.

### 24.3. Cần so sánh cùng process và cùng định nghĩa

Nếu trước là RSS của PID A, sau là RSS của PID B, phép trừ không diễn đạt delta của cùng process. Nếu PID bị tái sử dụng sau khi process thoát, công cụ theo dõi cần xác định thêm **thời điểm khởi tạo process** để tránh nhầm đối tượng đo.

## 25. `resource.getrusage` và peak RSS trên hệ Unix-like

Thư viện chuẩn Python có module `resource` trên các hệ Unix-like. Trường `ru_maxrss` thường cung cấp **high-water mark resident set** cho phạm vi thống kê đã chọn.

```python
# Ví dụ chỉ dành cho hệ Unix-like hỗ trợ module resource.
import resource

usage = resource.getrusage(resource.RUSAGE_SELF)
print("ru_maxrss (đơn vị phụ thuộc OS):", usage.ru_maxrss)
```

**Cảnh báo đơn vị quan trọng:** trong một số môi trường Linux, `ru_maxrss` thường được báo bằng **KiB**; trên macOS, đơn vị báo theo API truyền thống có thể là **byte**. Không viết `ru_maxrss / 1024` rồi khẳng định luôn có đơn vị MiB nếu chưa xác nhận nền tảng.

### 25.1. Peak không thể làm giảm bằng `gc.collect`

Nếu đã ghi nhận RSS đỉnh 1 GiB, việc giải phóng memory sau đó thường không làm `ru_maxrss` giảm. High-water mark ghi **đỉnh trong quá khứ**, nên nó thích hợp để trả lời **đã đạt tối đa bao nhiêu**, không phải **đang giữ bao nhiêu**.

### 25.2. Chạy process độc lập để có peak của từng thuật toán

Nếu đo A rồi B trong **cùng tiến trình**, peak của B có thể vẫn phản ánh A nếu A cao hơn. Để so sánh peak sạch:

- Tạo process mới cho mỗi thử nghiệm, hoặc
- Dùng công cụ có khả năng **reset mốc phù hợp** với đại lượng muốn đo.

Trên Linux, lệnh tham khảo:

```bash
/usr/bin/time -v python3 benchmark.py
```

`/usr/bin/time` trong nhiều hệ Linux có thể báo **Maximum resident set size** theo KiB và một số thông tin page fault. Cần phân biệt với lệnh `time` built-in của shell, kiểm tra phiên bản công cụ và phạm vi process được đo.

## 26. Vì sao `del` và `gc.collect` không nhất thiết làm RSS giảm?

Trong CPython:

1. `del name` **xóa liên kết tên**, không có nghĩa xóa ngay object nếu vẫn còn tham chiếu khác.
2. Khi bộ đếm tham chiếu về 0, nhiều object được giải phóng theo cơ chế tham chiếu; object tham gia chu trình có thể cần garbage collector.
3. Bộ nhớ object được trả về **allocator**, nhưng allocator có thể giữ pool/arena.
4. Nếu vùng ảo/trang vẫn được allocator giữ hoặc chưa đáp ứng điều kiện trả OS, RSS có thể giữ nguyên.

### 26.1. Ví dụ còn tham chiếu khác

```python
values = [bytearray(1024) for _ in range(2_000)]
alias = values

del values

assert len(alias) == 2_000
```

Các object vẫn còn được tham chiếu thông qua `alias`. Nếu một callback, cache, global dict hoặc closure giữ tham chiếu tương tự, object có thể sống lâu hơn ý định người viết.

### 26.2. Ví dụ không còn tên nhưng allocator có thể giữ trang

```python
import gc

temporary = [bytearray(2048) for _ in range(1_000)]
del temporary
gc.collect()

# Không viết:
# assert process_rss() == baseline_rss
#
# Kết quả RSS phụ thuộc allocator/OS, không có cam kết như trên.
```

`gc.collect()` có thể giúp thu hồi những object có chu trình tham chiếu theo quy tắc runtime, nhưng **không phải lệnh buộc kernel trả tất cả RSS**. Cũng không nên xem gọi `gc.collect()` liên tục là giải pháp mặc định cho rò rỉ.

### 26.3. Rò rỉ đối tượng và rò rỉ native

Nếu `tracemalloc` tăng cùng RSS theo workload lặp, có thể bắt đầu điều tra **đối tượng Python đang bị giữ**. Nếu RSS tăng nhưng `tracemalloc` gần như phẳng, nên xét:

- Native allocations ở C/C++ extension.
- Buffer của thư viện xử lý ảnh/dữ liệu.
- Memory-mapped regions và allocator metadata.
- Stack và số thread.
- Cache, fragmentation và khả năng reclaim của OS.

**Không đủ căn cứ** để kết luận “chắc chắn rò rỉ C++” chỉ vì hai đồ thị khác nhau.

## 27. Thư viện native và bộ nhớ nằm ngoài object Python

Một chương trình Python có thể gọi thư viện tính toán bằng C/C++, thao tác bộ đệm mạng, dữ liệu nén, video hoặc cơ sở dữ liệu nhúng. Một đối tượng Python nhỏ có thể chỉ **giữ tham chiếu tới vùng nhớ lớn** được cấp ở thư viện native.

### 27.1. Ví dụ tư duy với mảng số

Giả sử một mảng có `n=1.000.000` số thực 64-bit liên tục:

```text
Dung lượng dữ liệu thô =
  n × 8 byte
  = 8.000.000 byte
  ≈ 7,63 MiB
```

Đây mới là **payload dữ liệu** lý tưởng. Vùng quản lý mảng, metadata, căn chỉnh, bộ nhớ tạm, stride, bản sao và allocator overhead có thể làm footprint lớn hơn.

### 27.2. `nbytes` không luôn bằng “RAM riêng”

Một số thư viện mảng có thuộc tính như `nbytes` chỉ kích thước dữ liệu logic của mảng. Một **view** có thể chia sẻ cùng vùng dữ liệu với mảng gốc; cộng `nbytes` của từng view có thể **đếm trùng**. Một mảng ánh xạ file có thể có nhiều byte logic chưa resident. Một thư viện GPU có thể giữ dữ liệu ở **VRAM ngoài RAM tiến trình host**.

### 27.3. Vùng quản lý của runtime khác nhau

| Runtime/hệ sinh thái | Những vùng cần cân nhắc |
| --- | --- |
| CPython | Object allocations, allocator pools, native extensions, stacks, mmap |
| JVM | Java heap, metaspace, code cache, thread stacks, direct/native memory |
| Node.js/V8 | V8 heap, external/ArrayBuffer memory, native addons, process RSS |
| Trình duyệt | Nhiều process, renderer, graphics/GPU, network/process cache |
| ML với accelerator | Host RAM, pinned host memory, device VRAM, workspace/cache của framework |

Các dashboard “heap used” riêng của runtime thường **không bao trùm toàn process**. Khi đo mức dùng của một mô hình ML hoặc dịch vụ JVM, cần biết dữ liệu/allocator thực sự thuộc vùng nào.

## 28. Bộ nhớ và độ phức tạp không gian của thuật toán

**Độ phức tạp không gian** phân tích mức bộ nhớ cần khi **kích thước đầu vào n tăng**, dưới một mô hình tính toán đã xác định. Nó khác với một điểm đo RSS cụ thể trên một máy.

### 28.1. Tổng bộ nhớ và bộ nhớ phụ

Ví dụ tính tổng một dãy đã có sẵn:

```python
def sum_values(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
```

Khi coi phép cộng và biến tích lũy là chi phí hằng số:

- **Bộ nhớ đầu vào:** `Θ(n)` phần tham chiếu/dữ liệu đầu vào đã tồn tại ở nơi khác.
- **Bộ nhớ phụ của thuật toán:** `O(1)` cho `total` và biến duyệt theo mô hình đơn vị.
- **Thời gian:** `O(n)` phép cộng.

Điều này **không** có nghĩa RSS của cả Python interpreter là `O(1)` khi n thay đổi, vì vùng đầu vào vẫn phải ở đâu đó và runtime có overhead. Nếu số nguyên có độ lớn tùy ý tăng theo n, chi phí bit của `total` cũng cần xét trong mô hình chi tiết hơn.

### 28.2. Sinh dữ liệu một lần hay tạo list trung gian

```python
n = 100_000

eager = [i * i for i in range(n)]
eager_total = sum(eager)

lazy_total = sum(i * i for i in range(n))
assert eager_total == lazy_total
```

Trong hai ví dụ:

- Biểu thức list comprehension tạo **danh sách n phần tử**, cần không gian `Θ(n)` cho kết quả trung gian.
- Generator expression cho `sum` cung cấp lần lượt mỗi phần tử, thường tránh danh sách trung gian `Θ(n)`; bộ nhớ phụ phù hợp mô hình duyệt là `O(1)` ngoài trạng thái runtime và số nguyên tổng.

**Nhưng generator không tự làm mọi chương trình O(1) bộ nhớ**: nếu caller gọi `list(generator)`, hoặc generator giữ cả một cây dữ liệu/cache, bộ nhớ vẫn có thể tăng theo n.

### 28.3. Bộ nhớ đỉnh có thể do tạm thời

```python
def transform(values: list[int]) -> list[int]:
    left = [x * 2 for x in values]
    right = [x + 1 for x in left]
    return right
```

Ở thời điểm tạo `right`, `left` vẫn còn tồn tại; cả hai danh sách có thể đồng thời chiếm chỗ. Khi hàm trả về, `left` không còn cần thiết (trừ các tham chiếu khác), nhưng **peak** có thể cao hơn mức sau khi hàm kết thúc.

Có thể tối ưu bằng một lần duyệt:

```python
def transform_once(values: list[int]) -> list[int]:
    return [2 * x + 1 for x in values]
```

Hai hàm cho cùng kết quả số nguyên nếu không tràn trong miền áp dụng, nhưng hàm thứ hai tránh tạo danh sách `left` riêng. Trong Python số nguyên tùy ý không tràn như kiểu máy cố định, dù chi phí trên số rất lớn tăng theo độ dài bit.

### 28.4. Dự báo tăng trưởng

Nếu một cấu trúc chiếm khoảng `c·n + b` byte trong miền kích thước đủ lớn (b là overhead runtime), đo với vài giá trị n có thể giúp **ước lượng độ dốc**. Nhưng không nên dùng hai điểm đo để tuyên bố chứng minh độ phức tạp:

- Allocator tăng dung lượng theo bậc và giữ pool.
- Page size làm RSS tăng theo nấc.
- Cache và GC có thể thay đổi.
- Nhiều input khác nhau có thể có kích thước object con khác nhau.

**Chứng minh O(n) đến từ cấu trúc thuật toán; phép đo hỗ trợ kiểm chứng giả định và ước lượng hằng số thực tế.**

## 29. Thiết kế benchmark bộ nhớ tái lập được

Benchmark bộ nhớ dễ sai nếu chỉ chạy một lần rồi chụp màn hình Task Manager. Một quy trình tối thiểu:

1. **Định nghĩa câu hỏi:** peak RSS? current PSS? traced allocations? container memory.max?
2. **Chọn target:** PID cụ thể, toàn nhóm process, cgroup hay object.
3. **Ghi môi trường:** OS/kernel, Python/VM/runtime version, kiến trúc, RAM và cấu hình cgroup.
4. **Chọn input:** loại, kích thước, phân bố, seed nếu dùng ngẫu nhiên.
5. **Warm-up phù hợp:** tải module, JIT, cache theo chính sách; ghi rõ warm-up có nằm trong khoảng peak không.
6. **Đặt baseline:** đo trước thao tác, cùng phương pháp đo.
7. **Đo khi chạy:** lấy mẫu hoặc theo dõi peak đúng khoảng.
8. **Đo sau:** kiểm tra bộ nhớ đang giữ sau tác vụ/GC/idle theo mốc rõ.
9. **Lặp thí nghiệm:** process mới khi cần peak độc lập; nhiều lần đo để nhìn độ biến động.
10. **Báo cáo:** nêu metric, đơn vị, phạm vi, current/peak và yếu tố gây nhiễu.

### 29.1. Bảng kết quả nên có

| Lần chạy | Input | Baseline RSS | Peak RSS | RSS sau | Traced current sau | Ghi chú |
| --- | --- | --- | --- | --- | --- | --- |
| Run A | n=10.000 | 45 MiB | 65 MiB | 52 MiB | 3 MiB | Process độc lập |
| Run B | n=100.000 | 45 MiB | 145 MiB | 61 MiB | 8 MiB | Process độc lập |

**Mọi số trong bảng chỉ minh họa cấu trúc báo cáo, không phải benchmark đã thực hiện.** Traced current và RSS khác đơn vị quan sát; cột “RSS sau” không tự nói toàn bộ live heap.

### 29.2. Những nguồn nhiễu cần ghi nhận

- Garbage collection và thời điểm dọn object.
- Nhiều thread/process nền.
- Cache, file mapping, page cache của hệ điều hành.
- Python interpreter, native library và allocator khác version.
- Tần suất lấy mẫu quá thưa.
- In log, tạo snapshot, profiler cũng cấp phát thêm.
- Quyền đọc PSS/USS và các trang inaccessible.
- Container limit, memory pressure hoặc swap.

### 29.3. Một bản kết luận đúng mẫu

> “Ở Python 3.x trên Linux X, với input n=100.000 và process mới cho mỗi lần chạy, peak RSS được công cụ Y ghi nhận là 145 MiB, baseline 45 MiB. Đây là **đỉnh RSS của toàn tiến trình**, không phải kích thước của riêng danh sách. Các số chưa bao gồm phân tích shared pages/PSS và có thể khác trên môi trường khác.”

Đây là cách báo cáo biết **giới hạn suy luận** thay vì kết luận “thuật toán dùng chính xác 100 MiB” khi chưa có đủ dữ liệu.

## 30. Phân tích xu hướng: leak, cache và working set

Một mẫu đo theo thời gian hữu ích là cho ứng dụng chạy **nhiều chu kỳ công việc giống nhau**, quan sát các mốc ổn định sau mỗi chu kỳ.

```text
Chu kỳ:      0   1   2   3   4   5
RSS sau:   100 140 145 146 146 147 MiB

Mẫu A: tăng khi warm-up rồi gần plateau.

Chu kỳ:      0   1   2   3   4   5
RSS sau:   100 140 180 220 260 300 MiB

Mẫu B: tăng liên tục qua các chu kỳ giống nhau.
```

Mẫu A có thể phù hợp với **cache/allocator warm-up**; mẫu B đáng điều tra khả năng dữ liệu bị giữ hoặc workload thực sự tích lũy. **Không thể khẳng định leak chỉ bằng đồ thị RSS**: nếu cache không giới hạn theo nghiệp vụ hoặc số đối tượng sống được yêu cầu tăng, hai trường hợp cũng có thể có đồ thị giống nhau.

### 30.1. Triệu chứng đối chiếu

| Quan sát đồng thời | Hướng điều tra |
| --- | --- |
| Traced allocations tăng; USS tăng | Object Python/cấu trúc giữ tham chiếu |
| Traced allocations phẳng; USS/RSS tăng | Native memory, allocator, mapped/stack, fragmentation |
| VMS tăng; RSS ổn định | Reserve/mmap vùng chưa resident |
| RSS từng worker tăng sau khi ghi dữ liệu preload | COW bị phá, private pages tăng |
| Cgroup usage tăng nhưng RSS process ổn định | Page cache, kernel memory hoặc process khác |
| Peak tăng nhưng current quay lại mức cũ | Spike/temporary allocations |
| Available giảm, major faults/swap I/O tăng | Áp lực bộ nhớ host, có thể gây latency |

### 30.2. Vì sao không nên chỉ dùng `gc.collect()` làm “fix”?

Nếu một list lớn vẫn được cache/global giữ, gọi GC không xóa tham chiếu. Nếu allocator giữ arena, GC có thể giải phóng object nhưng RSS vẫn cao. Nếu một native library rò rỉ, bộ thu gom rác Python có thể không xử lý vùng đó.

Giải pháp đúng thường là:

- Xác định **ai sở hữu dữ liệu** và khi nào nó không còn cần thiết.
- Đặt **giới hạn cache**, chính sách eviction và kiểm soát kích thước batch.
- Tránh bản sao không cần thiết, xử lý streaming khi phù hợp.
- Quản lý vòng đời native resources và mapping.
- Điều chỉnh số worker/cấu hình memory limit có căn cứ.

## 31. Chẩn đoán sự cố: chọn phép đo theo triệu chứng

### 31.1. “Ứng dụng bị OOM nhưng heap profiler chỉ 100 MiB”

Kiểm tra lần lượt:

1. **OOM thuộc process hay container?** Có thông báo OOM kill hay chỉ một `MemoryError`?
2. **Metric heap** là Python traced, JVM heap, V8 heap hay một profiler native?
3. **Process RSS/USS/PSS** tại thời điểm gần lỗi là bao nhiêu?
4. Có **nhiều worker, thread stacks, direct buffers, mmap, native allocations**?
5. Cgroup `memory.current` có chứa **file cache/kernel memory** đáng kể?
6. Có spike ngắn không được dashboard lấy mẫu?

Không tăng giới hạn memory ngay mà không hiểu nguồn. Nếu quá tải do leak hoặc queue không giới hạn, tăng giới hạn có thể chỉ **hoãn sự cố**.

### 31.2. “Xóa danh sách mà RSS không giảm”

Hãy hỏi:

- Còn **alias, global cache hoặc closure** giữ tham chiếu không?
- Số traced blocks hoặc object sống có giảm?
- Allocator có giữ pool/arena để tái sử dụng?
- Có bị fragmentation không?
- Nếu process nghỉ và làm việc khác, RSS/USS biến động ra sao?

RSS giữ nguyên **không tự chứng minh list vẫn còn sống**.

### 31.3. “Máy báo free rất thấp, nhưng dịch vụ vẫn chạy mượt”

Đối chiếu:

- `MemAvailable` hoặc chỉ số khả dụng tương đương.
- Page cache và kernel reclaim.
- Swap-in/out, major faults, pressure.
- Thời gian đáp ứng và lỗi cấp phát.

Một lượng RAM dùng làm cache có thể là **lợi ích hiệu năng**, không phải lỗi.

### 31.4. “VMS 8 GiB, RSS 300 MiB, liệu có phải leak?”

Chưa thể kết luận. Cần xem:

- Vùng ảo được reserve/map vì mục đích gì?
- Có trang nào resident tăng theo thời gian?
- Có mapping mới xuất hiện không?
- Hạn chế không gian địa chỉ hoặc commit có làm allocation thất bại?

VMS lớn tự nó **không nói tiến trình đang giữ 8 GiB RAM vật lý**.

### 31.5. “Tổng RSS ba worker lớn hơn memory.current của container”

Kiểm tra trang **shared và COW**, cùng cách accounting của cgroup. Tổng RSS **đếm trùng mapping shared**, trong khi cgroup charge bộ nhớ theo quy tắc riêng. Nếu có điều kiện, so sánh **tổng PSS** và thành phần `memory.stat` để hiểu chênh lệch, nhưng không khẳng định chúng phải luôn bằng nhau.

## 32. Memory pressure và OOM: không chỉ nhìn số byte

**Memory pressure** mô tả mức mà ứng dụng/hệ thống phải **chờ đợi hoặc làm thêm công việc để có bộ nhớ**: thu hồi trang, nén, swap hoặc giải quyết tranh chấp tài nguyên. Nó có thể gây độ trễ ngay trước khi một giới hạn cứng bị vượt.

### 32.1. PSI trên Linux

Trên những kernel Linux hỗ trợ **Pressure Stall Information (PSI)**, có thể xem dữ liệu memory pressure trong các tệp như:

```bash
cat /proc/pressure/memory
```

Kết quả có thể có hai dòng khái niệm:

```text
some avg10=... avg60=... avg300=... total=...
full avg10=... avg60=... avg300=... total=...
```

- `some`: tỷ lệ thời gian trong đó **ít nhất một** tác vụ thuộc phạm vi đo bị stall vì pressure.
- `full`: tỷ lệ thời gian trong đó **mọi** tác vụ hoạt động không nhàn rỗi trong phạm vi đo đồng thời bị stall theo cơ chế PSI.
- `avg10/avg60/avg300`: chỉ số trung bình theo các cửa sổ thời gian được định nghĩa.
- `total`: tổng thời gian stall tích lũy theo đơn vị được API nêu.

Các chỉ số này không phải **số byte**, cũng không phải trực tiếp “tỷ lệ RAM đã dùng”. Khi một service có latency tăng bất thường, ghép PSI với bộ nhớ và swap giúp xác định **áp lực có thực sự làm tác vụ chờ hay không**.

### 32.2. OOM kill và lỗi cấp phát

Hai hiện tượng khác nhau:

1. **Allocation failure / `MemoryError`:** runtime/OS báo một yêu cầu cấp phát không thể hoàn thành theo chính sách và trạng thái hiện tại. Tiến trình có thể bắt/ghi nhận lỗi nếu còn đủ khả năng thực thi.
2. **OOM kill:** hệ điều hành hoặc cơ chế cgroup chọn kết thúc tiến trình khi vượt điều kiện thiếu tài nguyên. Ứng dụng có thể **không có cơ hội chạy `finally` hoặc tạo bản ghi lỗi thông thường**.

Không phải lúc nào một `MemoryError` cũng xuất hiện trước OOM kill. Việc xuất hiện OOM kill cũng không chứng minh có **rò rỉ**: một **đỉnh bộ nhớ hợp lệ nhưng vượt limit** cũng đủ gây sự cố.

### 32.3. Memory budget cần có dư địa

Một giới hạn `memory.max = 512 MiB` không có nghĩa “có thể cấp 512 MiB cho các list Python”. Limit có thể phải chứa:

```text
Memory budget
├── Runtime/interpreter
├── Data heap đang sống
├── Allocator overhead và phân mảnh
├── Thư viện native và buffer I/O
├── Stacks / các process/worker cùng cgroup
├── Những trang file cache và kernel được charge
└── Đỉnh tạm thời khi chuyển đổi dữ liệu
```

Nên chọn memory limit dựa trên **peak cgroup khi chạy workload thực tế**, mức biến động, số worker và mục tiêu độ tin cậy. Không chỉ lấy **heap current trung bình** rồi đặt limit bằng đúng số đó.

## 33. Phòng thí nghiệm A: đo cùng tác vụ qua nhiều lớp

Mục tiêu: quan sát **cùng một vùng dữ liệu Python** bằng những cách đo khác nhau, không cố ép các số bằng nhau.

### 33.1. Kịch bản

Thực hiện ba giai đoạn:

1. **Baseline:** lấy thông tin process khi chưa tạo payload lớn.
2. **Allocated:** tạo một tập buffer và giữ nó còn sống.
3. **Released:** xóa tham chiếu rồi đo lại.

Ghi **current traced**, **peak traced** và **RSS hiện tại** (nếu có `psutil`). Mỗi lần thí nghiệm nên dùng process mới để tránh các peak và allocator state từ bài thử trước.

### 33.2. Mã Python mẫu

```python
import gc
import os
import tracemalloc

try:
    import psutil
except ImportError:
    psutil = None


def mib(num_bytes: int) -> float:
    return num_bytes / (1024 ** 2)


def sample(label: str) -> None:
    current, peak = tracemalloc.get_traced_memory()
    if psutil is None:
        rss_text = "N/A (cần psutil)"
    else:
        rss = psutil.Process(os.getpid()).memory_info().rss
        rss_text = f"{mib(rss):.2f} MiB"

    print(
        f"{label:>12}: traced_current={mib(current):.2f} MiB; "
        f"traced_peak={mib(peak):.2f} MiB; "
        f"RSS={rss_text}"
    )


def main() -> None:
    tracemalloc.start()
    try:
        sample("baseline")
        blocks = [bytearray(4 * 1024) for _ in range(2_000)]
        assert len(blocks) == 2_000
        sample("allocated")
        del blocks
        gc.collect()
        sample("released")
    finally:
        tracemalloc.stop()


if __name__ == "__main__":
    main()
```

### 33.3. Cách đọc kết quả

- `traced_current` thường phản ánh những khối còn được `tracemalloc` theo dõi tại thời điểm đo.
- `traced_peak` có thể giữ giá trị cao sau khi `blocks` bị xóa.
- RSS có thể cao hơn traced current vì gồm các trang của toàn process.
- RSS sau `del` có thể vẫn cao hơn baseline vì allocator/pools hoặc trạng thái resident của OS.

**Không viết assertion rằng RSS tăng hoặc giảm đúng một số byte cụ thể**. Một thí nghiệm hiệu quả là ghi bảng với nhiều lần lặp trên **process riêng** và so sánh xu hướng.

### 33.4. Vì sao tự đo cũng làm thay đổi kết quả?

Gọi profiler, format chuỗi, tạo đối tượng `psutil.Process`, lấy snapshot hoặc `print` cũng tạo công việc và một số allocations. Có thể giảm nhiễu bằng cách:

- Chỉ ghi nhận các mốc đo cần thiết.
- Dùng cùng code đo cho các phương án so sánh.
- Lặp lại để thấy độ biến động.
- Đặt phần lớn hoạt động báo cáo ra ngoài giai đoạn cần đo nếu công cụ hỗ trợ.

## 34. Phòng thí nghiệm B: đo không gian phụ của thuật toán

**Đề:** So sánh hai phương án tính tổng bình phương của các số nguyên từ 0 tới n−1:

```python
def eager_sum_squares(n: int) -> int:
    squares = [x * x for x in range(n)]
    return sum(squares)


def streaming_sum_squares(n: int) -> int:
    return sum(x * x for x in range(n))


assert eager_sum_squares(100) == streaming_sum_squares(100)
```

### 34.1. Dự đoán trước khi đo

| Tiêu chí | Eager list | Generator expression |
| --- | --- | --- |
| Số lần lặp chủ đạo | n | n |
| List trung gian | Có n phần tử | Không |
| Không gian phụ theo mô hình đơn vị | `O(n)` | `O(1)` |
| Dữ liệu có thể tiêu thụ lại | List giữ kết quả trung gian nếu còn tham chiếu | Generator một lần, không giữ list trung gian |
| Peak RSS trên CPython | Có thể cao hơn khi n lớn | Thường tránh phần list trung gian |

### 34.2. Khi phân tích cần lưu ý

- Cả hai đều tính tổng và tạo các đối tượng số nguyên; số integer có thể lớn theo n.
- `range(n)` bản thân không tạo danh sách n số nguyên trong Python 3.
- Độ lớn n và cấu hình allocator quyết định liệu delta RSS có đủ lớn để phân biệt rõ.
- Nếu giữ lại `squares` sau khi tính, live heap của phương án eager vẫn cao; nếu hàm trả về số nguyên thì list trung gian sẽ không còn thuộc kết quả cuối.
- Lấy mẫu sau lời gọi chỉ nhìn **current**, nên nên có phép đo **peak** trong lúc chạy.

### 34.3. Bài mở rộng: xử lý dữ liệu từng lô

Giả sử file chứa 10 triệu bản ghi. Đọc toàn bộ thành list có thể chiếm bộ nhớ lớn. Một cách khác:

```python
def count_valid_lines(lines) -> int:
    count = 0
    for line in lines:
        if line.strip():
            count += 1
    return count
```

Hàm chỉ giữ biến đếm, không tự giữ toàn bộ file. Tuy vậy, nếu đối tượng `lines` đã là **list chứa 10 triệu chuỗi**, bộ nhớ đầu vào vẫn tồn tại. Để thật sự streaming từ nguồn, người gọi phải truyền **iterator/stream** đọc theo lượt.

## 35. Phòng thí nghiệm C: cùng tổng RSS, nhiều mức chi phí riêng khác nhau

Giả sử hai nhóm process có cùng tổng RSS là 300 MiB:

**Nhóm A:**

```text
3 process, mỗi process:
  60 MiB private
  40 MiB shared bởi cả ba

RSS mỗi process = 100 MiB
Tổng RSS = 300 MiB
Tổng PSS lý tưởng ≈ 220 MiB
```

**Nhóm B:**

```text
3 process, mỗi process:
  100 MiB private
  không có trang shared với nhau

RSS mỗi process = 100 MiB
Tổng RSS = 300 MiB
Tổng PSS lý tưởng = 300 MiB
```

Dù tổng RSS **giống nhau**, số trang resident **không trùng trong nhóm** khác nhau. Điều này giải thích vì sao khi điều chỉnh số worker của một ứng dụng web, chỉ đọc RSS từng worker không cho bức tranh đầy đủ về **chi phí bộ nhớ tăng thêm**.

### 35.1. Tính chi phí tăng thêm một worker

Nếu các thư viện/mapping của worker mới **đã có trong RAM** và tiếp tục được chia sẻ, chi phí host tăng có thể gần phần private mới cộng chi phí kernel và phụ trợ; không nhất thiết bằng toàn bộ RSS mới. Nhưng nếu worker mới **làm bẩn nhiều trang COW** hoặc tạo cache riêng, chi phí có thể tăng mạnh.

Vì vậy cần đo **delta ở đúng phạm vi ứng dụng** khi thêm worker dưới tải đại diện, kết hợp USS/PSS/cgroup, thay vì nhân máy móc theo RSS.

## 36. Bài tập và câu hỏi vận dụng có đáp án

### Bài 1 — Định nghĩa metric

**Đề:** Tiến trình có VMS=2 GiB và RSS=120 MiB. Có thể kết luận nó đang dùng 2 GiB RAM không?

**Đáp án:** **Không.** VMS bao gồm không gian địa chỉ ảo được reserve/map, có thể chưa resident. RSS 120 MiB là thông tin gần hơn về các trang resident của process ở thời điểm đo, nhưng còn bao gồm trang shared.

### Bài 2 — Private và shared

**Đề:** Process có 80 MiB private resident và 40 MiB shared resident với một process khác. Tính RSS, USS và PSS trong mô hình lý tưởng.

**Đáp án:** RSS=120 MiB, USS=80 MiB, PSS=80+40/2=100 MiB.

### Bài 3 — Ba worker

**Đề:** Ba worker cùng chia sẻ đúng 60 MiB thư viện resident; mỗi worker có 40 MiB private. Tính tổng RSS và tổng PSS.

**Đáp án:** Mỗi worker RSS=100 MiB nên tổng RSS=300 MiB. PSS mỗi worker=40+60/3=60 MiB nên tổng PSS=180 MiB. Tổng trang không trùng trong mô hình này = 3×40+60=180 MiB.

### Bài 4 — Không cộng RSS máy móc

**Đề:** Hai worker mỗi cái RSS 500 MiB. Có thể nói ứng dụng cần đúng 1.000 MiB RAM khác nhau không?

**Đáp án:** **Không.** Hai worker có thể chia sẻ trang thư viện, file mapping hoặc trang COW. Phải xem **PSS, USS, cgroup usage** và phạm vi process khác trước khi kết luận chi phí riêng.

### Bài 5 — PSS thay đổi dù RAM host không đổi

**Đề:** Trang 12 KiB được ba process cùng ánh xạ. Nếu một process thoát, PSS của hai process còn lại trên trang đó đổi ra sao, giả sử trang vẫn resident?

**Đáp án:** Ban đầu mỗi process được phân bổ 4 KiB; sau đó mỗi process còn lại được phân bổ 6 KiB. Tổng PSS trên trang của hai process còn lại vẫn là 12 KiB. **PSS từng process tăng không nhất thiết có thêm RAM vật lý được dùng**.

### Bài 6 — Peak và current

**Đề:** RSS lần lượt là 100, 650, 180, 170 MiB. RSS cuối, peak được quan sát và delta cuối–đầu?

**Đáp án:** RSS cuối=170 MiB; peak được quan sát=650 MiB; delta=+70 MiB. Không được nói công việc chỉ dùng thêm tối đa 70 MiB vì spike đã đạt +550 MiB.

### Bài 7 — Lấy mẫu quá thưa

**Đề:** Dashboard lấy mẫu 30 giây/lần, chương trình tạo buffer lớn trong 100 ms rồi giải phóng. Điều gì có thể xảy ra?

**Đáp án:** Không mẫu nào rơi vào khoảng 100 ms, khiến spike **không xuất hiện trong đồ thị**. Cần peak/high-water hoặc đo ở tần suất và lớp phù hợp.

### Bài 8 — Kích thước của list

**Đề:** `sys.getsizeof(values)` báo 8 KiB. Có thể kết luận tất cả đối tượng mà list tham chiếu cộng lại chỉ 8 KiB không?

**Đáp án:** **Không.** `getsizeof` thường cho kích thước **nông**, không cộng đệ quy mọi phần tử. Các phần tử còn có thể chia sẻ object, nên cách cộng cũng cần tránh đếm đôi.

### Bài 9 — Lệnh `del`

**Đề:** `a=[bytearray(1024)]; b=a; del a`. Các buffer còn sống không?

**Đáp án:** **Có**, vì `b` vẫn tham chiếu list chứa buffer. `del a` chỉ xóa một liên kết tên. Không được mong RSS giảm chỉ sau `del a`.

### Bài 10 — RSS không giảm sau GC

**Đề:** Một chương trình giải phóng hầu hết object, `tracemalloc` giảm nhưng RSS giữ nguyên. Điều gì có thể giải thích?

**Đáp án:** Allocator giữ pool/arena để dùng lại, fragmentations, trang vẫn resident hoặc các vùng khác của process không đổi. Không phải bằng chứng chắc chắn của leak. Cần kiểm tra object còn sống, USS/PSS và trạng thái runtime.

### Bài 11 — Traced allocations và native memory

**Đề:** RSS tăng đều còn `tracemalloc.get_traced_memory()` hầu như không đổi. Có thể kết luận chắc chắn rò rỉ trong C++ không?

**Đáp án:** **Không.** Native allocations là một khả năng, nhưng còn allocator cache, mmap, stack, phân mảnh, file mapping và những nguồn khác. Cần phân rã process memory và dùng công cụ native thích hợp.

### Bài 12 — Đơn vị

**Đề:** 1 GiB có bao nhiêu byte? Một giới hạn 1.000.000.000 byte tương đương xấp xỉ bao nhiêu MiB?

**Đáp án:** 1 GiB=1.073.741.824 byte. 1.000.000.000 byte≈953,7 MiB. Không nhầm GiB với GB.

### Bài 13 — Page cache

**Đề:** Linux báo MemFree=300 MiB, MemAvailable=5 GiB. Có đủ cơ sở nói hệ thống hết RAM không?

**Đáp án:** Chưa. MemAvailable ước lượng lượng RAM có thể cấp cho workload mới mà không cần swap đáng kể, có xét cache có thể thu hồi. Cần thêm pressure, swap và yêu cầu phân bổ.

### Bài 14 — Minor và major fault

**Đề:** Một vùng vừa được `mmap` rồi truy cập lần đầu. Có thể xuất hiện page fault dù chương trình không có bug không?

**Đáp án:** **Có.** Page fault có thể là cơ chế bình thường để cấp/truy cập trang. Minor fault không nhất thiết đọc đĩa, major fault gắn với hoạt động I/O để lấy trang theo cách công cụ định nghĩa.

### Bài 15 — Bộ nhớ cgroup

**Đề:** Container có một process RSS 300 MiB nhưng `memory.current` 460 MiB. Chỉ số nào “sai”?

**Đáp án:** Chưa có chỉ số nào chắc chắn sai. Cgroup có thể charge bộ nhớ của process khác, file cache và kernel memory, trong khi RSS chỉ đo process cụ thể. Cần xem `memory.stat`, danh sách worker và scope của cgroup.

### Bài 16 — Container còn RAM host

**Đề:** Host còn 8 GiB MemAvailable nhưng container limit 512 MiB và bị OOM kill. Có mâu thuẫn không?

**Đáp án:** Không. Container có **giới hạn riêng**; vượt `memory.max` có thể kích hoạt OOM theo cơ chế cgroup dù host còn tài nguyên.

### Bài 17 — Working set trên dashboard

**Đề:** Dashboard tính working set bằng cgroup usage trừ inactive_file. Có thể xem đó là USS của process không?

**Đáp án:** **Không.** Nó là phép xấp xỉ từ cgroup accounting, khác định nghĩa **private resident** của một process.

### Bài 18 — Windows Private Bytes

**Đề:** Một process Windows có Private Bytes cao hơn Private Working Set. Điều đó có tự mâu thuẫn không?

**Đáp án:** Không. **Private Bytes** phản ánh private committed memory theo cách Windows tính; **Private Working Set** là trang private đang resident theo định nghĩa Windows, nên hai số không nhất thiết bằng nhau.

### Bài 19 — Không gian phụ của thuật toán

**Đề:** Một hàm nhận list n số nguyên đã được tạo từ trước, duyệt tính tổng và chỉ lưu một biến `total`. Bộ nhớ phụ là `O(n)` hay `O(1)`?

**Đáp án:** Theo mô hình số học đơn vị chi phí, **bộ nhớ phụ O(1)**. Danh sách đầu vào vẫn có chi phí riêng `Θ(n)`; nếu xét độ dài bit của số nguyên cực lớn thì phải xác định mô hình chi tiết hơn.

### Bài 20 — Generator và list

**Đề:** `sum(x*x for x in range(n))` thường cần ít bộ nhớ phụ hơn `sum([x*x for x in range(n)])` vì sao?

**Đáp án:** Generator tạo từng phần tử theo yêu cầu, tránh list trung gian n phần tử; list comprehension giữ n phần tử tới khi `sum` xử lý xong. Cả hai vẫn có thể tạo các object tạm và kết quả tổng tăng theo độ lớn n.

### Bài 21 — Nhiều tiến trình

**Đề:** Master web server fork ba worker, tất cả có RSS cao khi vừa khởi động. Sau tải ghi dữ liệu, USS từng worker tăng. Giải thích?

**Đáp án:** Ban đầu các process có thể chia sẻ trang theo **copy-on-write**. Khi worker sửa dữ liệu/mapping phù hợp, có thể tạo trang private, làm USS tăng. Cần kiểm tra chính sách fork, preload và allocator.

### Bài 22 — Đỉnh của thuật toán thứ hai

**Đề:** Trong cùng process, thuật toán A đạt peak RSS 700 MiB, thuật toán B chỉ đạt 400 MiB. Đọc `ru_maxrss` sau B có nhất thiết báo 400 MiB không?

**Đáp án:** **Không.** High-water mark thường giữ đỉnh đã đạt từ đầu process, nên có thể vẫn phản ánh 700 MiB. Dùng process độc lập hoặc phương pháp reset phù hợp với metric.

### Bài 23 — Cumulative allocations

**Đề:** Một chương trình lặp 1.000 lần, mỗi lần cấp 1 MiB rồi giải phóng trước lượt sau. Tổng cấp phát và peak live data có thể là bao nhiêu?

**Đáp án:** Tổng dữ liệu đã yêu cầu cấp phát **xấp xỉ 1.000 MiB** qua các lượt, còn peak payload đang sống có thể chỉ **xấp xỉ 1 MiB** nếu không giữ bản trước. Đây chưa bao gồm runtime overhead và allocator/caches.

### Bài 24 — OOM có đồng nghĩa leak?

**Đề:** Một batch job hợp lệ cần 2 GiB peak cgroup nhưng bị giới hạn 1 GiB; sau khi chạy luôn bị OOM kill. Có thể gọi ngay là rò rỉ không?

**Đáp án:** **Không.** Đây có thể là **mức đỉnh hợp lệ vượt budget**. Cần cân nhắc streaming/batch nhỏ hơn, giảm số worker hoặc cấp thêm memory có căn cứ; leak là vấn đề khác.

### Bài 25 — Chọn metric

**Đề:** Nhóm cần biết chi phí RAM tăng thêm khi thêm một process worker trong server chia sẻ thư viện. Nên đo những gì?

**Đáp án:** Đo delta **cgroup/host** ở tải đại diện, kết hợp **USS/PSS** và RSS của worker; ghi điều kiện chia sẻ/COW, warm-up và số process. Không chỉ nhân RSS với số worker.

### Bài 26 — Chẩn đoán Python memory tăng

**Đề:** Sau mỗi chu kỳ tải giống nhau, RSS tăng thêm 20 MiB nhưng `tracemalloc` gần như không đổi. Nêu ít nhất bốn hướng điều tra.

**Đáp án:** Native allocations, allocator fragmentation/pool, memory-mapped file, thread stack, file-backed resident pages, bộ nhớ các process khác trong cgroup (nếu đồ thị cấp container), hoặc một nguồn cache khác ngoài khối được tracer ghi nhận. Phải xem **cùng scope đo** trước khi kết luận.

## 37. Checklist đo và báo cáo bộ nhớ

Trước khi gửi kết luận “ứng dụng dùng bao nhiêu RAM”, hãy tự kiểm:

1. **Đo cái gì?** Object, Python allocations, process hay toàn container?
2. **Chỉ số nào?** VMS, RSS, USS, PSS, heap current, heap peak hay cgroup usage?
3. **Đơn vị nào?** Byte, KiB, MiB, kB, MB hay GiB?
4. **Một hay nhiều PID?** Có worker, subprocess và service bên ngoài?
5. **Trang shared** có bị đếm trùng khi cộng RSS?
6. **Current hay peak?** Có spike ngắn bị bỏ sót do lấy mẫu?
7. **Baseline** đã được ghi tại thời điểm nhất quán chưa?
8. **Warm-up**/runtime/allocator có thay đổi giữa các lần đo?
9. **Tracemalloc** có được khởi động trước đoạn cần quan sát?
10. **Native memory** hoặc mmap có nằm ngoài profiler object?
11. **GC** đã giải phóng object hay chỉ chưa thu hồi trang?
12. **Cgroup** có charge cache/kernel và những process khác?
13. **Giới hạn container** có khác với RAM khả dụng của host?
14. **Memory pressure**, swap và page fault có gây latency thực tế?
15. **OS và công cụ** có dùng đúng định nghĩa cho cùng tên cột không?
16. **Tải đo** có đại diện workload sản xuất không?
17. **Input size** và phiên bản runtime đã được ghi rõ chưa?
18. **Kết luận** có phân biệt giả thuyết với chứng cứ đo không?
19. **Khắc phục** có nhắm đúng nguyên nhân thay vì chỉ tăng limit?
20. **Kiểm tra lại sau sửa** có dùng cùng điều kiện và cùng metric không?

### Bảng ghi nhớ nhanh

| Từ khóa | Điều cần nhớ |
| --- | --- |
| **VMS/VSZ** | Dung lượng vùng địa chỉ ảo được tính cho tiến trình |
| **RSS** | Trang thuộc process đang resident; gồm trang shared |
| **USS** | Phần resident riêng, không chia sẻ theo phép đo |
| **PSS** | Phân chia chi phí trang shared theo tỷ lệ |
| **Peak RSS** | Đỉnh resident đã được ghi nhận, không phải current |
| **`sys.getsizeof`** | Kích thước nông của đối tượng theo runtime |
| **`tracemalloc`** | Khối cấp phát được Python tracing theo dõi, không phải toàn RSS |
| **`memory.current`** | Bộ nhớ bị charge cho cgroup và con cháu theo accounting |
| **`MemAvailable`** | Ước lượng RAM có thể cấp cho workload mới theo kernel |
| **Swap** | Một số trang không resident được quản lý qua cơ chế hoán đổi |
| **Page fault** | Lần truy cập cần OS giải quyết mapping/trang |
| **COW** | Chia sẻ trang tới khi ghi, khi đó có thể tạo bản sao private |
| **Allocator cache** | Vùng rảnh được runtime giữ để tái sử dụng |
| **Fragmentation** | Chỗ trống không được sử dụng/thu hồi hiệu quả do bố trí |
| **Memory pressure** | Tác vụ phải chờ hoặc thu hồi/chuyển trang do thiếu tài nguyên |
| **Auxiliary space** | Bộ nhớ phụ của thuật toán ngoài phần đầu vào theo mô hình |

## 38. Kết luận

**Không có một con số “bộ nhớ sử dụng” duy nhất** trả lời đúng mọi câu hỏi. VMS mô tả **không gian ảo**, RSS mô tả **các trang resident của tiến trình**, USS nhấn mạnh **phần resident riêng**, còn PSS **chia phần shared theo tỷ lệ**. Những chỉ số đó khác với số byte được `sys.getsizeof` báo cho một đối tượng, các khối được `tracemalloc` theo dõi, memory footprint của một runtime, hay mức `memory.current` tính cho cả container.

Khi đo, cần xác định **phạm vi, đơn vị, thời điểm, current/peak, quan hệ chia sẻ và chi phí công cụ**. RSS có thể không giảm sau khi đối tượng được giải phóng vì allocator giữ pool; VMS lớn có thể đến từ mapping chưa resident; tổng RSS worker có thể đếm trùng thư viện; còn container OOM có thể xảy ra dù heap profiler cho kết quả thấp vì **native memory, cache, kernel hoặc nhiều process**.

Về mặt thuật toán, **độ phức tạp không gian** giải thích cách nhu cầu bộ nhớ tăng theo kích thước đầu vào, trong khi **phép đo process/cgroup** giúp kiểm chứng giới hạn thực tế của môi trường. Kết hợp hai góc nhìn cùng quan sát pressure, swap, lỗi cấp phát và xu hướng theo workload, người học có thể phân biệt **rò rỉ, cache, phân mảnh, spike, chia sẻ trang và giới hạn tài nguyên**, từ đó lựa chọn cách tối ưu có cơ sở cho chương trình chạy trên hệ điều hành, mạng và cơ sở dữ liệu.
