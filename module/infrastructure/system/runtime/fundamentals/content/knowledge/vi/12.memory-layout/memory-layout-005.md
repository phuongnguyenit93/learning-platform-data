# Đặt trước địa chỉ, cam kết tài nguyên và sử dụng bộ nhớ thực tế

Một chương trình có thể yêu cầu một vùng nhớ rất lớn nhưng chưa ghi dữ liệu vào mọi phần của vùng đó. Hệ điều hành có thể cho phép tiến trình **đặt trước một dải địa chỉ ảo**, sau đó mới **cam kết khả năng sử dụng bộ nhớ** cho một phần hoặc toàn bộ dải. Ngay cả khi bộ nhớ đã được cam kết, các trang vật lý vẫn có thể chưa nằm trong RAM cho đến khi chương trình thực sự truy cập. Vì vậy, các con số như “đã cấp phát”, “đã commit”, “virtual size” và “RAM đang dùng” mô tả những khía cạnh khác nhau.

Bài thuộc chương **Bố trí bộ nhớ** của module **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**. Trong module, runtime là các cơ chế hỗ trợ chương trình và phần mềm nói chung trong quá trình thực thi, không thuộc riêng một ngôn ngữ. Bài giải thích quan hệ giữa **không gian địa chỉ ảo**, **đặt trước địa chỉ**, **cam kết tài nguyên bộ nhớ** và **trang thực sự hiện diện trong RAM**. Các hệ điều hành có cách gọi và hợp đồng khác nhau; những ví dụ Windows/Linux dưới đây là hành vi theo nền tảng, không phải quy tắc áp dụng cho mọi hệ thống.

Sau bài học, bạn có thể:

- Phân biệt địa chỉ ảo, trang nhớ, bộ nhớ được đặt trước, bộ nhớ được cam kết và bộ nhớ đang resident.
- Giải thích vì sao một vùng địa chỉ lớn không đồng nghĩa RAM vật lý đã bị chiếm tương ứng.
- Mô tả demand paging, page fault, commit accounting, swap/page file và copy-on-write.
- Phân biệt cách biểu diễn reserve/commit trên một số hệ điều hành.
- Hiểu vì sao cấp phát thành công chưa bảo đảm mọi lần chạm bộ nhớ sau đó đều thành công.
- Đọc các chỉ số bộ nhớ và chẩn đoán lỗi do address space, commit limit hoặc áp lực RAM.

## 1. Bốn khái niệm cần tách riêng

Khi nói chương trình “xin 1 GB bộ nhớ”, câu nói đó có thể đang đề cập tới nhiều việc khác nhau:

1. **Đặt trước không gian địa chỉ:** giữ một dải địa chỉ ảo để tiến trình có thể sử dụng về sau.
2. **Cam kết bộ nhớ (commit):** yêu cầu hệ thống ghi nhận khả năng cung cấp backing/resource cho vùng nhớ theo hợp đồng của hệ điều hành.
3. **Ánh xạ trang:** thiết lập quan hệ giữa địa chỉ ảo với trang vật lý, tệp hoặc một nguồn dữ liệu khác.
4. **Làm cho trang resident:** trang dữ liệu thực sự đang có mặt trong RAM vật lý tại thời điểm quan sát.

Các bước này có liên quan nhưng **không nhất thiết diễn ra cùng lúc**. Một số hệ điều hành gộp nhiều bước vào một API; một số hệ thống cho phép đặt trước rồi cam kết từng phần. Một vùng đã được cam kết có thể chưa resident, và một vùng ánh xạ tệp có thể chưa cần đọc dữ liệu vào RAM.

| Khái niệm | Câu hỏi nó trả lời | Có đồng nghĩa RAM vật lý đã bị dùng? |
|---|---|---|
| **Virtual address reservation** | Tiến trình giữ dải địa chỉ ảo nào? | Không |
| **Commit / committed memory** | Hệ thống đã ghi nhận cam kết tài nguyên/backing cho vùng nào? | Không nhất thiết |
| **Mapping** | Địa chỉ ảo được liên hệ với trang vật lý hoặc nguồn dữ liệu nào? | Không nhất thiết; mapping có thể chưa resident |
| **Resident memory** | Những trang nào đang hiện diện trong RAM? | Có, tại thời điểm đo |
| **Working set** | Tập trang resident được ghi nhận sử dụng theo định nghĩa hệ điều hành là gì? | Có, nhưng cách tính phụ thuộc nền tảng |

### 1.1. Ví dụ trực quan

Giả sử một tiến trình cần một vùng địa chỉ ảo 1 GiB:

```text
Tiến trình xin giữ dải địa chỉ ảo 1 GiB
                │
                ▼
       Đặt trước vùng địa chỉ
                │
                ▼
  Cam kết tài nguyên cho một phần vùng
                │
                ▼
  Chương trình mới chạm vào một số trang
                │
                ▼
 Hệ điều hành xử lý page fault và đưa trang cần dùng vào RAM
```

Nếu chương trình chỉ truy cập 32 MiB trong vùng đã đặt trước, lượng RAM resident có thể nhỏ hơn nhiều so với 1 GiB. Con số thật còn phụ thuộc kích thước trang, metadata, dữ liệu dùng chung, cách cấp phát và hoạt động của hệ điều hành.

### 1.2. Một vùng địa chỉ không phải một dải RAM liên tục

Địa chỉ ảo liên tục trong tiến trình có thể được ánh xạ tới các trang vật lý nằm ở nhiều vị trí khác nhau. Hệ điều hành và phần cứng bộ nhớ ảo thực hiện việc ánh xạ qua bảng trang hoặc cơ chế tương đương.

Vì vậy:

- Một vùng địa chỉ ảo liên tục không yêu cầu các trang RAM vật lý phải liên tục.
- Hai tiến trình có thể nhìn thấy những địa chỉ ảo giống nhau nhưng ánh xạ tới các trang vật lý khác nhau.
- Hai tiến trình cũng có thể cùng ánh xạ một trang vật lý khi cơ chế chia sẻ cho phép.
- Địa chỉ ảo đã được đặt trước không tự có dữ liệu hoặc RAM tương ứng.

## 2. Không gian địa chỉ ảo và việc đặt trước địa chỉ

**Không gian địa chỉ ảo** (*virtual address space*) là tập hợp địa chỉ mà một tiến trình có thể tham chiếu theo kiến trúc và hệ điều hành. Trong mô hình thông dụng, mỗi tiến trình có một không gian địa chỉ được bảo vệ riêng, dù có thể chia sẻ một số mapping với tiến trình khác.

### 2.1. Đặt trước địa chỉ có tác dụng gì?

Đặt trước một vùng địa chỉ có nghĩa hệ thống giữ dải địa chỉ đó cho tiến trình theo cơ chế của nền tảng. Việc này có thể hữu ích khi:

- Cần một vùng địa chỉ lớn, liên tục về mặt ảo để quản lý cấu trúc dữ liệu.
- Muốn chia không gian thành các vùng dành cho heap, arena hoặc bộ nhớ chuyên dụng.
- Cần bảo đảm một dải địa chỉ chưa bị dùng cho mục đích khác trước khi cam kết từng phần.
- Muốn bố trí vùng guard hoặc vùng dự phòng để mở rộng sau.
- Runtime cần quản lý một không gian địa chỉ có cấu trúc mà không lập tức tiêu thụ backing cho toàn bộ vùng.

**Reservation không đồng nghĩa cấp RAM.** Nó chủ yếu giải quyết bài toán không gian địa chỉ: dải nào được giữ, dải nào còn trống, và vùng nào có thể được dùng cho mục đích khác.

### 2.2. Dải địa chỉ liên tục và phân mảnh không gian ảo

Một tiến trình có thể có tổng cộng nhiều vùng địa chỉ trống nhưng không có một dải liên tục đủ lớn cho một yêu cầu mới. Khi đó, thao tác đặt trước một vùng lớn có thể thất bại dù tổng dung lượng địa chỉ trống nhìn chung vẫn cao.

Ví dụ khái niệm:

```text
Không gian địa chỉ ảo:
| vùng A | trống | vùng B | trống nhỏ | vùng C | trống |

Tổng các vùng trống có thể đủ 200 MiB,
nhưng không có một khoảng liên tục 128 MiB.
```

Đây là **phân mảnh không gian địa chỉ ảo**. Nó khác phân mảnh heap do bộ cấp phát quản lý, và cũng khác phân mảnh RAM vật lý. Hệ thống có thể có đủ RAM nhưng vẫn không tìm được dải địa chỉ ảo đáp ứng một yêu cầu cụ thể.

### 2.3. Địa chỉ ảo 32-bit và 64-bit

Độ rộng địa chỉ ảnh hưởng đến kích thước không gian địa chỉ mà tiến trình có thể biểu diễn. Tiến trình 32-bit có không gian địa chỉ hữu hạn và thường nhỏ hơn đáng kể so với tiến trình 64-bit. Không phải toàn bộ dải biểu diễn đều dành cho ứng dụng: hệ điều hành, cấu hình, vùng kernel, mapping và các giới hạn nền tảng có thể làm giảm phần có thể dùng.

Tiến trình 64-bit thường có không gian địa chỉ rộng hơn nhiều, giúp đặt trước vùng lớn và giảm một số vấn đề phân mảnh địa chỉ. Nhưng **không gian địa chỉ rộng không tạo thêm RAM vật lý**, cũng không loại bỏ giới hạn commit, quota hoặc giới hạn bộ nhớ của container/VM.

### 2.4. Guard region và vùng dự phòng

Runtime hoặc hệ điều hành có thể dành một vùng địa chỉ làm **guard region** hoặc guard page. Việc truy cập vùng đó có thể tạo lỗi bảo vệ, giúp phát hiện tràn stack hoặc truy cập ngoài phạm vi.

Guard page không nhất thiết có backing vật lý như một trang dữ liệu bình thường. Nó có thể được thiết lập với quyền không truy cập hoặc cơ chế bảo vệ đặc biệt. Vai trò chính là tạo ranh giới phát hiện lỗi, không phải lưu dữ liệu ứng dụng.

## 3. Cam kết bộ nhớ (commit) là gì?

Trong một số hệ điều hành, **commit** là khái niệm quản lý cam kết tài nguyên bộ nhớ. Khi hệ thống chấp nhận commit cho một vùng, nó ghi nhận nghĩa vụ có thể cung cấp backing phù hợp cho những trang đó theo chính sách nền tảng. Nguồn backing có thể liên quan tới RAM và vùng lưu trữ hỗ trợ paging, nhưng chi tiết khác nhau theo hệ điều hành.

Commit giúp hệ thống theo dõi tổng lượng bộ nhớ mà nó đã hứa có thể phục vụ, thay vì chỉ nhìn lượng RAM đang resident ở thời điểm hiện tại.

### 3.1. Commit không phải là trang đã nằm trong RAM

Một trang đã commit có thể chưa được chương trình chạm tới. Khi trang chưa cần dữ liệu, hệ thống có thể chưa phải cấp một khung trang vật lý trong RAM cho nó. Khi chương trình lần đầu đọc/ghi, cơ chế demand paging hoặc cơ chế tương đương mới đưa trang vào trạng thái cần thiết.

Do đó có thể cùng lúc có:

- **Committed bytes** cao.
- **Resident/working-set bytes** thấp hơn đáng kể.
- Một số trang chưa từng được truy cập.

### 3.2. Commit limit và commit charge

Trên những hệ điều hành có khái niệm commit accounting rõ ràng, hai chỉ số thường được nhắc tới là:

- **Commit charge:** lượng cam kết hệ thống đã cấp cho các vùng nhớ thuộc phạm vi được tính.
- **Commit limit:** giới hạn tổng cam kết hệ thống có thể chấp nhận theo cấu hình và tài nguyên hỗ trợ.

Khi commit charge tiến gần commit limit, yêu cầu commit mới có thể thất bại hoặc hệ thống phải áp dụng chính sách xử lý áp lực bộ nhớ. Điều này có thể xảy ra ngay cả khi một số tiến trình hiện chưa có toàn bộ trang resident trong RAM.

Không nên coi commit limit là “dung lượng RAM còn trống”. Nó là chỉ số về cam kết/backing theo hợp đồng của hệ điều hành. Tên gọi, cách tính và khả năng quan sát thay đổi giữa các nền tảng.

### 3.3. Vì sao hệ thống cần commit accounting?

Nếu hệ điều hành chấp nhận vô hạn mọi yêu cầu cấp phát mà không tính đến khả năng cung cấp backing, nhiều tiến trình có thể cùng tin rằng chúng sẽ dùng được lượng bộ nhớ lớn hơn khả năng hệ thống hỗ trợ. Khi tất cả cùng chạm vào các trang đó, hệ thống có thể rơi vào áp lực nghiêm trọng.

Commit accounting là một cách kiểm soát **lượng tài nguyên đã hứa**. Nó không bảo đảm mọi thao tác bộ nhớ trong tương lai sẽ thành công trong mọi hoàn cảnh, bởi còn có quota, giới hạn container, lỗi thiết bị, mapping, quyền và những điều kiện khác.

## 4. Phân biệt reservation, commit và residency bằng một sơ đồ

```mermaid
flowchart TD
    A["Ứng dụng / runtime yêu cầu vùng nhớ"] --> B["Đặt trước dải địa chỉ ảo"]
    B --> C{"Có cần cam kết backing ngay?"}
    C -- "Có" --> D["Commit / ghi nhận cam kết"]
    C -- "Chưa" --> E["Giữ vùng địa chỉ, chưa commit"]
    E --> F["Commit một phần khi cần"]
    D --> G["Trang có thể vẫn chưa resident"]
    F --> G
    G --> H{"Chương trình truy cập trang?"}
    H -- "Chưa" --> G
    H -- "Có" --> I["Page fault / xử lý demand paging"]
    I --> J["Ánh xạ hoặc cấp trang vật lý phù hợp"]
    J --> K["Trang resident trong RAM"]
```

Sơ đồ là mô hình giải thích. Trên một hệ điều hành, API có thể gộp reserve và commit; trên hệ khác, khái niệm commit có thể được quản lý theo cách khác hoặc không được trình bày trực tiếp cho ứng dụng.

| Giai đoạn | Điều hệ thống đã làm | Điều chưa thể kết luận |
|---|---|---|
| Đặt trước | Giữ dải địa chỉ ảo theo yêu cầu | Chưa thể kết luận có backing hoặc RAM |
| Commit | Ghi nhận cam kết tài nguyên theo chính sách OS | Chưa thể kết luận tất cả trang đã nằm trong RAM |
| Mapping | Thiết lập liên hệ địa chỉ ảo với nguồn trang | Trang có thể chưa được đọc vào RAM |
| First touch | Chương trình lần đầu truy cập một trang | Cần hệ thống xử lý page fault hoặc cơ chế tương ứng |
| Resident | Trang hiện diện trong RAM tại thời điểm đo | Không bảo đảm trang sẽ ở RAM mãi mãi |

## 5. Demand paging và page fault

**Demand paging** là cơ chế nạp hoặc tạo trang khi chương trình cần truy cập, thay vì bắt buộc đưa toàn bộ vùng nhớ vào RAM ngay khi tạo mapping.

Khi chương trình truy cập một địa chỉ ảo, phần cứng kiểm tra ánh xạ và quyền. Nếu trang chưa có mapping hợp lệ trong trạng thái hiện tại, có thể phát sinh **page fault** để hệ điều hành xử lý.

### 5.1. Page fault không luôn là lỗi chương trình

Page fault là một ngoại lệ phần cứng được dùng để thông báo rằng thao tác truy cập cần được hệ điều hành xem xét. Có nhiều nguyên nhân:

- Trang hợp lệ nhưng chưa được nạp vào RAM.
- Trang ánh xạ tới tệp và cần đọc dữ liệu từ storage.
- Trang anonymous cần được cấp khung trang và có thể khởi tạo bằng giá trị mặc định.
- Copy-on-write cần tạo bản sao riêng trước khi ghi.
- Truy cập vi phạm quyền hoặc địa chỉ không hợp lệ.

Những trường hợp đầu có thể được xử lý bình thường; trường hợp cuối có thể dẫn đến lỗi truy cập bộ nhớ hoặc chấm dứt tiến trình.

### 5.2. Soft fault và hard fault

Trong một số hệ thống, người ta phân biệt:

- **Soft/minor fault:** cần cập nhật ánh xạ hoặc xử lý trang mà không phải đọc dữ liệu từ thiết bị lưu trữ chậm; ví dụ trang đã có trong cache hoặc copy-on-write tạo mapping mới.
- **Hard/major fault:** cần thực hiện I/O để lấy nội dung trang từ storage, swap/page file hoặc nguồn dữ liệu khác.

Tên gọi và cách đếm khác nhau theo công cụ/hệ điều hành. Một page fault không tự đồng nghĩa đọc đĩa; cần xem loại fault và số liệu I/O liên quan.

### 5.3. Vòng đời của một trang anonymous

Ví dụ khái niệm cho một vùng nhớ riêng:

```text
Đặt trước / tạo mapping
        │
        ▼
Trang chưa resident
        │
        │ chương trình lần đầu ghi vào trang
        ▼
Page fault
        │
        ▼
Hệ điều hành cấp/ánh xạ trang vật lý
        │
        ▼
Trang resident và chứa dữ liệu
        │
        ├── Có thể được giữ trong RAM
        └── Có thể bị thu hồi/đẩy ra theo chính sách bộ nhớ
```

Đối với vùng anonymous mới, hệ thống có thể bảo đảm trang mới đọc ra có giá trị mặc định theo hợp đồng API, thường là các byte 0. Cách cấp phát và zero-fill có thể được tối ưu bằng trang zero dùng chung, copy-on-write hoặc cơ chế tương tự.

## 6. Khi nào bộ nhớ thực sự được dùng trong RAM?

Một trang thường trở thành resident khi có hoạt động cần nội dung của nó và hệ điều hành thiết lập ánh xạ vật lý phù hợp. Đây có thể là lần đọc/ghi đầu tiên, lỗi trang, nạp dữ liệu từ tệp hoặc thao tác chủ động làm nóng trang.

### 6.1. First touch

**First touch** là lần đầu tiến trình thực sự truy cập một trang. Với demand paging, việc này có thể gây chi phí:

- Phát sinh page fault.
- Cấp khung trang vật lý hoặc tìm trang đã có.
- Khởi tạo/zero-fill trang nếu cần.
- Đọc dữ liệu từ tệp hoặc swap nếu cần.
- Cập nhật bảng trang và trạng thái quyền truy cập.

Vì vậy, thao tác reserve/commit có thể nhanh, nhưng vòng lặp ghi vào toàn bộ vùng nhớ lớn có thể mất nhiều thời gian hơn vì phải làm resident hàng loạt trang.

### 6.2. Đọc và ghi có thể khác nhau

Đọc một trang mới và ghi vào trang mới có thể đi qua các đường xử lý khác nhau:

- Một trang chỉ đọc có thể được ánh xạ tới trang zero dùng chung hoặc trang file cache.
- Khi ghi, hệ thống có thể cần cấp trang riêng do copy-on-write.
- Trang đã dirty có thể cần được ghi lại xuống backing store khi bị thu hồi, tùy loại mapping.

Do đó, một phép đo chỉ đọc vùng nhớ không nhất thiết phản ánh chi phí cấp phát và ghi dữ liệu như workload thật.

### 6.3. RAM có thể được tái sử dụng

Resident không phải trạng thái vĩnh viễn. Khi có áp lực bộ nhớ, hệ điều hành có thể:

- Thu hồi trang file-backed có thể đọc lại từ tệp.
- Đẩy trang anonymous ít dùng ra swap/page file nếu được hỗ trợ.
- Loại bỏ cache có thể tạo lại.
- Giảm working set của tiến trình.
- Áp dụng chính sách giới hạn hoặc kết thúc tiến trình trong trường hợp nghiêm trọng.

Một trang có thể từng resident rồi không còn resident; khi truy cập lại, hệ thống có thể phải nạp hoặc tạo lại.

## 7. Cam kết bộ nhớ trên Windows: reserve và commit

Windows cung cấp mô hình API tách khá rõ **reserve** và **commit** trong các thao tác quản lý bộ nhớ ảo.

### 7.1. MEM_RESERVE

Với cơ chế như VirtualAlloc, cờ MEM_RESERVE có thể dùng để đặt trước một vùng địa chỉ ảo trong không gian địa chỉ của tiến trình. Vùng này được giữ lại để có thể commit về sau, nhưng bản thân thao tác reserve không cam kết backing cho toàn bộ vùng.

Hệ quả:

- Vùng địa chỉ không được cấp cho một mapping khác trong tiến trình theo quy tắc hệ thống.
- Chưa thể coi toàn bộ vùng là bộ nhớ committed.
- Chưa thể kết luận toàn bộ vùng chiếm lượng RAM vật lý tương ứng.

### 7.2. MEM_COMMIT

MEM_COMMIT yêu cầu hệ thống cam kết tài nguyên cho các trang trong vùng. Windows quản lý **system commit charge** và **commit limit**; commit có thể thất bại nếu không đủ khả năng cam kết theo giới hạn hệ thống.

Trang đã commit không nhất thiết đã nằm trong RAM ngay. Việc truy cập trang có thể khiến hệ điều hành cấp hoặc ánh xạ trang vật lý khi cần.

### 7.3. Minh họa bằng mã giả

```text
// Mã giả theo ý tưởng VirtualAlloc trên Windows
base = reserve_virtual_region(size = 1 GiB)

if base is invalid:
    handle_address_reservation_failure()

commit_range(base + 0 MiB, size = 64 MiB)

if commit_failed:
    handle_commit_failure()

// Chỉ khi truy cập các trang, chúng mới cần được xử lý/resident.
write_to_pages(base, first_64_MiB)
```

Đây là mã giả mô tả hai giai đoạn, không phải đoạn mã đầy đủ có thể biên dịch. Trong API thật, cần dùng đúng cờ, căn chỉnh địa chỉ/kích thước theo trang, kiểm tra lỗi và giải phóng vùng nhớ bằng API phù hợp.

### 7.4. Decommit và release

Windows còn phân biệt việc **decommit** các trang đã commit với **release** vùng địa chỉ đã reserve:

- **Decommit:** bỏ cam kết của các trang theo API, nhưng có thể giữ vùng địa chỉ đã reserve để commit lại sau.
- **Release:** trả vùng địa chỉ đã reserve về hệ thống theo quy tắc API.

Hai thao tác không tương đương. Nếu chỉ decommit, dải địa chỉ có thể vẫn thuộc vùng đã đặt trước; nếu release, vùng địa chỉ không còn được giữ theo reservation cũ.

Tên gọi này là chi tiết Windows. Các hệ điều hành khác có API và khái niệm tương ứng khác.

## 8. Linux và overcommit: cấp phát không đồng nghĩa đã bảo đảm backing

Linux sử dụng không gian địa chỉ ảo, mapping, demand paging và cơ chế quản lý bộ nhớ riêng. Tuy nhiên, mô hình API phổ biến không trình bày reserve/commit theo cặp MEM_RESERVE/MEM_COMMIT giống Windows.

### 8.1. mmap và cấp phát lazy

Một chương trình có thể dùng mmap để tạo mapping trong không gian địa chỉ. Với anonymous mapping, hệ thống có thể cấp dải địa chỉ và thiết lập mapping mà chưa cần tạo trang RAM cho mọi vị trí ngay lập tức. Khi chương trình chạm vào các trang, page fault có thể dẫn đến cấp trang vật lý.

Các thư viện cấp phát heap như allocator hệ thống cũng có thể dùng brk, mmap hoặc chiến lược nội bộ khác. Một lời gọi cấp phát ở tầng ứng dụng không nhất thiết tương ứng một lần xin trang vật lý riêng từ kernel.

### 8.2. Overcommit là gì?

**Memory overcommit** là chính sách cho phép hệ thống chấp nhận tổng yêu cầu bộ nhớ ảo/commit theo cách có thể vượt quá lượng RAM và swap có thể phục vụ đồng thời, tùy chế độ và heuristic.

Điều này có thể hữu ích vì nhiều chương trình đặt trước hoặc cấp phát vùng nhớ mà không bao giờ chạm vào toàn bộ vùng. Nếu hệ thống chỉ tính lượng RAM thực sự được dùng ngay, nó có thể tận dụng tài nguyên linh hoạt hơn.

Nhưng overcommit tạo ra rủi ro: nhiều tiến trình cùng chạm vào lượng bộ nhớ đã yêu cầu có thể khiến hệ thống không đủ khả năng cung cấp. Khi đó cấp phát hoặc truy cập có thể thất bại; hệ thống có thể kích hoạt chính sách xử lý thiếu bộ nhớ, bao gồm chọn tiến trình để kết thúc trong môi trường có OOM killer.

### 8.3. Các chế độ overcommit trên Linux

Linux có cấu hình vm.overcommit_memory với các chế độ thường được mô tả:

| Chế độ | Ý nghĩa khái quát |
|---|---|
| 0 | Heuristic overcommit: kernel dùng heuristic để quyết định có chấp nhận yêu cầu hay không |
| 1 | Always overcommit: chấp nhận cam kết theo cách nới lỏng hơn, không áp dụng kiểm tra strict như chế độ 2 |
| 2 | Strict overcommit: kiểm soát theo giới hạn commit được tính từ RAM và swap cùng các quy tắc cấu hình |

Chi tiết tính toán và ngoại lệ phụ thuộc phiên bản kernel/cấu hình. Không nên dùng bảng này để suy ra rằng mọi malloc thành công đều chắc chắn có đủ RAM, hoặc rằng chế độ 2 biến mọi lần truy cập thành không thể thất bại.

### 8.4. Mã giả với mmap

```text
// Mã giả minh họa ý tưởng trên hệ thống có mmap
region = map_anonymous_region(size = 1 GiB)

if mapping_failed:
    handle_mapping_failure()

// Chỉ ghi vào 64 MiB đầu tiên
touch_pages(region, range = first_64_MiB)

// Các trang còn lại có thể chưa resident.
```

Mã giả không thể hiện đầy đủ cờ mmap, quyền, căn chỉnh, kiểm tra lỗi hay xử lý tín hiệu. Nó chỉ minh họa rằng **mapping địa chỉ và làm resident mọi trang là hai việc khác nhau**.

## 9. Bộ cấp phát của runtime và cam kết ở hệ điều hành

Ứng dụng thường không trực tiếp xin từng trang từ kernel cho mỗi đối tượng nhỏ. Nó gọi bộ cấp phát ở tầng runtime/thư viện; bộ cấp phát quản lý heap hoặc arena và chỉ khi cần mới xin thêm vùng lớn từ hệ điều hành.

```mermaid
flowchart TD
    A["Ứng dụng yêu cầu cấp phát đối tượng"] --> B["Allocator / runtime heap"]
    B --> C{"Có vùng trống trong arena?"}
    C -- "Có" --> D["Trả vùng cho ứng dụng"]
    C -- "Không" --> E["Yêu cầu thêm vùng từ OS"]
    E --> F["OS: mapping / reservation / commit theo nền tảng"]
    F --> G["Trang được xử lý khi truy cập"]
    G --> B
    D --> H["Ứng dụng đọc/ghi đối tượng"]
```

### 9.1. Ba tầng cấp phát

| Tầng | Ví dụ yêu cầu | Điều được quản lý |
|---|---|---|
| **Ứng dụng** | Tạo một đối tượng hoặc bộ đệm 4 KiB | Vòng đời dữ liệu và quyền sở hữu logic |
| **Allocator/runtime** | Lấy một block từ heap hoặc arena | Kích thước block, free list, cache, phân mảnh |
| **Hệ điều hành** | Mapping, reserve, commit hoặc cấp trang | Không gian địa chỉ, backing, trang và bảo vệ bộ nhớ |

Một ứng dụng có thể giải phóng một đối tượng nhưng allocator vẫn giữ vùng heap để tái sử dụng. Vì vậy, số byte ứng dụng đã free không nhất thiết làm RSS hoặc commit charge giảm ngay.

Ngược lại, allocator có thể trả một số trang không còn cần thiết về hệ điều hành, khiến mức dùng bộ nhớ giảm. Điều này phụ thuộc chiến lược allocator, kích thước vùng trống và API nền tảng.

### 9.2. Logical allocation không bằng physical allocation

Khi ứng dụng tạo 10 triệu đối tượng nhỏ, allocator có thể cấp chúng từ một số arena lớn. Kernel không nhất thiết nhận 10 triệu yêu cầu riêng. Cũng không nhất thiết mỗi đối tượng chiếm một trang vật lý riêng; nhiều đối tượng có thể nằm trong cùng trang.

Do đó, khi phân tích bộ nhớ, cần hỏi đang đo:

- Tổng kích thước đối tượng còn sống?
- Dung lượng heap allocator đã giữ?
- Số byte commit?
- Số trang resident?
- Bộ nhớ chia sẻ với tiến trình khác?

## 10. Ánh xạ tệp, shared memory và copy-on-write

Không phải mọi trang nhớ đều là vùng anonymous do tiến trình tự cấp phát. Hệ điều hành còn hỗ trợ ánh xạ tệp, thư viện và vùng chia sẻ.

### 10.1. File-backed mapping

Một tệp có thể được ánh xạ vào không gian địa chỉ tiến trình. Chương trình truy cập một vùng địa chỉ như thể đang đọc dữ liệu trong bộ nhớ; hệ điều hành có thể nạp trang tương ứng từ tệp khi cần.

Lợi ích:

- Có thể truy cập dữ liệu lớn theo từng phần.
- Hệ điều hành quản lý cache trang và I/O.
- Nhiều tiến trình có thể ánh xạ cùng một tệp.
- Có thể giảm việc sao chép dữ liệu giữa buffer ứng dụng và kernel trong một số tình huống.

Tuy nhiên, mapping không có nghĩa toàn bộ tệp đã nằm trong RAM. Các trang chưa truy cập có thể chưa resident.

### 10.2. Copy-on-write

**Copy-on-write (COW)** cho phép nhiều mapping ban đầu cùng tham chiếu dữ liệu/trang dùng chung ở chế độ phù hợp. Khi một bên ghi, hệ thống tạo bản sao riêng hoặc xử lý tương đương trước khi cho phép thay đổi, để tránh làm thay đổi dữ liệu mà bên khác đang nhìn thấy.

Ví dụ, sau khi tạo tiến trình con theo cơ chế hỗ trợ COW, cha và con có thể ban đầu cùng tham chiếu nhiều trang. Khi một bên ghi vào trang, hệ điều hành có thể cấp một trang riêng và sao chép nội dung trước khi ghi.

```mermaid
flowchart TD
    A["Ban đầu: tiến trình A và B cùng tham chiếu trang P"] --> B["B ghi vào trang P"]
    B --> C["Page fault / xử lý copy-on-write"]
    C --> D["Tạo trang P2 riêng cho B"]
    D --> E["A tiếp tục dùng P; B dùng P2"]
```

COW có thể giúp tạo mapping/tiến trình hiệu quả vì không cần sao chép mọi trang ngay lập tức. Nhưng khi nhiều trang bị ghi, lượng RAM và chi phí sao chép có thể tăng.

### 10.3. Shared memory

Nhiều tiến trình có thể cùng ánh xạ một vùng nhớ chia sẻ để trao đổi dữ liệu. Trong trường hợp đó, các tiến trình có thể cùng sử dụng những trang vật lý tương ứng theo cơ chế nền tảng.

Shared memory cần giao thức đồng bộ và quyền truy cập rõ ràng. Nếu hai tiến trình cùng ghi mà không phối hợp, dữ liệu có thể bị race condition. Dùng chung trang vật lý không tự tạo ra tính nhất quán nghiệp vụ.

## 11. Bộ nhớ resident, working set và các chỉ số dễ nhầm

Một tiến trình có thể có nhiều chỉ số bộ nhớ, mỗi chỉ số phản ánh một khía cạnh. Tên gọi và cách tính cụ thể thay đổi giữa công cụ/hệ điều hành.

| Chỉ số | Ý nghĩa khái quát | Cần thận trọng vì |
|---|---|---|
| **Virtual size / VAS** | Tổng vùng địa chỉ ảo được ánh xạ hoặc quản lý trong tiến trình theo định nghĩa công cụ | Có thể gồm vùng reserve lớn chưa resident |
| **Committed bytes / private bytes** | Lượng bộ nhớ được ghi nhận cam kết hoặc riêng tư theo định nghĩa nền tảng | Không đồng nhất giữa các hệ điều hành; cần xem chính xác tên chỉ số |
| **RSS (Resident Set Size)** | Số trang resident được tính cho tiến trình | Có thể tính cả trang chia sẻ và không phản ánh phần RAM độc quyền |
| **PSS (Proportional Set Size)** | Phân bổ phần trang chia sẻ theo tỷ lệ giữa các tiến trình trong một số công cụ | Không có sẵn hoặc không được tính giống nhau trên mọi nền tảng |
| **Working set** | Tập trang resident được hệ điều hành ghi nhận là thuộc working set của tiến trình | Có thể thay đổi theo thời gian và chính sách trim |
| **Private bytes** | Bộ nhớ được tính là riêng của tiến trình theo công cụ Windows hoặc công cụ tương ứng | Không đồng nghĩa chính xác với lượng đối tượng ứng dụng còn sống |
| **Peak working set / peak RSS** | Mức resident cao nhất được ghi nhận trong khoảng vòng đời đo | Không nói lên mức hiện tại |

Không nên cộng RSS của mọi tiến trình để suy ra RAM vật lý đang dùng mà không tính đến trang chia sẻ; cùng một trang có thể được tính trong RSS của nhiều tiến trình. Các chỉ số như PSS cố gắng phân bổ phần chia sẻ, nhưng vẫn cần hiểu cách công cụ tính.

### 11.1. Virtual size lớn chưa chắc là memory leak

Một runtime có thể đặt trước một vùng địa chỉ lớn để phục vụ heap hoặc arena. Nếu vùng đó chưa commit hoặc chưa resident, virtual size có thể lớn trong khi RAM sử dụng thực tế thấp hơn nhiều.

Để kết luận rò rỉ bộ nhớ, cần xem xu hướng của:

- Đối tượng còn sống hoặc heap in-use.
- Commit/private memory.
- RSS/working set.
- Số lượng mapping và vùng allocator giữ lại.
- Cache và dữ liệu có chủ đích.

Một chỉ số tăng đơn lẻ chưa đủ kết luận memory leak.

### 11.2. RSS tăng không nhất thiết do heap ứng dụng

RSS có thể tăng do:

- Nạp thêm thư viện hoặc mô-đun.
- Truy cập thêm các trang của file mapping.
- Cache trang hoặc bộ đệm native.
- Tạo stack cho luồng mới.
- COW tạo bản sao trang.
- Heap/arena tăng.

Do đó, cần phân loại nguồn vùng nhớ trước khi thay đổi giới hạn hoặc tối ưu allocator.

## 12. Áp lực bộ nhớ và việc thu hồi trang

Khi RAM có áp lực, hệ điều hành cần cân bằng giữa các tiến trình và cache hệ thống. Nó có thể thu hồi những trang ít dùng hoặc yêu cầu backing phù hợp.

### 12.1. Reclaim và paging

Một số trang có thể bỏ đi rồi đọc lại từ tệp khi cần; trang anonymous có thể cần swap/page file hoặc cơ chế tương ứng nếu muốn giữ nội dung sau khi bị loại khỏi RAM. Trang đang dirty có thể phải ghi ra backing store trước khi thu hồi.

Việc paging có thể làm một truy cập bộ nhớ tưởng như bình thường trở nên rất chậm nếu phải đọc từ thiết bị lưu trữ.

### 12.2. Thrashing

**Thrashing** là tình trạng hệ thống dành quá nhiều thời gian đưa trang vào/ra bộ nhớ thay vì thực hiện công việc hữu ích. Dấu hiệu có thể gồm:

- Page fault nặng hoặc I/O paging tăng cao.
- Độ trễ tăng mạnh dù CPU không đạt hiệu suất tương ứng.
- Các tiến trình liên tục chờ bộ nhớ hoặc storage.
- Throughput giảm khi số tiến trình/workload tăng.

Giải pháp có thể là giảm mức đồng thời, giới hạn working set, tối ưu truy cập dữ liệu, tăng RAM hoặc điều chỉnh kiến trúc lưu trữ. Chỉ tăng swap có thể kéo dài thời gian trước khi hết bộ nhớ nhưng không thay thế được RAM cho workload cần truy cập liên tục.

### 12.3. OOM và thất bại cấp phát

Khi không thể đáp ứng nhu cầu bộ nhớ, hệ thống có thể:

- Từ chối yêu cầu commit/mapping/cấp phát.
- Trả lỗi cho allocator hoặc API.
- Phát sinh lỗi khi truy cập trang theo chính sách nền tảng.
- Kích hoạt cơ chế chọn và kết thúc tiến trình để giải phóng tài nguyên.
- Áp dụng giới hạn riêng của container/cgroup hoặc VM.

Trên Linux, OOM killer là một cơ chế có thể được kích hoạt khi hệ thống không thể tiếp tục cấp phát bộ nhớ theo tình trạng và chính sách hiện tại. Trong container, cgroup memory limit có thể khiến một workload bị OOM trong khi host tổng thể vẫn còn RAM. Trên Windows, commit limit hoặc các giới hạn khác có thể khiến commit/cấp phát thất bại.

**Không nên giả định cùng một API sẽ báo lỗi ở cùng thời điểm trên mọi hệ điều hành.** Với overcommit, một yêu cầu mapping/cấp phát có thể thành công ban đầu nhưng hệ thống gặp khó khăn khi trang thực sự được chạm tới.

## 13. Ví dụ: đặt trước 1 GiB nhưng chỉ dùng 64 MiB

Giả sử một ứng dụng cần một vùng địa chỉ đủ lớn cho cấu trúc dữ liệu tăng dần. Nó đặt trước 1 GiB nhưng lúc đầu chỉ sử dụng 64 MiB.

### 13.1. Các số đo có thể khác nhau

| Trạng thái | Vùng địa chỉ đã giữ | Bộ nhớ đã commit | Resident ước lượng |
|---|---:|---:|---:|
| Sau reserve | 1 GiB | 0 MiB (theo mô hình reserve/commit tách biệt) | Gần 0 MiB cho vùng này |
| Sau commit 64 MiB | 1 GiB | 64 MiB | Có thể vẫn thấp trước khi chạm trang |
| Sau khi ghi 64 MiB | 1 GiB | 64 MiB | Có thể xấp xỉ 64 MiB cộng overhead/metadata |
| Sau khi dùng thêm 128 MiB | 1 GiB | 192 MiB | Phụ thuộc số trang thực sự được truy cập và giữ resident |

Đây là số liệu **minh họa theo mô hình có reserve/commit riêng**, không phải số đo dự đoán chính xác cho mọi hệ điều hành. Trong môi trường có overcommit hoặc API khác, cách tính commit có thể khác.

### 13.2. Điều gì xảy ra nếu chạm vào toàn bộ 1 GiB?

Nếu ứng dụng dần commit và ghi vào toàn bộ vùng:

- Nhu cầu commit có thể tăng.
- Nhiều trang trở thành resident.
- RAM vật lý sử dụng có thể tăng đáng kể.
- Áp lực bộ nhớ có thể làm hệ điều hành reclaim hoặc paging.
- Nếu giới hạn commit, cgroup hoặc VM không đủ, thao tác có thể thất bại.

Việc reserve một vùng lớn giúp chuẩn bị không gian địa chỉ; nó không bảo đảm tài nguyên vật lý cho mọi phần của vùng khi workload tăng.

## 14. Vì sao cấp phát thành công chưa đảm bảo dùng được đến cùng?

Một thao tác cấp phát thành công chỉ chứng minh **điều kiện tại tầng API và thời điểm đó** được đáp ứng theo hợp đồng. Các điều kiện khác có thể thay đổi:

- Trang chưa resident và cần được cấp khi first touch.
- Hệ thống đang overcommit và các tiến trình khác cũng tăng sử dụng.
- Container/cgroup có giới hạn thấp hơn tổng RAM host.
- VM bị giới hạn RAM hoặc ballooning/reclaim từ tầng ảo hóa.
- Mapping có thể bị thay đổi hoặc tài nguyên backing gặp lỗi.
- Tiến trình có thể chạm giới hạn address space hoặc commit limit về sau.

Vì vậy, ứng dụng quan trọng nên xử lý lỗi cấp phát và lỗi truy cập theo hợp đồng nền tảng, giới hạn lượng dữ liệu đồng thời và có chiến lược giảm tải.

### 14.1. Không dùng reserve như lời hứa về RAM

Nếu một ứng dụng cần bảo đảm rằng một vùng dữ liệu quan trọng có thể được sử dụng, chỉ reserve địa chỉ là chưa đủ. Cần hiểu API commit/backing của hệ điều hành, giới hạn tiến trình/VM/container và khả năng hệ thống thực sự cung cấp tài nguyên.

Ngay cả commit thành công cũng không có nghĩa dữ liệu đã nằm trong RAM, và cũng không thay thế việc xử lý lỗi I/O, thiết bị hoặc giới hạn khác.

### 14.2. Pre-touch bộ nhớ

Một số ứng dụng chủ động chạm vào từng trang trước khi đưa workload thật vào. Việc này có thể:

- Làm lộ sớm chi phí page fault/zero-fill.
- Làm resident một phần vùng nhớ cần dùng.
- Giảm một số bất ngờ về độ trễ trong giai đoạn xử lý thật.

Nhưng pre-touch cũng có chi phí CPU/RAM và có thể làm hệ thống chịu áp lực bộ nhớ sớm hơn. Nó không bảo đảm các trang sẽ luôn resident; hệ điều hành vẫn có thể reclaim chúng sau đó. Chỉ nên dùng khi có lý do hiệu năng và đo lường thực tế.

## 15. Phân tích lỗi theo từng tầng

| Triệu chứng | Tầng có thể liên quan | Câu hỏi cần kiểm tra |
|---|---|---|
| Không đặt trước được vùng lớn | Address space | Có đủ dải địa chỉ liên tục? Có phân mảnh hoặc giới hạn kiến trúc? |
| Reserve thành công nhưng commit thất bại | Commit accounting/backing | Commit charge, commit limit và quota hiện tại là bao nhiêu? |
| Commit thành công nhưng RSS tăng khi ghi | Demand paging/residency | Trang nào được chạm? Có COW hoặc file-backed mapping? |
| Mapping thành công nhưng lần đọc đầu rất chậm | Page fault/I/O | Trang có phải đọc từ file hoặc swap không? |
| RAM tăng sau khi tạo nhiều luồng | Stack/allocator | Stack được reserve/commit thế nào? Có nhiều luồng không cần thiết? |
| RSS cao nhưng heap in-use thấp | Mapping/cache/native memory | Có file mapping, thư viện, allocator arena hoặc vùng chia sẻ? |
| Tiến trình bị OOM trong container | Cgroup/quota | Giới hạn container, memory usage và memory events ra sao? |
| Máy paging liên tục | System memory pressure | Working set, swap, số tiến trình và access pattern thế nào? |

### 15.1. Quy trình điều tra

1. **Xác định chỉ số đang xem:** virtual size, commit, private bytes, RSS, PSS, working set hay heap in-use?
2. **Xác định tầng cấp phát:** ứng dụng, allocator/runtime, mapping hệ điều hành hay vùng nhớ chia sẻ?
3. **Kiểm tra trạng thái vùng:** reserve, commit, mapped, resident, dirty hay file-backed?
4. **Kiểm tra chính sách:** overcommit, commit limit, swap/page file, cgroup/VM limit và quyền.
5. **Quan sát page fault và I/O:** first touch có đọc storage không, có COW không, paging có tăng không?
6. **Đối chiếu theo thời gian:** xem chỉ số trước và sau workload, không dựa vào một snapshot duy nhất.
7. **Thử workload đại diện:** chỉ đọc, ghi lần đầu, ghi lặp lại, giải phóng và cấp phát lại để tách các chi phí.

Không nên tăng giới hạn bộ nhớ ngay khi thấy virtual size lớn. Trước tiên phải xác định vùng đó có thực sự resident, committed hoặc đang gây áp lực hay không.

## 16. Bộ nhớ trong VM và container

Đặt trước địa chỉ và commit vẫn diễn ra ở tầng tiến trình, nhưng môi trường bên dưới có thể thêm giới hạn.

### 16.1. Trong VM

Guest OS quản lý không gian địa chỉ và trang của tiến trình theo góc nhìn của VM. Hypervisor và host quản lý RAM vật lý mà VM được cấp, cùng những cơ chế như ballooning hoặc reclaim tùy nền tảng.

Một tiến trình trong guest có thể thấy RAM khả dụng theo cấu hình VM, nhưng mức RAM vật lý host phải cung cấp còn phụ thuộc:

- RAM được cấp hoặc đặt trước cho VM.
- Overcommit RAM ở tầng hypervisor nếu có.
- Các VM khác cùng sử dụng host.
- Ballooning, swapping ở host và chính sách reclaim.
- Bộ nhớ dành cho thiết bị ảo hoặc thành phần quản lý.

Vì vậy, **commit thành công trong guest không có nghĩa host không thể chịu áp lực bộ nhớ**. Cần quan sát cả guest OS lẫn host/hypervisor.

### 16.2. Trong container

Container thông thường dùng kernel của host đang chạy container. Vùng địa chỉ và trang nhớ của tiến trình vẫn được quản lý bởi kernel đó, nhưng nhóm tiến trình có thể bị giới hạn bằng cgroup hoặc cơ chế tương đương.

Ví dụ host có 32 GiB RAM nhưng container chỉ được phép dùng 1 GiB. Một tiến trình có thể đặt trước vùng địa chỉ 4 GiB vì reservation không nhất thiết tiêu thụ RAM. Nhưng khi commit/touch đủ trang để vượt giới hạn container, workload có thể gặp lỗi cấp phát hoặc bị hệ thống xử lý theo chính sách memory limit.

Điều cần nhớ:

- **Host còn RAM** không có nghĩa container được phép dùng thêm.
- **Virtual size lớn** không nhất thiết vượt memory limit theo cùng cách RSS/charge được tính.
- **Memory usage của container** có thể tính cả một số cache hoặc shared memory theo định nghĩa cgroup/tool.
- Cần xem giới hạn và chỉ số ở đúng cgroup/namespace của workload.

## 17. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| “Reserve 1 GiB nghĩa là đã chiếm 1 GiB RAM.” | Reserve chủ yếu giữ địa chỉ ảo; RAM chưa nhất thiết được cấp. |
| “Commit 1 GiB nghĩa là 1 GiB đã resident.” | Commit và residency là hai khái niệm khác nhau. |
| “Virtual size chính là lượng RAM tiến trình dùng.” | Virtual size có thể gồm vùng chưa chạm, mapping tệp và vùng dự phòng. |
| “Page fault luôn là lỗi chương trình.” | Page fault có thể là cơ chế demand paging bình thường; chỉ một số trường hợp là truy cập không hợp lệ. |
| “Cấp phát thành công thì mọi lần chạm sau đều chắc chắn thành công.” | Overcommit, quota, áp lực bộ nhớ và các giới hạn khác có thể gây thất bại về sau. |
| “Linux có cùng reserve/commit API như Windows.” | Linux có mô hình mapping và overcommit riêng; không nên áp nguyên semantics của Windows. |
| “Free một đối tượng làm RAM giảm ngay.” | Allocator có thể giữ arena để tái sử dụng; OS chỉ thu hồi khi điều kiện phù hợp. |
| “RSS của các tiến trình cộng lại bằng RAM đã dùng.” | Trang chia sẻ có thể được tính trong nhiều RSS; cần hiểu PSS và chỉ số hệ thống. |
| “Container được cấp RAM bằng tổng RAM host.” | Container có thể có memory limit riêng thấp hơn rất nhiều. |
| “Pre-touch bảo đảm trang luôn ở RAM.” | Hệ điều hành vẫn có thể reclaim trang sau đó. |

## 18. Ghi nhớ và áp dụng

Khi đọc một con số bộ nhớ hoặc điều tra lỗi cấp phát, hãy đặt năm câu hỏi:

1. **Đang nói tới địa chỉ hay dữ liệu?** Vùng địa chỉ ảo đã được giữ, hay các trang dữ liệu đã được truy cập?
2. **Đã commit chưa?** Hệ điều hành đã ghi nhận backing/cam kết theo hợp đồng nào?
3. **Đã resident chưa?** Trang đang có mặt trong RAM hay có thể phải được nạp/tạo khi first touch?
4. **Ai đang quản lý?** Allocator/runtime, kernel, VM/hypervisor hay cgroup/container?
5. **Đang đo chỉ số gì?** Virtual size, commit charge, private bytes, RSS, PSS, working set hay heap in-use?

**Đặt trước địa chỉ** giải quyết việc giữ một dải không gian địa chỉ ảo. **Commit** là khái niệm cam kết tài nguyên/backing theo chính sách hệ điều hành. **Residency** phản ánh trang đang hiện diện trong RAM ở thời điểm đo. Ba khái niệm này liên hệ với nhau nhưng không thể thay thế cho nhau.

Trong **RUNTIME_FUNDAMENTALS**, hiểu rõ các tầng này giúp giải thích vì sao một ứng dụng có thể giữ vùng địa chỉ lớn mà chưa dùng nhiều RAM, vì sao cấp phát thành công vẫn có thể gặp lỗi khi truy cập, và vì sao các chỉ số virtual/commit/resident khác nhau. Những nguyên lý này áp dụng cho chương trình và phần mềm nói chung, không phụ thuộc ngôn ngữ lập trình.
