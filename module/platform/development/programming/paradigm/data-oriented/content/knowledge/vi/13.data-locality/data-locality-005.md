# Chia dữ liệu thành khối vừa với tập dữ liệu đang hoạt động

> **Chương:** Tính cục bộ  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Trọng tâm:** Chia một phép tính lớn thành các khối (*blocking*, *tiling*, *chunking*) sao cho phần dữ liệu thực sự cần dùng trong một giai đoạn có cơ hội nằm gần CPU, được tái sử dụng trước khi bị đẩy khỏi cache và vẫn giữ nguyên hợp đồng dữ liệu.

Một chương trình tính toán trên ma trận lớn có thể chậm dù chỉ dùng các vòng lặp đơn giản. Một nguyên nhân là: chương trình liên tục mang dữ liệu từ cấp bộ nhớ xa tới CPU, sử dụng một vài giá trị rồi chuyển sang vùng khác. Khi quay lại vùng cũ, những dòng dữ liệu ấy có thể đã bị đẩy khỏi cache, khiến quá trình nạp lặp lại.

Một cách tổ chức khác là **xử lý trọn vẹn một vùng nhỏ trước khi chuyển sang vùng kế tiếp**. Vùng nhỏ ấy được gọi là *tile* hoặc *block*. Nếu các giá trị trong tile được dùng nhiều lần, CPU có thể tận dụng **tính cục bộ thời gian** (*temporal locality*) và **tính cục bộ không gian** (*spatial locality*) tốt hơn.

Tuy nhiên, “chia nhỏ” không tự động làm chương trình nhanh hơn. Chọn tile quá lớn có thể làm working set vượt khả năng lưu giữ của cache; tile quá nhỏ làm tăng chi phí vòng lặp và giảm cơ hội vector hóa. Với một phép quét chỉ đọc dữ liệu một lần, chia khối có thể không tạo thêm reuse nào. Với thuật toán có phụ thuộc giữa các phần tử, đổi thứ tự xử lý còn có thể làm sai kết quả.

Trong **Data-Oriented Programming (DOP)**, ta bắt đầu từ **dữ liệu, hợp đồng và kiểu truy cập**, tách xử lý khỏi bố trí lưu trữ, giữ mutation trong vùng có quyền sở hữu rõ. Những kỹ thuật như SoA, ECS, xử lý theo lô và SIMD đều có thể kết hợp với blocking, nhưng việc tối ưu phải được chứng minh bằng **tính đúng đắn và phép đo trên workload thực**.

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Định nghĩa **working set** theo một khoảng xử lý và phân biệt nó với tổng kích thước dữ liệu của ứng dụng.
2. Giải thích blocking/tiling cải thiện locality bằng cách **tái sử dụng dữ liệu trong khối** và giảm số lần mang cùng dữ liệu qua các cấp bộ nhớ.
3. Ước lượng kích thước tile từ số mảng, kích thước mỗi phần tử, vùng đệm đầu ra, halo, metadata và ngân sách cache.
4. Viết nhân ma trận **naive** và **tiled** trên `Float64Array`, xử lý đầy đủ các tile ở cạnh không đủ kích thước.
5. Thiết kế phép xử lý lưới kiểu **stencil** có halo, giữ nguyên ngữ nghĩa biên và tránh ghi đè đầu vào cần dùng.
6. Nhận diện khi nào chunking **không có lợi**, nhất là với một phép quét tuần tự chỉ dùng mỗi phần tử một lần.
7. Liên hệ tile với AoS/SoA, ECS archetype/chunk, SIMD, TLB và phân chia quyền ghi giữa các worker.
8. Xây benchmark có kiểm chứng kết quả, phân biệt latency/bandwidth/compute và đánh giá nhiều kích thước tile.

## 2. Working set: dữ liệu được dùng trong một khoảng xử lý

**Working set** là tập dữ liệu mà chương trình có khả năng truy cập trong một cửa sổ thời gian hoặc một đoạn tính toán đang xét. Đây không nhất thiết là toàn bộ dữ liệu đã được cấp phát.

Ví dụ một ứng dụng có:

- Một ma trận `A` dung lượng 800 MiB.
- Một ma trận `B` dung lượng 800 MiB.
- Một ma trận kết quả `C` dung lượng 800 MiB.
- Một bảng tham số 16 KiB.

Tổng dữ liệu hơn 2 GiB, nhưng một đoạn phép tính có thể chỉ cần một tile của `A`, một tile của `B` và một tile của `C`. **Working set của đoạn ấy có thể nhỏ hơn nhiều** so với tổng dung lượng ứng dụng.

Ngược lại, nếu chương trình liên tục nhảy giữa các vị trí ngẫu nhiên của hai ma trận lớn, working set hiệu dụng của nó có thể rất lớn dù mỗi lệnh chỉ đọc 8 byte.

### 2.1. Một phép tính có thể có nhiều working set

Xét pipeline:

```text
Đọc dữ liệu → chuẩn hóa → tính toán → tổng hợp → xuất báo cáo
```

Ở bước chuẩn hóa, chương trình có thể dùng mỗi bản ghi đầu vào và bộ quy tắc nhỏ. Ở bước tính toán, nó cần các mảng số liên tiếp. Bước tổng hợp có thể dùng một bảng nhóm theo khóa. Mỗi bước có **kiểu truy cập và tập dữ liệu nóng khác nhau**.

Do đó, không có một “working set của toàn chương trình” đủ để quyết định mọi cấu trúc lưu trữ. Cần chọn **đơn vị công việc đang tối ưu** và hỏi dữ liệu nào sẽ được dùng lại trong đơn vị đó.

### 2.2. Working set khác cache capacity

Một cache 32 KiB không có nghĩa mọi working set đúng 32 KiB đều “vừa chắc chắn”. Còn có:

- Dữ liệu stack, vòng lặp, metadata và những vùng được tác vụ khác dùng.
- Cách ánh xạ địa chỉ vào cache set và số way.
- Những dòng của tile lân cận được nạp trước.
- Prefetch, chính sách thay thế và sự cạnh tranh giữa các luồng.
- Các cấp cache khác nhau, chẳng hạn cache riêng mỗi lõi và cache dùng chung.
- TLB và các trang bộ nhớ cần dịch địa chỉ.

**“Vừa cache” là một giả thuyết để thử nghiệm**, không phải điều chỉ cần chia tổng byte cho kích thước cache danh nghĩa là chứng minh được.

## 3. Vì sao chia khối có thể nhanh hơn?

Giả sử một thuật toán cần dùng lại cùng một vùng 100 lần. Nếu giữa hai lượt dùng vùng ấy chương trình chạm tới rất nhiều dữ liệu khác, cache có thể không giữ được dữ liệu cũ.

```text
Tổ chức kém cục bộ:
  quét mọi vùng cho thao tác 1
  quét mọi vùng cho thao tác 2
  ...
  quét mọi vùng cho thao tác 100

Tổ chức theo tile:
  tile 0: thực hiện các thao tác có thể gộp trên tile 0
  tile 1: thực hiện các thao tác có thể gộp trên tile 1
  ...
```

Ở cách thứ hai, dữ liệu đã nạp có cơ hội được sử dụng nhiều lần **trước khi chuyển sang vùng khác**.

```mermaid
flowchart TD
    A["Dữ liệu lớn hơn cache"] --> B["Chọn đơn vị tile"]
    B --> C["Tạo/nhận phần dữ liệu cần cho tile"]
    C --> D["Thực hiện những phép tính có thể gộp"]
    D --> E{"Còn cần dữ liệu trong tile?"}
    E -->|Có| D
    E -->|Không| F["Hoàn tất ghi kết quả và chuyển tile"]
    F --> G{"Còn tile?"}
    G -->|Có| C
    G -->|Không| H["Kết quả cuối"]
```

Những bước có thể gộp **phải độc lập hoặc có thứ tự phụ thuộc được chứng minh hợp lệ**. Không được vì muốn tiết kiệm cache mà đổi thứ tự tính thuế, xử lý giao dịch hay cập nhật state theo cách làm sai nghiệp vụ.

### 3.1. Tái sử dụng là điều kiện then chốt

Nếu một mảng được đọc đúng một lần, tính tổng rồi bỏ đi, một vòng lặp tuần tự đã có locality tốt. Chia thêm thành nhiều tile có thể chỉ tạo vòng lặp lồng nhau mà không giảm byte phải đọc.

Nếu hai ma trận được nhân với nhau, từng giá trị có thể tham gia nhiều tích. **Nhân ma trận là ví dụ mạnh cho tiling** vì có tiềm năng reuse lớn.

Nếu tính trung bình lân cận trên ảnh, các pixel ở ranh giới vùng được dùng nhiều lần bởi những ô lân cận. Tiling có thể cải thiện khả năng giữ vùng ảnh và halo trong cache.

Không nên bắt đầu bằng câu hỏi “tile size bao nhiêu?” mà phải bắt đầu bằng câu hỏi **“dữ liệu nào được dùng lại và có thể giữ chúng gần nhau trong bao lâu?”**

## 4. Blocking, tiling, chunking và batching khác nhau thế nào?

Những từ này có thể chồng lấp trong thực tế, nhưng nên dùng rõ trong thiết kế:

| Thuật ngữ | Ý chính | Ví dụ | Cần phân biệt |
| --- | --- | --- | --- |
| **Blocking** | Chia thao tác trên dữ liệu thành khối để tăng locality | Nhân ma trận theo các block | Không bắt buộc mỗi block là hình vuông |
| **Tiling** | Biến đổi không gian vòng lặp thành những tile có biên rõ | Tile \(32\times32\) trong ảnh | Phải giữ phụ thuộc và xử lý tile mép |
| **Chunking** | Chia một dãy hoặc tập dữ liệu thành đoạn | Xử lý từng 4.096 hạt | Chia đoạn chưa chắc tạo reuse |
| **Batching** | Gom nhiều tác vụ/sự kiện để giảm overhead | 500 truy vấn DB thành một batch | Giảm overhead I/O không đồng nghĩa tăng cache locality |
| **Vectorization/SIMD** | Một lệnh xử lý nhiều phần tử | Cộng 8 float trong một vector | Tile không tự bảo đảm compiler dùng SIMD |
| **Partitioning** | Chia quyền sở hữu/không gian làm việc | Mỗi worker sở hữu vài tile | Có thể nhằm song song chứ không chỉ cache |

Ví dụ xử lý 1.000.000 bản ghi theo batch 5.000 bản ghi có thể giảm số lần gọi API, nhưng nếu mỗi bản ghi phải truy cập ngẫu nhiên vào một cơ sở dữ liệu từ xa thì batch size không tự giải quyết locality trong RAM.

Một **tile** thường có nghĩa mạnh hơn: tổ chức thứ tự tính toán sao cho các vùng dữ liệu được **dùng lại trong một phạm vi nhỏ**.

## 5. Mô hình phần cứng tối thiểu trước khi chọn tile

CPU thường có nhiều cấp cache, với kích thước, latency, băng thông và mức độ chia sẻ khác nhau. Cache dùng **cache line** làm một đơn vị quan trọng trong việc giữ và luân chuyển dữ liệu.

Một mô hình khái niệm:

```text
Thanh ghi / đơn vị thực thi
         ↕
     L1 cache
         ↕
     L2 cache
         ↕
   LLC / L3 nếu có
         ↕
   DRAM / bộ nhớ khác
```

Không có cam kết mọi CPU có đúng ba cấp, cùng kích thước line hay cùng chính sách trao đổi. Một lần L1 miss cũng **không đồng nghĩa** một lần đọc DRAM: dữ liệu có thể được cấp bởi L2/LLC, cache của lõi khác hoặc đã được prefetch.

### 5.1. Không chỉ tối ưu số byte

Một phép tính có thể bị hạn chế bởi:

- **Băng thông:** quá nhiều byte phải truyền trên mỗi đơn vị tính toán.
- **Độ trễ:** truy cập phụ thuộc nhau, đặc biệt pointer chasing hoặc lookup khó dự đoán.
- **Năng lực tính toán:** nhân/cộng, nhánh hoặc chuyển đổi kiểu chiếm phần lớn thời gian.
- **Đồng bộ:** tranh cache line, khóa hoặc điểm chờ giữa worker.
- **TLB:** truy cập nhiều trang bộ nhớ và thiếu bản dịch địa chỉ.
- **Cấp phát/GC:** tạo và hủy quá nhiều vùng tạm trong runtime.

Blocking thường nhắm tới locality và reuse; nó không phải phương thuốc cho mọi nút thắt trên.

### 5.2. Hai loại locality

**Spatial locality:** những địa chỉ gần nhau được truy cập gần nhau. Ví dụ duyệt `Float64Array` từ trái sang phải.

**Temporal locality:** một giá trị vừa dùng sẽ được dùng lại sớm. Ví dụ giữ tile `A` và `B` để tạo nhiều đóng góp cho tile `C`.

Tiling tốt thường **kết hợp cả hai**: dữ liệu trong tile được bố trí thuận lợi cho vòng lặp liên tiếp, đồng thời được dùng lại trước khi chuyển sang tile tiếp.

## 6. Case study: nhân ma trận và vấn đề truy cập bộ nhớ

Giả sử:

\[
A\in \mathbb{R}^{M\times K},\quad
B\in \mathbb{R}^{K\times N},\quad
C=AB
\]

Mỗi phần tử của kết quả:

\[
C_{i,j}=\sum_{k=0}^{K-1}A_{i,k}B_{k,j}
\]

Với ma trận lưu **row-major**, phần tử `(r,c)` có vị trí:

\[
\operatorname{index}(r,c)=r\cdot\mathrm{cols}+c
\]

Một hiện thực ngây thơ có thể dùng ba vòng lặp theo `i, j, k`:

```text
for i:
  for j:
    sum = 0
    for k:
      sum += A[i,k] * B[k,j]
    C[i,j] = sum
```

Với mỗi ô `C[i,j]`:

- Truy cập `A[i,k]` khi `k` tăng đi theo **một hàng liên tiếp** của `A`.
- Truy cập `B[k,j]` khi `k` tăng nhảy **N phần tử** mỗi bước — có thể kém spatial locality nếu `N` lớn.
- Các phép tính ở hai ô `C[i,j]` và `C[i,j+1]` dùng lại nhiều giá trị của cùng hàng `A`, nhưng thứ tự vòng lặp và sức chứa cache quyết định việc tái sử dụng có hiệu quả không.

Về độ phức tạp, cả naive và tiled đều thực hiện số phép nhân/cộng tỷ lệ \(O(MKN)\). Sự khác biệt tiềm năng nằm ở **hành trình dữ liệu qua hệ thống cache**, không phải độ phức tạp tiệm cận.

## 7. Chuẩn bị kiểu dữ liệu và kiểm tra hình dạng ma trận

Các ví dụ TypeScript từ phần này đến phần 10 được hiểu là nằm trong cùng một module, dùng chung kiểu và helper.

Ta cố ý dùng `Float64Array` để có **kích thước phần tử 8 byte** và bố trí liên tiếp có thể mô tả. Đầu vào và đầu ra sử dụng **buffer riêng** để việc tối ưu không vô tình sửa các ma trận nguồn.

```typescript
type Matrix = Readonly<{
  rows: number;
  cols: number;
  data: Float64Array; // row-major
}>;

function assertMatrixShape(matrix: Matrix): void {
  if (
    !Number.isSafeInteger(matrix.rows) ||
    !Number.isSafeInteger(matrix.cols) ||
    matrix.rows < 0 ||
    matrix.cols < 0
  ) {
    throw new RangeError("Số hàng/cột không hợp lệ");
  }

  const total = matrix.rows * matrix.cols;
  if (
    !Number.isSafeInteger(total) ||
    matrix.data.length !== total
  ) {
    throw new RangeError("Buffer không khớp hình dạng");
  }
}

function assertCompatible(a: Matrix, b: Matrix): void {
  assertMatrixShape(a);
  assertMatrixShape(b);
  if (a.cols !== b.rows) {
    throw new RangeError("Chiều ma trận không tương thích");
  }
}
```

Các kiểm tra này chứng minh **hình dạng và độ dài**, chưa kiểm tra tất cả phần tử là số hữu hạn. Trong ứng dụng nhận dữ liệu từ file/API, cần validate miền số, giới hạn kích thước và xử lý cấp phát lỗi tùy yêu cầu. TypeScript `Readonly<...>` cũng không biến `Float64Array` thành dữ liệu bất biến ở runtime; nơi gọi phải **không sửa buffer đầu vào trong khi tính**.

## 8. Phiên bản không chia khối: nhân ma trận naive

```typescript
function multiplyNaive(a: Matrix, b: Matrix): Matrix {
  assertCompatible(a, b);

  const m = a.rows;
  const kCount = a.cols;
  const n = b.cols;

  const outputSize = m * n;
  if (!Number.isSafeInteger(outputSize)) {
    throw new RangeError("Ma trận kết quả quá lớn");
  }
  const c = new Float64Array(outputSize);

  for (let i = 0; i < m; i++) {
    for (let j = 0; j < n; j++) {
      let sum = 0;

      for (let k = 0; k < kCount; k++) {
        sum +=
          a.data[i * kCount + k] *
          b.data[k * n + j];
      }

      c[i * n + j] = sum;
    }
  }

  return { rows: m, cols: n, data: c };
}
```

Đây là phiên bản chuẩn để **kiểm tra tính đúng đắn** và làm đường cơ sở khi benchmark. Mã rõ ràng nhưng có thể phải truy cập `B` theo cột rời rạc trong bộ nhớ row-major.

Không nên mặc định nó luôn chậm hơn mọi phiên bản tiled. Với ma trận nhỏ vừa cache, chi phí vòng lặp lồng của tiled có thể lớn hơn lợi ích locality. Compiler/JIT cũng có thể tối ưu những mẫu vòng lặp khác nhau tùy môi trường.

### 8.1. Một thuật toán đã tuần tự vẫn có thể chưa tận dụng tốt dữ liệu

Dữ liệu của `A` được đọc liên tiếp trong vòng `k`, nhưng `B` bị truy cập với stride `n × 8` byte. Nếu mỗi lần đọc chỉ dùng một giá trị ở một cache line, tỷ lệ byte hữu ích của việc nạp có thể thấp trong mô hình line cache.

Dù các lần tính `C[i,j]` liên tiếp dùng những cột liền nhau của `B`, việc chúng có còn ở cache không phụ thuộc working set. Tiling cho phép **đổi thứ tự tính một cách có kiểm soát** để xử lý các vùng cột `B` gần nhau khi dữ liệu còn nóng.

## 9. Phiên bản chia khối: nhân ma trận tiled

Chúng ta chia chiều `M`, `N` và `K` thành các khối có kích thước tối đa `tileSize`. Với một tile kết quả `C[ii:ii+T, jj:jj+T]`, chương trình lần lượt nhân các tile tương ứng của `A` và `B` để tích lũy đóng góp.

```mermaid
flowchart TD
    A["Chọn tile C theo hàng ii và cột jj"] --> B["Khởi tạo/tái sử dụng vùng kết quả C tile"]
    B --> C["Chọn dải kk của chiều K"]
    C --> D["Đọc A tile (ii,kk) và B tile (kk,jj)"]
    D --> E["Tích lũy vào C tile"]
    E --> F{"Còn dải kk?"}
    F -->|Có| C
    F -->|Không| G["Hoàn tất C tile, chuyển tile kế"]
```

### 9.1. Hiện thực TypeScript hoàn chỉnh

```typescript
function multiplyTiled(
  a: Matrix,
  b: Matrix,
  tileSize: number
): Matrix {
  assertCompatible(a, b);

  if (
    !Number.isSafeInteger(tileSize) ||
    tileSize < 1
  ) {
    throw new RangeError("tileSize phải là số nguyên dương");
  }

  const m = a.rows;
  const kCount = a.cols;
  const n = b.cols;

  const outputSize = m * n;
  if (!Number.isSafeInteger(outputSize)) {
    throw new RangeError("Ma trận kết quả quá lớn");
  }

  // Typed array mới luôn được khởi tạo về 0.
  // Hàm không ghi vào buffer a.data hoặc b.data.
  const c = new Float64Array(outputSize);

  for (let ii = 0; ii < m; ii += tileSize) {
    const iEnd = Math.min(ii + tileSize, m);

    for (let jj = 0; jj < n; jj += tileSize) {
      const jEnd = Math.min(jj + tileSize, n);

      for (let kk = 0; kk < kCount; kk += tileSize) {
        const kEnd = Math.min(kk + tileSize, kCount);

        for (let i = ii; i < iEnd; i++) {
          const rowA = i * kCount;
          const rowC = i * n;

          for (let k = kk; k < kEnd; k++) {
            const aValue = a.data[rowA + k];
            const rowB = k * n;

            // C và B được đọc/ghi theo các cột liên tiếp.
            for (let j = jj; j < jEnd; j++) {
              c[rowC + j] +=
                aValue * b.data[rowB + j];
            }
          }
        }
      }
    }
  }

  return { rows: m, cols: n, data: c };
}
```

Đặc điểm quan trọng của vòng lặp:

- **`ii` và `jj`:** chọn một vùng kết quả nhỏ.
- **`kk`:** chọn phần theo chiều nhân chung để góp vào vùng kết quả ấy.
- **`i, k, j` bên trong:** dùng một số `A[i,k]` cho nhiều cột `j` liên tiếp; đọc `B[k,j]` và cập nhật `C[i,j]` liên tiếp.
- **`Math.min` tại mọi chiều:** xử lý đúng tile cuối khi kích thước ma trận **không chia hết** cho tile size.
- **`C` được cấp phát mới:** vùng kết quả không alias với input.
- **Số lượng phép toán:** vẫn tỷ lệ \(O(MKN)\) và thêm overhead của tổ chức vòng lặp.

Một phiên bản tối ưu thấp hơn có thể đóng gói (*pack*) các tile `A` hoặc `B` vào buffer tạm có alignment/stride thuận lợi rồi dùng microkernel. Ví dụ này **không tự pack tile**; nó chỉ thay đổi thứ tự duyệt trên các `Float64Array` row-major đã có.

### 9.2. Kiểm tra kết quả với ma trận không chia hết tile

```typescript
import { strict as assert } from "node:assert";

const a: Matrix = {
  rows: 3,
  cols: 4,
  data: new Float64Array([
    1, 2, 3, 4,
    5, 6, 7, 8,
    0, 1, 0, 1,
  ]),
};

const b: Matrix = {
  rows: 4,
  cols: 2,
  data: new Float64Array([
    1, 2,
    3, 4,
    5, 6,
    7, 8,
  ]),
};

const reference = multiplyNaive(a, b);
const tiled = multiplyTiled(a, b, 3);

assert.equal(tiled.rows, 3);
assert.equal(tiled.cols, 2);
assert.deepEqual(Array.from(reference.data), [
  50, 60,
  114, 140,
  10, 12,
]);
assert.deepEqual(
  Array.from(tiled.data),
  Array.from(reference.data)
);

// a và b không bị sửa:
assert.equal(a.data[0], 1);
assert.equal(b.data[0], 1);
```

Ở đây \(M=3\), \(K=4\), \(N=2\), `tileSize = 3`. Chiều `K` có một tile 3 phần tử và một tile 1 phần tử, giúp kiểm tra xử lý phần dư.

Với số thực nói chung, hai cách tổ chức có thể cho kết quả khác vài đơn vị làm tròn nếu thứ tự cộng/nhân hoặc cách compiler tối ưu khác nhau. Không nên dùng so sánh tuyệt đối cho mọi workload số thực; cần **sai số chấp nhận theo miền ứng dụng**. Ví dụ trên dùng số nguyên nhỏ có thể biểu diễn chính xác để đơn giản hóa việc kiểm chứng.

## 10. Ước lượng working set của một tile nhân ma trận

Giả sử tất cả phần tử dùng `float64` (8 byte) và ta dùng ba tile vuông tối đa \(T\times T\) cho `A`, `B` và `C`.

Một **mô hình lý tưởng hóa** về payload cần hiện diện cùng lúc:

\[
W(T)\approx 3T^2\times8=24T^2\ \text{byte}
\]

Tùy thuật toán, kết cấu của các tile và chu kỳ tái sử dụng, những vùng dữ liệu này có thể là các lát không liên tiếp trong ma trận row-major. Mô hình **không tự chứng minh** cả ba tile thực sự nằm nguyên trong cache, và **không gồm** stack, metadata, cache conflicts hay buffer khác.

| Tile \(T\) | Payload \(24T^2\) | Xấp xỉ KiB |
| ---: | ---: | ---: |
| 8 | 1.536 byte | 1,5 KiB |
| 16 | 6.144 byte | 6 KiB |
| 24 | 13.824 byte | 13,5 KiB |
| 32 | 24.576 byte | 24 KiB |
| 48 | 55.296 byte | 54 KiB |
| 64 | 98.304 byte | 96 KiB |
| 128 | 393.216 byte | 384 KiB |

Giả sử một CPU có L1 data cache danh nghĩa 32 KiB cho lõi đang chạy: `T=32` theo mô hình cần khoảng 24 KiB payload, **có thể là điểm thử ban đầu**, nhưng không có bảo đảm đạt hiệu năng tốt nhất. `T=64` có thể không vừa L1 nhưng vẫn có thể tận dụng L2 hoặc cơ chế blocking nhiều cấp.

### 10.1. Dành khoảng trống thay vì dùng 100% cache

Nếu ngân sách cache mục tiêu là \(C_{\mathrm{budget}}\) byte, một bất đẳng thức sơ bộ:

\[
3T^2s \le C_{\mathrm{budget}}
\]

với \(s\) là số byte mỗi phần tử. Từ đó:

\[
T \le \sqrt{\frac{C_{\mathrm{budget}}}{3s}}.
\]

**Ví dụ:** chọn ngân sách mô hình 20 KiB cho ba tile `float64`:

\[
T \le \sqrt{\frac{20\times1024}{3\times8}}
\approx 29{,}2.
\]

Ta có thể thử `T=24`, `T=28` hoặc `T=32` trong benchmark. `20 KiB` chỉ là ngân sách **tự đặt** để chừa chỗ cho dữ liệu khác, không phải tỉ lệ khuyến cáo cố định cho mọi CPU.

Nếu trong kernel còn có tile phụ `D`, bộ đệm đóng gói, bảng lookup hoặc trạng thái cho mỗi worker, phải **cộng chúng vào working set**.

### 10.2. Kích thước phần tử ảnh hưởng trực tiếp

Đổi từ `float64` sang `float32` làm payload thô từ 8 xuống 4 byte/phần tử, nhưng **cũng thay đổi độ chính xác và giới hạn miền giá trị**. Không được chọn float32 chỉ vì “vừa cache” khi nghiệp vụ yêu cầu độ chính xác của float64 hoặc kiểu số nguyên/decimal.

Tương tự, một bản ghi AoS 32 byte có thể tiêu tốn working set khác với một cột SoA 4 byte, ngay cả khi số entity giống nhau.

## 11. Tại sao tile nhỏ có thể giảm lưu lượng bộ nhớ?

Một khối nhân ma trận cạnh \(T\) thực hiện số phép nhân và cộng tỷ lệ \(O(T^3)\), trong khi lượng dữ liệu duy nhất của ba tile tỷ lệ \(O(T^2)\).

Nếu một tile thực sự được tái sử dụng hiệu quả, **số phép toán trên mỗi byte dữ liệu mang vào** (*arithmetic intensity*) có xu hướng tăng khi \(T\) tăng. Đây là lý do blocking đặc biệt có ý nghĩa với các phép nhân ma trận.

Xét một khối đóng góp:

```text
A tile: T × T
B tile: T × T
C tile: T × T

Cho mỗi A[i,k], nhân với nhiều B[k,j] trong tile
và cộng vào nhiều C[i,j].

Ta giữ vùng C nhỏ thay vì đi khắp ma trận C
giữa các lần tính liên quan.
```

### 11.1. Đừng cộng byte một cách ngây thơ

Công thức \(24T^2\) chỉ tính **tổng payload của ba tile**, không phải số byte chắc chắn được đọc từ DRAM cho mọi lần gọi kernel. Dữ liệu có thể:

- Đã có ở cache từ tile trước.
- Được dùng lại bởi tile kết quả khác.
- Được pack thành bản sao trung gian.
- Bị thay thế rồi nạp lại do cache capacity hoặc conflicts.
- Gây lưu lượng ghi trả cho những line bị sửa.

Vì vậy, không được lấy số tile nhân thẳng \(24T^2\) rồi khẳng định đó là băng thông DRAM thực tế. Cần đo tại cấp bộ nhớ muốn tối ưu.

### 11.2. Tile lớn hơn cũng có chi phí

Khi \(T\) tăng:

- Cơ hội reuse trong tile có thể tăng.
- Nhưng working set tăng theo \(T^2\).
- Cache có thể không giữ đủ A/B/C và phải thay thế dữ liệu nhiều lần.
- Các vòng lặp có thể ít linh hoạt hơn với ma trận không chia hết.
- Tài nguyên dùng cho nhiều luồng/microkernel có thể bị cạnh tranh.

Vì vậy, hiệu năng theo tile size thường có **điểm tốt theo workload**, không tăng mãi khi tile lớn dần.

## 12. Thứ tự vòng lặp cũng là một phần của locality

Tiling không chỉ là chia chỉ số ra thành khoảng. **Thứ tự các vòng lặp trong tile** ảnh hưởng trực tiếp đến truy cập.

Trong mã tiled ở phần 9, vòng trong cùng duyệt `j`:

```text
Giữ A[i,k] trong biến aValue
for j trong đoạn jj..jEnd:
  C[i,j] += aValue * B[k,j]
```

Với row-major, `B[k,j]` và `C[i,j]` được truy cập theo địa chỉ liên tiếp khi `j` tăng.

Nếu vòng trong cùng duyệt `k` và giữ `j` cố định:

```text
for k:
  sum += A[i,k] * B[k,j]
```

`B[k,j]` có stride theo hàng. Hai cách có thể cùng tính đúng một sản phẩm, nhưng khác khả năng tận dụng spatial locality.

### 12.1. Reordering phải tôn trọng phụ thuộc

Trong phép nhân ma trận, các tích `A[i,k]*B[k,j]` đóng góp vào cùng ô `C[i,j]`. Về số học thực chính xác, có thể đổi nhiều thứ tự cộng. Với số thực nhị phân, **thứ tự cộng khác có thể cho bit khác**.

Với thuật toán cập nhật trạng thái mà phần tử sau đọc **kết quả vừa ghi** ở phần tử trước, đổi thứ tự còn có thể **thay đổi chính thuật toán**, không chỉ thay số làm tròn.

Tối ưu hợp lệ khi xác định rõ:

- Phép toán có tính độc lập giữa các phần tử không?
- Có thao tác reduction nào và thứ tự reduction được quy định thế nào?
- Có yêu cầu bit-for-bit reproducibility không?
- Điều kiện biên và thứ tự sự kiện có mang ý nghĩa nghiệp vụ không?

## 13. Tiling trên lưới ảnh: stencil và vùng halo

Không phải mọi thuật toán có reuse đều là nhân ma trận. Một **stencil** tính giá trị mỗi điểm từ các điểm lân cận, ví dụ một bộ lọc 5 điểm:

\[
out_{r,c}=
\frac{
4\,in_{r,c}
+in_{r-1,c}
+in_{r+1,c}
+in_{r,c-1}
+in_{r,c+1}
}{8}.
\]

Công thức chỉ áp dụng cho ô **không ở biên**. Ta sẽ giữ ô biên bằng giá trị đầu vào.

Mỗi ô đầu vào có thể được đọc bởi nhiều ô đầu ra lân cận. Khi chia tile, để tính tile đầu ra \(T\times T\), ta cần thêm **vành halo một ô** ở xung quanh dữ liệu đầu vào.

```text
Tile đầu ra 4 × 4:
       +-------------------+
       | o  o  o  o        |
       | o  o  o  o        |
       | o  o  o  o        |
       | o  o  o  o        |
       +-------------------+

Vùng input cần đọc:
  một lớp trên, dưới, trái, phải của tile
  → tối đa vùng (T + 2) × (T + 2).
```

**Halo** là những phần tử nằm ngoài miền đầu ra của tile nhưng cần để tính các phần tử nằm sát biên tile.

### 13.1. Mô hình working set có halo

Với stencil bán kính \(r\), một tile đầu ra \(T\times T\) và phần tử `float64` 8 byte:

\[
W_{\mathrm{input}}\approx (T+2r)^2\times8
\]

\[
W_{\mathrm{output}}\approx T^2\times8.
\]

Tổng payload mô hình:

\[
W_{\mathrm{stencil}}(T,r)
\approx 8\left((T+2r)^2+T^2\right).
\]

Với \(T=48\) và \(r=1\):

- Input halo: \(50^2\times8 = 20\,000\) byte.
- Output: \(48^2\times8 = 18\,432\) byte.
- Tổng: \(38\,432\) byte, khoảng **37,53 KiB**.

Với \(T=64\) và \(r=1\):

- Input: \(66^2\times8=34\,848\) byte.
- Output: \(64^2\times8=32\,768\) byte.
- Tổng: \(67\,616\) byte, khoảng **66,03 KiB**.

Đây là ước lượng **payload vùng cần truy cập**, không phải khẳng định cần cấp phát riêng hai buffer nhỏ như vậy. Nếu chỉ dùng view trực tiếp vào mảng lớn, những dòng cache được nạp phụ thuộc stride, cache line và loop order.

### 13.2. Tile càng nhỏ, tỷ lệ halo càng cao

Với một tile vuông cạnh \(T\) và halo bán kính \(r\), tỷ số số ô input trên số ô output là:

\[
h(T,r)=\frac{(T+2r)^2}{T^2}.
\]

Với \(r=1\):

- `T=8`: \(100/64=1{,}5625\).
- `T=16`: \(324/256\approx1{,}266\).
- `T=64`: \(4356/4096\approx1{,}0635\).

Tile nhỏ có thể làm **cùng pixel halo được đọc qua nhiều tile**. Điều này là một chi phí đối lập với lợi ích giữ working set nhỏ.

**Tối ưu phải cân đối reuse bên trong tile, trùng lặp halo, số lần chuyển tile và chi phí quản lý ranh giới.**

## 14. Ví dụ TypeScript: stencil không chia tile và chia tile

Cả hai phiên bản dùng **hai buffer input/output khác nhau**. Lý do: tính trung bình theo lân cận cần đọc snapshot input ổn định; nếu ghi đè vào input trong khi quét, các ô sau có thể dùng những giá trị vừa thay đổi và chuyển thành một thuật toán khác.

### 14.1. Helper kiểm tra lưới

```typescript
function assertGrid(
  input: Float64Array,
  rows: number,
  cols: number
): void {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols) ||
    input.length !== rows * cols
  ) {
    throw new RangeError("Hình dạng lưới không hợp lệ");
  }
}
```

Ví dụ giả định giá trị đầu vào hữu hạn và không vượt miền số học của phép tính; nếu nhận dữ liệu chưa tin cậy, cần validate thêm.

### 14.2. Phiên bản tuần tự

```typescript
function stencil5Naive(
  input: Float64Array,
  rows: number,
  cols: number
): Float64Array {
  assertGrid(input, rows, cols);

  // Sao chép để ô biên được giữ nguyên.
  const output = input.slice();

  for (let r = 1; r < rows - 1; r++) {
    for (let c = 1; c < cols - 1; c++) {
      const i = r * cols + c;

      output[i] = (
        4 * input[i] +
        input[i - cols] +
        input[i + cols] +
        input[i - 1] +
        input[i + 1]
      ) / 8;
    }
  }

  return output;
}
```

Bản này đã duyệt đầu ra theo hàng, tức có **spatial locality tương đối thuận lợi**. Với stencil 5 điểm chỉ một lượt, chia tile chưa chắc nhanh hơn: các hàng lân cận có thể đã được hardware cache/prefetch giữ tốt.

### 14.3. Phiên bản tiled

```typescript
function stencil5Tiled(
  input: Float64Array,
  rows: number,
  cols: number,
  tileSize: number
): Float64Array {
  assertGrid(input, rows, cols);

  if (
    !Number.isSafeInteger(tileSize) ||
    tileSize < 1
  ) {
    throw new RangeError("tileSize không hợp lệ");
  }

  const output = input.slice();

  // Chỉ xử lý miền nội bộ: r=1..rows-2, c=1..cols-2.
  for (let rr = 1; rr < rows - 1; rr += tileSize) {
    const rEnd = Math.min(rr + tileSize, rows - 1);

    for (let cc = 1; cc < cols - 1; cc += tileSize) {
      const cEnd = Math.min(cc + tileSize, cols - 1);

      for (let r = rr; r < rEnd; r++) {
        for (let c = cc; c < cEnd; c++) {
          const i = r * cols + c;

          output[i] = (
            4 * input[i] +
            input[i - cols] +
            input[i + cols] +
            input[i - 1] +
            input[i + 1]
          ) / 8;
        }
      }
    }
  }

  return output;
}
```

Mã **không sao chép halo thành buffer riêng**. Nó tính tile đầu ra nhưng truy cập input lân cận trực tiếp trên mảng lớn. Halo là **phạm vi phụ thuộc dữ liệu**, không nhất thiết là một lần cấp phát vật lý.

Cần phân biệt:

- **Tiled traversal:** đổi thứ tự xử lý để tăng cơ hội locality, như ví dụ.
- **Explicit tile packing:** sao chép vùng cần dùng (gồm halo) vào buffer nhỏ, rồi tính trên buffer ấy. Có thêm chi phí sao chép, nhưng đôi khi hữu ích cho kernel phức tạp hoặc GPU.
- **Temporal blocking:** thực hiện nhiều bước thời gian trên một tile. Khó hơn nhiều vì halo phải lớn lên theo số bước và cần bảo đảm dữ liệu giữa tile không bị sai.

### 14.4. Kiểm thử tile mép và điều kiện biên

```typescript
import { strict as assert } from "node:assert";

const rows = 5;
const cols = 7;

const input = Float64Array.from(
  { length: rows * cols },
  (_, i) => i + 1
);

const copy = input.slice();
const naive = stencil5Naive(input, rows, cols);
const tiled = stencil5Tiled(input, rows, cols, 3);

assert.deepEqual(
  Array.from(tiled),
  Array.from(naive)
);
assert.deepEqual(
  Array.from(input),
  Array.from(copy)
);

// Biên không bị thay đổi.
assert.equal(tiled[0], input[0]);
assert.equal(tiled[cols - 1], input[cols - 1]);

// Không có miền nội bộ khi kích thước quá nhỏ.
assert.deepEqual(
  Array.from(stencil5Tiled(
    new Float64Array([1, 2]),
    1, 2, 4
  )),
  [1, 2]
);
```

`rows=5`, `cols=7`, `tileSize=3` tạo các tile mép không đầy đủ. Ví dụ dùng cùng biểu thức và cùng thứ tự cộng cho từng ô, nên so khớp chính xác phù hợp với các số nhỏ trong test. Với kernel phức tạp hoặc đổi thứ tự phép tính, cần tiêu chí sai số theo yêu cầu ứng dụng.

## 15. Không phải mọi thuật toán đều có lợi khi chia khối

Một vòng lặp cập nhật từng phần tử độc lập:

```typescript
function scale(
  values: Float64Array,
  factor: number
): Float64Array {
  const output = new Float64Array(values.length);

  for (let i = 0; i < values.length; i++) {
    output[i] = values[i] * factor;
  }

  return output;
}
```

Đây là một **streaming pass**: mỗi phần tử nguồn được đọc một lần, mỗi phần tử đầu ra được ghi một lần. Phép tính không cần dùng lại cùng phần tử nhiều lần.

Phiên bản chia chunk:

```typescript
function scaleChunked(
  values: Float64Array,
  factor: number,
  chunkSize: number
): Float64Array {
  if (
    !Number.isSafeInteger(chunkSize) ||
    chunkSize < 1
  ) {
    throw new RangeError("chunkSize không hợp lệ");
  }

  const output = new Float64Array(values.length);

  for (
    let start = 0;
    start < values.length;
    start += chunkSize
  ) {
    const end = Math.min(start + chunkSize, values.length);

    for (let i = start; i < end; i++) {
      output[i] = values[i] * factor;
    }
  }

  return output;
}
```

Cả hai đều đọc/ghi theo thứ tự liên tiếp và thực hiện cùng một phép nhân trên mỗi phần tử. Chunking **không tự làm byte cần chuyển ít hơn**; nó chỉ thêm vòng lặp ngoài và các phép tính biên chunk.

Vậy tại sao vẫn dùng chunking ở đây?

- Để **phân quyền ghi** cho nhiều worker trên các dải không chồng lấp.
- Để báo tiến độ hoặc đưa điểm hủy tác vụ có kiểm soát.
- Để giới hạn lượng dữ liệu tạm do một pha xử lý khác cần.
- Để kết hợp nhiều phép biến đổi theo một đoạn và tránh tạo buffer trung gian khổng lồ.
- Để chia việc theo đơn vị phù hợp với scheduler hoặc thiết bị.

Nếu chỉ làm một phép quét đơn, vòng lặp `scale` đơn giản có thể tốt hơn. **Tile là một công cụ phục vụ reuse và tổ chức công việc, không phải mục tiêu tự thân.**

## 16. Fusing nhiều bước: giảm dữ liệu trung gian và tăng reuse

Giả sử pipeline thực hiện:

```text
Bước A: y[i] = x[i] * factor
Bước B: z[i] = y[i] + bias
Bước C: output[i] = max(0, z[i])
```

Nếu viết thành ba phép `map` riêng trên các buffer lớn, chương trình có thể cấp phát/ghi/đọc lại `y` và `z`. Một phép **fusion** có thể giảm dữ liệu trung gian:

```typescript
function transformFused(
  input: Float64Array,
  factor: number,
  bias: number
): Float64Array {
  const output = new Float64Array(input.length);

  for (let i = 0; i < input.length; i++) {
    const y = input[i] * factor;
    const z = y + bias;
    output[i] = Math.max(0, z);
  }

  return output;
}
```

Với các phép biến đổi **từng phần tử độc lập**, fusion có thể quan trọng hơn tiling vì dữ liệu trung gian chỉ tồn tại trong biến cục bộ.

Khi mỗi bước cần các vùng lân cận khác nhau hoặc có phụ thuộc toàn cục, fusion phải được thiết kế cẩn thận. Không thể gộp tùy ý một bước chuẩn hóa toàn tập theo trung bình chung vào một vòng lặp từng phần tử nếu chưa có giá trị trung bình chính xác.

### 16.1. Chunk + fusion

Trong pipeline xử lý ảnh:

```text
Đọc tile + halo
  → lọc cục bộ
  → chuyển đổi giá trị theo pixel
  → tổng hợp một vài thống kê cục bộ
  → ghi kết quả tile
```

Nếu tất cả phép biến đổi có thể chạy hợp lệ trong phạm vi tile, buffer trung gian có thể được giữ nhỏ. Tuy nhiên, nếu bước lọc thứ hai cần các giá trị ở tile kề bên, phải có halo bổ sung hoặc sắp lịch pha phù hợp.

**Lợi ích của fusion và tiling thường đến từ việc giảm vòng đời của dữ liệu trung gian**: dữ liệu được tạo, sử dụng và loại bỏ trong cùng một vùng công việc thay vì lưu toàn bộ mảng tạm.

## 17. Tile nhiều chiều và khối không nhất thiết vuông

Chọn tile \(T\times T\) thuận tiện cho giải thích, nhưng không phải mọi workload đều tối ưu ở tile vuông.

Một phép xử lý ma trận có thể dùng tile:

\[
T_M\times T_N\times T_K
\]

trong đó:

- \(T_M\) quyết định số hàng kết quả được cập nhật.
- \(T_N\) quyết định số cột kết quả.
- \(T_K\) quyết định chiều dài đóng góp trong một lượt.

Mô hình payload khi dùng ba vùng tile dạng:

\[
W \approx s(T_MT_K + T_KT_N + T_MT_N)
\]

với `s` byte/phần tử.

Một tile hình chữ nhật có thể phù hợp hơn nếu:

- Bố trí `B` đặc biệt thuận lợi cho quét theo cột `j`.
- Kernel vector hóa theo chiều `N`.
- Dữ liệu có rất nhiều hàng nhưng rất ít cột.
- Cấp cache hoặc buffer đóng gói khác nhau giữa A/B/C.
- Từng worker cần một khối kết quả có granularity thuận tiện.

### 17.1. Chia khối theo nhiều cấp cache

Một thư viện nhân ma trận tối ưu có thể dùng nhiều cấp blocking:

```text
Lớp ngoài: chia ma trận thành macro tile để tận dụng LLC/L2
    ↓
Lớp giữa: pack các panel vào buffer liên tiếp
    ↓
Lớp trong: micro tile vừa thanh ghi/vector
    ↓
Lệnh SIMD/FMA
```

Đây là một chiến lược phần mềm/hardware cụ thể, **không phải cấu trúc bắt buộc** của mọi ứng dụng. Với code JavaScript thông thường, nhiều cấp vòng lặp có thể không được JIT tối ưu như thư viện BLAS chuyên dụng.

Đối với những tác vụ tính toán lớn, trước khi tự viết kernel phức tạp, nên đánh giá thư viện số hoặc engine đã tối ưu cho nền tảng sử dụng. Kiến thức tiling giúp hiểu **vì sao** một kernel nhanh và cách tổ chức dữ liệu quanh nó, không đòi mọi ứng dụng phải tự tạo BLAS.

## 18. Chia khối gắn với layout: AoS, SoA và AoSoA

Nếu một hệ thống có hàng triệu entity, mỗi entity có:

```text
x, y, vx, vy, health, displayName, metadata...
```

một tile gồm 1.024 entity có thể vẫn rất lớn nếu mỗi entity mang theo những trường lạnh không dùng trong bước tính toán.

### 18.1. AoS: tile theo bản ghi

**Array of Structures (AoS)** đóng gói các trường theo từng entity:

```text
[x0 y0 vx0 vy0 ...][x1 y1 vx1 vy1 ...]
```

Nếu phép tính nóng dùng hầu hết trường, AoS nhỏ có thể có locality tốt. Nếu chỉ dùng `x` và `vx`, việc quét một tile AoS lớn có thể nạp nhiều byte không cần thiết.

### 18.2. SoA: tile theo cột

**Structure of Arrays (SoA)** lưu:

```text
x:  [x0 x1 x2 ...]
y:  [y0 y1 y2 ...]
vx: [v0 v1 v2 ...]
vy: [w0 w1 w2 ...]
```

Với SoA, working set của một tile cập nhật riêng x theo vx chủ yếu liên quan **hai cột x/vx**, không phải toàn bộ dữ liệu entity.

### 18.3. AoSoA: nhóm cột thành các block

**Array of Structures of Arrays (AoSoA)** tổ chức một block entity thành các dải cùng trường:

```text
Block 0:
  [x0 x1 x2 x3]
  [y0 y1 y2 y3]
  [vx0 vx1 vx2 vx3]
  [vy0 vy1 vy2 vy3]
Block 1:
  [x4 x5 x6 x7] ...
```

AoSoA có thể kết hợp khả năng quét cột theo SIMD với phạm vi block nhỏ. Nhưng chọn block size phải xử lý phần dư, alignment, các trường không đồng bộ và chi phí truy cập ngẫu nhiên một entity.

### 18.4. Chọn layout và tile cùng nhau

**Không nên chọn tile size trước rồi bỏ qua record stride.** Nếu một record AoS là 80 byte, 512 record đã chiếm khoảng 40 KiB payload. Nếu một phép tính chỉ cần hai cột `float32`, SoA cho 512 entity chỉ cần khoảng \(2\times512\times4=4096\) byte dữ liệu nóng (chưa tính các cấu trúc khác).

Điều này không chứng minh SoA luôn nhanh: truy cập ID và những trường khác ở pha kế tiếp có thể cần chuyển đổi hoặc lookup. Cần đo **cả chuỗi tác vụ liên quan**.

## 19. ECS và tính cục bộ theo archetype/chunk

Trong **Entity–Component–System (ECS)**, một system thường duyệt mọi entity có một bộ component nhất định, ví dụ `Position` và `Velocity`.

Một hệ thống ECS có thể nhóm entity theo **archetype** — tập loại component mà entity mang. Trong mỗi archetype, dữ liệu có thể được chia thành **chunk** có giới hạn dung lượng.

```text
Archetype: Position + Velocity

Chunk 0:
  Entity IDs: [E1 E2 E3 ...]
  Positions:  [P1 P2 P3 ...]
  Velocities: [V1 V2 V3 ...]

Chunk 1:
  Entity IDs: [E101 E102 ...]
  Positions:  [P101 P102 ...]
  Velocities: [V101 V102 ...]
```

Với một system di chuyển, nếu mỗi chunk có đủ những cột cần thiết và được sắp đặt phù hợp, việc xử lý từng chunk có thể tận dụng locality tốt.

### 19.1. Chunk capacity phụ thuộc kích thước component nóng

Nếu mỗi entity có `Position` 8 byte và `Velocity` 8 byte, chưa tính ID, metadata và alignment, 1.000 entity cần khoảng **16.000 byte** cho hai component. Nhưng nếu chunk còn chứa nhiều component khác hoặc sparse metadata, working set thực sẽ lớn hơn.

Một chunk được cấp phát 16 KiB **không có nghĩa** phần thực sự cần cho system cũng đúng 16 KiB; layout của engine và các cột được truy cập mới quyết định.

### 19.2. Quyền sở hữu và thay đổi cấu trúc

Trong ECS, thêm/xóa component có thể khiến entity **chuyển archetype hoặc chunk**. Vị trí dense cũng có thể thay đổi do compaction. Do đó:

- **Entity ID/handle** phải được phân biệt với vị trí lưu vật lý.
- Không ghép `Position[i]` với `Velocity[i]` từ hai tập độc lập chỉ vì cùng index.
- Có thể dùng **command buffer** để trì hoãn thêm/xóa đến điểm đồng bộ.
- Khi xử lý song song, mỗi worker cần vùng ghi rõ ràng hoặc cơ chế đồng bộ.

Chia chunk giúp tổ chức dữ liệu và việc làm, nhưng không tự bảo đảm các bất biến hoặc an toàn đồng thời.

## 20. Chia tile cho nhiều worker: sở hữu dữ liệu và false sharing

Để song song hóa nhân ma trận, một cách tự nhiên là giao **các tile kết quả `C` không chồng lấp** cho những worker khác nhau.

```text
Worker 0 → C tile (0,0)
Worker 1 → C tile (0,1)
Worker 2 → C tile (1,0)
Worker 3 → C tile (1,1)
```

Mỗi worker có thể **đọc chung** ma trận `A` và `B` nếu chúng thực sự ổn định, và chỉ **ghi** tile `C` thuộc quyền sở hữu của mình.

Điều đó giúp tránh hai worker cùng cập nhật một ô kết quả. Nhưng:

- Hai tile khác nhau có thể cùng chạm **một cache line** ở ranh giới nếu chia cột trong cùng hàng.
- Cache coherence có thể tạo **false sharing** dù worker ghi những ô khác nhau.
- Nếu worker cần làm việc với cùng một buffer tạm hoặc shared reduction, phải quản lý quyền ghi/bộ nhớ của buffer đó riêng.
- Cần điểm đồng bộ trước khi công bố snapshot kết quả hoàn chỉnh.

### 20.1. Vì sao hai tile không chồng index vẫn có thể false share?

Giả sử mỗi phần tử `float64` 8 byte và dòng cache 64 byte: một dòng có thể chứa tám phần tử.

```text
Một hàng C:
... [c0 c1 c2 c3 c4 c5 c6 c7] [c8 c9 ...]
         └──── một cache line ────┘

Worker A ghi c0..c3
Worker B ghi c4..c7
```

Không có ô nào được ghi bởi cả hai worker, nhưng cả hai vẫn có thể tranh quyền ghi một dòng cache. Trong một bài toán có thời gian ghi lớn, điều đó có thể làm throughput giảm.

Một chiến lược là **phân chia theo dải hàng** hoặc **căn chỉnh ranh giới tile với granularity ghi khi có thể**. Tuy nhiên, số hàng/cột, base alignment, stride và cache line thực tế đều ảnh hưởng; không có quy tắc “chia mỗi 8 số” áp dụng an toàn cho mọi buffer và CPU.

### 20.2. Tiled algorithm có thể tạo race nếu ownership không rõ

Nếu hai worker cùng tích lũy vào **một tile C** với những dải `kk` khác nhau:

```text
Worker A: C tile += A tile0 × B tile0
Worker B: C tile += A tile1 × B tile1
```

cả hai ghi cùng các ô của C, gây data race nếu không đồng bộ. Cần chọn:

- Một worker độc quyền tính trọn tile C.
- Mỗi worker có **partial result buffer riêng**, rồi reduction theo thứ tự được kiểm soát.
- Hoặc cơ chế atomic/synchronization thích hợp nếu có lý do rõ.

Reduction song song trên số thực có thể làm thay đổi thứ tự cộng, nên tính lặp lại bit-for-bit phải được quy định riêng.

### 20.3. Trình tự publish kết quả

```mermaid
flowchart LR
    A["Snapshot input A/B ổn định"] --> B["Lập danh sách tile C"]
    B --> C["Giao tile C không chồng lấp"]
    C --> D["Worker tính trên vùng được sở hữu"]
    D --> E["Barrier / chờ tất cả tile hoàn thành"]
    E --> F["Kiểm tra bất biến kết quả"]
    F --> G["Công bố snapshot C"]
```

Nếu một worker lỗi giữa chừng, không nên cho client đọc một snapshot **được hứa là hoàn tất** nhưng thực tế chỉ có một phần tile đã tính. Cần bỏ workspace hoặc đánh dấu trạng thái partial theo hợp đồng.

## 21. Đúng đắn trước tối ưu: Jacobi và Gauss–Seidel

Một lỗi rất thường gặp là tối ưu thứ tự vòng lặp mà không xác nhận thuật toán có phụ thuộc dữ liệu.

Xét cập nhật lưới:

```text
new[r,c] = average(old neighbors)
```

**Jacobi:** mọi điểm của bước thời gian mới được tính từ **snapshot cũ**. Có thể chia tile độc lập để tính các ô đầu ra, miễn halo được đọc từ input cũ.

**Gauss–Seidel:** mỗi điểm có thể dùng **giá trị mới vừa cập nhật** của những điểm đã xử lý trước đó. Thứ tự duyệt là một phần của thuật toán; đổi thứ tự tile có thể làm kết quả thay đổi, dù công thức tại từng điểm trông giống nhau.

So sánh:

| Tiêu chí | Jacobi | Gauss–Seidel |
| --- | --- | --- |
| Dữ liệu đọc | Snapshot từ bước trước | Có thể đọc giá trị mới cập nhật trong cùng bước |
| Song song từng tile đầu ra | Thường dễ tổ chức nếu input ổn định | Cần xem phụ thuộc và thứ tự |
| Buffer | Thường dùng input/output riêng | Có thể cập nhật tại chỗ theo thứ tự xác định |
| Đổi loop order | Giữ phép tính của một bước nếu output độc lập | Có thể đổi ý nghĩa cập nhật |
| Halo | Cần halo từ input snapshot | Cần chính sách giao tiếp/cập nhật phụ thuộc |

Trong ứng dụng nghiệp vụ, tương tự: hai batch cập nhật tài khoản có thể không hoán đổi được nếu lệnh sau phụ thuộc số dư sau lệnh trước. **Tính cục bộ không được phép làm hỏng thứ tự nghiệp vụ.**

### 21.1. Sai số số thực và tính xác định

Ngay cả khi không có phụ thuộc trạng thái, đổi thứ tự cộng các đóng góp cũng có thể làm khác kết quả số thực do làm tròn. Có thể đặt yêu cầu:

- **Bit-for-bit:** cùng byte đầu ra trên môi trường được chỉ định.
- **Sai số tuyệt đối/tương đối:** kết quả đủ gần reference theo ngưỡng.
- **Bất biến miền nghiệp vụ:** ví dụ bảo toàn tổng khối lượng trong một sai số cho phép.

Nếu cần tái lập kết quả khi dùng nhiều worker, phải điều chỉnh cả **thứ tự reduction, kiểu số và chính sách làm tròn**; tile size đơn thuần không giải quyết điều này.

## 22. Tile size không thể chọn chỉ bằng kích thước cache

Một ước lượng working set là **điểm bắt đầu**, nhưng tile size thực tế còn liên quan:

| Yếu tố | Ảnh hưởng |
| --- | --- |
| Số cột/row stride | Truy cập có liên tiếp hay nhảy qua nhiều dòng? |
| Cache associativity | Các dòng có cạnh tranh cùng set không? |
| Hardware prefetch | Các luồng truy cập có dễ được dự đoán không? |
| TLB/page | Tile chạm bao nhiêu trang và theo mẫu nào? |
| SIMD width | Chiều tile có phù hợp vector/microkernel không? |
| Thread count | Nhiều worker có cùng chia cache hoặc bandwidth không? |
| Packing | Có thêm bản sao tile để tạo layout thuận lợi không? |
| Halo size | Tile quá nhỏ tăng tỷ lệ dữ liệu halo bị lặp |
| Kernel compute intensity | Tile có tạo đủ phép toán trên mỗi byte không? |
| Edge distribution | Kích thước không chia hết tạo bao nhiêu tile không đầy? |
| GC/JIT/compiler | Code vòng lặp có được tối ưu hoặc gặp overhead không? |
| NUMA và bộ nhớ đa socket | Dữ liệu thuộc vùng nhớ gần worker nào? |

### 22.1. TLB và page locality

Cache line thường nhỏ hơn page bộ nhớ rất nhiều. Một thuật toán nhảy giữa các trang xa nhau có thể gặp **TLB misses** do phải dịch nhiều địa chỉ ảo sang vật lý.

Tiling có thể làm các truy cập tập trung vào một số ít trang trong một khoảng thời gian. Nhưng điều đó còn phụ thuộc layout ma trận, stride và page size của hệ thống.

Không nên suy ra “tile fit L1” đồng nghĩa “không có TLB miss”. Hai loại tài nguyên là khác nhau.

### 22.2. NUMA và quy mô lớn hơn cache

Trên máy nhiều socket, **Non-Uniform Memory Access (NUMA)** làm chi phí truy cập phụ thuộc nút bộ nhớ và lõi đang chạy. Phân vùng tile theo worker, cách khởi tạo bộ nhớ và vị trí dữ liệu có thể ảnh hưởng hiệu năng.

Đây là tầng tối ưu riêng, quan trọng ở một số máy chủ nhiều lõi; không nên đưa các giả định NUMA vào một ứng dụng đơn luồng thông thường khi chưa có bằng chứng.

### 22.3. GPU không dùng nguyên mô hình tile của CPU

GPU cũng dùng tile và có các vùng bộ nhớ như register/shared memory/cache/global memory, nhưng **granularity thực thi và ngân sách tài nguyên khác CPU**. Tile tối ưu cho L1 CPU không nhất thiết phù hợp GPU shared memory.

Nếu port thuật toán sang GPU, cần thiết kế lại theo giới hạn thread block, register pressure, shared memory, coalesced access, synchronization và occupancy của nền tảng ấy.

## 23. Chia tile thích nghi và cache-oblivious

Hai cách tiếp cận thường thấy:

**Cache-aware tiling:** chọn tile size dựa vào hiểu biết về cache, kiểu dữ liệu và workload. Có thể là cấu hình, autotune hoặc quy tắc của thư viện.

**Cache-oblivious algorithms:** tổ chức tính toán bằng cách chia đệ quy mà không cố định một tile size trực tiếp dựa vào một cache cụ thể. Một số thuật toán được thiết kế sao cho khi vùng bài toán đủ nhỏ, việc chia đệ quy tạo locality tốt ở nhiều cấp cache.

Ví dụ ý tưởng chia ma trận đệ quy:

```text
multiply(A,B,C):
  nếu bài toán nhỏ:
      kernel cơ sở
  ngược lại:
      chia A/B/C thành các vùng con
      xử lý những đóng góp hợp lệ giữa các vùng
```

**Không phải mọi chương trình đệ quy đều cache-oblivious hiệu quả.** Độ phức tạp call stack, layout thật, phụ thuộc tính toán và kernel cơ sở vẫn quan trọng. Đệ quy quá sâu trong JavaScript có thể tăng overhead hoặc vượt call stack.

### 23.1. Autotuning kích thước tile

Một hệ thống có thể thử nhiều `tileSize` trên dữ liệu đại diện rồi lưu lựa chọn tốt. Nhưng autotune phải có giới hạn:

- Chọn các kích thước hợp lệ và giới hạn bộ nhớ.
- Giữ cùng kết quả theo hợp đồng.
- Đo nhiều lần trên điều kiện đủ ổn định.
- Không dùng tập dữ liệu bí mật/nhạy cảm làm output của benchmark.
- Phân biệt kết quả cho ma trận nhỏ và ma trận lớn.
- Không khẳng định một kích thước thắng trên mọi kiến trúc và mọi runtime.

Đôi khi chỉ cần thử các giá trị như `8,16,24,32,48,64` là đủ để tìm lựa chọn tương đối tốt; nhưng **không có danh sách cố định tối ưu cho mọi hệ thống**.

## 24. Benchmark: chứng minh tile có tạo lợi ích không

Một benchmark có ích cần so **cùng công việc** và đảm bảo kết quả đúng.

### 24.1. Chuẩn bị ma trận tương đương

```typescript
function makeMatrix(
  rows: number,
  cols: number,
  seed: number
): Matrix {
  if (
    !Number.isSafeInteger(rows) ||
    !Number.isSafeInteger(cols) ||
    rows < 0 ||
    cols < 0 ||
    !Number.isSafeInteger(rows * cols)
  ) {
    throw new RangeError("Hình dạng không hợp lệ");
  }

  const data = new Float64Array(rows * cols);

  // Dữ liệu xác định, không dựa vào Math.random().
  for (let i = 0; i < data.length; i++) {
    data[i] = ((i * 17 + seed) % 97) / 97;
  }

  return { rows, cols, data };
}
```

`makeMatrix` tạo dữ liệu theo công thức đơn giản để có thể tái lập cùng test trong phạm vi số nhỏ. Đây không phải bộ sinh ngẫu nhiên chất lượng cao và không nên dùng làm nguồn dữ liệu mật mã.

### 24.2. Một hàm đo thời gian tối thiểu

```typescript
function timeMatrix(
  label: string,
  run: () => Matrix,
  repetitions: number
): void {
  if (
    !Number.isSafeInteger(repetitions) ||
    repetitions < 1
  ) {
    throw new RangeError("repetitions không hợp lệ");
  }

  // Warm-up sơ bộ. Benchmark nghiêm ngặt cần nhiều mẫu hơn.
  let checksum = run().data[0] ?? 0;
  checksum += run().data[0] ?? 0;

  const start = performance.now();
  for (let i = 0; i < repetitions; i++) {
    const result = run();
    checksum += result.data[0] ?? 0;
  }
  const elapsedMs = performance.now() - start;

  console.log({
    label,
    elapsedMs,
    perRunMs: elapsedMs / repetitions,
    checksum,
  });
}

const benchA = makeMatrix(192, 192, 1);
const benchB = makeMatrix(192, 192, 2);

timeMatrix("naive", () => multiplyNaive(benchA, benchB), 5);

for (const tile of [8, 16, 24, 32, 48, 64]) {
  timeMatrix(
    "tiled " + tile,
    () => multiplyTiled(benchA, benchB, tile),
    5
  );
}
```

Mã đo trong môi trường JavaScript có `performance.now()`. **Đây là minh họa phương pháp**, không phải kết quả benchmark; không có con số tốc độ nào được suy ra từ đoạn code. Đối với workload có nguồn dữ liệu lớn, thời gian cấp phát output và GC có thể là thành phần đáng kể — cần báo rõ có đo cả cấp phát hay chỉ kernel.

### 24.3. Kiểm chứng trước khi so tốc độ

Với số thực, dùng sai số có ngưỡng:

```typescript
function matricesClose(
  x: Matrix,
  y: Matrix,
  absTolerance = 1e-9,
  relTolerance = 1e-9
): boolean {
  if (
    x.rows !== y.rows ||
    x.cols !== y.cols ||
    x.data.length !== y.data.length
  ) {
    return false;
  }

  for (let i = 0; i < x.data.length; i++) {
    const a = x.data[i];
    const b = y.data[i];

    if (!Number.isFinite(a) || !Number.isFinite(b)) {
      return false;
    }

    const diff = Math.abs(a - b);
    const scale = Math.max(Math.abs(a), Math.abs(b));

    if (diff > absTolerance + relTolerance * scale) {
      return false;
    }
  }

  return true;
}

const benchReference = multiplyNaive(benchA, benchB);

for (const tile of [1, 8, 16, 24, 32, 48, 64, 257]) {
  const actual = multiplyTiled(benchA, benchB, tile);
  if (!matricesClose(benchReference, actual)) {
    throw new Error("Tiling tạo kết quả khác ngưỡng");
  }
}
```

Đoạn kiểm tra `matricesClose` từ chối `NaN`/`Infinity` và dùng tổng hợp sai số tuyệt đối/tương đối. Ngưỡng `1e-9` chỉ phù hợp minh họa với ma trận thử này, không phải ngưỡng chuẩn cho mọi bài toán khoa học. Với bài toán rất lớn, tình trạng điều kiện kém, phép toán có nhiều bước hoặc dữ liệu cực đại, nên chọn tiêu chí ổn định số học riêng.

### 24.4. Cách thu số liệu đáng tin hơn

- Chạy nhiều vòng đo và báo **median, spread**, không chỉ một elapsed time.
- Đảo thứ tự các phiên bản để giảm thiên lệch do cache/JIT.
- Test cả ma trận nhỏ vừa cache, vừa/giáp ranh giới cache và lớn hơn LLC.
- Test kích thước **không chia hết** tile.
- Tách thời gian xây input, chuyển layout, pack tile, kernel và cấp phát output khi cần.
- Dùng profiler để xem bottleneck ở CPU, cache miss, memory bandwidth hay GC.
- Giữ kiểm tra kết quả ngoài đoạn timing hoặc kiểm tra checksum đúng cách.
- Kiểm tra máy không quá tải/giảm xung bất thường; ghi lại runtime và cấu hình.

### 24.5. Counter nào trả lời câu hỏi nào?

| Chỉ số | Diễn giải | Lưu ý |
| --- | --- | --- |
| Wall-clock time | Người dùng thực sự phải đợi bao lâu? | Chịu ảnh hưởng scheduler và GC |
| Throughput | Số phần tử/tác vụ mỗi giây | Các phiên bản phải làm cùng việc |
| L1/L2/LLC miss | Dữ liệu thiếu ở cấp cache được đo | L1 miss không đồng nghĩa DRAM access |
| DRAM read/write bytes | Lưu lượng bộ nhớ ngoài nếu phần cứng cung cấp | Không suy từ số L1 miss × 64 |
| Instructions/cycles | Chi phí thực thi | Bị ảnh hưởng bởi nhánh/JIT |
| Cache-to-cache traffic | Gợi ý chi phí coherence/false sharing | Cần kiểm tra vị trí worker và workload |
| Page/TLB events | Áp lực dịch địa chỉ | Khác cache miss dữ liệu |
| Allocation/GC | Chi phí vùng đệm tạm/runtime | Tiling thêm buffer có thể tăng áp lực GC |

## 25. Những sai lầm phổ biến

**“Chia nhỏ dữ liệu thì chắc chắn nhanh hơn.”** Không. Nếu chỉ quét một lần theo thứ tự tốt, chunking có thể không giảm lần nạp nào và chỉ thêm overhead.

**“Tile nhỏ hơn cache danh nghĩa thì chắc chắn vừa cache.”** Không. Working set còn metadata, stack, các tile khác, associativity, dữ liệu cạnh tranh và prefetch.

**“Có thể chọn tile size bằng cách lấy căn bậc hai của cache rồi dùng ở mọi thuật toán.”** Không. Ma trận có A/B/C; stencil có halo; phép tính theo cột có stride khác; phần tử có kích thước và số mảng khác.

**“Tile size bằng kích thước SIMD là tối ưu.”** Không. SIMD width, số register, lượng dữ liệu tái sử dụng và cache capacity là các yếu tố khác nhau.

**“Mỗi cache miss tương đương một lần đọc DRAM.”** Không. Miss ở L1 có thể được phục vụ bởi L2/LLC hoặc cache khác.

**“Nhân ma trận tiled làm giảm độ phức tạp từ \(O(N^3)\) xuống \(O(N^2)\).”** Sai. Với phép nhân ma trận chuẩn, tiling thay tổ chức truy cập và tái sử dụng; số phép nhân/cộng vẫn tỷ lệ \(O(N^3)\).

**“Halo chỉ là phần bị thừa nên có thể bỏ đi.”** Không. Halo chứa dữ liệu lân cận cần để tính đúng các ô sát biên tile. Bỏ halo hoặc đọc sai bước thời gian sẽ làm sai stencil.

**“Một tile đọc/ghi độc lập là đủ để chạy song song an toàn.”** Cần chứng minh worker không chồng vùng ghi, không dùng alias mutable ngoài ý muốn, có điểm đồng bộ và không phá thứ tự nghiệp vụ.

**“Hai tile không chồng index thì không có false sharing.”** Không hẳn. Hai vùng ghi khác nhau vẫn có thể nằm trong cùng cache line.

**“Một vòng lặp tiled nhanh hơn trong microbenchmark sẽ làm cả sản phẩm nhanh hơn.”** Không nhất thiết. Tổng thời gian có thể bị chi phối bởi I/O, chuyển layout, kiểm tra dữ liệu, mạng hoặc bước khác. Cần đo toàn pipeline.

**“Đổi loop order không ảnh hưởng kết quả.”** Có thể ảnh hưởng sai số số thực hoặc làm thay đổi ngữ nghĩa nếu thuật toán có phụ thuộc cập nhật.

**“Dùng thuật toán cache-oblivious thì khỏi cần đo.”** Không. Kernel cơ sở, stack overhead, layout và phần cứng vẫn quyết định hiệu năng thực.

## 26. Checklist thiết kế blocking/tiling

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| **Workload** | Phép tính đọc/ghi dữ liệu nào; phần tử nào được dùng lại nhiều lần? |
| **Working set** | Trong một tile cần những buffer, metadata, halo và output nào? |
| **Ngân sách** | Tile có đủ nhỏ để có cơ hội tận dụng cấp cache mục tiêu? Có chừa chỗ cho dữ liệu khác? |
| **Bố trí** | AoS/SoA/AoSoA, row-major/column-major và stride có phù hợp thứ tự loop không? |
| **Cache line/TLB** | Truy cập có liên tiếp, split line, nhảy nhiều page hay tranh cache set không? |
| **Kích thước tile** | Có thử nhiều giá trị, tile chữ nhật, mép không đầy và workload khác nhau không? |
| **Bộ nhớ tạm** | Có pack/convert hay tạo object/buffer ngoài ý muốn không? |
| **Độ chính xác** | Đổi thứ tự tính có giữ kết quả đúng trong ngưỡng yêu cầu không? |
| **Phụ thuộc** | Có ràng buộc kiểu Jacobi/Gauss–Seidel hoặc thứ tự nghiệp vụ cần giữ không? |
| **Ownership** | Ai ghi mỗi tile, ai đọc input, có mutation làm hỏng snapshot không? |
| **Song song** | Vùng ghi có chồng lấp hoặc false sharing? Có đồng bộ trước khi công bố? |
| **Benchmark** | Đã kiểm tra đúng đầu ra, đo nhiều lượt và có số liệu ngoài microbenchmark không? |

Một chương trình nhỏ, ít dữ liệu hoặc không phải đường xử lý nóng có thể **không cần** áp dụng kỹ thuật này. Độ phức tạp bổ sung chỉ đáng giá khi hiểu được mục tiêu và có phép đo chứng minh.

## 27. Bài tập thực hành

### Bài tập 1: Ước lượng working set ma trận

Cho ba tile vuông \(T\times T\) của `float64`, mỗi phần tử 8 byte.

**Yêu cầu:** Tính working set payload khi \(T=16\), \(T=32\), \(T=64\). Nếu chỉ đặt ngân sách dữ liệu mô hình 24 KiB, những kích thước nào thỏa?

**Gợi ý:** \(W=3T^2\times8\). Các kết quả lần lượt 6 KiB, 24 KiB, 96 KiB; \(T=16\) và \(T=32\) thỏa ngân sách tính theo mô hình.

### Bài tập 2: Xử lý tile cuối không đầy

Một ma trận có 70 hàng, 50 cột. Chọn tile size 32 cho hai chiều.

**Yêu cầu:** Có bao nhiêu tile kết quả? Những kích thước tile ở mép là bao nhiêu?

**Gợi ý:** Theo chiều hàng có 32, 32, 6; theo chiều cột có 32, 18. Có \(3\times2=6\) tile kết quả. Mỗi vòng lặp dùng `Math.min` để xử lý kích thước thực.

### Bài tập 3: Đổi loop order của phép nhân ma trận

Với ma trận row-major, so sánh cách duyệt `i,j,k` và `i,k,j`.

**Yêu cầu:** Xác định stride khi truy cập `B[k,j]` ở vòng trong của mỗi cách, và lý giải tác động locality. Nêu vì sao phải kiểm tra kết quả số thực.

**Gợi ý:** Trong `i,j,k`, `k` tăng làm địa chỉ `B` nhảy `N` phần tử. Trong `i,k,j`, `j` tăng làm `B` theo cột liên tiếp trong một hàng. Việc tích lũy và làm tròn có thể khác.

### Bài tập 4: Tính halo của stencil

Một tile đầu ra 40×40, stencil có bán kính 2 ô theo cả hàng/cột.

**Yêu cầu:** Tính kích thước input tối đa có halo, tỷ lệ số ô input/ô output và payload nếu dùng `float32`.

**Gợi ý:** Input \(44\times44=1936\) ô; output 1600 ô; tỷ lệ \(1936/1600=1{,}21\). Payload input riêng là \(1936\times4=7744\) byte.

### Bài tập 5: Jacobi và Gauss–Seidel

Hai phiên bản cập nhật lưới đều tính trung bình lân cận. Phiên bản A đọc từ input cũ và ghi sang output mới; phiên bản B ghi đè input và đọc giá trị mới ở những vị trí đã đi qua.

**Yêu cầu:** Giải thích vì sao đổi thứ tự tile giữa hai phiên bản không có cùng ý nghĩa; chỉ ra phiên bản nào thuận lợi hơn khi chạy nhiều worker độc lập trên các tile đầu ra.

**Gợi ý:** A là dạng Jacobi, dùng snapshot đầu vào ổn định. B có phụ thuộc cập nhật kiểu Gauss–Seidel; không được tùy tiện chia tile độc lập.

### Bài tập 6: Không có reuse thì có cần tile?

Một hàm duyệt một mảng 100 triệu số, nhân mỗi số với 2 rồi ghi vào buffer kết quả.

**Yêu cầu:** Đề xuất có nên chia tile chỉ vì cache hay không, nêu ít nhất hai lý do khác vẫn có thể dùng chunking.

**Gợi ý:** Một luồng streaming liên tiếp đã có locality tốt; tile không giảm byte bắt buộc. Chunking có thể phục vụ phân chia công việc, kiểm soát bộ nhớ trung gian hoặc báo tiến độ.

### Bài tập 7: Chọn layout cho ECS

Một `MovementSystem` chỉ cần `positionX` và `velocityX` của 500.000 entity mỗi frame, trong khi tên hiển thị và lịch sử chỉ đọc thỉnh thoảng.

**Yêu cầu:** Đề xuất layout/chunk cho trường nóng, xác định working set của 4.096 entity nếu mỗi trường dùng `float32`, chưa tính ID/metadata.

**Gợi ý:** Với SoA hai cột, payload nóng là \(4096\times2\times4=32768\) byte = 32 KiB. Nếu dùng AoS chứa nhiều trường lạnh, footprint có thể lớn hơn.

### Bài tập 8: Song song hóa tile kết quả

Hai worker được giao hai tile `C` khác nhau nhưng nằm cạnh nhau trên cùng hàng của ma trận `float64`.

**Yêu cầu:** Phân biệt data race với false sharing; đề xuất thay đổi cách chia việc để giảm khả năng tranh line.

**Gợi ý:** Mỗi ô thuộc đúng một worker tránh ghi trùng về logic; tuy nhiên hai tile có thể đụng cùng cache line ở ranh giới. Có thể chia dải hàng hoặc căn chỉnh ranh giới và đo.

### Bài tập 9: Benchmark theo cấp cache

Một tối ưu tiled nhanh hơn trên ma trận 128×128 nhưng chậm hơn trên ma trận 1024×1024.

**Yêu cầu:** Nêu những giả thuyết khả dĩ và cách kiểm tra, không chỉ chọn kết luận “tile không tốt”.

**Gợi ý:** Tile size có thể quá nhỏ/quá lớn, chi phí loop, working set, cache set, JIT, layout và bộ nhớ đỉnh thay đổi theo kích thước. Thử nhiều tile sizes và profiler/counters khi có.

### Bài tập 10: Kiểm tra chi phí dữ liệu tạm

Một pipeline có ba bước xử lý ảnh, mỗi bước tạo một mảng full-size mới. Bạn muốn gộp chúng vào tile để giảm cấp phát.

**Yêu cầu:** Chỉ ra điều kiện để fusion hợp lệ, cách tính halo khi có hai phép lọc lân cận liên tiếp và chiến lược kiểm thử kết quả.

**Gợi ý:** Hai bộ lọc bán kính 1 có thể cần halo hiệu dụng đến bán kính 2 nếu tính hai bước trong cùng tile. Cần input snapshot phù hợp và không được dùng giá trị chưa hoàn tất từ tile khác. So kết quả với pipeline gốc.

### Bài tập 11: Tile hình chữ nhật

Một bước nhân ma trận dùng `float32` và tile \(T_M=32\), \(T_N=64\), \(T_K=16\).

**Yêu cầu:** Tính tổng payload A/B/C tile theo mô hình \(4(T_MT_K+T_KT_N+T_MT_N)\), và cho biết nó có nhỏ hơn ngân sách 32 KiB hay không.

**Gợi ý:** \(32\times16=512\), \(16\times64=1024\), \(32\times64=2048\) phần tử; tổng 3584 phần tử ×4 = 14.336 byte, khoảng 14 KiB. Chưa gồm metadata/packing/đối tượng khác.

### Bài tập 12: Lựa chọn trên hệ thống nhiều CPU

Một hệ thống có nhiều worker và các socket NUMA. Mỗi worker xử lý tile của vùng dữ liệu lớn.

**Yêu cầu:** Ngoài cache size, hãy liệt kê ít nhất bốn dữ kiện cần thu thập trước khi chọn tile và cách phân việc.

**Gợi ý:** Vị trí cấp phát bộ nhớ, số luồng, cache chia sẻ, băng thông NUMA, affinity, kích thước trang, phân bố tải, false sharing và tần suất trao đổi dữ liệu giữa các tile.

## 28. Ghi nhớ

**Chia dữ liệu thành khối vừa với working set** là cách tổ chức việc tính toán để các giá trị cần dùng trong một đoạn xử lý có cơ hội được lưu ở cấp bộ nhớ gần CPU và **tái sử dụng nhiều lần trước khi chuyển vùng**. Mục tiêu không phải tạo tile nhỏ nhất, mà là chọn **đơn vị công việc giảm truy cập bộ nhớ không cần thiết mà vẫn giữ nguyên kết quả**.

Các nguyên tắc cốt lõi:

- **Bắt đầu từ reuse:** nhân ma trận và stencil có mẫu tái sử dụng rõ; một phép quét tuần tự đơn giản có thể không cần tiling.
- **Ước lượng working set đúng thành phần:** input, output, buffer trung gian, halo, record stride, index và metadata đều có thể ảnh hưởng.
- **Chọn tile theo nhiều ràng buộc:** cache, TLB, SIMD, số worker, halo overhead, kiểu số và độ lớn bài toán.
- **Giữ tính đúng đắn:** xử lý tile mép, ranh giới, định danh, sai số số thực, phụ thuộc dữ liệu và thứ tự nghiệp vụ.
- **Giữ quyền sở hữu vùng ghi:** các worker có thể đọc snapshot chung, nhưng mỗi vùng kết quả cần quy tắc ghi và công bố rõ ràng.
- **Đo theo workload:** time, throughput, byte thực truyền, cache/TLB events và chi phí cấp phát mới xác nhận lợi ích.

Đó là tinh thần của **DATA_ORIENTED_PROGRAMMING**: làm rõ dữ liệu, hợp đồng và tác vụ; giới hạn mutation vào vùng được sở hữu; rồi chọn bố trí và thứ tự xử lý dựa trên **mẫu truy cập thực tế**. Một tile phù hợp có thể biến nhiều lượt nạp lại dữ liệu thành những phép tính được thực hiện ngay khi dữ liệu còn nóng — nhưng chỉ khi thuật toán có reuse và thiết kế được chứng minh đúng.

