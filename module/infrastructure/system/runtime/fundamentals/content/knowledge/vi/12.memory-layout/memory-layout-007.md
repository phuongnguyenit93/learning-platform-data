# Bộ nhớ riêng, vùng chia sẻ và cơ chế sao chép khi ghi

## 1. Vì sao cần hiểu bộ nhớ riêng và bộ nhớ chia sẻ?

Một ứng dụng có thể tạo nhiều tiến trình để xử lý công việc song song. Mỗi tiến trình cần vùng nhớ riêng để dữ liệu của nó không bị tiến trình khác tùy ý ghi đè. Tuy vậy, các tiến trình đôi khi vẫn cần đọc chung một bộ dữ liệu lớn, trao đổi kết quả hoặc tạo một tiến trình con mà không phải sao chép ngay toàn bộ bộ nhớ của tiến trình cha.

Hệ điều hành và phần cứng quản lý bộ nhớ cung cấp nhiều cơ chế để đáp ứng các nhu cầu đó: **không gian địa chỉ riêng**, **ánh xạ bộ nhớ chia sẻ** và **sao chép khi ghi (copy-on-write, COW)**. Chúng có quan hệ với nhau nhưng giải quyết các vấn đề khác nhau:

- Bộ nhớ riêng tạo ranh giới bảo vệ và trạng thái độc lập giữa các tiến trình.
- Vùng nhớ chia sẻ cho phép nhiều tiến trình truy cập cùng một vùng dữ liệu được thiết lập có chủ đích.
- COW cho phép nhiều bên tạm thời dùng chung các trang nhớ, rồi tạo bản sao riêng khi một bên thực sự ghi.

Bài học thuộc chương **Bố trí bộ nhớ** của **RUNTIME_FUNDAMENTALS** — tìm hiểu runtime độc lập với ngôn ngữ lập trình. Runtime trong bài là runtime của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình. Các nguyên lý này áp dụng cho tiến trình native, máy ảo, dịch vụ hệ thống và những môi trường thực thi có quản lý bộ nhớ.

**Ý chính:** «riêng» và «chia sẻ» trước hết mô tả quyền truy cập và ngữ nghĩa của ánh xạ bộ nhớ. Chúng không đơn giản nói rằng mỗi tiến trình luôn có một bộ RAM vật lý riêng hoặc mọi vùng nhớ cùng địa chỉ đều là một đối tượng.

## 2. Không gian địa chỉ của tiến trình

Một **process (tiến trình)** thường có không gian địa chỉ ảo riêng (*virtual address space*). Các địa chỉ mà mã của tiến trình sử dụng được diễn giải thông qua các bảng ánh xạ bộ nhớ do hệ điều hành quản lý và phần cứng hỗ trợ.

Không gian địa chỉ có thể chứa nhiều vùng:

| Vùng khái niệm | Nội dung thường gặp | Đặc điểm |
| --- | --- | --- |
| **Mã chương trình (text/code)** | Chỉ thị máy hoặc vùng mã được nạp | Thường có quyền đọc và thực thi; có thể chia sẻ trang mã chỉ đọc giữa tiến trình |
| **Dữ liệu tĩnh (data/BSS)** | Biến toàn cục hoặc dữ liệu tồn tại trong vòng đời chương trình | Có thể có phần chỉ đọc và phần có thể ghi |
| **Heap** | Đối tượng/vùng nhớ cấp phát động | Vòng đời không nhất thiết trùng với một lời gọi hàm |
| **Stack của thread** | Trạng thái lời gọi, biến cục bộ và dữ liệu tạm | Mỗi thread thông thường có stack riêng |
| **Vùng ánh xạ (memory mappings)** | Thư viện, tệp, shared memory hoặc vùng nhớ thiết bị | Quyền và cách chia sẻ phụ thuộc loại ánh xạ |

Đây là mô hình khái quát; bố cục thực tế phụ thuộc hệ điều hành, kiến trúc, loader và runtime. Một tiến trình có thể có nhiều vùng ánh xạ khác nhau, không nhất thiết chỉ có một khối liên tục cho mỗi loại dữ liệu.

### Địa chỉ ảo không phải địa chỉ RAM

Hai tiến trình có thể cùng sử dụng một giá trị địa chỉ ảo, chẳng hạn `0x400000`, nhưng địa chỉ đó trong mỗi tiến trình có thể ánh xạ tới hai trang vật lý khác nhau. Ngược lại, hai tiến trình có thể ánh xạ những địa chỉ ảo khác nhau tới cùng một trang vật lý khi hệ điều hành thiết lập vùng chia sẻ.

```text
Process A address space           Process B address space
0x400000 ──┐                      0x700000 ──┐
           │                                  │
           v                                  v
      Physical page P                    Physical page Q
      (private to A)                      (private to B)

0x500000 ──┐                      0x900000 ──┐
           │                                  │
           +──────────────┐  ┌────────────────+
                          v  v
                    Shared physical page S
```

Hình minh họa hai trường hợp: địa chỉ ảo riêng ánh xạ tới trang vật lý riêng; và địa chỉ ảo khác nhau ánh xạ tới cùng trang vật lý chia sẻ. Quyền đọc/ghi/thực thi được kiểm tra theo ánh xạ và cơ chế bảo vệ của nền tảng.

## 3. Bộ nhớ riêng: mỗi tiến trình có trạng thái và ranh giới bảo vệ

**Bộ nhớ riêng (private memory)** là vùng nhớ có ngữ nghĩa truy cập riêng cho một tiến trình hoặc một ngữ cảnh sở hữu. Trong mô hình bộ nhớ ảo phổ biến, tiến trình chỉ được truy cập các địa chỉ được ánh xạ hợp lệ trong không gian địa chỉ của nó, theo quyền mà hệ thống cấp.

Ví dụ, tiến trình A và B đều có một biến `counter` tại cùng địa chỉ ảo. Nếu mỗi tiến trình ánh xạ biến đó tới trang vật lý riêng, việc A thay đổi counter không làm thay đổi counter của B.

```text
Process A                          Process B
counter = 10                       counter = 10
    |                                  |
    v                                  v
Private page A                     Private page B

A ghi counter = 11
    |
    v
Private page A: 11                 Private page B: 10
```

### Bộ nhớ riêng đem lại điều gì?

- **Cách ly dữ liệu:** tiến trình khác không thể đọc/ghi trực tiếp vùng riêng chỉ bằng cách đoán địa chỉ ảo.
- **Giảm lan truyền lỗi:** lỗi ghi bộ nhớ trong tiến trình thường không trực tiếp ghi đè vùng riêng của tiến trình khác.
- **Không gian thực thi độc lập:** cùng một binary có thể được nạp vào nhiều tiến trình với dữ liệu và trạng thái riêng.
- **Quản lý quyền:** hệ điều hành có thể cấp quyền ánh xạ khác nhau cho từng vùng và từng tiến trình.

### Riêng không có nghĩa là không bao giờ chia sẻ

Không gian địa chỉ của tiến trình là riêng, nhưng bên trong nó vẫn có thể chứa các ánh xạ tới trang vật lý dùng chung. Ví dụ, nhiều tiến trình có thể dùng chung các trang mã chỉ đọc của một thư viện. Một tiến trình cũng có thể chủ động ánh xạ một vùng shared memory.

Do đó cần phân biệt:

- **Không gian địa chỉ riêng:** mỗi tiến trình có ngữ cảnh ánh xạ và bảo vệ riêng.
- **Trang vật lý riêng:** trang chỉ được ánh xạ bởi một chủ thể hoặc có nội dung độc lập.
- **Ngữ nghĩa private mapping:** thao tác ghi của tiến trình không làm thay đổi bản nhìn thấy qua các ánh xạ khác theo hợp đồng của loại ánh xạ đó.

Ba điều này có liên quan nhưng không đồng nhất.

## 4. Vùng nhớ chia sẻ là gì?

**Vùng nhớ chia sẻ (shared memory)** là vùng dữ liệu được thiết lập để nhiều tiến trình hoặc nhiều thành phần thực thi có thể truy cập cùng nội dung vật lý hoặc cùng đối tượng bộ nhớ được quản lý chung.

Một vùng shared memory có thể được tạo bằng API hệ điều hành, ánh xạ tệp, cơ chế IPC, bộ nhớ chia sẻ do runtime quản lý hoặc một cơ chế nền tảng tương đương. Mỗi tiến trình thường ánh xạ vùng đó vào một địa chỉ ảo riêng; các địa chỉ không cần giống nhau.

```text
Process A                         Process B
virtual address 0x500000          virtual address 0x900000
        |                                  |
        +---------------+  +---------------+
                        v  v
                 Shared memory region
                 ┌────────────────────┐
                 │ shared counter = 5 │
                 │ shared queue      │
                 └────────────────────┘
```

Nếu A ghi giá trị mới vào vùng chia sẻ, B có thể quan sát được thay đổi đó khi truy cập vùng tương ứng, theo quy tắc đồng bộ và nhất quán bộ nhớ của hệ thống.

### Những trường hợp dùng shared memory

- Trao đổi khối dữ liệu lớn giữa các tiến trình mà không muốn sao chép nhiều lần qua socket hoặc pipe.
- Chia sẻ cache, bảng tra cứu hoặc trạng thái dùng chung.
- Kết nối producer và consumer thông qua ring buffer hoặc queue trong bộ nhớ.
- Chia sẻ dữ liệu giữa tiến trình điều phối và worker.
- Chia sẻ trang dữ liệu giữa các thành phần của một dịch vụ chạy trên cùng host.

### Shared memory không tự cung cấp đồng bộ

Hai tiến trình cùng ghi một vùng dữ liệu có thể ghi đè hoặc đọc trạng thái chưa hoàn chỉnh nếu không có quy tắc đồng bộ. Shared memory chỉ tạo khả năng truy cập chung; nó không tự giải quyết race condition, thứ tự bộ nhớ hay tính nhất quán của cấu trúc dữ liệu.

## 5. Phân biệt private memory và shared memory

| Tiêu chí | Private memory | Shared memory |
| --- | --- | --- |
| **Mục đích** | Giữ trạng thái riêng và cách ly truy cập | Trao đổi hoặc duy trì dữ liệu chung |
| **Người truy cập** | Theo ngữ cảnh sở hữu và quyền được cấp | Nhiều tiến trình/thành phần được ánh xạ hoặc cấp quyền |
| **Địa chỉ ảo** | Thuộc không gian địa chỉ của tiến trình | Mỗi tiến trình có thể ánh xạ cùng vùng ở địa chỉ khác nhau |
| **Trang vật lý** | Có thể riêng; cũng có thể dùng cơ chế chia sẻ/COW bên dưới | Thường cùng tham chiếu tới trang hoặc đối tượng bộ nhớ chung |
| **Ghi dữ liệu** | Thay đổi bản nhìn riêng theo ngữ nghĩa private | Thay đổi có thể được các bên khác quan sát |
| **Đồng bộ** | Thường ít tranh chấp liên tiến trình hơn | Cần mutex, semaphore, atomic hoặc giao thức phối hợp phù hợp |
| **Vòng đời** | Thường gắn với tiến trình hoặc vùng cấp phát | Cần quy tắc tạo, mở, đóng, thu hồi và xử lý khi chủ thể chết |
| **Rủi ro** | Lỗi nội bộ, rò rỉ bộ nhớ, dangling access | Race condition, dữ liệu không nhất quán, truy cập trái quyền |

Một chương trình thực tế thường dùng **cả hai**: phần lớn dữ liệu nghiệp vụ là riêng; một số vùng được chia sẻ có chủ đích để giao tiếp hoặc tối ưu.

## 6. Copy-on-write (COW) là gì?

**Copy-on-write (sao chép khi ghi)** là kỹ thuật trì hoãn việc tạo bản sao dữ liệu cho đến khi có bên thực sự cần sửa dữ liệu đó. Ban đầu, nhiều chủ thể có thể cùng tham chiếu tới một trang hoặc vùng dữ liệu. Hệ thống bảo vệ vùng đó khỏi việc ghi trực tiếp; khi một chủ thể cố ghi, hệ thống tạo bản sao riêng cho chủ thể ghi rồi cho phép thao tác tiếp tục trên bản sao.

Mục tiêu của COW là tránh sao chép dữ liệu không cần thiết. Nếu các bên chỉ đọc, chúng có thể tiếp tục dùng chung bản dữ liệu gốc.

### Ý tưởng qua ba thời điểm

```text
T0 — Trước khi có ghi
Process A ──┐
            ├────> Physical page P (shared, read-only for COW)
Process B ──┘

T1 — A cố ghi vào trang P
Process A ──> Page fault / COW handling
Process B ──> Physical page P

T2 — Sau khi xử lý COW
Process A ─────> Physical page P-A (bản sao riêng, writable)
Process B ─────> Physical page P   (bản gốc)
```

Hình minh họa hai tiến trình chia sẻ một trang trước khi ghi; sau khi A ghi, A dùng bản sao riêng còn B tiếp tục dùng trang gốc. COW có thể áp dụng cho nhiều chủ thể và nhiều trang, không chỉ đúng hai tiến trình.

## 7. COW hoạt động ở mức trang nhớ như thế nào?

Trong hệ thống bộ nhớ ảo có hỗ trợ COW, cơ chế phổ biến có thể diễn ra như sau:

1. **Thiết lập ánh xạ dùng chung:** hai hoặc nhiều bảng trang tham chiếu cùng một trang vật lý.
2. **Đánh dấu quyền ghi:** các ánh xạ COW được đặt ở trạng thái không cho ghi trực tiếp, dù ngữ nghĩa của vùng nhớ cho phép tiến trình sửa dữ liệu riêng.
3. **Tiến trình thực hiện lệnh ghi:** CPU/MMU phát hiện quyền ghi hiện tại không cho phép và tạo page fault hoặc ngoại lệ bảo vệ tương ứng.
4. **Nhân hệ điều hành xác định COW:** handler kiểm tra trang có thuộc trường hợp copy-on-write hợp lệ hay không.
5. **Tạo trang riêng:** hệ thống cấp trang vật lý mới, sao chép nội dung trang cũ sang trang mới.
6. **Cập nhật ánh xạ:** bảng trang của tiến trình ghi được cập nhật để trỏ tới trang mới với quyền ghi phù hợp.
7. **Tiếp tục lệnh:** sau khi xử lý thành công, chỉ thị ghi có thể được thực hiện lại trên trang riêng.

```mermaid
sequenceDiagram
    participant App as Tiến trình A
    participant CPU as CPU / MMU
    participant Kernel as Bộ xử lý lỗi trang của OS
    participant RAM as Bộ nhớ vật lý
    App->>CPU: Ghi vào trang đang đánh dấu COW
    CPU->>Kernel: Page fault do quyền ghi
    Kernel->>Kernel: Xác nhận ánh xạ là COW hợp lệ
    Kernel->>RAM: Cấp trang mới và sao chép nội dung
    RAM-->>Kernel: Trang riêng mới
    Kernel->>Kernel: Cập nhật bảng trang và quyền ghi
    Kernel-->>CPU: Hoàn tất xử lý fault
    CPU-->>App: Tiếp tục chỉ thị ghi
```

Sơ đồ mô tả một đường triển khai phổ biến. Chi tiết có thể khác theo kiến trúc, OS, loại ánh xạ và tình trạng trang. Nếu không thể cấp trang mới, hệ thống có thể báo lỗi hoặc kết thúc thao tác theo chính sách tài nguyên.

### COW fault không nhất thiết là lỗi chương trình

Một page fault có thể là cơ chế bình thường để hệ điều hành xử lý COW. Nó không giống một truy cập bất hợp lệ bị từ chối vĩnh viễn. Sau khi hệ điều hành tạo trang riêng và cập nhật quyền, chỉ thị ban đầu có thể tiếp tục thành công.

## 8. COW và tạo tiến trình con

Một ứng dụng có thể tạo tiến trình con từ tiến trình cha. Sao chép toàn bộ nội dung bộ nhớ ngay lập tức sẽ tốn thời gian và bộ nhớ, đặc biệt khi tiến trình con chỉ cần đọc hoặc chỉ sửa một phần nhỏ.

Một số hệ điều hành dùng COW trong quá trình tạo tiến trình:

1. Tiến trình cha có các trang dữ liệu đang được ánh xạ.
2. Tiến trình con được tạo với không gian địa chỉ logic tương ứng.
3. Ban đầu, cha và con có thể cùng tham chiếu tới những trang vật lý hiện có.
4. Các trang phù hợp được bảo vệ theo cơ chế COW.
5. Khi cha hoặc con ghi vào một trang, hệ thống tạo bản sao riêng cho bên ghi.

```mermaid
flowchart TD
    P["Tiến trình cha: trang A, B, C"] --> FORK["Tạo tiến trình con"]
    FORK --> SHARE["Cha và con cùng ánh xạ A, B, C theo COW"]
    SHARE --> READ{"Chỉ đọc?"}
    READ -->|"Có"| SAME["Tiếp tục dùng chung trang"]
    READ -->|"Cha ghi B"| CP["Tạo B-parent riêng"]
    READ -->|"Con ghi C"| CC["Tạo C-child riêng"]
    CP --> RESULT["Các trang không bị ghi vẫn dùng chung"]
    CC --> RESULT
```

Điểm quan trọng là **không nhất thiết sao chép toàn bộ heap và dữ liệu ngay khi tạo tiến trình con**. Việc sao chép trang thường được trì hoãn cho tới khi có ghi. Tuy nhiên, tạo tiến trình vẫn có chi phí thiết lập cấu trúc tiến trình, bảng trang, metadata và những tài nguyên khác; không phải hoàn toàn miễn phí.

### Ví dụ

Giả sử tiến trình cha có 100 MiB trang dữ liệu. Sau khi tạo con:

- Nếu cả hai chỉ đọc, phần lớn các trang có thể tiếp tục được chia sẻ.
- Nếu con ghi 5 MiB dữ liệu phân bố trên các trang khác nhau, chỉ những trang bị ghi mới cần tách theo COW.
- Nếu con ghi gần như toàn bộ dữ liệu, lợi ích tiết kiệm bản sao ban đầu giảm và hệ thống cuối cùng có thể phải cấp gần tương đương dung lượng riêng.

Các con số trên chỉ minh họa. COW hoạt động theo đơn vị trang và các metadata, không nhất thiết theo đúng số byte mà chương trình thay đổi.

## 9. COW khác với sao chép thông thường

| Tiêu chí | Sao chép ngay (eager copy) | Copy-on-write |
| --- | --- | --- |
| **Thời điểm sao chép** | Ngay khi yêu cầu tạo bản sao | Khi có thao tác ghi cần tách dữ liệu |
| **Chi phí ban đầu** | Tốn thời gian và bộ nhớ để sao chép dữ liệu | Thường thấp hơn nếu dữ liệu chưa bị ghi |
| **Trường hợp chỉ đọc** | Vẫn phải trả chi phí sao chép nếu đã tạo bản sao đầy đủ | Có thể tiếp tục chia sẻ mà không sao chép trang |
| **Khi ghi** | Mỗi bản sao đã có vùng dữ liệu riêng | Có thể phát sinh page fault, cấp trang và copy |
| **Tính độc lập** | Bản sao có dữ liệu riêng ngay sau khi hoàn tất | Có ngữ nghĩa tách biệt khi ghi, dù ban đầu cùng dùng trang |
| **Độ phức tạp runtime** | Cơ chế đơn giản hơn ở thời điểm ghi | Cần theo dõi quyền trang, xử lý fault và cập nhật ánh xạ |

### COW không phải shallow copy hay deep copy theo nghĩa cấu trúc dữ liệu

Shallow copy và deep copy nói về cách sao chép cấu trúc đối tượng và các đối tượng con theo ngữ nghĩa dữ liệu. COW ở mức trang nhớ nói về **thời điểm tách trang vật lý khi có ghi**. Một hệ thống có thể dùng COW để triển khai hiệu quả một dạng sao chép logic, nhưng hai thuật ngữ không thể thay thế cho nhau.

Ví dụ, một cấu trúc có nhiều con trỏ tới các đối tượng khác có thể được sao chép nông về mặt logic; COW ở cấp trang không tự quyết định đối tượng con nào nên được sao chép sâu.

## 10. COW và ánh xạ private/shared của tệp

Một tệp có thể được ánh xạ vào không gian địa chỉ của tiến trình. Tùy loại ánh xạ, thao tác ghi có ngữ nghĩa khác nhau:

- **Ánh xạ chia sẻ (shared mapping):** thay đổi được ghi vào vùng dùng chung và có thể được tiến trình khác nhìn thấy; với ánh xạ tệp, thay đổi có thể được ghi ngược vào tệp theo quy tắc hệ điều hành.
- **Ánh xạ riêng (private mapping):** thay đổi của tiến trình được giữ riêng; hệ thống có thể dùng COW để tránh sao chép trang trước khi thực sự ghi.

Ví dụ khái niệm:

```text
File data
   |
   +---- Shared mapping in Process A
   |          |
   |          +-- A writes → shared view can change for B
   |
   +---- Private/COW mapping in Process B
              |
              +-- B writes → B receives private page
```

Không phải mọi thay đổi trong shared mapping đều được ghi xuống thiết bị lưu trữ ngay lập tức. Cache, đồng bộ ghi, flush và quy tắc nhất quán phụ thuộc hệ điều hành, filesystem và API. «Tiến trình khác nhìn thấy thay đổi» cũng cần xét đồng bộ bộ nhớ và thời điểm quan sát.

## 11. Shared memory cần đồng bộ như thế nào?

Khi nhiều tiến trình cùng đọc/ghi vùng chia sẻ, cần bảo đảm chúng không quan sát trạng thái trung gian hoặc ghi đè lẫn nhau ngoài ý muốn.

Các cơ chế phổ biến:

| Cơ chế | Vai trò |
| --- | --- |
| **Mutex liên tiến trình** | Bảo đảm một vùng tới hạn chỉ được một bên truy cập theo chế độ độc quyền tại một thời điểm |
| **Semaphore** | Điều phối số lượng chủ thể được phép tiếp tục hoặc báo hiệu sự kiện |
| **Atomic operation** | Thực hiện thao tác trên giá trị chia sẻ theo tính nguyên tử được hỗ trợ |
| **Condition/event** | Thông báo một điều kiện hoặc trạng thái đã thay đổi |
| **Protocol/ownership** | Quy định bên nào được đọc/ghi từng vùng và thời điểm chuyển quyền |

Ví dụ producer-consumer:

```text
Producer process                    Consumer process
       |                                    |
       | ghi item vào shared queue          |
       v                                    |
   [Shared queue]                           |
       |                                    |
       +---- signal "item available" ------>|
                                            v
                                      đọc item khỏi queue
                                            |
                                      cập nhật read index
```

Nếu producer cập nhật dữ liệu nhưng chưa cập nhật trạng thái queue theo đúng thứ tự, consumer có thể đọc dữ liệu chưa hoàn chỉnh. Cần dùng primitive đồng bộ và quy tắc memory ordering phù hợp.

### Race condition

Giả sử hai tiến trình cùng đọc counter bằng 10, cùng tăng lên 11 rồi cùng ghi. Kết quả cuối có thể là 11 thay vì 12 vì thao tác tăng không được thực hiện nguyên tử. Đây là ví dụ về **lost update**.

Shared memory làm việc trao đổi nhanh hơn, nhưng không tự biến các thao tác đọc-sửa-ghi thành atomic. Phải chọn lock hoặc atomic operation theo yêu cầu.

## 12. Quyền truy cập và bảo mật của vùng chia sẻ

Vùng nhớ chia sẻ mở rộng ranh giới dữ liệu: một lỗi hoặc thành phần không đáng tin cậy có thể làm thay đổi dữ liệu mà bên khác đang sử dụng.

Khi thiết kế shared memory, cần xác định:

- **Ai được tạo vùng?** Tiến trình nào có quyền khởi tạo và đặt kích thước?
- **Ai được mở/ánh xạ?** Có kiểm tra danh tính, quyền hoặc namespace không?
- **Ai được đọc/ghi?** Có thể cấp chỉ đọc cho consumer và quyền ghi cho producer không?
- **Ai sở hữu vòng đời?** Thành phần nào chịu trách nhiệm đóng/thu hồi?
- **Dữ liệu có được xác thực?** Bên nhận có kiểm tra cấu trúc, kích thước và trạng thái trước khi dùng không?
- **Có dữ liệu nhạy cảm không?** Có cần xóa hoặc giới hạn quyền sau khi kết thúc phiên không?

Không nên cho mọi tiến trình có quyền ghi toàn bộ vùng chia sẻ nếu chỉ một số bên cần cập nhật. Chia vùng dữ liệu, phân vai trò producer/consumer và dùng giao thức kiểm tra giúp giảm rủi ro.

### Tiến trình chết khi đang giữ lock

Nếu một tiến trình chết khi đang giữ mutex hoặc đang cập nhật cấu trúc dữ liệu, tiến trình khác có thể bị kẹt hoặc nhìn thấy trạng thái dở dang. Một số primitive hỗ trợ phát hiện owner chết; ứng dụng vẫn cần quy trình phục hồi dữ liệu và khôi phục invariant. Không nên giả định hệ điều hành luôn tự sửa được cấu trúc shared memory.

## 13. Chi phí và hiệu năng của COW

COW giảm chi phí sao chép ban đầu trong trường hợp nhiều trang không bị sửa, nhưng chuyển một phần chi phí sang thời điểm ghi.

### Chi phí có thể phát sinh

- Page fault khi lần đầu ghi vào trang đang dùng COW.
- Cấp phát trang vật lý mới.
- Sao chép nội dung trang, thường là cả trang dù chỉ thay đổi một phần nhỏ.
- Cập nhật page table và có thể cần xử lý TLB.
- Tăng mức sử dụng bộ nhớ khi nhiều trang bị ghi ở các bản sao khác nhau.
- Tăng độ trễ đột biến ở workload ghi nhiều ngay sau khi tạo bản sao.

### Khi nào COW có lợi?

- Tiến trình con chủ yếu đọc dữ liệu của tiến trình cha.
- Snapshot được tạo nhưng phần lớn trang không thay đổi.
- Nhiều bản sao cùng dùng dữ liệu nền chỉ đọc.
- Tạo bản sao logic thường xuyên nhưng chỉ một tỷ lệ nhỏ dữ liệu bị sửa.

### Khi nào lợi ích giảm?

- Ngay sau khi tạo bản sao, mọi bên đều ghi vào phần lớn trang.
- Trang chứa dữ liệu thường xuyên thay đổi nên liên tục phát sinh COW.
- Hệ thống thiếu RAM, khiến cấp trang mới gây áp lực bộ nhớ hoặc swap.
- Chi phí page fault/copy làm xấu độ trễ của đường ghi quan trọng.

**COW không làm cho việc sao chép biến mất; nó trì hoãn và chỉ thực hiện cho phần cần tách.**

## 14. COW và bộ nhớ dùng chung của thư viện

Nhiều tiến trình có thể cùng nạp một thư viện. Các trang mã chỉ đọc có thể được ánh xạ dùng chung vì không tiến trình nào được phép sửa nội dung mã đó. Những vùng dữ liệu cần thay đổi riêng cho từng tiến trình có thể được ánh xạ private và sử dụng COW hoặc cơ chế tương đương.

```text
Process A                    Process B
  code mapping                 code mapping
       |                            |
       +------------+  +------------+
                    v  v
             Shared read-only code page

  writable data mapping       writable data mapping
       |                            |
       v                            v
   Private data A              Private data B
```

Điều này giúp nhiều tiến trình dùng cùng mã thư viện mà vẫn có dữ liệu trạng thái riêng. Tuy nhiên, cách ánh xạ cụ thể phụ thuộc định dạng binary, loader, quyền trang và hệ điều hành.

## 15. Đo lường bộ nhớ riêng và bộ nhớ chia sẻ

Các công cụ hệ thống có thể báo nhiều chỉ số bộ nhớ khác nhau. Cần hiểu cách tính trước khi cộng số liệu giữa nhiều tiến trình.

| Chỉ số | Ý nghĩa khái quát | Lưu ý |
| --- | --- | --- |
| **Virtual size (VSZ/VIRT)** | Tổng không gian địa chỉ ảo được ánh xạ hoặc dành chỗ | Không đồng nghĩa RAM vật lý đang dùng |
| **Resident set size (RSS)** | Các trang đang hiện diện trong RAM của tiến trình | Có thể tính cả trang chia sẻ trong mỗi tiến trình |
| **Private dirty** | Trang riêng đã bị ghi và cần lưu/giữ riêng | Hữu ích để xem phần bộ nhớ riêng thực tế |
| **Shared clean** | Trang chia sẻ chưa bị sửa theo cách cần giữ riêng | Có thể là mã thư viện hoặc trang dùng chung khác |
| **Proportional set size (PSS)** | Phân bổ tỷ lệ trang chia sẻ cho các tiến trình đang dùng | Giúp ước lượng phần bộ nhớ quy trách nhiệm cho từng tiến trình |

Ví dụ, nếu cùng một trang vật lý 4 KiB được ánh xạ vào bốn tiến trình, RSS của từng tiến trình có thể tính 4 KiB. Cộng RSS sẽ cho 16 KiB dù chỉ có một trang vật lý. PSS có thể phân bổ khoảng 1 KiB cho mỗi tiến trình trong trường hợp chia sẻ đều; cách báo cáo cụ thể tùy công cụ và hệ điều hành.

Vì vậy, **không cộng RSS của các tiến trình một cách máy móc để suy ra lượng RAM duy nhất mà ứng dụng tiêu thụ**. Cần xem private/shared, PSS hoặc số liệu cấp hệ thống phù hợp.

## 16. COW trong snapshot và những hệ thống khác

Ý tưởng COW không chỉ dùng khi tạo process. Một số hệ thống dùng kỹ thuật tương tự để tạo snapshot:

- **Snapshot bộ nhớ máy ảo:** nhiều trạng thái có thể tham chiếu cùng trang ban đầu; trang được tách khi guest hoặc hệ thống ghi.
- **Snapshot filesystem/volume:** các block dữ liệu được chia sẻ cho tới khi một phiên bản cần thay đổi block.
- **Image/layer của hệ thống triển khai:** nhiều lớp có thể dùng chung dữ liệu nền, còn thay đổi được ghi vào lớp riêng.
- **Cấu trúc dữ liệu persistent/immutable:** phiên bản mới chia sẻ phần không đổi và tạo node mới cho phần thay đổi.

Các trường hợp trên có thể dùng cùng ý tưởng nhưng **đơn vị sao chép và tầng hiện thực khác nhau**. COW bộ nhớ ảo thường thao tác theo trang; snapshot filesystem thao tác theo block hoặc đơn vị lưu trữ; cấu trúc dữ liệu persistent thao tác theo node/nhánh logic.

Không nên suy ra rằng COW ở một tầng tự động bảo đảm COW ở mọi tầng khác.

## 17. Các tình huống thường gây nhầm lẫn

### Tình huống A — hai tiến trình cùng địa chỉ ảo

Tiến trình A và B cùng có địa chỉ ảo `0x800000`. Nếu bảng trang của chúng ánh xạ tới hai trang vật lý khác nhau, dữ liệu là riêng dù con số địa chỉ giống nhau. Muốn biết có chia sẻ hay không, phải xem ánh xạ vật lý/quy tắc vùng nhớ.

### Tình huống B — hai tiến trình có địa chỉ ảo khác nhau

A ánh xạ shared memory tại `0x500000`, B ánh xạ cùng vùng tại `0x900000`. Hai địa chỉ khác nhau nhưng có thể cùng truy cập một vùng vật lý. Không thể xác định chia sẻ chỉ bằng cách so sánh con số địa chỉ.

### Tình huống C — tạo tiến trình con nhưng RAM chưa tăng gấp đôi

Sau khi tạo tiến trình con, cha và con có thể cùng dùng các trang theo COW. Nếu con chỉ đọc, nhiều trang không cần sao chép. RAM tăng mạnh hơn khi một hoặc cả hai bên ghi vào nhiều trang.

### Tình huống D — một tiến trình ghi vào vùng private mapping

Nếu ánh xạ private dùng COW, thay đổi của tiến trình có thể được giữ trong trang riêng và không làm thay đổi nội dung qua ánh xạ khác hoặc ghi ngược vào file nguồn theo ngữ nghĩa của loại mapping đó.

### Tình huống E — shared memory bị dữ liệu sai

Hai tiến trình cùng truy cập một queue trong shared memory nhưng không đồng bộ đúng. Dù vùng nhớ được chia sẻ chính xác, queue vẫn có thể hỏng do race condition. Vấn đề nằm ở giao thức đồng bộ, không phải ở việc ánh xạ có thành công hay không.

## 18. Chẩn đoán và xử lý sự cố

| Triệu chứng | Khả năng liên quan | Hướng kiểm tra |
| --- | --- | --- |
| Bộ nhớ tăng mạnh sau khi tạo nhiều process con | Nhiều trang bị ghi nên COW tạo bản riêng | Theo dõi private dirty, số page fault và workload ghi |
| RSS cộng theo process lớn hơn RAM thực tế dùng | Các trang shared bị tính trong RSS của nhiều tiến trình | Xem PSS, shared/private và số liệu toàn host |
| Dữ liệu thay đổi ở tiến trình khác ngoài dự kiến | Vùng shared memory hoặc aliasing | Kiểm tra mapping, quyền ghi và ai có thể sửa |
| Hai process ghi đè trạng thái nhau | Thiếu đồng bộ trong shared memory | Kiểm tra mutex/atomic, critical section và memory ordering |
| Page fault tăng sau khi fork/snapshot | COW fault khi trang bị ghi lần đầu | Xem số trang bị dirty, độ phân tán ghi và chi phí copy |
| Tiến trình bị treo khi dùng shared memory | Lock bị giữ, protocol chờ sai hoặc owner chết | Kiểm tra trạng thái lock, timeout và phục hồi owner |
| Dữ liệu riêng bị lộ giữa các tiến trình | Ánh xạ/quyền hoặc vùng chia sẻ cấu hình sai | Kiểm tra page permissions, identity và quyền mở shared region |

### Quy trình điều tra

1. Xác định dữ liệu đang nằm trong private mapping, shared mapping hay vùng COW.
2. Kiểm tra tiến trình nào tạo vùng nhớ, tiến trình nào mở/ánh xạ và với quyền gì.
3. Xác định page fault là demand paging, COW fault hay truy cập không hợp lệ.
4. Đo RSS, private dirty, shared pages và PSS thay vì chỉ xem tổng VIRT.
5. Kiểm tra đồng bộ và thứ tự truy cập nếu nhiều tiến trình cùng ghi.
6. Kiểm tra vòng đời: vùng chia sẻ có bị đóng/thu hồi khi một tiến trình vẫn dùng không?
7. Thử tái hiện với workload chỉ đọc và workload ghi để tách chi phí COW.

## 19. Checklist thiết kế

- [ ] Xác định dữ liệu nào cần riêng theo tiến trình và dữ liệu nào cần chia sẻ.
- [ ] Chọn cơ chế chia sẻ phù hợp: shared memory, mapping tệp, IPC khác hoặc dịch vụ dữ liệu.
- [ ] Xác định quyền đọc/ghi và danh tính được phép ánh xạ vùng chia sẻ.
- [ ] Định nghĩa giao thức đồng bộ cho mọi dữ liệu có thể được ghi đồng thời.
- [ ] Xác định chủ sở hữu và vòng đời của shared region.
- [ ] Xử lý trường hợp tiến trình chết giữa thao tác hoặc đang giữ lock.
- [ ] Đánh giá mức độ ghi để ước lượng lợi ích và chi phí COW.
- [ ] Kiểm tra áp lực RAM khi nhiều trang bị copy-on-write.
- [ ] Dùng chỉ số bộ nhớ phân biệt private và shared khi giám sát.
- [ ] Kiểm thử trên hệ điều hành và runtime mục tiêu, không giả định mọi nền tảng dùng cùng cách hiện thực.

## 20. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu chính xác |
| --- | --- |
| «Mỗi tiến trình có RAM vật lý riêng hoàn toàn.» | Mỗi tiến trình có không gian địa chỉ riêng; các trang vật lý có thể được chia sẻ hoặc COW. |
| «Cùng địa chỉ ảo nghĩa là cùng dữ liệu.» | Ánh xạ của mỗi tiến trình có thể trỏ tới trang vật lý khác nhau. |
| «Địa chỉ ảo khác nhau nghĩa là dữ liệu riêng.» | Nhiều địa chỉ ảo có thể ánh xạ tới cùng trang vật lý. |
| «Private mapping luôn có bản sao vật lý ngay lập tức.» | Một số hệ thống dùng COW và chỉ tạo trang riêng khi ghi. |
| «COW không bao giờ sao chép dữ liệu.» | COW trì hoãn sao chép; thao tác ghi có thể tạo bản sao trang. |
| «Một page fault luôn là lỗi nghiêm trọng.» | Page fault có thể là cơ chế bình thường để nạp trang hoặc xử lý COW. |
| «Shared memory tự đồng bộ các thao tác ghi.» | Cần lock, atomic, semaphore hoặc protocol phù hợp. |
| «Shared memory luôn nhanh hơn mọi IPC.» | Chi phí đồng bộ, tranh chấp, cache và quản lý vòng đời vẫn có thể đáng kể. |
| «COW luôn tiết kiệm RAM.» | Nếu phần lớn trang đều bị ghi, cuối cùng vẫn phải tạo nhiều bản sao. |
| «RSS của các process có thể cộng để tính RAM duy nhất.» | Trang shared có thể bị tính lặp; cần xem PSS và private/shared. |
| «COW bộ nhớ và deep copy là cùng một khái niệm.» | COW ở cấp trang trì hoãn tách vùng nhớ; deep copy nói về cấu trúc dữ liệu được sao chép. |

## 21. Tự kiểm tra

**Câu 1.** Hai tiến trình có cùng địa chỉ ảo `0x500000`. Có thể kết luận chúng đang truy cập cùng một trang vật lý không?

**Câu 2.** Hai tiến trình ánh xạ cùng một shared memory tại hai địa chỉ ảo khác nhau. Chúng có thể nhìn thấy thay đổi của nhau không?

**Câu 3.** Sau khi tạo tiến trình con theo cơ chế COW, nếu cả cha và con chỉ đọc các trang dữ liệu thì có cần sao chép toàn bộ ngay không?

**Câu 4.** Tiến trình A ghi vào một trang đang được chia sẻ theo COW. Điều gì thường xảy ra trước khi chỉ thị ghi tiếp tục?

**Câu 5.** Vì sao shared memory cần mutex hoặc atomic khi nhiều tiến trình cùng cập nhật counter?

**Câu 6.** Một tiến trình có RSS 100 MiB, trong đó 60 MiB là trang chia sẻ. Nếu cộng RSS của bốn tiến trình tương tự, có thể kết luận chúng dùng 400 MiB RAM vật lý riêng không?

**Câu 7.** Một tiến trình ghi vào private file mapping. Theo ngữ nghĩa private mapping dùng COW, thay đổi đó có nhất thiết ghi vào file gốc không?

**Câu 8.** Một hệ thống tạo snapshot bộ nhớ nhưng workload sau đó ghi vào hầu hết trang. Lợi ích COW sẽ thay đổi thế nào?

### Gợi ý đáp án

1. **Không.** Cần kiểm tra bảng ánh xạ; cùng địa chỉ ảo có thể trỏ tới trang vật lý khác nhau trong mỗi tiến trình.
2. **Có.** Nếu cả hai ánh xạ cùng một vùng chia sẻ, thay đổi có thể được quan sát qua ánh xạ kia, theo quy tắc đồng bộ và nhất quán bộ nhớ.
3. **Không nhất thiết.** Các trang có thể tiếp tục được chia sẻ; COW chỉ tách trang khi có thao tác ghi cần bản riêng.
4. CPU phát sinh page fault; hệ điều hành xác nhận trường hợp COW, cấp trang mới, sao chép nội dung và cập nhật ánh xạ/quyền ghi.
5. Vì thao tác đọc-sửa-ghi có thể bị xen kẽ, gây lost update hoặc trạng thái không nhất quán; mutex/atomic thiết lập quy tắc phối hợp.
6. **Không.** RSS có thể tính lặp trang chia sẻ trong mỗi tiến trình; cần xem PSS, private pages và số liệu toàn hệ thống.
7. **Không nhất thiết.** Với ngữ nghĩa private mapping, thay đổi được giữ riêng cho tiến trình và không làm thay đổi file nguồn như shared mapping.
8. Lợi ích giảm vì nhiều trang phải được sao chép; chi phí COW chuyển thành cấp phát và copy trang, có thể gần với sao chép ngay.

## 22. Ghi nhớ

Khi phân tích một vùng nhớ, hãy hỏi:

1. **Không gian địa chỉ nào đang dùng vùng này?** Địa chỉ ảo của tiến trình nào?
2. **Ánh xạ tới đâu?** Trang vật lý riêng, trang dùng chung hay trang đang được chia sẻ theo COW?
3. **Ai có quyền đọc/ghi?** Quyền ánh xạ và danh tính có phù hợp không?
4. **Khi ghi thì chuyện gì xảy ra?** Ghi trực tiếp vùng chung, thay đổi bản riêng hay phát sinh COW fault?
5. **Ai đồng bộ và quản lý vòng đời?** Lock, atomic, owner và quy tắc thu hồi đã rõ chưa?

Bộ nhớ riêng giúp cách ly trạng thái giữa tiến trình; shared memory cho phép trao đổi dữ liệu qua một vùng được thiết lập có chủ đích; copy-on-write trì hoãn việc tách trang cho tới khi có bên cần ghi. COW có thể giảm chi phí sao chép ban đầu, nhưng không loại bỏ chi phí ghi và cần được đánh giá theo workload thực tế.

Đối với **runtime của chương trình và phần mềm nói chung**, hiểu ba cơ chế này giúp giải thích vì sao nhiều tiến trình có thể dùng chung một phần RAM mà vẫn có trạng thái riêng, vì sao tạo tiến trình con không nhất thiết sao chép ngay toàn bộ dữ liệu, và vì sao shared memory cần đồng bộ cũng như kiểm soát quyền. Đây là nền tảng để phân tích cách hệ điều hành, runtime và chương trình phối hợp quản lý bộ nhớ.
