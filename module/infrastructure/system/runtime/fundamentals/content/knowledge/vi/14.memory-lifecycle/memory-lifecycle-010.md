# Phân biệt giải phóng logic, tái sử dụng nội bộ và trả nhớ cho hệ điều hành

Khi một đối tượng không còn được chương trình sử dụng, ta thường nói bộ nhớ của nó đã được giải phóng. Nhưng trong một runtime thực tế, “giải phóng” có thể chỉ có nghĩa đối tượng không còn sống theo logic ứng dụng, hoặc block đã được trả về bộ cấp phát để dùng lại. Vùng địa chỉ và các trang RAM mà allocator đang quản lý vẫn có thể được giữ lại để phục vụ những lần cấp phát sau.

Vì vậy cần phân biệt ba mốc:

1. **Giải phóng logic:** chương trình xác định dữ liệu/đối tượng không còn cần thiết hoặc không còn được phép sử dụng.
2. **Tái sử dụng nội bộ:** bộ cấp phát nhận lại block và có thể dùng block đó cho yêu cầu khác.
3. **Trả nhớ cho hệ điều hành:** allocator hoặc runtime giải phóng/thu hẹp mapping hay backing resource để hệ điều hành có thể thu hồi tài nguyên tương ứng.

Ba mốc này có thể xảy ra gần nhau hoặc cách nhau đáng kể. Hiểu đúng chúng giúp giải thích vì sao ứng dụng đã giải phóng nhiều đối tượng nhưng RSS chưa giảm, vì sao allocator vẫn giữ bộ nhớ để tăng tốc, và khi nào bộ nhớ thực sự có thể được dùng bởi tiến trình khác.

Bài học thuộc chương **Vòng đời bộ nhớ** của **RUNTIME_FUNDAMENTALS**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các ví dụ áp dụng cho allocator thủ công, runtime có garbage collector, pool, arena và hệ thống quản lý bộ nhớ ở nhiều cấp.

## 1. Ba lớp của vòng đời bộ nhớ

Một vùng nhớ thường đi qua nhiều lớp quản lý. Ở cấp ứng dụng, chương trình tạo và sử dụng dữ liệu. Ở cấp allocator, một block được cấp cho yêu cầu và sau đó được trả lại vào cấu trúc quản lý nội bộ. Ở cấp hệ điều hành, các vùng địa chỉ ảo và trang backing được cấp, ánh xạ, thu hồi hoặc trả lại theo chính sách hệ thống.

| Lớp | Câu hỏi chính | Trạng thái khi “giải phóng” |
| --- | --- | --- |
| Logic ứng dụng | Đối tượng còn được sử dụng không? | Không còn tham chiếu hợp lệ hoặc vòng đời đã kết thúc |
| Allocator/runtime | Block có còn thuộc một yêu cầu đang hoạt động không? | Block trở thành free trong pool/arena/cache |
| Hệ điều hành/phần cứng | Vùng mapping và trang backing còn được giữ không? | Có thể vẫn resident, được giữ lại, bị thu hồi hoặc được unmap/decommit |

Một đối tượng có thể đã chết ở lớp logic nhưng chưa được thu hồi ở lớp allocator. Một block có thể đã free trong allocator nhưng trang chứa block đó vẫn nằm trong heap của tiến trình. Ngay cả khi trang không còn resident, vùng địa chỉ ảo cũng có thể vẫn được giữ để tái sử dụng.

## 2. Giải phóng logic: dữ liệu không còn cần cho công việc

**Giải phóng logic** là mốc chương trình xác định một đối tượng hoặc vùng dữ liệu không còn thuộc về công việc đang hoạt động. Cách đạt tới mốc này phụ thuộc mô hình quản lý bộ nhớ:

- Với quản lý tường minh, thành phần sở hữu gọi thao tác giải phóng hoặc kết thúc vòng đời tài nguyên.
- Với reference counting, bộ đếm tham chiếu có thể về 0 và đối tượng đủ điều kiện được thu hồi.
- Với tracing garbage collector, đối tượng không còn reachable từ các root và có thể được thu gom ở chu kỳ phù hợp.
- Với arena/pool theo phạm vi, toàn bộ nhóm dữ liệu có thể hết vòng đời cùng lúc khi phạm vi công việc kết thúc.
- Với vùng nhớ dùng chung, một tiến trình có thể ngừng sử dụng vùng nhưng vùng chỉ được hủy khi không còn bên sở hữu hoặc bên tham gia cần nó.

Điểm cần lưu ý: **không còn cần về mặt nghiệp vụ không luôn đồng nghĩa bộ nhớ đã được trả lại ngay**. Runtime có thể trì hoãn thu hồi để giảm chi phí, chờ safe point, gom nhóm đối tượng hoặc giữ dữ liệu trong cache.

### 2.1. Vòng đời đối tượng và vòng đời block không giống nhau

Một đối tượng có thể được tạo bên trong một block lớn hơn. Khi đối tượng kết thúc vòng đời, allocator có thể:

- Đánh dấu block chứa nó là trống.
- Giữ block trong một free list để tái sử dụng.
- Giữ nguyên cả trang/arena vì còn đối tượng khác nằm trong cùng vùng.
- Trả một vùng riêng biệt cho hệ điều hành nếu nó đủ lớn và được quản lý độc lập.

Ngược lại, một vùng nhớ có thể còn được giữ dù đối tượng nghiệp vụ đã kết thúc vì cache hoặc pool vẫn sở hữu block đó. Đây có thể là hành vi tối ưu có chủ đích, không nhất thiết là memory leak.

## 3. Tái sử dụng nội bộ: block free vẫn thuộc vùng quản lý của allocator

Khi ứng dụng trả một block về allocator, allocator thường ghi nhận block đó là có thể dùng lại. Thao tác này không nhất thiết làm giảm lượng bộ nhớ mà hệ điều hành đã cấp cho tiến trình.

Allocator có thể giữ block trong:

- **Free list:** danh sách các block trống có thể cấp lại.
- **Thread cache:** cache riêng theo luồng cho các block nhỏ để giảm tranh chấp đồng bộ.
- **Size-class cache:** nhóm block theo kích thước để tìm nhanh.
- **Arena hoặc pool:** vùng lớn chứa nhiều block; allocator giữ vùng để phục vụ yêu cầu tương lai.
- **Central free structure:** cấu trúc chung nhận block từ các cache hoặc arena.

Khi có yêu cầu mới phù hợp, allocator có thể lấy block từ các cấu trúc này mà không cần xin thêm vùng nhớ từ hệ điều hành.

```mermaid
flowchart TD
    A["Ứng dụng yêu cầu block"] --> B["Allocator cấp block từ pool/arena"]
    B --> C["Ứng dụng sử dụng dữ liệu"]
    C --> D["Kết thúc vòng đời / free"]
    D --> E["Block được trả về allocator"]
    E --> F{"Có thể tái sử dụng nội bộ?"}
    F -->|Có| G["Free list / cache / pool"]
    G --> H{"Có yêu cầu phù hợp mới?"}
    H -->|Có| I["Cấp lại block"]
    I --> C
    H -->|Chưa| G
    F -->|Không hoặc cần thu hẹp| J["Allocator xem xét thu hồi vùng"]
    J --> K["Decommit / unmap / trả vùng cho OS"]
```

### 3.1. Vì sao allocator giữ bộ nhớ?

Giữ lại bộ nhớ đã nhận từ hệ điều hành có thể đem lại lợi ích:

- Lần cấp phát tiếp theo có thể dùng block đã có, tránh system call hoặc thao tác mapping mới.
- Cache theo luồng có thể giảm khóa và tranh chấp giữa nhiều worker.
- Arena có thể giữ cấu trúc phù hợp với nhóm kích thước hoặc vòng đời đối tượng.
- Allocator có thể gom nhiều yêu cầu nhỏ vào một vùng lớn, giảm overhead quản lý.
- Dự trữ dung lượng giúp ứng dụng xử lý burst tải mà không liên tục xin và trả vùng.

Đổi lại, lượng memory mà hệ điều hành nhìn thấy ở tiến trình có thể vẫn cao sau khi ứng dụng đã giải phóng nhiều đối tượng. Một phần dung lượng đó là **free nhưng đang được allocator giữ để tái sử dụng**.

### 3.2. Free không có nghĩa block lập tức dùng được ở mọi nơi

Một block được free trong thread cache có thể chưa sẵn sàng cho một arena khác hoặc luồng khác. Allocator có thể cần chuyển block về cấu trúc trung tâm, gộp block liền kề hoặc thực hiện bước đồng bộ trước khi cấp lại.

Tương tự, một pool có thể chỉ cấp block cho một loại đối tượng hoặc một size class nhất định. Dung lượng trống trong pool đó không nhất thiết dùng được cho mọi yêu cầu khác.

## 4. Trả nhớ cho hệ điều hành: unmap, decommit và thu hồi trang

Để hệ điều hành có thể sử dụng lại tài nguyên, allocator/runtime có thể cần trả lại hoặc thay đổi trạng thái vùng mà nó đã nhận. Các cơ chế phổ biến gồm:

- **Unmap/release mapping:** bỏ ánh xạ và giải phóng vùng địa chỉ ảo do allocator quản lý theo API nền tảng.
- **Decommit/discard backing:** giữ hoặc giải phóng một phần không gian địa chỉ nhưng bỏ cam kết/backing hoặc nội dung trang theo quy tắc hệ thống.
- **Page reclaim:** hệ điều hành thu hồi trang resident; có thể giữ mapping nhưng lấy lại frame vật lý.
- **Shrink heap/arena:** allocator thu hẹp vùng cuối hoặc trả các extent không còn cần.
- **Return dedicated allocation:** vùng cấp phát lớn được quản lý riêng có thể được trả lại tương đối độc lập với các block nhỏ.

Tên gọi và ngữ nghĩa khác nhau giữa hệ điều hành. Unmap thường bỏ mapping trong không gian địa chỉ; decommit có thể giữ reservation nhưng bỏ backing; page reclaim có thể làm trang không resident mà mapping vẫn tồn tại. Không nên dùng ba từ này như thể chúng luôn là cùng một thao tác.

### 4.1. Trả trang vật lý nhưng giữ địa chỉ ảo

Một allocator có thể giữ lại một vùng địa chỉ ảo để dùng lại sau, nhưng hệ điều hành có thể thu hồi các trang backing hoặc đưa chúng ra khỏi trạng thái resident. Khi ứng dụng chạm vào vùng đó lần nữa, runtime/OS có thể cần cấp hoặc nạp trang trở lại.

Vì vậy, có thể xảy ra tình huống:

- Virtual size gần như không đổi.
- RSS giảm vì một số trang không còn resident.
- Vùng địa chỉ ảo vẫn được giữ để allocator tái sử dụng.

### 4.2. Bỏ mapping hoàn toàn

Nếu allocator trả hẳn một mapping riêng cho hệ điều hành, vùng địa chỉ ảo tương ứng có thể trở nên không còn hợp lệ trong tiến trình. Lần cấp phát sau có thể phải tạo mapping mới.

Một vùng lớn được cấp riêng qua cơ chế mapping thường dễ trả độc lập hơn block nhỏ nằm trong một arena có nhiều block còn sống. Nhưng điều này phụ thuộc allocator và nền tảng.

## 5. Vì sao free block chưa chắc trả được trang cho OS?

Hệ điều hành thường quản lý backing theo trang, còn allocator quản lý block có kích thước nhỏ hơn. Một trang có thể chứa nhiều block:

```text
Một trang 4 KiB (ví dụ minh họa):
+----------+----------+----------+----------+
| Block A  | Block B  | Block C  | Block D  |
| đang dùng| free     | đang dùng| free     |
+----------+----------+----------+----------+

Block B và D đã free, nhưng trang vẫn chứa A và C đang dùng.
Allocator không thể trả toàn bộ trang nếu vẫn cần giữ A và C.
```

Đây là một nguyên nhân phổ biến khiến allocator giữ lại vùng nhớ dù nhiều block đã được giải phóng.

Một trang thường chỉ có thể được trả hoặc discard an toàn khi không còn dữ liệu đang sống cần giữ trong trang đó, hoặc allocator có thể di chuyển dữ liệu sống đi nơi khác. Nếu block trống nằm rải rác trong nhiều trang, việc thu hồi có thể khó hơn so với trường hợp các block sống tập trung.

### 5.1. Mối liên hệ với phân mảnh

External fragmentation có thể khiến free space bị chia nhỏ, còn các block đang dùng giữ lại nhiều trang ở trạng thái chỉ sử dụng một phần. Allocator có thể tái sử dụng các block trống đó, nhưng khó trả toàn bộ trang cho hệ điều hành.

Coalescing giúp gộp block trống liền kề trong cùng vùng. Compaction hoặc relocation có thể gom các block còn sống để tạo trang trống hoàn toàn, nhưng chỉ thực hiện được khi runtime có khả năng cập nhật tham chiếu an toàn.

## 6. Chuỗi trạng thái từ cấp phát đến trả lại hệ điều hành

Một vòng đời khái quát:

```mermaid
stateDiagram-v2
    [*] --> AvailableToAllocator: Vùng đã được allocator quản lý
    AvailableToAllocator --> Allocated: Cấp block cho ứng dụng
    Allocated --> LogicallyDead: Đối tượng hết vòng đời
    LogicallyDead --> FreeInAllocator: Runtime/allocator thu hồi block
    FreeInAllocator --> AvailableToAllocator: Giữ lại để tái sử dụng
    FreeInAllocator --> ReclaimCandidate: Chọn vùng để thu hẹp
    ReclaimCandidate --> AvailableToAllocator: Chỉ discard backing, giữ reservation
    ReclaimCandidate --> ReleasedToOS: Unmap/release vùng
    ReleasedToOS --> [*]
```

Đây là mô hình đơn giản hóa. Trong hệ thống có garbage collector, đối tượng có thể ở trạng thái unreachable trước khi được thu gom. Với allocator theo trang, nhiều block phải cùng được giải phóng trước khi trang trở thành reclaim candidate. Với shared memory, vùng có thể chỉ được hủy khi không còn tiến trình tham gia.

### 6.1. Ba mốc thời gian có thể cách xa nhau

Giả sử một request tạo 10 MB dữ liệu tạm:

1. Request kết thúc, dữ liệu không còn cần: giải phóng logic.
2. Runtime/allocator đánh dấu các block là free: có thể tái sử dụng nội bộ.
3. Allocator giữ arena 10 MB vì dự đoán có request mới.
4. Sau một khoảng thời gian ít tải, allocator gộp và trả một số trang hoặc mapping cho OS.

Nếu bước 4 không xảy ra, điều đó chưa tự chứng minh có rò rỉ. Cần xem allocator có chủ ý giữ cache/arena hay vùng vẫn bị block sống giữ lại.

## 7. Các cách quản lý bộ nhớ và thời điểm thu hồi

| Mô hình | Khi nào dữ liệu được coi là hết vòng đời? | Khi nào block/vùng được tái sử dụng? | Khi nào OS có thể nhận lại tài nguyên? |
| --- | --- | --- | --- |
| Cấp phát/giải phóng tường minh | Khi chủ sở hữu gọi thao tác free/release đúng hợp đồng | Khi allocator nhận block và đưa vào cấu trúc free | Khi allocator trả vùng/page/mapping phù hợp |
| Reference counting | Khi bộ đếm tham chiếu về 0 (nếu không có chu trình giữ lẫn nhau) | Sau khi destructor/cleanup và allocator thu hồi block | Khi vùng chứa đối tượng có thể thu hẹp hoặc trả |
| Tracing garbage collection | Khi đối tượng không reachable và collector xử lý | Sau khi collector thu gom và runtime đưa vùng vào free space | Khi collector/allocator có thể trả trang hoặc heap segment |
| Arena/region allocation | Khi cả region hoặc phạm vi hết vòng đời | Có thể reset và tái sử dụng toàn bộ region | Khi region được release/decommit và không còn mapping cần giữ |
| Object pool | Khi đối tượng trả slot về pool | Slot được cấp cho đối tượng cùng loại/nhóm | Khi pool có thể thu nhỏ hoặc hủy slab/region rỗng |
| Shared memory | Khi giao thức sở hữu và mọi bên tham gia cho phép hủy | Vùng có thể tái sử dụng khi trạng thái chia sẻ được reset | Khi mapping/segment được tháo khỏi mọi bên và đối tượng nền được hủy |

Không có quy tắc chung rằng garbage collector luôn trả RAM cho OS hoặc explicit free luôn làm RSS giảm ngay. Cả hai đều có thể đưa block về allocator trước, rồi allocator quyết định thời điểm thu hẹp.

## 8. Garbage collection: unreachable chưa đồng nghĩa đã trả RAM

Trong runtime có tracing garbage collector, khi đối tượng không còn reachable từ các root, nó trở thành ứng viên để thu gom. Nhưng thời điểm phát hiện và thu gom có thể khác thời điểm đối tượng mất khả năng được sử dụng về mặt logic.

Sau khi collector thu gom:

- Vùng chứa đối tượng có thể trở thành free space trong heap của runtime.
- Runtime có thể dùng lại vùng đó cho đối tượng mới.
- Heap có thể giữ nguyên kích thước để giảm chi phí mở rộng/thu hẹp lặp lại.
- Một số segment hoặc page trống hoàn toàn có thể được trả về hệ điều hành.

Vì thế, sau một đợt GC, số đối tượng sống có thể giảm mạnh nhưng RSS không giảm tương ứng. Điều này có thể là hành vi bình thường nếu heap giữ lại vùng trống để tái sử dụng.

### 8.1. Finalization và cleanup

Một số runtime có cơ chế finalizer hoặc callback khi đối tượng được thu gom. Không nên dựa vào finalizer như một thời điểm giải phóng tài nguyên xác định, vì lịch thu gom không nhất thiết xảy ra ngay. Tài nguyên hệ điều hành như file handle, socket hoặc lock thường cần cơ chế đóng/cleanup tường minh hoặc quản lý scope phù hợp.

### 8.2. Heap growth và heap shrink

Runtime có thể mở rộng heap khi cần thêm vùng cho đối tượng. Sau khi thu gom, runtime có thể:

- Giữ heap đã mở rộng để phục vụ cấp phát sau.
- Trả các segment hoàn toàn trống.
- Decommit một phần trang nhưng giữ reservation.
- Thu hẹp heap theo ngưỡng hoặc chu kỳ.

Chính sách này là đánh đổi giữa mức sử dụng bộ nhớ và chi phí mở rộng/thu hẹp. Thu hẹp quá thường xuyên có thể gây dao động và làm lần cấp phát sau chậm hơn.

## 9. Khi nào allocator có thể trả bộ nhớ cho hệ điều hành?

Một số điều kiện thường giúp việc trả nhớ khả thi:

- Vùng hoặc mapping được quản lý độc lập, không chứa block sống khác.
- Một dãy trang liên tục đã hoàn toàn không còn dữ liệu cần giữ.
- Các block free đã được gộp để tạo extent đủ lớn.
- Thread cache hoặc arena đã chuyển block về cấu trúc quản lý có thể thu hẹp.
- Chính sách allocator cho phép release ở kích thước và thời điểm đó.
- Hệ điều hành hỗ trợ thao tác decommit, discard, unmap hoặc shrink phù hợp.

Một số allocator trả vùng lớn trực tiếp khi free; một số giữ lại để tái sử dụng; một số chỉ trả khi vượt ngưỡng hoặc khi hệ thống chịu memory pressure. Không thể suy ra chính sách chỉ từ tên hàm giải phóng ở phía ứng dụng.

### 9.1. Cấp phát lớn và cấp phát nhỏ

Cấp phát lớn đôi khi được quản lý bằng mapping riêng. Khi vùng đó được giải phóng, allocator có thể unmap trực tiếp mà không ảnh hưởng tới các block nhỏ khác.

Cấp phát nhỏ thường được gom vào arena hoặc slab. Một block nhỏ được free chỉ tạo một slot trống; cả trang hoặc arena có thể vẫn chứa các đối tượng khác.

Đây là lý do cùng một API giải phóng có thể làm RSS giảm rõ rệt với vùng lớn nhưng gần như không thay đổi với nhiều block nhỏ.

## 10. Đo lường: phân biệt bộ nhớ sống, bộ nhớ free và bộ nhớ resident

Để hiểu trạng thái bộ nhớ, cần đo ở đúng lớp:

| Chỉ số | Cho biết điều gì? | Không thể kết luận trực tiếp |
| --- | --- | --- |
| Live bytes / live objects | Dữ liệu/đối tượng còn sống theo runtime hoặc ứng dụng | Lượng RAM vật lý đang chiếm |
| Requested bytes | Tổng kích thước ứng dụng yêu cầu | Block/metadata thực allocator đã giữ |
| Allocated/committed bytes của allocator | Dung lượng allocator đang quản lý hoặc cấp phát theo định nghĩa công cụ | Toàn bộ dung lượng đã resident |
| Allocator free bytes | Block trống có thể tái sử dụng nội bộ | Đã trả lại cho hệ điều hành |
| Heap/arena reserved | Vùng địa chỉ hoặc vùng quản lý allocator đã giữ | Tất cả trang đều có RAM vật lý |
| RSS | Trang resident được tính cho tiến trình | Bộ nhớ riêng thuần túy; có thể gồm trang chia sẻ |
| PSS | Phần resident được phân bổ theo tỷ lệ trang chia sẻ, nếu có | Tổng dung lượng allocator có thể tái sử dụng |
| Swap usage | Nội dung trang đang được giữ trong vùng hoán đổi theo công cụ | Block free trong allocator |
| Virtual size | Vùng địa chỉ ảo được dùng/đặt trước theo công cụ | Lượng RAM thực tế |

### 10.1. Ví dụ sau khi giải phóng một nhóm đối tượng

Giả sử trước khi giải phóng, một tiến trình có:

- 500 MB live object data.
- 650 MB block/segment allocator đang giữ.
- 600 MB RSS.

Sau khi một batch kết thúc:

- Live object data giảm còn 200 MB.
- Allocator đánh dấu 300 MB block là free để tái sử dụng.
- Allocator vẫn giữ 650 MB segment vì các trang còn chứa object sống và vì muốn phục vụ batch tiếp theo.
- RSS có thể vẫn xấp xỉ 600 MB.

Đây không nhất thiết là rò rỉ. Phần chênh lệch có thể là free space trong allocator, metadata, cache và trang resident còn được giữ. Nếu sau đó allocator thu hẹp vùng, RSS hoặc virtual size có thể giảm tùy thao tác và công cụ đo.

## 11. Vì sao RSS không giảm ngay sau free hoặc GC?

Một số nguyên nhân thường gặp:

1. **Allocator giữ block để tái sử dụng:** block đã free nhưng vẫn nằm trong arena hoặc free list.
2. **Trang còn chứa object sống:** một vài block đang dùng ngăn cả trang được trả về.
3. **Thread cache chưa flush:** block free vẫn nằm trong cache cục bộ, chưa được chuyển về cấu trúc trung tâm.
4. **Deferred coalescing:** allocator trì hoãn gộp block để giảm chi phí đường giải phóng.
5. **Heap policy:** runtime chỉ thu hẹp heap khi vượt ngưỡng hoặc trong chu kỳ bảo trì.
6. **Mapping còn được giữ:** vùng địa chỉ ảo được giữ lại dù backing đã được decommit hoặc trang không resident.
7. **Trang dùng chung:** trang còn được tiến trình khác ánh xạ hoặc được tính vào RSS theo cách của công cụ.
8. **Cache có chủ đích:** ứng dụng hoặc runtime giữ dữ liệu để giảm thời gian xử lý lần sau.

Ngược lại, RSS giảm không nhất thiết chứng minh ứng dụng đã giảm số đối tượng sống theo cùng tỷ lệ. Trang có thể bị thu hồi hoặc swap-out dù dữ liệu vẫn thuộc trạng thái logic cần bảo toàn.

## 12. Memory leak, cache retention và allocator retention

Ba tình huống dễ bị nhầm:

| Hiện tượng | Bản chất | Dấu hiệu cần tìm |
| --- | --- | --- |
| **Memory leak** | Dữ liệu không còn cần nhưng vẫn bị giữ do mất tham chiếu/không thu hồi hoặc logic sở hữu sai | Live objects hoặc allocated bytes tăng theo thời gian và không có đường giải phóng phù hợp |
| **Cache retention** | Dữ liệu được giữ có chủ đích để tăng tốc hoặc tránh tính toán lại | Có giới hạn/eviction policy; giảm khi cache bị trim hoặc tải thay đổi |
| **Allocator retention** | Block đã free nhưng allocator giữ vùng để tái sử dụng | Live bytes giảm, allocator free bytes tăng, RSS có thể chưa giảm |

Một hệ thống có thể đồng thời có cả ba. Ví dụ, ứng dụng có cache không giới hạn (cache retention gây tăng bộ nhớ), một đường xử lý quên giải phóng buffer (memory leak), và allocator giữ arena đã rảnh (allocator retention).

Để phân biệt, cần kết hợp heap profile/object graph, số liệu allocator, RSS/PSS và xu hướng theo thời gian. Chỉ nhìn RSS cao không đủ để kết luận có memory leak.

## 13. Ví dụ xuyên suốt: dịch vụ xử lý đơn hàng theo batch

Giả sử dịch vụ nhận một batch gồm 50.000 đơn. Mỗi đơn tạo các đối tượng tạm để phân tích, kiểm tra và tính tổng tiền. Sau khi batch hoàn tất, các đối tượng tạm không còn cần thiết.

### 13.1. Điều xảy ra ở ba lớp

1. **Logic:** batch hoàn tất; các đối tượng tạm không còn được tham chiếu bởi công việc đang hoạt động.
2. **Runtime/allocator:** GC hoặc thao tác giải phóng thu hồi block; block quay lại pool/arena và được đánh dấu free.
3. **Hệ điều hành:** allocator xem xét các trang/segment đã trống; nếu có thể, nó decommit hoặc unmap một phần vùng để OS thu hồi tài nguyên.

Nếu các đối tượng của batch nằm xen kẽ với cache hoặc object sống dài hạn trong cùng trang, allocator có thể không trả được trang đó. Nếu dịch vụ dùng request arena riêng và hủy cả arena khi batch kết thúc, việc thu hồi theo nhóm có thể dễ dàng hơn.

### 13.2. Minh họa số liệu

| Thời điểm | Live objects | Allocator free space | RSS |
| --- | ---: | ---: | ---: |
| Trước batch | 200 MB | 50 MB | 350 MB |
| Trong batch | 500 MB | 20 MB | 650 MB |
| Sau giải phóng logic và thu hồi block | 200 MB | 320 MB | 650 MB |
| Sau allocator trim/release | 200 MB | 80 MB | 410 MB |

Số liệu giả định nhằm minh họa. Ở hàng “sau giải phóng logic”, live objects giảm nhưng RSS chưa đổi vì allocator giữ các trang để tái sử dụng. Sau trim/release, một phần vùng có thể được trả lại và RSS giảm.

### 13.3. Khi nào nên lo lắng?

- Live objects tăng liên tục dù tải đã trở về mức bình thường: điều tra memory leak hoặc cache không giới hạn.
- Live objects giảm, allocator free bytes tăng và RSS ổn định: có thể là retention để tái sử dụng; kiểm tra giới hạn và chính sách trim.
- Live objects ổn định nhưng RSS tăng theo thời gian: xem fragmentation, arena/thread cache, mapping và cache.
- RSS giảm nhưng swap/page fault tăng: có thể hệ thống đang thu hồi hoặc hoán đổi trang, không nhất thiết workload đã giảm dữ liệu sống.

## 14. Cách giảm lượng bộ nhớ bị giữ không cần thiết

Một số biện pháp có thể cân nhắc:

- Đặt giới hạn và chính sách eviction cho cache.
- Dùng arena/region cho dữ liệu có vòng đời ngắn và kết thúc cùng nhau.
- Gom các đối tượng có vòng đời tương tự để giảm việc một object sống lâu giữ cả trang.
- Giảm số lượng bản sao buffer và kích thước hàng đợi.
- Flush thread cache hoặc trim allocator khi có thời điểm phù hợp, nếu runtime hỗ trợ.
- Trả mapping lớn riêng biệt ngay khi không còn cần nếu chi phí tạo lại chấp nhận được.
- Dùng pool có khả năng thu nhỏ hoặc hủy slab rỗng.
- Đặt giới hạn heap/allocator và kiểm thử hành vi khi gần ngưỡng.
- Theo dõi live bytes, allocator free bytes và RSS cùng lúc.

Không nên gọi trim sau mỗi lần free. Thu hẹp và mở rộng vùng liên tục có thể làm tăng system call, page fault, phân mảnh và độ trễ cấp phát. Mục tiêu là cân bằng giữa bộ nhớ giữ lại và chi phí cấp phát lại.

## 15. Chẩn đoán sự cố theo đúng lớp

| Triệu chứng | Lớp cần xem | Hướng kiểm tra |
| --- | --- | --- |
| Đối tượng đã hết vòng đời nhưng live bytes không giảm | Logic/runtime/GC | Tham chiếu còn giữ, root, chu trình, finalizer hoặc chu kỳ GC |
| Live bytes giảm nhưng allocator usage không giảm | Allocator | Free list, arena, pool, size class, thread cache |
| Allocator free bytes tăng nhưng RSS không giảm | Allocator và OS | Trang còn object sống, arena retention, deferred coalescing, page release policy |
| RSS giảm nhưng virtual size giữ nguyên | Mapping/OS | Decommit hoặc reclaim backing trong khi reservation còn tồn tại |
| Free nhiều block nhưng cấp phát lớn vẫn thất bại | Allocator/fragmentation | Largest free block, coalescing, arena boundary, compaction |
| RSS tăng theo số worker | Thread cache/arena | Mỗi worker có cache hoặc arena riêng? Có giới hạn và cơ chế thu hồi? |
| Bộ nhớ tăng rồi giảm theo chu kỳ | Cache/GC/allocator | Tương quan với batch, GC, trim và workload |
| Ứng dụng bị OOM dù đã free nhiều block | Allocator/OS/quota | Block có được trả về OS? Commit, RSS, limit và fragmentation ra sao? |

### Quy trình chẩn đoán

1. Xác định đối tượng nào đã hết vòng đời theo logic ứng dụng.
2. Đo live objects/live bytes hoặc heap profile để xem runtime đã thu hồi chưa.
3. Đo allocator allocated/free/reserved bytes để xác định block đã quay về allocator chưa.
4. Kiểm tra free list, arena, pool, thread cache và khả năng gộp block.
5. Đo RSS/PSS, virtual size, page residency và mapping để xem OS đã thu hồi phần nào.
6. Kiểm tra giới hạn tiến trình/container, commit và swap nếu có.
7. So sánh trước/sau một chu kỳ tải hoặc trim để phân biệt retention có chủ đích với tăng trưởng không kiểm soát.

Đo ở nhiều lớp giúp xác định chính xác điểm dừng của vòng đời: đối tượng chưa chết, block chưa free, allocator giữ vùng hay hệ điều hành chưa thu hồi trang.

## 16. Những nhầm lẫn thường gặp

**“Free một đối tượng là RSS phải giảm ngay.”** Không đúng. Block có thể chỉ quay về allocator; trang vẫn chứa dữ liệu sống khác hoặc được giữ để tái sử dụng.

**“GC chạy xong là heap trả hết cho OS.”** Không đúng. Collector có thể tạo free space nội bộ và giữ heap để phục vụ cấp phát sau.

**“Allocator giữ bộ nhớ nghĩa là memory leak.”** Không nhất thiết. Đây có thể là cache/arena retention có chủ đích. Cần xem live bytes, giới hạn và xu hướng.

**“Block free có thể được dùng cho mọi yêu cầu.”** Không luôn đúng. Block có thể thuộc size class, pool, arena hoặc thread cache có phạm vi riêng.

**“RSS giảm nghĩa là đối tượng đã được giải phóng logic.”** Không đúng. OS có thể thu hồi hoặc swap-out trang trong khi trạng thái logic vẫn cần được bảo toàn.

**“Unmap, decommit và page reclaim là cùng một thao tác.”** Không đúng. Chúng có thể lần lượt bỏ mapping, bỏ backing nhưng giữ reservation, hoặc thu hồi trang resident trong khi mapping vẫn tồn tại.

**“Trim allocator càng thường xuyên càng tốt.”** Không đúng. Trim có chi phí và có thể khiến lần cấp phát sau chậm hơn; cần cân bằng với giới hạn bộ nhớ.

## 17. Tự kiểm tra

**Câu 1.** Một đối tượng không còn được ứng dụng sử dụng nhưng chưa được GC thu gom. Nó đã được trả về allocator chưa?

**Trả lời:** Chưa chắc. Nó có thể chỉ mới unreachable; collector cần chạy và xử lý đối tượng trước khi vùng chứa nó trở thành free space.

**Câu 2.** Ứng dụng gọi free và allocator đưa block vào free list. RSS có bắt buộc giảm không?

**Trả lời:** Không. Allocator có thể giữ trang/arena để tái sử dụng; hệ điều hành chưa cần thu hồi tài nguyên.

**Câu 3.** Một trang 4 KiB chứa hai block đang dùng và hai block đã free. Có thể trả cả trang cho OS không?

**Trả lời:** Thông thường không, nếu hai block đang dùng vẫn cần dữ liệu trong trang. Cần di chuyển dữ liệu sống hoặc chờ chúng kết thúc trước khi trả toàn trang.

**Câu 4.** Virtual size không đổi nhưng RSS giảm sau một thao tác decommit. Có thể giải thích thế nào?

**Trả lời:** Vùng địa chỉ ảo có thể vẫn được giữ reservation, trong khi backing/resident pages đã được bỏ hoặc thu hồi.

**Câu 5.** Live bytes giảm mạnh, allocator free bytes tăng, RSS giữ nguyên. Có thể là leak không?

**Trả lời:** Chưa đủ căn cứ. Đây có thể là allocator retention để tái sử dụng. Cần theo dõi xu hướng, chính sách trim và khả năng trả trang.

**Câu 6.** Vì sao một mapping lớn được cấp riêng có thể trả về OS dễ hơn một block nhỏ trong arena?

**Trả lời:** Mapping riêng có thể được unmap độc lập; block nhỏ thường nằm chung trang/arena với các block khác nên không thể trả cả vùng khi vẫn còn dữ liệu sống.

**Ghi nhớ:** **Giải phóng logic** kết thúc nhu cầu sử dụng đối tượng; **tái sử dụng nội bộ** đưa block về free list, cache hoặc pool của allocator; **trả nhớ cho hệ điều hành** mới cho phép hệ thống thu hồi mapping, backing hoặc trang tương ứng. Ba mốc này không nhất thiết đồng thời. Muốn phân tích bộ nhớ chính xác, hãy quan sát live data, allocator free/reserved space, RSS/PSS và trạng thái mapping ở từng lớp của runtime phần mềm nói chung.
