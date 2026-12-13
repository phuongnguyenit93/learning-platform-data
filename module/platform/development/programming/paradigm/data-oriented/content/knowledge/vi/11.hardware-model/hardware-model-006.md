# Địa chỉ ảo, trang nhớ và vai trò của TLB

Trong **DATA_ORIENTED_PROGRAMMING**, hiệu năng không chỉ phụ thuộc số phép toán mà còn phụ thuộc cách dữ liệu được đặt trong bộ nhớ và cách CPU truy cập dữ liệu đó. Khi chương trình đọc một phần tử mảng, CPU không nhất thiết sử dụng ngay một địa chỉ vật lý của RAM: phần lớn hệ điều hành và bộ xử lý hiện đại cung cấp **bộ nhớ ảo**, chia không gian địa chỉ thành **trang** và dùng **TLB** để tăng tốc phép dịch địa chỉ. Hiểu cơ chế này giúp giải thích vì sao hai thuật toán có cùng độ phức tạp tính toán vẫn có thể chênh lệch đáng kể về thời gian thực thi.

Bài này thuộc chương **Mô hình phần cứng**, trong module **DATA_ORIENTED_PROGRAMMING**: biểu diễn rõ hợp đồng và quyền sở hữu dữ liệu, giảm trạng thái biến đổi không cần thiết, tách xử lý khỏi biểu diễn dữ liệu, đồng thời đánh giá bố trí bộ nhớ, tính cục bộ, ECS, xử lý theo lô và SIMD bằng số đo thực tế. Trọng tâm ở đây là cách **địa chỉ ảo → trang → bảng trang → TLB → địa chỉ vật lý** liên hệ tới những quyết định thiết kế dữ liệu đó.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt **địa chỉ ảo** của tiến trình, **địa chỉ vật lý**, **khung trang** và **trang nhớ**.
- Tách địa chỉ thành **số trang ảo** (*virtual page number, VPN*) và **độ lệch trong trang** (*page offset*), thực hiện phép tính với kích thước trang minh họa.
- Giải thích **bảng trang** (*page table*) và vai trò của **MMU** (*Memory Management Unit*) trong ánh xạ, bảo vệ truy cập.
- Trình bày **TLB** (*Translation Lookaside Buffer*) là bộ nhớ đệm cho thông tin dịch địa chỉ, và phân biệt **TLB miss**, **cache miss** với **page fault**.
- Giải thích vì sao kiểu truy cập tuần tự, nhảy bước lớn, truy cập ngẫu nhiên và kích thước *working set* có thể tác động tới TLB.
- Đánh giá các giải pháp như chia lô, cải thiện locality, chỉ số liên tiếp, trang lớn và bố trí AoS/SoA theo bối cảnh thực tế, thay vì khẳng định một cách tổ chức luôn nhanh hơn.

## 2. Vì sao tồn tại địa chỉ ảo?

Một chương trình có thể nhìn thấy một không gian địa chỉ hợp lý gồm mã lệnh, ngăn xếp (*stack*), vùng cấp phát động (*heap*) và vùng ánh xạ tệp. Nó thường không cần biết vị trí thật của từng byte trong RAM. **Địa chỉ ảo** là địa chỉ mà CPU sử dụng trong ngữ cảnh của một không gian địa chỉ; hệ điều hành cùng phần cứng quản lý ánh xạ tới trang vật lý hoặc trạng thái chưa có trang vật lý tương ứng.

Ví dụ, hai tiến trình có thể cùng sử dụng địa chỉ ảo mang giá trị số `0x1000` nhưng ánh xạ tới các trang vật lý khác nhau. Một tiến trình không được tự ý đọc bộ nhớ riêng của tiến trình khác chỉ nhờ biết cùng địa chỉ ảo; **quyền truy cập** được kiểm tra theo cấu hình ánh xạ và cơ chế bảo vệ của hệ thống.

Các lợi ích quan trọng:

1. **Cô lập và bảo vệ:** trang có thể có quyền đọc, ghi, thực thi hoặc bị cấm truy cập; chi tiết tùy kiến trúc và hệ điều hành.
2. **Định vị linh hoạt:** vùng địa chỉ ảo liên tiếp không nhất thiết được hỗ trợ bằng các khung vật lý liên tiếp; hệ điều hành có thể sắp đặt trang vật lý khác nhau.
3. **Chia sẻ có kiểm soát:** nhiều tiến trình có thể ánh xạ cùng một vùng vật lý khi giao thức hệ điều hành cho phép, ví dụ thư viện chia sẻ hoặc ánh xạ bộ nhớ chung.
4. **Quản lý bộ nhớ theo nhu cầu:** một vùng địa chỉ có thể được dành trước và chỉ được cấp trang vật lý khi truy cập; một số hệ thống cũng có thể đưa nội dung trang ra vùng lưu trữ phụ theo chính sách quản lý bộ nhớ.

**Không phải mọi địa chỉ ảo đều có trang vật lý hợp lệ tại mọi thời điểm.** Truy cập một địa chỉ không được ánh xạ, vi phạm quyền hoặc cần hệ điều hành cấp/phục hồi trang có thể sinh **page fault**. Tùy nguyên nhân, hệ điều hành có thể xử lý rồi cho lệnh tiếp tục, hoặc báo lỗi tới chương trình.

## 3. Trang nhớ và khung trang: cách chia không gian địa chỉ

Hãy hình dung không gian địa chỉ ảo được chia thành các khối có kích thước cố định gọi là **trang ảo** (*virtual page*); RAM được xét thành các **khung trang vật lý** (*physical frame*) có kích thước tương ứng. Trong ví dụ này, ta giả định mỗi trang chứa **4 KiB = 4096 byte**, một kích thước phổ biến nhưng **không phải hằng số của mọi nền tảng hay mọi ánh xạ**.

Với một địa chỉ ảo `VA` và kích thước trang `P`:

```text
VPN    = floor(VA / P)
offset = VA mod P
```

Khi `P = 4096 = 2^12`, độ lệch trong trang sử dụng 12 bit thấp của địa chỉ. Bảng trang ánh xạ `VPN` sang **số khung trang vật lý** (*physical frame number, PFN*); địa chỉ vật lý có thể được mô tả bằng:

```text
PA = PFN × P + offset
```

Ở mô hình trang cùng kích thước, **offset được giữ nguyên** khi chuyển từ trang ảo sang khung vật lý; phần chọn khung thay đổi.

### Ví dụ tính bằng số

Giả sử một lệnh muốn đọc địa chỉ ảo `VA = 0x12345`, kích thước trang `0x1000` (4096 byte):

- `VPN = 0x12` (18 ở hệ thập phân).
- `offset = 0x345` (837 byte).
- Bảng trang giả định ánh xạ `VPN = 0x12` tới `PFN = 0x9A`.
- Địa chỉ vật lý tương ứng là `PA = 0x9A000 + 0x345 = 0x9A345`.

```text
Địa chỉ ảo VA       0x12345
                   ┌──────────┬───────────┐
                   │ VPN=0x12 │ off=0x345 │
                   └────┬─────┴─────┬─────┘
                        │           │
                    bảng trang      │ giữ nguyên
                        ▼           │
                   PFN=0x9A         │
                        └──────┬────┘
                               ▼
Địa chỉ vật lý PA             0x9A345
```

Đây là một phép tính minh họa, **không phải địa chỉ thật được đọc từ JavaScript hoặc hệ điều hành**. Trên các CPU thực, không gian địa chỉ có thể dùng nhiều mức bảng trang, các cỡ trang khác nhau và các tầng dịch bổ sung khi chạy máy ảo.

## 4. Bảng trang và MMU thực hiện công việc gì?

**Bảng trang** là cấu trúc dữ liệu mô tả ánh xạ và thuộc tính các trang. **MMU** là bộ phận phần cứng tham gia dịch địa chỉ và áp dụng kiểm tra quyền. Một mục ánh xạ có thể chứa thông tin như:

| Thông tin | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Trang ảo / đường dẫn tra cứu | Xác định vùng địa chỉ ảo đang truy cập | Trang `VPN = 0x12` |
| Khung trang vật lý | Chỉ ra nơi dữ liệu được đặt nếu ánh xạ hợp lệ và có trang cư trú | `PFN = 0x9A` |
| Tình trạng hợp lệ/hiện diện | Cho biết phép ánh xạ có thể được sử dụng ngay không | Trang hiện diện hoặc cần được xử lý |
| Quyền truy cập | Cho phép/không cho phép đọc, ghi hoặc thực thi | Trang mã thường không cần quyền ghi |
| Thuộc tính bổ sung | Các bit phục vụ theo dõi, quản lý hoặc chính sách kiến trúc | Đã truy cập, đã ghi bẩn, thuộc tính bộ nhớ... |

Một bảng trang phẳng có một mục cho mọi trang ảo có thể rất lớn nếu không gian địa chỉ rộng và thưa. Vì vậy, nhiều kiến trúc dùng **bảng trang nhiều mức** (*multi-level page tables*): mỗi bước chọn một mục để dẫn tới mức tiếp theo; chỉ những phần cần thiết của cấu trúc phải được tạo. Một số hệ thống/kiến trúc còn hỗ trợ mô hình bảng khác. **Không nên suy ra số mức bảng trang từ tên ngôn ngữ lập trình**; nó phụ thuộc phần cứng, chế độ địa chỉ và hệ điều hành.

Việc đi qua bảng trang để tìm ánh xạ có thể cần **nhiều lần truy cập bộ nhớ**. Nếu CPU phải thực hiện việc này cho mọi lệnh tải/lưu, chi phí sẽ rất lớn. Đây là lý do **TLB** có vai trò quan trọng.

## 5. TLB là gì, cache cái gì và hoạt động ra sao?

**Translation Lookaside Buffer (TLB)** là bộ nhớ đệm nhỏ, chuyên dụng cho **thông tin dịch địa chỉ**; nó không phải cache chứa chính toàn bộ dữ liệu ứng dụng. Theo mô hình đơn giản, TLB giữ các mục dạng:

```text
(ngữ cảnh không gian địa chỉ, VPN, cỡ trang) -> (PFN, quyền, thuộc tính)
```

“Ngữ cảnh” rất quan trọng: cùng một VPN ở hai tiến trình không nhất thiết ánh xạ cùng PFN. Phần cứng/hệ điều hành sử dụng các cơ chế như thẻ định danh không gian địa chỉ (*ASID/PCID*, tùy kiến trúc) và việc vô hiệu hóa các mục cũ để không nhầm ánh xạ giữa các tiến trình.

```mermaid
flowchart TD
    A["CPU phát sinh địa chỉ ảo"] --> B["Tra TLB theo trang/ngữ cảnh"]
    B -->|"TLB hit"| C["Có thông tin ánh xạ và quyền"]
    B -->|"TLB miss"| D["Tra cứu bảng trang<br/>page-table walk"]
    D -->|"Ánh xạ hợp lệ"| E["Đưa thông tin dịch vào TLB"]
    D -->|"Không có ánh xạ dùng được<br/>hoặc vi phạm quyền"| F["Page fault / xử lý ngoại lệ"]
    E --> C
    C --> G["Xác định địa chỉ vật lý<br/>và thực hiện truy cập"]
```

Đây là sơ đồ **khái niệm**. Trên phần cứng thật, một phần tra cứu cache dữ liệu và TLB có thể chồng lấp; các cấp TLB và cơ chế *page walk* khác nhau theo CPU. Trên nhiều kiến trúc thông dụng, phần cứng tự đi bảng trang khi TLB miss, còn hệ điều hành quản lý các bảng; trên những kiến trúc khác, phần mềm có thể tham gia xử lý miss. Không nên coi mọi CPU đều có một trình tự tuần tự giống hệt sơ đồ.

**TLB hit:** đã có bản dịch phù hợp, không cần thực hiện lại toàn bộ quá trình tra cứu bảng trang chỉ để xác định ánh xạ này. Sau đó, dữ liệu vẫn có thể phải được tìm trong các cấp cache hoặc RAM.

**TLB miss:** TLB không có bản dịch cần dùng. Nếu trang đã có ánh xạ hợp lệ, CPU có thể thực hiện *page-table walk*, nạp thông tin dịch rồi tiếp tục. **TLB miss không đồng nghĩa page fault**, và càng không có nghĩa tự động đọc dữ liệu từ ổ đĩa.

**Page fault:** truy cập cần hệ điều hành hoặc cơ chế ngoại lệ xử lý vì trạng thái ánh xạ/quyền không cho phép hoàn thành bình thường theo đường dịch hiện tại. Trường hợp được xử lý có thể là cấp trang mới, copy-on-write, phục hồi trang đã bị đẩy ra lưu trữ; cũng có thể là vi phạm quyền hoặc địa chỉ không hợp lệ và dẫn đến lỗi chương trình. **Không phải page fault nào cũng đòi hỏi đọc đĩa.**

## 6. TLB, cache dữ liệu và page fault khác nhau như thế nào?

Ba khái niệm thường bị trộn lẫn khi nói về chương trình “chậm vì bộ nhớ”:

| Cơ chế | Đơn vị/đối tượng chính | Trường hợp miss hoặc lỗi | Hệ quả |
| --- | --- | --- | --- |
| **TLB** | Bản dịch trang ảo → khung vật lý (kèm ngữ cảnh/quyền) | Không có bản dịch phù hợp trong TLB | Cần tra bảng trang hoặc cơ chế xử lý thích hợp |
| **CPU data cache** | Dòng cache (*cache line*) chứa dữ liệu và một số metadata | Dòng dữ liệu yêu cầu không có ở cấp cache đang xét | Có thể tìm ở cache cấp tiếp theo hoặc truy cập bộ nhớ |
| **Page fault** | Trạng thái ánh xạ và bảo vệ của trang | Truy cập không thể hoàn tất bình thường theo ánh xạ/quyền hiện có | Cần xử lý ngoại lệ, có thể hoàn tất hoặc báo lỗi |

Ví dụ, chương trình duyệt tuần tự một mảng lớn. TLB có thể **hit** cho nhiều phần tử cùng trang, nhưng CPU cache vẫn **miss** khi cần dòng cache mới. Ngược lại, một trang mới được chạm tới có thể gây **TLB miss** trong khi dữ liệu của một địa chỉ khác vẫn đang nằm ở cache. Việc dịch địa chỉ và tìm dữ liệu có tương tác ở mức vi kiến trúc, song chúng giải quyết **hai loại thông tin khác nhau**.

Ta cũng cần phân biệt:

- **TLB miss nhưng không page fault:** bản dịch nằm trong bảng trang và trang vật lý đang hiện diện.
- **Page fault nhỏ (*minor fault*)** theo cách phân loại của hệ điều hành: hệ điều hành giải quyết mà không cần lấy nội dung trang từ thiết bị lưu trữ, ví dụ cấp trang mới hoặc thiết lập một ánh xạ đã sẵn có.
- **Page fault lớn (*major fault*)** theo cách phân loại thường dùng: cần I/O để lấy nội dung trang từ lưu trữ. Chi tiết cách thống kê có thể khác giữa hệ điều hành.
- **Lỗi bảo vệ:** trang có ánh xạ nhưng phép truy cập (chẳng hạn ghi vào vùng chỉ đọc) không được phép; đây không phải lỗi “thiếu cache”.

Một phép đo chỉ ghi nhận **số cache miss** không đủ chứng minh nút thắt do TLB; một phép đo chỉ đếm **page fault** cũng không phản ánh mọi chi phí dịch địa chỉ.

## 7. TLB reach: bao nhiêu dữ liệu có thể được ánh xạ cùng lúc?

Một cách ước lượng đơn giản là **TLB reach**: dung lượng vùng nhớ mà số mục TLB đang xét có thể biểu diễn nếu mỗi mục dùng cùng kích thước trang. Công thức mô hình:

```text
TLB reach = số mục dịch trang × kích thước trang
```

Giả sử một TLB dữ liệu minh họa có **64 mục**, và mỗi mục dịch một trang **4 KiB**:

```text
64 × 4 KiB = 256 KiB
```

Nếu cũng 64 mục nhưng dùng trang **2 MiB**:

```text
64 × 2 MiB = 128 MiB
```

Các con số trên chỉ để **minh họa phép tính**, không phải thông số bảo đảm của máy đang dùng. CPU thật có thể có nhiều cấp TLB, tập mục hỗ trợ kích thước trang khác nhau, cách tổ chức theo tập (*set associativity*) và chính sách thay thế. Do đó, vùng nhớ thực tế được dịch hiệu quả phụ thuộc cả cách truy cập lẫn cấu trúc TLB; một phép nhân không dự đoán chính xác tỷ lệ miss.

**Working set theo trang** là tập các trang mà một giai đoạn xử lý thường xuyên đụng tới. Nếu giai đoạn này liên tục truy cập dữ liệu trải trên nhiều trang hơn số bản dịch được giữ hiệu quả trong TLB, chương trình có thể phải tra bảng trang thường xuyên. Ngược lại, nếu ta xử lý nhiều phần tử trong **cùng một trang trước khi sang trang tiếp theo**, cùng bản dịch có thể được tái sử dụng.

### Ví dụ với mảng số

Với một mảng `Float64Array`, mỗi phần tử là 8 byte. **Nếu** giả định vùng dữ liệu bắt đầu đúng ranh giới trang 4096 byte và chỉ xét payload mảng:

- Một trang chứa `4096 / 8 = 512` phần tử.
- `1.048.576` phần tử chiếm `8.388.608` byte = **8 MiB** = **2048 trang**.
- Duyệt tuần tự 512 phần tử trong cùng trang có cơ hội tái sử dụng bản dịch trang và những dòng cache liên tiếp.
- Duyệt theo các chỉ số cách nhau `512` phần tử sẽ nhảy khoảng **một trang** mỗi bước; nếu vòng truy cập quay đi quay lại trên hàng nghìn trang, áp lực TLB có thể tăng.

Trong chương trình thực, vị trí bắt đầu của payload có thể **không căn đúng ranh giới trang**, và runtime có thể thêm phần quản lý bên ngoài payload. Vì vậy, đây là mô hình lý thuyết để hiểu kiểu truy cập, không phải phép đếm TLB miss thực tế của JavaScript.

## 8. Thực hành tính trang bằng TypeScript

JavaScript và TypeScript không cho code ứng dụng thông thường biết trực tiếp địa chỉ ảo/vật lý của từng phần tử mảng. Ta vẫn có thể viết mô hình toán học cho một vùng nhớ **giả lập** để tính VPN, offset và lượng trang mà một mẫu truy cập có thể chạm tới.

### 8.1. Chia địa chỉ thành trang và offset

Dùng `bigint` để tránh mất chính xác khi biểu diễn địa chỉ lớn hơn phạm vi số nguyên an toàn của `number`. Đoạn mã sau là **mô phỏng địa chỉ**, không yêu cầu quyền truy cập bộ nhớ vật lý:

```ts
type AddressParts = Readonly<{
  vpn: bigint;
  offset: bigint;
}>;

function splitVirtualAddress(
  virtualAddress: bigint,
  pageSize: bigint
): AddressParts {
  if (virtualAddress < 0n) {
    throw new RangeError("Địa chỉ ảo phải không âm");
  }
  if (pageSize <= 0n || (pageSize & (pageSize - 1n)) !== 0n) {
    throw new RangeError("Kích thước trang phải là lũy thừa của 2");
  }
  return {
    vpn: virtualAddress / pageSize,
    offset: virtualAddress % pageSize,
  };
}

const pageSize = 4096n;
const parts = splitVirtualAddress(0x12345n, pageSize);
console.log(parts.vpn.toString(16));    // "12"
console.log(parts.offset.toString(16)); // "345"

const simulatedPfn = 0x9An;
const physicalAddress = simulatedPfn * pageSize + parts.offset;
console.log(physicalAddress.toString(16)); // "9a345"
```

Chúng ta chỉ thực hiện phép tính trên số nguyên. Bản dịch `0x12 → 0x9A` được **giả định** có sẵn; code không truy cập bảng trang thật. Trên môi trường ảo hóa, còn có thể có thêm giai đoạn dịch từ địa chỉ vật lý của máy khách sang địa chỉ vật lý của máy chủ; ví dụ này cố ý không mô hình hóa tầng đó.

### 8.2. So sánh số trang được chạm bởi hai mẫu truy cập

```ts
function pagesTouched(
  firstAddress: bigint,
  elementSize: bigint,
  indices: readonly number[],
  pageSize: bigint
): bigint[] {
  if (elementSize <= 0n) throw new RangeError("elementSize phải dương");

  const pages = new Set<bigint>();
  for (const index of indices) {
    if (!Number.isSafeInteger(index) || index < 0) {
      throw new RangeError("index phải là số nguyên không âm");
    }
    const address = firstAddress + BigInt(index) * elementSize;
    pages.add(splitVirtualAddress(address, pageSize).vpn);
  }
  return [...pages].sort((a, b) => a < b ? -1 : a > b ? 1 : 0);
}

// Vùng giả lập căn trang, phần tử 8 byte.
const sequential = Array.from({ length: 512 }, (_, i) => i);
const strided = Array.from({ length: 512 }, (_, i) => i * 512);

const pagesSequential = pagesTouched(0n, 8n, sequential, 4096n);
const pagesStrided = pagesTouched(0n, 8n, strided, 4096n);

console.log(pagesSequential.length); // 1 trang
console.log(pagesStrided.length);    // 512 trang
```

Hai mẫu truy cập đều đọc **512 phần tử**, nhưng trong mô hình trên một mẫu đụng **1 trang** và mẫu kia đụng **512 trang**. Đây là khác biệt **lượng trang tiếp xúc**, **không phải phép đo số TLB miss**. Một cache hoặc TLB có thể đã giữ sẵn bản dịch; đồng thời mức độ tái sử dụng và thứ tự lặp qua các chỉ số còn quyết định áp lực thực tế.

Mô hình giả sử mỗi phần tử có kích thước 8 byte và không vượt ranh giới trang. Khi phần tử lớn hơn hoặc truy cập trải qua nhiều byte, việc tính số trang cần xét cả **khoảng byte được truy cập**, không chỉ địa chỉ đầu của phần tử.

## 9. Từ cơ chế phần cứng tới thiết kế dữ liệu

**Tính cục bộ theo không gian** (*spatial locality*) nghĩa là truy cập các địa chỉ gần nhau trong một khoảng thời gian; **tính cục bộ theo thời gian** (*temporal locality*) nghĩa là truy cập lại dữ liệu gần đây. Hai ý tưởng này có ích cho cache dữ liệu **và** khả năng tái sử dụng bản dịch trang ở TLB, nhưng không bảo đảm tăng tốc nếu thuật toán và thời gian thực thi bị giới hạn bởi yếu tố khác.

Xem một tập bản ghi cảm biến:

```ts
type Reading = Readonly<{
  sensorId: string;
  temperature: number;
  humidity: number;
  timestampMs: number;
}>;

// AoS: mỗi phần tử là một object chứa đủ trường.
const readings: readonly Reading[] = [
  { sensorId: "S-1", temperature: 21.5, humidity: 65, timestampMs: 1 },
  { sensorId: "S-2", temperature: 22.0, humidity: 61, timestampMs: 2 },
];

// SoA: gom riêng cột số thường được quét.
const temperatures = new Float64Array([21.5, 22.0]);
```

Nếu bước xử lý chỉ tính trung bình nhiệt độ cho hàng triệu bản ghi, cột `Float64Array` có payload số liên tiếp, thường có cơ hội tận dụng cache, giảm truy cập object không liên quan và tuần tự đi qua ít vùng nhớ hơn. Một mảng object JavaScript có thể gồm nhiều tham chiếu tới các object phân tán; **không được giả định** tất cả trường của mọi object nằm liên tiếp theo thứ tự mảng.

Tuy nhiên, **SoA không tự làm giảm số trang phải dùng trong mọi công việc**. Nếu mỗi phép xử lý cần `sensorId`, `humidity`, `temperature` và `timestampMs` cùng lúc, việc duyệt qua nhiều cột có thể làm tăng số dòng cache hoặc trang được chạm. Việc chuyển đổi AoS → SoA còn có chi phí cấp phát/sao chép. Thiết kế phải căn cứ **phép toán thực sự nóng** và số đo.

### Ba chiến lược cần phân biệt

| Chiến lược | Tác động tiềm năng | Đánh đổi và điều kiện |
| --- | --- | --- |
| **Quét tuần tự, xử lý theo khối (*blocking/tiling*)** | Tăng tái sử dụng dữ liệu và bản dịch của vùng đang xử lý | Kích thước khối phụ thuộc cache, TLB, thuật toán và khả năng song song |
| **Bố trí dữ liệu theo trường cần dùng** | Giảm đọc các trường không liên quan; cải thiện tính liên tiếp cho vòng lặp | Có chi phí chuyển đổi, đồng bộ index và có thể làm truy vấn kiểu khác chậm hơn |
| **Giảm tập trang đang hoạt động** | Có cơ hội giảm TLB miss khi truy cập lặp lại trên working set | Cần tránh chỉ giảm số trang nhưng làm tăng công việc tính toán hoặc I/O khác |

**ECS (Entity Component System).** Nhiều thiết kế ECS lưu component của các thực thể theo nhóm hoặc mảng liên tiếp để hệ thống quét `Position`, `Velocity` nhanh hơn. Đây là một cách chọn bố trí bộ nhớ theo phép xử lý. Lợi ích có thể đến từ cache và việc giảm truy cập rời rạc, **không chỉ từ TLB**. Nếu hệ thống liên tục đi theo con trỏ sang object ở những trang khác, TLB/cache có thể chịu chi phí cao hơn tùy kích thước working set.

**Batch processing.** Khi xử lý một lô, có thể gom các bản ghi liên quan và xử lý đủ dữ liệu trong cùng khối trước khi chuyển khối. Nhưng nếu dữ liệu bị chia sẻ/mutable giữa nhiều worker, còn phải có hợp đồng quyền sở hữu hoặc đồng bộ; cải thiện locality không thay thế an toàn dữ liệu.

**SIMD.** Phép tính vector trên các mảng số liên tiếp có thể giảm chi phí trên mỗi phần tử khi công cụ thực thi hỗ trợ. SIMD và TLB giải quyết vấn đề khác nhau: SIMD thực hiện nhiều phép toán bằng một số lệnh ít hơn, còn TLB giúp giảm chi phí dịch địa chỉ. Một vòng SIMD vẫn có thể chậm nếu liên tục truy cập dữ liệu ở những trang rời rạc.

## 10. Trang lớn (*huge pages*) có giải quyết mọi TLB miss không?

Nhiều hệ thống hỗ trợ **trang lớn hơn trang cơ sở**, ví dụ 2 MiB thay vì 4 KiB trên một số cấu hình x86-64. Giữ cùng dung lượng dữ liệu, trang lớn có thể làm **giảm số bản dịch trang cần thiết** và tăng khả năng bao phủ địa chỉ của TLB. Điều này đặc biệt đáng cân nhắc khi làm việc trên một vùng nhớ lớn và truy cập thường xuyên.

Tuy nhiên, trang lớn có chi phí và điều kiện:

- Có thể gây **lãng phí dung lượng trong một trang** khi dữ liệu nhỏ hoặc phân mảnh, và hạn chế cách cấp phát/thu hồi từng phần.
- Hệ điều hành, runtime, cấu hình quyền truy cập và cơ chế cấp phát quyết định trang lớn có thực sự được sử dụng hay không; ứng dụng không nhất thiết điều khiển trực tiếp.
- Việc cấp phát, thu hồi, di chuyển hoặc gộp/tách trang lớn có thể tạo thêm chi phí; trong một số môi trường, chính sách tự động cho trang lớn có các đánh đổi về độ trễ.
- TLB cho các cỡ trang khác nhau có thể có dung lượng/số mức khác nhau; **không thể** chỉ thay 4 KiB bằng 2 MiB trong một công thức rồi khẳng định tốc độ sẽ tăng đúng tỷ lệ.

Đừng bật trang lớn chỉ vì thấy mảng lớn. Trước hết phải xác định workload gặp áp lực dịch địa chỉ, đo trước/sau và kiểm tra ảnh hưởng tới bộ nhớ, page fault, thời gian cấp phát cũng như độ trễ cuối.

## 11. Chuyển ngữ cảnh, thay đổi ánh xạ và tính nhất quán của TLB

Hệ điều hành có thể chuyển CPU từ tiến trình này sang tiến trình khác. Vì cùng một địa chỉ ảo trong hai tiến trình có thể có ý nghĩa khác nhau, các bản dịch TLB không được sử dụng nhầm ngữ cảnh. Cơ chế **ASID/PCID** (tùy nền tảng) cho phép gắn định danh không gian địa chỉ với mục dịch để giảm nhu cầu xóa toàn bộ TLB khi chuyển ngữ cảnh, nhưng không có nghĩa mọi bản dịch đều có thể dùng mãi.

Khi hệ điều hành sửa ánh xạ hoặc quyền của trang, các bản dịch đã cache có thể trở nên **cũ**. Hệ thống cần thực hiện quy trình vô hiệu hóa hoặc đồng bộ TLB thích hợp; trên máy nhiều CPU, đôi khi phải yêu cầu các lõi khác vô hiệu hóa bản dịch liên quan (*TLB shootdown*). Đây là một dạng chi phí quản lý bộ nhớ, khác với một lần TLB miss của ứng dụng.

Từ góc nhìn người viết thuật toán:

- Không nên suy ra CPU có bản dịch ổn định chỉ vì đối tượng vẫn ở cùng địa chỉ ảo; hệ điều hành/runtime có thể quản lý ánh xạ theo chính sách của chúng.
- Không thay đổi quyền hoặc ánh xạ bộ nhớ liên tục chỉ để tối ưu một vòng lặp nếu chưa đo chi phí hệ thống tương ứng.
- **Địa chỉ ảo ổn định không đồng nghĩa địa chỉ vật lý ổn định**, và một chương trình quản lý bằng GC có thêm ranh giới quyền sở hữu/bố trí đối tượng do runtime quyết định.

Đối với code Java/JVM hoặc JavaScript, việc cải thiện locality thường bắt đầu từ **dạng dữ liệu và mẫu truy cập**, không phải từ cố gắng tự đọc/sửa bảng trang của hệ điều hành.

## 12. Đo đạc đúng nút thắt thay vì suy đoán

Một số dấu hiệu đáng kiểm tra: xử lý một tập dữ liệu nhỏ rất nhanh nhưng khi dữ liệu vượt khỏi cache/TLB thì độ trễ tăng mạnh; vòng lặp ngẫu nhiên chậm hơn quét tuần tự; hoặc thời gian truy cập dữ liệu chiếm phần lớn tổng thời gian dù phép tính số học đơn giản.

Để kiểm chứng, hãy làm theo các bước:

1. **Xác định workload:** kích thước dữ liệu, tỷ lệ đọc/ghi, thứ tự truy cập, tỷ lệ phần tử lặp lại và số worker đang hoạt động.
2. **Đặt hai biến thể có cùng ý nghĩa:** ví dụ một phép cộng trên dữ liệu liên tiếp và trên những chỉ số truy cập cách trang. Giữ nguyên số phép tính và khối lượng dữ liệu có ích.
3. **Lặp và làm nóng thích hợp:** tách thời gian khởi tạo/giải mã khỏi vòng đo; cân nhắc JIT, GC, prefetch và sự biến động lịch chạy của hệ điều hành.
4. **Đo nhiều chỉ số:** thời gian mỗi lần chạy, throughput, p95/p99 nếu phù hợp, CPU cycles, cache miss, DTLB/ITLB miss hoặc *page walks* **nếu bộ đếm phần cứng và quyền truy cập cho phép**.
5. **Đo thêm page fault và I/O:** nếu có page fault lớn hoặc đang đọc đĩa, nút thắt có thể không phải TLB. Khi dữ liệu vừa được cấp trang lần đầu, minor fault cũng có thể làm sai lệch kết luận.
6. **Kiểm tra tính đúng:** tối ưu bố trí bộ nhớ không được làm đổi hợp đồng dữ liệu, thứ tự kết quả hay an toàn khi xử lý đồng thời.

Các công cụ profiling và tên bộ đếm thay đổi theo hệ điều hành/CPU. Không nên diễn giải mọi bộ đếm tên “TLB miss” là cùng một sự kiện chính xác; một số bộ đếm ghi nhận miss ở một cấp TLB, số lần page walk hoặc các sự kiện gần tương đương. Công cụ có thể cần đặc quyền và bộ đếm có thể bị giới hạn trong môi trường máy ảo.

**Ví dụ benchmark cần thận trọng:** so sánh hai vòng truy cập `Float64Array` bằng JavaScript. Runtime không công khai trang vật lý, JIT có thể tối ưu vòng lặp khác nhau, và GC/lịch hệ thống có thể gây nhiễu. Kết quả thời gian chỉ cho biết **hiệu năng của cấu hình đo**, không trực tiếp chứng minh số TLB miss nếu thiếu bộ đếm tương ứng.

## 13. Kiểm tra kiến thức với các tình huống cụ thể

| Tình huống | Diễn giải đúng |
| --- | --- |
| CPU không có bản dịch trong TLB nhưng bảng trang có ánh xạ hợp lệ | TLB miss, có thể page-table walk; **không nhất thiết page fault** |
| Truy cập trang được cấp theo nhu cầu lần đầu | Có thể sinh page fault để hệ điều hành cấp trang; thường không cần lấy dữ liệu từ đĩa |
| Truy cập vùng chỉ đọc bằng lệnh ghi | Có thể sinh ngoại lệ bảo vệ; không giải thích bằng cache miss |
| Đọc nhiều phần tử nằm trong cùng trang | Có cơ hội dùng lại bản dịch của trang đó |
| Truy cập hàng nghìn trang ngẫu nhiên, lặp đi lặp lại | Có thể tăng áp lực TLB tùy dung lượng và tổ chức TLB |
| Một mảng dùng 8 MiB payload | Số trang cơ sở 4 KiB trong mô hình căn trang là 2048; số miss thật còn phụ thuộc mẫu truy cập |
| Bật trang lớn | Có thể tăng TLB reach nhưng không bảo đảm tăng tốc mọi workload |
| `Float64Array` có phần tử liên tiếp | Payload số liên tiếp, nhưng JavaScript không cho truy cập trực tiếp ánh xạ vật lý hay số TLB miss |
| Hai tiến trình dùng cùng VA `0x1000` | Không có nghĩa cùng một PFN; ngữ cảnh ánh xạ quyết định |
| Cache dữ liệu hit | Không thể tự suy ra “TLB luôn hit”; các bộ nhớ đệm có chức năng và tổ chức khác nhau |

Có thể tự kiểm tra bằng các câu hỏi ngắn:

1. Với trang 4 KiB, địa chỉ `0x2F123` có VPN và offset bằng bao nhiêu?
2. Vì sao TLB miss **không** bắt buộc phải đọc đĩa?
3. Một bộ nhớ đệm 64 bản dịch trang 4 KiB có TLB reach minh họa là bao nhiêu?
4. Nếu vòng lặp chỉ đọc một cột số trong bản ghi lớn, bạn sẽ cân nhắc thay đổi gì ở layout trước khi thử trang lớn?
5. Vì sao một bảng trang đúng vẫn cần cơ chế vô hiệu hóa bản dịch TLB khi quyền truy cập được thay đổi?

**Gợi ý đáp án nhanh:** (1) `VPN = 0x2F`, `offset = 0x123`; (2) một bản dịch có thể vẫn tồn tại hợp lệ trong bảng trang; (3) 256 KiB; (4) cân nhắc quét cột liên tiếp, giảm truy cập rời rạc và đo; (5) bản dịch cũ đã cache không được phép tiếp tục cấp quyền truy cập sai.

## 14. Bài tập vận dụng: chọn layout cho hệ thống phân tích

Một dịch vụ xử lý **2 triệu điểm đo**, mỗi điểm có `timestampMs`, `sensorId`, `temperature` và `humidity`. Phần lớn truy vấn chỉ tính trung bình và ngưỡng của `temperature`, đôi khi cần tổng hợp theo `sensorId`. Hệ thống cần kết quả có thể kiểm tra lại và không được thay đổi dữ liệu nguồn ngoài ý muốn.

1. Mô tả hai kiểu biểu diễn dữ liệu: AoS với các bản ghi đầy đủ và SoA với mảng `Float64Array` cho các trường số. Chỉ rõ quy tắc ánh xạ chỉ số và quyền sở hữu dữ liệu.
2. Tính dung lượng payload của một cột `Float64Array` chứa 2 triệu nhiệt độ. Với trang 4 KiB và giả định payload bắt đầu đúng ranh giới trang, cột này chạm tối thiểu bao nhiêu trang? Nếu không căn trang, kết quả có thể lệch như thế nào?
3. So sánh phép duyệt tuần tự và phép duyệt cách nhau 512 phần tử trong một lô lớn. Giải thích **số trang tiếp xúc** khác **số TLB miss** như thế nào.
4. Đề xuất cách chia khối để tổng hợp nhiệt độ, vừa thuận lợi cho cache/TLB vừa giữ hợp đồng không sửa dữ liệu đầu vào.
5. Chọn các chỉ số benchmark để đánh giá có nên chuyển từ AoS sang SoA. Nêu cách tách ảnh hưởng của JIT, GC, cache, TLB và I/O khi đo trên môi trường cụ thể.
6. Nếu có yêu cầu dùng trang lớn, nêu lợi ích kỳ vọng, các chi phí có thể phát sinh và tiêu chí quyết định giữ hay bỏ.

**Gợi ý kiểm tra:** `2.000.000 × 8 = 16.000.000` byte cho một cột `Float64Array`. Với `4096` byte/trang và giả định căn đúng trang, cần `ceil(16.000.000 / 4096) = 3907` trang. Nếu payload không được căn trang, số trang chạm tới có thể nhiều hơn tối đa một trang so với phép tính cho vùng căn trang. Tổng số trang được chạm **không phải** số lần TLB miss; một bản dịch có thể được dùng nhiều lần.

**Ghi nhớ:** địa chỉ ảo tạo không gian địa chỉ và ranh giới bảo vệ; bảng trang ánh xạ trang ảo tới khung vật lý; **TLB lưu đệm thông tin dịch địa chỉ** để hạn chế chi phí tra bảng trang. Một TLB miss khác với cache miss và page fault. Khi thiết kế dữ liệu, hãy ưu tiên hợp đồng rõ ràng, quyền sở hữu kiểm soát được và mẫu truy cập có tính cục bộ; chỉ kết luận về cache, TLB, trang lớn, ECS hay SIMD sau khi đo trên workload thực tế.
