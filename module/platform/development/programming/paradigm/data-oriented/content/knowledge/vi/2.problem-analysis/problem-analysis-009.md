# Thiết lập dữ liệu mẫu đại diện và tiêu chí đánh giá thiết kế

> **Chương:** Phân tích bài toán  
> **Module:** Data Oriented Programming (DOP) — thiết kế dữ liệu có hợp đồng rõ ràng, phép biến đổi tách khỏi trạng thái; đánh giá cả tính dễ hiểu lẫn hiệu năng của cách bố trí dữ liệu, tính cục bộ, ECS, xử lý theo lô và SIMD.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Xác định **workload** (tập thao tác thực tế) và viết **hợp đồng dữ liệu** trước khi lập bộ dữ liệu mẫu.
2. Thiết kế dữ liệu mẫu đại diện theo hình dạng, số lượng, phân bố, tính thưa/dày, vòng đời và các tình huống biên.
3. Tạo dữ liệu tổng hợp có thể tái lập bằng seed, đồng thời kiểm chứng dữ liệu mẫu không phá vỡ bất biến.
4. Phân biệt **bộ dữ liệu kiểm thử tính đúng đắn**, **bộ dữ liệu benchmark** và **dữ liệu chịu tải/bất thường**.
5. Xây dựng tiêu chí so sánh thiết kế gồm tính đúng đắn, thời gian chạy, độ trễ, thông lượng, bộ nhớ, chi phí chuyển đổi và khả năng bảo trì.
6. Lập một thí nghiệm công bằng để so sánh các biểu diễn như mảng bản ghi (AoS), các cột (SoA), các cách xử lý theo lô hoặc ECS mà không kết luận chỉ dựa trên một con số.

## 2. Bắt đầu từ câu hỏi: dữ liệu nào và phép xử lý nào?

Một thiết kế dữ liệu chỉ có ý nghĩa trong **ngữ cảnh sử dụng**. Một mảng một triệu bản ghi có thể được truy cập theo nhiều cách:

- Quét mọi bản ghi để tính tổng.
- Tra cứu một bản ghi theo mã định danh.
- Chỉ đọc hai trường số và bỏ qua các trường khác.
- Cập nhật một phần nhỏ bản ghi liên tục.
- Nhóm theo khóa có phân bố lệch.
- Nhận dữ liệu dưới dạng luồng, xử lý theo lô, rồi ghi kết quả.

Các thao tác này có thể dẫn tới lựa chọn cấu trúc và bố trí rất khác nhau. Vì vậy, trước khi đo tốc độ, hãy viết ra **đầu vào**, **phép biến đổi**, **đầu ra**, **điều kiện hợp lệ** và **mẫu truy cập**.

Ví dụ xuyên suốt: một dịch vụ xử lý **dòng hàng của đơn hàng**. Mỗi dòng hàng có:

- `id`: định danh duy nhất trong tập đang xét.
- `skuId`: mã sản phẩm dưới dạng số nguyên.
- `quantity`: số lượng nguyên dương.
- `unitPriceVnd`: đơn giá theo VND, số nguyên không âm.
- `active`: dòng hàng có được tính vào tổng hiện tại hay không.

Yêu cầu nghiệp vụ đầu tiên: tính tổng tiền của các dòng hàng đang hoạt động.

\[
T = \sum_{i=1}^{N}
\begin{cases}
q_i \times p_i & \text{khi active}_i \\
0 & \text{khi không active}_i
\end{cases}
\]

Trong đó `q_i` và `p_i` lần lượt là số lượng và đơn giá của dòng thứ `i`.

Dù triển khai bằng AoS hay SoA, kết quả của cùng một tập bản ghi **phải giống nhau** nếu đã giữ nguyên ngữ nghĩa, miền số và quy tắc tính toán. Đây là tiêu chí bắt buộc trước khi so sánh hiệu năng.

## 3. Dữ liệu mẫu đại diện là gì?

**Dữ liệu mẫu đại diện** (*representative dataset*) là tập dữ liệu mô phỏng được những đặc điểm của đầu vào mà hệ thống sẽ gặp, trong phạm vi câu hỏi cần đánh giá. Tính đại diện không có nghĩa là sao chép mọi bản ghi sản xuất; nó có nghĩa là giữ lại các đặc điểm **có thể làm thay đổi hành vi hoặc kết quả thiết kế**.

Bộ dữ liệu chỉ chứa 1.000 dòng hàng ngẫu nhiên đều, giá trị luôn nhỏ và không có trường hợp biên rất hữu ích để kiểm tra phép tính cơ bản. Nhưng bộ đó không đủ để kết luận về hiệu năng khi hệ thống thật có hàng triệu dòng, nhiều khóa sản phẩm lặp lại và các đợt cập nhật đồng thời.

Bốn chiều cần xem xét:

| Chiều | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Hình dạng** (*shape*) | Bản ghi có trường nào; trường nào tùy chọn; quan hệ ra sao? | Bản ghi phẳng; lồng thông tin giảm giá; một số loại dòng khác nhau |
| **Quy mô** (*scale*) | Có bao nhiêu phần tử, kích thước mỗi phần tử, số khóa phân biệt? | 100, 100.000 hay 1 triệu dòng; 500 hay 20.000 SKU |
| **Phân bố** (*distribution*) | Giá trị và khóa có xuất hiện đều không? | 80% dòng thuộc 1% SKU nóng; nhiều giá bằng 0; nhiều giá trị sát ngưỡng |
| **Vòng đời và truy cập** (*lifecycle / access*) | Đọc, ghi, thêm, xóa, tái sử dụng ra sao? | Quét theo lô, cập nhật trạng thái, thêm dòng mới, xóa sau khi hết hạn |

Một dữ liệu mẫu có thể đại diện cho **một thao tác** nhưng không đại diện cho toàn bộ hệ thống. Ví dụ dữ liệu SoA là một ứng viên tốt khi quét các cột số liên tục, nhưng không đủ thông tin để đánh giá thao tác tìm một đơn hàng và hiển thị mọi trường.

### 3.1. Chất lượng mẫu phụ thuộc câu hỏi nghiên cứu

Trước khi tạo dữ liệu, hãy viết một hoặc nhiều giả thuyết kiểm chứng được:

- **Giả thuyết A:** Với tác vụ chỉ đọc `quantity`, `unitPriceVnd` và `active` trên một triệu dòng, SoA có thể giảm lượng dữ liệu không liên quan phải đọc so với một số cách lưu theo bản ghi.
- **Giả thuyết B:** Với tác vụ tra cứu và cập nhật một dòng theo `id`, biểu diễn có chỉ mục có thể quan trọng hơn việc dùng AoS hay SoA.
- **Giả thuyết C:** Với luồng dữ liệu tăng liên tục, xử lý theo lô có thể tăng thông lượng nhưng cũng tăng thời gian chờ của phần tử đầu lô.
- **Giả thuyết D:** Với tác vụ tính toán trên nhiều thực thể có cùng component, ECS có thể giúp tổ chức truy vấn và vòng lặp; lợi ích cần được đối chiếu với chi phí quản lý component.

Các giả thuyết này dẫn trực tiếp đến việc chọn hồ sơ dữ liệu, phép đo và điều kiện so sánh.

## 4. Bước 1 — Mô tả hợp đồng và bất biến của mẫu

Để tạo dữ liệu có giá trị, trước hết xác định dữ liệu **hợp lệ** là gì. Với ví dụ dòng hàng:

| Thuộc tính | Hợp đồng của bài toán minh họa | Vì sao cần |
| --- | --- | --- |
| `id` | Số nguyên duy nhất trong tập, từ 1 trở lên | Tra cứu và so khớp cùng dòng hàng |
| `skuId` | Số nguyên từ 1 đến `skuCount` | Kiểm soát số khóa phân biệt và phân bố nóng |
| `quantity` | Số nguyên từ 1 đến 100 | Tránh số âm, số thực và giá trị không thực tế cho ví dụ |
| `unitPriceVnd` | Số nguyên từ 0 đến 200.000 | Diễn đạt tiền VND không có phần lẻ; có trường hợp giá 0 |
| `active` | Boolean | Xác định rõ điều kiện tính tổng |
| Tổng tính toán | Không vượt giới hạn số nguyên an toàn của JavaScript | Kết quả AoS/SoA có thể so sánh chính xác |

Các giới hạn 100 và 200.000 **là giả định của ví dụ**, không phải quy tắc phổ quát cho hệ thống bán hàng. Trong dự án thực tế, các giới hạn phải xuất phát từ hợp đồng, quan sát dữ liệu và quy tắc nghiệp vụ.

Phân biệt hai lớp:

1. **Đầu vào chưa tin cậy:** có thể sai kiểu, thiếu trường, vượt miền hoặc chứa khóa lạ. Lớp này cần kiểm tra và phản hồi lỗi.
2. **Dữ liệu đã kiểm tra cho lõi tính toán:** đã thỏa bất biến; có thể được dùng để đo hiệu năng của thuật toán thuần hoặc vòng lặp xử lý.

Không trộn ngẫu nhiên dữ liệu sai hợp đồng vào benchmark lõi tính toán, trừ khi mục tiêu của benchmark chính là **đo chi phí kiểm tra hoặc xử lý lỗi**.

### 4.1. Hợp đồng còn bao gồm ngữ nghĩa

Cần quy định:

- Tổng tiền là **trước hay sau giảm giá**, có bao gồm thuế và phí hay không.
- `active=false` có nghĩa “không tính”, chứ không phải “số lượng bằng 0”.
- Hai dòng có cùng `skuId` có được phép tồn tại không? Trong ví dụ, **có** vì `id` mới là định danh duy nhất.
- Thứ tự dòng có ảnh hưởng đến kết quả không? Với tổng số nguyên an toàn, tổng không phụ thuộc thứ tự; với phép biến đổi có làm tròn từng bước, thứ tự và quy tắc làm tròn có thể quan trọng.

Dữ liệu có đúng kiểu nhưng sai ý nghĩa vẫn làm benchmark đánh giá nhầm thiết kế.

## 5. Bước 2 — Xây dựng ma trận hồ sơ dữ liệu

Một bộ mẫu duy nhất thường che khuất trường hợp xấu. Hãy dùng **ma trận nhiều hồ sơ** (*profiles*) để bao phủ các tình huống cần đo.

| Hồ sơ | Quy mô ví dụ | Phân bố dữ liệu | Mục đích |
| --- | ---: | --- | --- |
| **Tiny / smoke** | 10–100 dòng | Vài SKU, giá trị rõ ràng | Xác minh đầu ra bằng tay; phát hiện lỗi cơ bản |
| **Typical / bình thường** | 100.000 dòng | Phân bố gần với sử dụng dự kiến | Đo workload thường gặp |
| **Peak / đỉnh tải** | 1.000.000 dòng | Cùng quy tắc, quy mô lớn hơn | Đo thông lượng, cấp phát và áp lực bộ nhớ |
| **Skewed / lệch khóa** | 1.000.000 dòng | Ví dụ 80% dòng thuộc 1% SKU | Đánh giá nhóm, tra cứu, khóa nóng |
| **Boundary / biên hợp lệ** | Từ vài dòng đến quy mô lớn | Dữ liệu sát cận dưới/cận trên, trống hoặc giá 0 khi cho phép | Bắt lỗi tràn, nhầm miền, chia cho 0, sai chỉ mục |
| **Mutation / thay đổi** | Theo số thực thể và số cập nhật | Nhiều cập nhật ngẫu nhiên, thêm/xóa theo lô | Đo chi phí duy trì chỉ mục và cấu trúc |

Các con số trong bảng là **đầu vào minh họa**, cần thay bằng số đo hoặc giả định được ghi rõ của hệ thống thực.

### 5.1. Đừng chỉ đổi số phần tử

Một tập 1 triệu dòng có thể có 1 triệu mã SKU khác nhau, hoặc chỉ 100 mã. Hai trường hợp đều có cùng `N` nhưng tác vụ nhóm theo `skuId` khác nhau rõ rệt:

- Ít SKU: nhiều lần truy cập cùng một bộ đếm; kết quả nhóm nhỏ.
- Nhiều SKU: bảng nhóm lớn hơn; truy cập và cấp phát phân tán hơn.
- SKU lệch mạnh: nhóm nóng được cập nhật thường xuyên, có thể gây tranh chấp trong xử lý song song.

Tương tự, một luồng chứa 100.000 dòng mỗi giây có thể đến đều theo thời gian hoặc dồn thành một đợt ngắn. Trường hợp thứ hai thử thách hàng đợi và cơ chế backpressure.

### 5.2. Phân biệt dữ liệu trống và dữ liệu không hợp lệ

Nếu hợp đồng cho phép tập dòng hàng rỗng thì kết quả tổng là 0. Nếu hợp đồng quy định ít nhất một dòng, tập rỗng cần nằm trong bộ **kiểm tra từ chối đầu vào**, không nằm trong bộ đầu vào hợp lệ của phép tính.

Các trường hợp biên đáng kiểm tra:

- Một dòng duy nhất.
- Tất cả `active=false`.
- Tất cả `unitPriceVnd=0`.
- Một SKU xuất hiện ở mọi dòng.
- Tất cả SKU khác nhau.
- Giá trị sát giới hạn số nguyên hoặc giới hạn kiểu mảng.
- Các dòng đến theo thứ tự bất kỳ.
- Thêm/xóa làm số phần tử thay đổi giữa các lượt.
- Với luồng sự kiện: bản ghi trễ, trùng lặp, sai thứ tự và đợt gửi bù.

**Không ép mọi tình huống vào một dataset.** Các tập nhỏ, có mục tiêu rõ, sẽ dễ tái hiện lỗi và quy trách nhiệm cho nguyên nhân hơn.

## 6. Bước 3 — Chọn nguồn dữ liệu và bảo đảm khả năng tái lập

Ba cách chuẩn bị thường gặp:

| Nguồn | Điểm mạnh | Giới hạn |
| --- | --- | --- |
| **Dữ liệu thực đã xử lý phù hợp** | Thể hiện phân bố, mức độ thiếu, tương quan và đỉnh tải đã quan sát | Có thể chứa thông tin nhạy cảm; quá khứ không bảo đảm đại diện cho tương lai |
| **Dữ liệu tổng hợp có quy tắc** (*synthetic*) | Dễ tái lập, dễ tạo biên, điều khiển quy mô và mức lệch | Có thể bỏ sót tương quan hoặc hiện tượng hiếm nếu mô hình hóa đơn giản |
| **Dữ liệu thủ công nhỏ** | Dễ kiểm tra bằng tay và tạo ca lỗi chính xác | Không đại diện cho thông lượng hoặc chi phí bộ nhớ ở quy mô lớn |

Trong thực hành, nên kết hợp: dữ liệu thủ công cho điều kiện đúng/sai, dữ liệu tổng hợp cho benchmark có kiểm soát và phân bố được hiệu chỉnh từ quan sát thực tế nếu có quyền sử dụng.

Để tái lập, ghi lại ít nhất:

- **Phiên bản quy tắc sinh dữ liệu** và **seed**.
- Hồ sơ, số phần tử, số khóa phân biệt, tỷ lệ khóa nóng và miền giá trị.
- Cách chuẩn hóa dữ liệu, cách xử lý phần tử lỗi.
- Thứ tự dữ liệu hoặc quy tắc xáo trộn.
- Phiên bản mã, runtime, cấu hình phần cứng và lệnh chạy benchmark.

Chỉ ghi “dùng dữ liệu ngẫu nhiên” không đủ, vì hai lần chạy có thể nhận hai tập có đặc tính rất khác nhau.

### 6.1. Cảnh giác với dữ liệu sản xuất

Nếu sử dụng dữ liệu thực, cần quyền phù hợp và cơ chế bảo vệ thông tin nhạy cảm; ẩn danh đơn giản có thể không đủ nếu các trường có thể kết hợp để suy ra danh tính. Nên ưu tiên đặc trưng thống kê tổng hợp (phân bố, phân vị, tỷ lệ null, tương quan, đỉnh tải) để điều khiển dữ liệu tổng hợp khi việc sao chép dữ liệu gốc là không cần thiết.

## 7. Ví dụ mã: tạo mẫu có seed và hồ sơ phân bố

Ví dụ TypeScript sau tạo dòng hàng **hợp lệ** với hai chế độ: phân bố gần đều và phân bố khóa lệch. Chương trình không phụ thuộc thư viện bên ngoài. Hàm sinh số giả ngẫu nhiên có seed phục vụ **benchmark tái lập**, không dành cho mục đích mật mã.

```ts
type Line = Readonly<{
  id: number;
  skuId: number;
  quantity: number;
  unitPriceVnd: number;
  active: boolean;
}>;

type Profile = "uniform" | "skewed";

function makeRandom(seed: number): () => number {
  if (!Number.isInteger(seed) || seed === 0) {
    throw new Error("seed phải là số nguyên khác 0");
  }

  let state = seed >>> 0;
  if (state === 0) {
    throw new Error("seed phải có phần 32 bit khác 0");
  }

  return () => {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    state >>>= 0;
    return state / 4294967296; // [0, 1)
  };
}

function generateLines(
  count: number,
  skuCount: number,
  seed: number,
  profile: Profile
): Line[] {
  if (
    !Number.isSafeInteger(count) || count < 0 ||
    !Number.isSafeInteger(skuCount) || skuCount < 1 ||
    count > 1_000_000
  ) {
    throw new Error("count hoặc skuCount ngoài miền ví dụ");
  }

  const random = makeRandom(seed);
  const hotSkuCount = Math.max(1, Math.ceil(skuCount * 0.01));
  const lines: Line[] = [];

  for (let i = 0; i < count; i++) {
    const chooseHot =
      profile === "skewed" && random() < 0.8;
    const skuRange = chooseHot ? hotSkuCount : skuCount;

    lines.push({
      id: i + 1,
      skuId: 1 + Math.floor(random() * skuRange),
      quantity: 1 + Math.floor(random() * 100),
      unitPriceVnd: Math.floor(random() * 200001),
      active: random() < 0.9
    });
  }

  return lines;
}

const typical = generateLines(100_000, 2_000, 2026, "uniform");
const skewed = generateLines(100_000, 2_000, 2026, "skewed");
```

**Giải thích thiết kế bộ sinh:**

- Cùng các tham số và seed sẽ cho cùng một chuỗi đầu ra trong cùng logic tính toán.
- `id` không lặp; `quantity` thuộc 1–100; `unitPriceVnd` thuộc 0–200.000; `active` là boolean.
- Chế độ `skewed` cho khoảng 80% cơ hội chọn SKU từ nhóm “nóng” gồm 1% SKU đầu tiên; 20% còn lại vẫn có thể chọn SKU nóng. Vì vậy **tỷ lệ thực tế của nhóm nóng cao hơn hoặc bằng khoảng 80% trên trung bình**, không chính xác tuyệt đối 80%.
- `count` được giới hạn trong ví dụ để tránh tạo tập dữ liệu lớn ngoài ý muốn. Giới hạn RAM thực tế còn phụ thuộc runtime và cấu trúc đối tượng.
- Bộ sinh này chỉ thay đổi phân bố `skuId`, còn số lượng/đơn giá/trạng thái sinh theo các quy tắc đơn giản. Nó **chưa mô phỏng** sự tương quan như hàng bán chạy thường có giá khác hoặc trạng thái hoạt động thay đổi theo thời gian.

Lưu ý: Nếu cần kiểm chứng nhiều hồ sơ với cùng seed, vẫn phải lưu rõ từng hồ sơ; “cùng seed” không có nghĩa hai tập `uniform` và `skewed` chứa các bản ghi tương ứng nhau từng trường.

### 7.1. Bổ sung ca biên xác định

Dữ liệu ngẫu nhiên rất khó bảo đảm tình huống hiếm xuất hiện. Dùng một bộ ca thủ công:

```ts
const boundaryCases: ReadonlyArray<Line[]> = [
  [], // Chỉ hợp lệ nếu hợp đồng cho phép tập rỗng
  [
    { id: 1, skuId: 1, quantity: 1,
      unitPriceVnd: 0, active: true }
  ],
  [
    { id: 1, skuId: 1, quantity: 100,
      unitPriceVnd: 200000, active: true },
    { id: 2, skuId: 1, quantity: 1,
      unitPriceVnd: 15000, active: false }
  ]
];
```

Với tập thứ ba, tổng tiền phải là 20.000.000 VND, vì dòng không hoạt động không được tính. Những giá trị cố định có đáp án tính tay giúp phát hiện lỗi điều kiện lọc hoặc lỗi nhân số.

### 7.2. Dữ liệu sai hợp đồng cần bộ riêng

Một bộ kiểm thử parser/validator có thể chứa:

```json
[
  {"id": 1, "skuId": 2, "quantity": "3",
   "unitPriceVnd": 1000, "active": true},
  {"id": 2, "skuId": 2, "quantity": -1,
   "unitPriceVnd": 1000, "active": true},
  {"id": 3, "skuId": 2, "quantity": 1.5,
   "unitPriceVnd": 1000, "active": true},
  {"id": 4, "skuId": 2, "quantity": 1,
   "unitPriceVnd": 1000}
]
```

Từng bản ghi phải bị từ chối **nếu** hợp đồng yêu cầu `quantity` là số nguyên dương và `active` là trường bắt buộc. Mẫu này kiểm tra **tính đúng đắn của biên vào**, không phải trường hợp hợp lệ để đo tốc độ phép cộng tổng.

## 8. Bước 4 — Định nghĩa workload trước khi chạy thử

**Workload** là mô tả thao tác mà hệ thống thực sự thực hiện, gồm tỷ lệ, tần suất, kích thước, độ đồng thời và đầu ra cần quan sát. Ví dụ:

| Workload | Hoạt động | Tần suất giả định | Đặc điểm cần đo |
| --- | --- | --- | --- |
| **W1 — Scan** | Quét tất cả dòng hoạt động và tính tổng | 60% lượt xử lý | Tốc độ quét, bộ nhớ truy cập, kết quả tính |
| **W2 — Lookup** | Tra cứu theo `id` rồi đọc cả bản ghi | 20% | Độ trễ tra cứu và chi phí chỉ mục |
| **W3 — Update** | Đổi trạng thái hoặc số lượng một phần tử | 15% | Chi phí ghi, đồng bộ và duy trì cấu trúc |
| **W4 — Group** | Nhóm tổng tiền theo `skuId` | 5% | Độ lệch khóa, bộ nhớ cho nhóm, thao tác băm |

Tỷ lệ là **giả định minh họa**. Nếu hệ thống thực tế có 95% lookup và 5% scan thì kết luận từ bảng trên không áp dụng trực tiếp.

Với mỗi workload, cần ghi:

- Kích thước đầu vào hoặc số phần tử mỗi yêu cầu.
- Phần trăm đọc/ghi, tần suất cập nhật, độ đồng thời.
- Phân bố khóa và mức độ trùng lặp.
- Giới hạn độ trễ đầu cuối hoặc thông lượng bắt buộc.
- Có bao gồm parse, validate, chuyển đổi bố trí, I/O hay chỉ phần lõi tính toán?
- Bất biến trước và sau thao tác.
- Cách kết quả sẽ được tiêu thụ để tránh phép tính bị bỏ qua khi tối ưu.

### 8.1. Tách các phạm vi đo

Hai câu hỏi khác nhau cần hai phép đo khác nhau:

1. **Đo lõi xử lý:** dữ liệu đã hợp lệ và có sẵn ở bố trí cần dùng. So sánh chi phí của vòng lặp AoS và SoA khi quét.
2. **Đo đầu cuối:** từ dữ liệu đầu vào, qua parse/validate/chuyển đổi, xử lý và xuất kết quả. So sánh tổng chi phí sử dụng thiết kế trong ứng dụng.

Nếu SoA cần chuyển đổi mảng đối tượng sang nhiều mảng số trước mỗi lần quét, chỉ đo vòng lặp SoA sẽ bỏ sót một chi phí quan trọng. Nếu chuyển đổi một lần nhưng quét 1.000 lần, chi phí chuyển đổi được phân bổ trên nhiều lượt hơn. Cần đo theo đúng vòng đời dữ liệu.

## 9. Bước 5 — Thiết kế các phương án để so sánh công bằng

Một thí nghiệm tốt thay đổi **một giả thuyết chính tại một thời điểm**, giữ những yếu tố khác tương đương và kiểm chứng rằng các phương án xử lý cùng ý nghĩa.

Ví dụ so sánh AoS và SoA cho phép tính W1.

### 9.1. Phương án A: mảng bản ghi (AoS ở mức logic)

```ts
type Line = Readonly<{
  id: number;
  skuId: number;
  quantity: number;
  unitPriceVnd: number;
  active: boolean;
}>;

function totalActiveAoS(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    if (line.active) {
      total += line.quantity * line.unitPriceVnd;
    }
  }
  return total;
}
```

Trong TypeScript, `Line[]` là mảng các tham chiếu đến đối tượng do engine quản lý. Đây là “AoS” theo cách tổ chức **logic**, không bảo đảm các đối tượng JavaScript nằm sát nhau như `struct[]` của C/C++.

### 9.2. Phương án B: các cột số liên tục (SoA)

```ts
type Columns = Readonly<{
  quantity: Uint16Array;
  priceVnd: Uint32Array;
  active: Uint8Array;
}>;

function toColumns(lines: readonly Line[]): Columns {
  const n = lines.length;
  const quantity = new Uint16Array(n);
  const priceVnd = new Uint32Array(n);
  const active = new Uint8Array(n);

  for (let i = 0; i < n; i++) {
    const line = lines[i];
    quantity[i] = line.quantity;
    priceVnd[i] = line.unitPriceVnd;
    active[i] = line.active ? 1 : 0;
  }

  return { quantity, priceVnd, active };
}

function totalActiveSoA(columns: Columns): number {
  const { quantity, priceVnd, active } = columns;
  if (quantity.length !== priceVnd.length ||
      quantity.length !== active.length) {
    throw new Error("Các cột phải cùng chiều dài");
  }

  let total = 0;
  for (let i = 0; i < quantity.length; i++) {
    if (active[i]) {
      total += quantity[i] * priceVnd[i];
    }
  }
  return total;
}

const lines = generateLines(100_000, 2_000, 2026, "uniform");
const columns = toColumns(lines);

const a = totalActiveAoS(lines);
const b = totalActiveSoA(columns);
if (a !== b) {
  throw new Error("Hai biểu diễn cho kết quả khác nhau");
}
```

Đoạn ví dụ giả định các hàm và kiểu từ các khối mã trước được đặt chung trong một tệp. **Bước chuyển đổi** `toColumns` phải nhận dữ liệu đã kiểm tra hợp đồng, vì typed array có thể chuyển đổi hoặc cắt giá trị ngoài miền một cách âm thầm. Trường hợp đầu vào chưa tin cậy phải validate trước; riêng `Line` ở TypeScript không bảo đảm hợp lệ tại runtime.

Với miền giả định (`quantity` ≤ 100, `unitPriceVnd` ≤ 200.000, `N` ≤ 1.000.000), tổng lớn nhất là:

\[
1.000.000 \times 100 \times 200.000
= 20.000.000.000.000
\]

Giá trị này nhỏ hơn `Number.MAX_SAFE_INTEGER` của JavaScript (9.007.199.254.740.991), nên phép nhân và phép cộng số nguyên trong ví dụ có thể so sánh chính xác. Với dữ liệu giá trị lớn hơn, cần đổi cách biểu diễn hoặc kiểm tra giới hạn trước khi tính.

### 9.3. Đối chiếu đủ các chi phí

Khi hai phương án có ý nghĩa và đầu ra như nhau, hãy so sánh:

- Thời gian tạo dữ liệu và parse đầu vào (nếu nằm trong phạm vi).
- Thời gian xây dựng biểu diễn hoặc chỉ mục.
- Thời gian chạy W1 và các workload khác.
- Bộ nhớ đỉnh và số lần cấp phát.
- Chi phí cập nhật, thêm/xóa phần tử.
- Chi phí chuyển dữ liệu về hình dạng dùng cho API/giao diện.
- Độ phức tạp của hợp đồng, cách kiểm tra lỗi và bảo trì.

Không dùng kết quả W1 để khẳng định SoA tối ưu cho lookup W2 hoặc update W3.

## 10. Bước 6 — Xây dựng tiêu chí đánh giá

Một bộ tiêu chí cân bằng phải bao gồm **tính đúng đắn**, **đặc tính phi chức năng** và **độ phức tạp thiết kế**.

### 10.1. Nhóm A — Điều kiện bắt buộc (*hard gates*)

Đây là các điều kiện không được đánh đổi để lấy tốc độ:

| Điều kiện | Cách kiểm chứng | Tiêu chuẩn |
| --- | --- | --- |
| Hợp đồng dữ liệu | Các ca đầu vào đúng/sai và kiểm tra bất biến | Chỉ chấp nhận dữ liệu phù hợp hợp đồng |
| Ngữ nghĩa tương đương | Chạy cùng dataset trên các phương án | Cùng đầu ra theo quy tắc đã công bố |
| Miền số an toàn | Kiểm tra giới hạn kiểu và giá trị cực đại | Không tràn/cắt số âm thầm |
| Tính nhất quán | Kiểm tra cập nhật, trạng thái và đồng thời nếu có | Không vi phạm bất biến vòng đời |
| Khả năng khôi phục | Thử lỗi khi đọc/ghi, thay đổi cấu trúc hoặc gián đoạn | Có hành vi lỗi và khôi phục xác định |

Nếu không vượt một điều kiện bắt buộc, phương án **chưa đủ điều kiện** để đưa vào bảng xếp hạng hiệu năng.

### 10.2. Nhóm B — Hiệu năng và tài nguyên

| Chỉ số | Ý nghĩa | Cách ghi và lưu ý |
| --- | --- | --- |
| **Latency** | Thời gian hoàn thành một yêu cầu/lô | Ghi ms; phân biệt lõi xử lý và đầu cuối |
| **p50, p95, p99** | Phân vị thời gian phản hồi | Dùng đủ số mẫu để phân vị đuôi có ý nghĩa; ghi số lượng và phương pháp tính |
| **Throughput** | Số yêu cầu/phần tử xử lý mỗi giây | Ghi đơn vị chính xác: rows/s, batches/s, requests/s |
| **Peak memory** | Bộ nhớ cao nhất trong thử nghiệm | Ghi RSS/heap/allocated tùy công cụ; không trộn các đại lượng |
| **Allocations / GC** | Cấp phát và tạm dừng gom rác | Có thể gây biến động độ trễ ở runtime quản lý bộ nhớ |
| **CPU và cache** | Mức sử dụng CPU, cache miss, băng thông | Cần công cụ hỗ trợ và hiểu rõ cách đo trên nền tảng |
| **Conversion cost** | Chi phí chuyển AoS ↔ SoA hoặc xây chỉ mục | Phải tính theo tần suất chuyển đổi |
| **Startup / warm-up** | Chi phí khởi tạo và tối ưu JIT | Quan trọng với tác vụ chạy một lần hoặc tác vụ ngắn |

Với thông lượng:

\[
\text{Throughput} =
\frac{\text{số phần tử hoàn thành}}{\text{tổng thời gian tính bằng giây}}
\]

Nếu một phép quét 100.000 dòng mất 10 ms, thông lượng tương ứng là 10 triệu dòng/giây cho **phép quét đó**. Không suy ra dịch vụ có thể phục vụ 10 triệu yêu cầu HTTP/giây; một yêu cầu và một dòng là hai đơn vị khác nhau.

### 10.3. Nhóm C — Độ rõ ràng và chi phí bảo trì

Một thiết kế nhanh hơn nhưng gây lỗi chỉ mục, phức tạp khi cập nhật hoặc phá vỡ hợp đồng API có thể không đáng dùng.

Một rubric đơn giản:

| Câu hỏi | Cách đánh giá |
| --- | --- |
| Mô hình có dễ giải thích cho nhóm nghiệp vụ? | Các khái niệm, đơn vị và bất biến có tên rõ ràng |
| Phép xử lý có dễ kiểm thử độc lập? | Có thể truyền đầu vào xác định, so sánh đầu ra, hạn chế tác dụng phụ |
| Trạng thái biến đổi có ranh giới rõ? | Biết ai sở hữu và khi nào được thay đổi |
| Biểu diễn có dễ thêm trường, thêm loại dữ liệu? | Đo chi phí sửa đổi và khả năng tương thích |
| Dễ quan sát lỗi? | Có log/metric hữu ích, có ca kiểm chứng tái lập |
| Phù hợp năng lực đội ngũ? | Độ phức tạp được hỗ trợ bởi yêu cầu và lợi ích đo được |

Có thể chấm theo thang 1–5 kèm giải thích, nhưng **không thay thế đo lường bằng điểm cảm tính**. Cần người đánh giá thống nhất ý nghĩa từng mức và ghi lý do cho mỗi điểm.

## 11. Bước 7 — Thiết kế quy trình benchmark đáng tin cậy

### 11.1. Trước khi đo

1. **Chốt mã và dataset**: cùng phiên bản, seed, hồ sơ, quy mô.
2. **Xác minh kết quả**: so sánh với đáp án nhỏ tính tay và đối chiếu các phương án trên dữ liệu lớn.
3. **Xác định phạm vi thời gian**: lõi thuật toán hay toàn bộ pipeline, có tính chuyển đổi/khởi tạo hay không.
4. **Khống chế môi trường**: cùng máy, CPU, runtime, cờ tối ưu, tài nguyên nền và cấu hình dữ liệu.
5. **Làm nóng khi phù hợp**: với JIT, chạy lượt không tính thời gian trước khi thu mẫu; cũng cần phép đo riêng nếu cold start là yêu cầu.
6. **Chọn số lần lặp**: đủ lớn để thấy độ biến thiên; đặc biệt khi đánh giá p95/p99 phải thu đủ nhiều quan sát.
7. **Đặt thứ tự thí nghiệm hợp lý**: luân phiên hoặc thay đổi thứ tự các phương án qua các phiên để giảm ảnh hưởng nhiệt độ CPU và tiến trình nền.

### 11.2. Trong khi đo

- Dùng đồng hồ đơn điệu có độ phân giải phù hợp, chẳng hạn `performance.now()` trong môi trường hỗ trợ.
- Đảm bảo kết quả được tiêu thụ/kiểm tra; ở môi trường biên dịch tối ưu, một phép tính không dùng có thể bị loại bỏ.
- Không log từng phần tử trong đoạn đang đo.
- Đừng vừa tạo dữ liệu, vừa tính tổng, vừa ghi file nếu muốn cô lập chi phí quét.
- Tránh dùng các phép đo quá ngắn so với độ phân giải đồng hồ; có thể gom nhiều lượt rồi quy đổi.
- Ghi hiện tượng bộ nhớ tăng, GC và điều kiện hệ thống bất thường.
- Phân biệt **xử lý nối tiếp** và **xử lý song song**; cùng tốc độ CPU cao không đồng nghĩa cùng throughput khi nhiều worker tranh tài nguyên.

### 11.3. Sau khi đo

- Kiểm tra các kết quả trả về vẫn tương đương.
- Báo cáo số mẫu, trung vị, độ phân tán (ví dụ min–max hoặc khoảng tứ phân vị) và phân vị khi đủ dữ liệu.
- Ghi rõ kết quả của từng hồ sơ: tiny, typical, peak, skewed, mutation.
- Đánh dấu các thử nghiệm thất bại hoặc phải đo lại; không chỉ chọn những lượt nhanh nhất.
- Giữ mã benchmark, seed và cấu hình có thể tái lập.

**Cẩn trọng với p99:** 20 lần lặp không đủ cơ sở tốt để ước lượng ổn định phân vị 99 của độ trễ. Nếu p99 là yêu cầu quan trọng, hãy đo rất nhiều yêu cầu đại diện qua nhiều phiên và quan sát cả các yếu tố nhiễu ngoài chương trình.

### 11.4. Mẫu mã đo thời gian cơ bản

Đoạn minh họa giả sử dữ liệu và các hàm từ mục 7 và 9 đã có sẵn:

```ts
function elapsedMs(compute: () => number): {
  samples: number[];
  result: number;
} {
  // Các lượt warm-up có thể điều chỉnh theo runtime.
  for (let i = 0; i < 5; i++) compute();

  const samples: number[] = [];
  let result = 0;

  for (let i = 0; i < 30; i++) {
    const start = performance.now();
    result = compute();
    samples.push(performance.now() - start);
  }

  return { samples, result };
}

const input = generateLines(100_000, 2_000, 2026, "uniform");
const cols = toColumns(input); // Ngoài vùng đo quét thuần
const aos = elapsedMs(() => totalActiveAoS(input));
const soa = elapsedMs(() => totalActiveSoA(cols));

if (aos.result !== soa.result) {
  throw new Error("Không tương đương về kết quả");
}

console.log({
  aosSamplesMs: aos.samples,
  soaSamplesMs: soa.samples,
  totalVnd: aos.result
});
```

Đây là **khung đo minh họa**, chưa phải bộ benchmark chuẩn: 30 lượt hữu ích để học cách ghi nhận biến thiên nhưng không đủ cho mọi đánh giá phân vị cao, và việc đo theo thứ tự cố định A rồi B có thể chịu ảnh hưởng JIT, tải nền và nhiệt CPU. Khi đánh giá nghiêm túc, hãy tăng số mẫu, luân phiên thứ tự qua các phiên, quan sát biến thiên giữa các lần chạy và dùng công cụ benchmark/profile phù hợp với môi trường.

## 12. Diễn giải kết quả mà không đánh đồng tương quan với nguyên nhân

Giả sử thu được bảng **số liệu giả định để minh họa cách đọc**, không phải kết quả benchmark đã chạy:

| Phương án | Quét 1 triệu dòng | Chi phí chuyển đổi một lần | Bộ nhớ đỉnh | Nhận xét |
| --- | ---: | ---: | --- | --- |
| A — mảng đối tượng | 15 ms | 0 ms | Cần đo trên runtime thật | Đơn giản để thao tác theo bản ghi |
| B — các typed array | 8 ms | 35 ms | Cần đo trên runtime thật | Có thể hợp với nhiều lượt quét cột |

Nếu chuyển sang SoA **cho đúng một lần quét**, thời gian cộng gộp giả định là `35 + 8 = 43 ms`, lớn hơn `15 ms`. Nếu chuyển đổi **một lần để thực hiện 100 lượt quét**, tổng là:

- A: `100 × 15 = 1.500 ms`.
- B: `35 + 100 × 8 = 835 ms`.

Đây là phép tính minh họa về **phân bổ chi phí chuyển đổi**, chưa tính nhiều yếu tố như GC, thay đổi trạng thái, lưu kết quả, mức sử dụng bộ nhớ và độ trễ đầu cuối. Nó cho thấy vì sao **vòng đời dữ liệu** có thể quan trọng hơn tốc độ của một vòng lặp đơn lẻ.

### 12.1. Không được suy luận quá mức

Từ một phép thử SoA nhanh hơn trong W1, ta **chưa thể kết luận**:

- SoA luôn nhanh hơn AoS.
- Mọi dịch vụ nên dùng typed array.
- SIMD đã được sử dụng thực sự.
- ECS sẽ cải thiện hiệu năng.
- Phương án B có độ trễ HTTP thấp hơn hoặc dùng ít RAM hơn.

Muốn khẳng định cơ chế như SIMD hay cache locality, cần công cụ và bằng chứng bổ sung, chẳng hạn profile CPU, báo cáo vectorization từ trình biên dịch (khi có), các bộ đếm phần cứng và phép đo trên kiến trúc đích. Với JavaScript, động thái tối ưu còn phụ thuộc engine và trạng thái JIT.

### 12.2. Đánh giá bằng ngưỡng chấp nhận và mức ưu tiên

Có thể đặt tiêu chí trước khi chạy thử, ví dụ **giả định yêu cầu của dự án**:

| Tiêu chí | Ngưỡng minh họa | Ý nghĩa |
| --- | --- | --- |
| Tính đúng đắn | 100% ca hợp đồng và bất biến bắt buộc đạt | Điều kiện loại trừ |
| W1 typical | Trung vị dưới 20 ms/lô | Khả năng xử lý thường gặp |
| W1 peak | Hoàn thành lô không quá 100 ms ở tải đỉnh giả định | Tính ổn định khi số phần tử tăng |
| Bộ nhớ đỉnh | Không vượt ngân sách RAM môi trường mục tiêu | Tránh lỗi tài nguyên |
| Thời gian chuyển đổi | Phải tính vào pipeline đầu cuối | Không bỏ sót chi phí |
| Khả năng cập nhật | Không phát sinh lỗi đồng bộ, sai liên kết chỉ số | Tính đúng đắn vòng đời |
| Độ phức tạp bảo trì | Có người chịu trách nhiệm, kiểm thử và khả năng mở rộng schema | Khả năng triển khai lâu dài |

Ngưỡng chỉ có giá trị khi được **gắn với yêu cầu thật**. Nếu cả hai phương án đều đáp ứng, một thiết kế rõ ràng, dễ sửa và ít chi phí chuyển đổi có thể hợp lý hơn dù không có thời gian quét thấp nhất. Nếu phương án đơn giản không đạt giới hạn tài nguyên, thiết kế phức tạp hơn có thể đáng đầu tư.

## 13. Liên hệ tới ECS, xử lý theo lô, tính cục bộ và SIMD

Việc thiết lập dữ liệu mẫu còn quan trọng với các kỹ thuật tối ưu trong Data-Oriented Design.

### 13.1. ECS: đo cả truy vấn và biến động thành phần

Trong Entity–Component–System, entity là định danh, component chứa dữ liệu và system xử lý các thực thể có tập component phù hợp. Nếu benchmark chỉ tạo một triệu entity với cùng hai component và quét tuần tự, kết quả có thể thiên về cơ chế duyệt dữ liệu.

Để đại diện cho trò chơi/mô phỏng thật, cần thêm hồ sơ:

- Entity có các tập component khác nhau.
- Nhiều entity được thêm/xóa trong mỗi khung hình.
- Component được thêm/bớt khiến thực thể đổi nhóm/archetype.
- Một số system đọc ít component, số khác ghi nhiều component.
- Mẫu cập nhật có điểm nóng hoặc truy cập ngẫu nhiên.

Đánh giá tốc độ **tạo/hủy entity**, **thêm/bớt component**, **truy vấn** và **chạy system** riêng biệt trước khi tổng hợp kết quả khung hình.

### 13.2. Batch processing: kích thước lô tạo đánh đổi

Tăng kích thước lô có thể giảm overhead điều phối nhưng gây:

- Chờ lâu hơn để đủ lô.
- Tăng bộ nhớ đệm.
- Gia tăng độ trễ của phần tử đầu tiên.
- Khó phân lập lỗi và thử lại từng phần tử.

Hãy tạo các hồ sơ theo lô 1, 100, 1.000, 10.000 phần tử (chỉ là ví dụ), ghi cả **throughput** và **độ trễ đầu cuối**. Cần mô phỏng đợt đến đều và đợt đến dồn, không chỉ đo một lô đã sẵn trong RAM.

### 13.3. SIMD: mẫu số và nhánh quyết định khả năng vector hóa

Nếu muốn đánh giá khả năng xử lý nhiều giá trị bằng cùng một chỉ thị:

- Tạo dữ liệu số đồng nhất và các mảng liên tục khi phù hợp.
- So sánh vòng lặp có điều kiện thưa/đậm đặc, tỷ lệ phần tử hoạt động khác nhau.
- Kiểm tra cả số phần tử không chia hết cho độ rộng vector.
- Giữ kết quả đầu ra tương đương; lưu ý sai số nếu dùng số thực và quy tắc làm tròn khác nhau.
- Xác minh trình biên dịch/runtime thực sự tạo mã vector hóa trước khi quy tăng tốc cho SIMD.

Đừng coi “dùng SoA” hoặc “có vòng lặp `for`” là bằng chứng đã dùng SIMD.

### 13.4. Bộ nhớ và tính cục bộ: dữ liệu nhỏ dễ đánh lừa

Một dataset vừa đủ nằm trong cache có thể làm cả hai phương án rất nhanh và che khuất chi phí truy cập RAM. Dữ liệu lớn hơn cache có thể bộc lộ khác biệt. Nhưng tăng số phần tử không đồng nghĩa thay đổi duy nhất một yếu tố: có thể đồng thời tăng áp lực GC, chi phí phân trang và thay đổi tần suất cache miss.

Vì thế, nên thử **nhiều mức quy mô** và ghi kích thước dữ liệu vật lý thay vì chỉ số bản ghi. Nếu dùng mảng đối tượng JavaScript, kích thước mỗi đối tượng không nên ước lượng như cấu trúc C vì phụ thuộc engine.

## 14. Quy trình phân tích từ yêu cầu đến quyết định

```mermaid
flowchart TD
    A["Xác định yêu cầu nghiệp vụ"] --> B["Công bố hợp đồng và bất biến"]
    B --> C["Mô tả workload và vòng đời"]
    C --> D["Lập ma trận dữ liệu mẫu"]
    D --> E["Tạo dữ liệu và kiểm tra tính đại diện"]
    E --> F["Xây các phương án thiết kế"]
    F --> G["Kiểm chứng kết quả tương đương"]
    G --> H{"Qua điều kiện bắt buộc?"}
    H -->|Không| I["Sửa thiết kế hoặc dữ liệu thử"]
    I --> G
    H -->|Có| J["Benchmark nhiều hồ sơ và workload"]
    J --> K["Tổng hợp hiệu năng, bộ nhớ, chi phí duy trì"]
    K --> L["Quyết định theo ngưỡng và nhu cầu thật"]
```

Quy trình đề xuất:

1. **Viết câu hỏi đánh giá:** “SoA có giúp W1 trên dữ liệu peak không?” thay vì “SoA có tốt không?”.
2. **Lập hợp đồng dữ liệu:** kiểu, đơn vị, miền hợp lệ, trường bắt buộc, bất biến.
3. **Vẽ workload:** tần suất quét, tra cứu, cập nhật và các tác dụng phụ.
4. **Tạo ma trận hồ sơ:** typical, peak, skewed, boundary, mutation.
5. **Sinh/thu thập dữ liệu tái lập:** seed và tham số; kiểm tra các đặc điểm thống kê mong muốn.
6. **Lấy phương án đơn giản làm baseline:** giữ được đầu ra và có thể đo lặp.
7. **Thử nghiệm trong cùng điều kiện:** xét cả lõi xử lý và đầu cuối.
8. **Ra quyết định có điều kiện:** chỉ chọn phương án thỏa hợp đồng, ngưỡng tài nguyên và chi phí duy trì.

Không cần thử mọi phương án tối ưu có thể tưởng tượng. Phạm vi thử nghiệm nên đủ để trả lời câu hỏi đã đặt ra.

## 15. Mẫu phiếu đánh giá có thể dùng trong dự án

```text
Tên thử nghiệm:
  Quét tổng tiền các dòng hàng hoạt động

Câu hỏi:
  Với workload W1, SoA có giảm thời gian quét sau khi tính
  chi phí chuyển đổi dữ liệu trong vòng đời thật không?

Hợp đồng:
  id duy nhất; skuId hợp lệ; quantity 1..100;
  unitPriceVnd 0..200000; active là boolean;
  tổng tiền là số nguyên an toàn

Dữ liệu:
  Seed: 2026
  Generator version: v1
  Typical: 100.000 dòng; 2.000 SKU; uniform
  Peak: 1.000.000 dòng; 20.000 SKU; uniform
  Skewed: 1.000.000 dòng; 80% lượt chọn nhóm 1% SKU nóng
  Boundary: giá 0, tất cả inactive, một dòng,
            giá trị cận trên

Workload:
  W1: scan tổng tiền
  W2: lookup theo id
  W3: cập nhật active/quantity
  W4: group theo skuId

Phạm vi đo:
  Core scan riêng; end-to-end gồm chuyển đổi;
  conversion một lần hay mỗi yêu cầu phải ghi rõ

Điều kiện bắt buộc:
  Kết quả đúng, không mất dữ liệu, bất biến giữ nguyên

Chỉ số:
  Median ms, p95 ms (nếu đủ mẫu), rows/s,
  peak memory, allocations, conversion ms,
  thời gian cập nhật và chi phí duy trì

Môi trường:
  Hardware / OS / runtime / phiên bản mã / cờ cấu hình

Kết luận:
  Nêu rõ phương án, hồ sơ và workload mà kết luận áp dụng;
  ghi số đo, giới hạn thử nghiệm và bước kiểm chứng tiếp theo
```

Phiếu này có thể lưu cùng mã benchmark và dữ liệu sinh mẫu để người khác tái lập hoặc phản biện kết quả.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng vài bản ghi “đẹp” | Bỏ sót lỗi biên và điểm nghẽn khi quy mô lớn | Ma trận hồ sơ nhỏ–thường–đỉnh–lệch–biên |
| Sinh ngẫu nhiên không seed | Không tái hiện chính xác khi kết quả khác nhau | Lưu seed, tham số và phiên bản generator |
| Giả định phân bố đều | Bỏ sót khóa nóng và tranh chấp cập nhật | Đo hoặc mô phỏng phân bố lệch |
| Đo vòng lặp mà bỏ chi phí chuyển đổi | Lựa chọn tối ưu cục bộ có thể chậm hơn đầu cuối | Đo cả core và end-to-end |
| So sánh hai thuật toán có ý nghĩa khác nhau | Tăng tốc do bỏ bớt công việc | Kiểm chứng đầu ra và bất biến trước benchmark |
| Dùng một lần chạy và báo thời gian nhỏ nhất | Kết luận phụ thuộc nhiễu máy/JIT | Lặp trên nhiều phiên, báo thống kê và điều kiện |
| Tuyên bố SIMD từ kết quả nhanh hơn | Gán nguyên nhân khi chưa có bằng chứng | Kiểm tra mã máy/profiler và điều kiện vector hóa |
| Chỉ đo throughput mà quên latency | Batch lớn có thể làm người dùng chờ lâu | Đo cả thông lượng và phân vị độ trễ |
| Chỉ đo thao tác đọc | Không phản ánh chi phí thêm/xóa/cập nhật | Mô phỏng đầy đủ vòng đời dữ liệu |
| Dùng bộ mẫu chứa dữ liệu cá nhân khi không cần | Tăng rủi ro riêng tư và khó chia sẻ thí nghiệm | Dùng dữ liệu tổng hợp hoặc đặc trưng thống kê phù hợp |
| “Nhanh nhất” là tiêu chí duy nhất | Thiết kế khó sửa, dễ sai, tốn tài nguyên khác | Coi tính đúng đắn là điều kiện bắt buộc; dùng nhiều tiêu chí |

## 17. Bài tập thực hành

### Bài 1 — Xây ma trận hồ sơ

Một hệ thống nhận sự kiện vị trí từ 10.000 thiết bị, trung bình một sự kiện mỗi 5 giây. Đề xuất ít nhất bốn hồ sơ dữ liệu đại diện để đánh giá luồng tiếp nhận và lưu trữ. Giải thích trường hợp nào thử nghiệm dữ liệu đến dồn và trường hợp nào thử nghiệm trùng lặp.

### Bài 2 — Tính dữ liệu và thông lượng

Giả sử 250.000 dòng hàng được xử lý trong 25 ms. Thông lượng quét theo dòng/giây là bao nhiêu? Kết quả có chứng minh dịch vụ xử lý được số yêu cầu HTTP tương đương không?

### Bài 3 — Kiểm chứng hai biểu diễn

Bạn chuyển một triệu bản ghi từ AoS sang SoA. Hãy nêu ít nhất năm bất biến phải giữ trước khi khẳng định hai phương án tương đương.

### Bài 4 — Lựa chọn benchmark công bằng

Thiết kế A đọc danh sách bản ghi và tính tổng mất 20 ms. Thiết kế B chuyển sang SoA mất 40 ms, sau đó tính tổng mất 8 ms. Nếu mỗi lô chỉ tính một lần, thiết kế nào có thời gian xử lý cộng gộp thấp hơn? Nếu cùng lô được quét 20 lần thì sao? Những khoản nào còn thiếu trong phép so sánh?

### Bài 5 — Quyết định với nhiều tiêu chí

Một thiết kế ECS làm vòng cập nhật hạt nhanh hơn 25%, nhưng thao tác thêm/bớt component chậm hơn nhiều và tăng đáng kể độ phức tạp gỡ lỗi. Hãy mô tả các thông tin cần thu thập trước khi chọn ECS cho sản phẩm.

<details>
<summary>Gợi ý đáp án</summary>

**Bài 1.** Có thể dùng: hồ sơ đều ở 2.000 sự kiện/giây (10.000 / 5), hồ sơ đỉnh tải khi nhiều thiết bị gửi cùng lúc, hồ sơ gửi bù sau mất mạng và hồ sơ có sự kiện trùng/đến trễ. Đo độ trễ, thông lượng, hàng đợi, tính đúng đắn và chính sách xử lý trùng.

**Bài 2.** `250.000 / 0,025 = 10.000.000` dòng/giây. Đây là thông lượng của phép quét đo được, không phải số yêu cầu HTTP/giây vì mỗi yêu cầu còn có I/O, mạng, kiểm tra, điều phối và chi phí khác.

**Bài 3.** Cùng số phần tử; các cột cùng độ dài; thứ tự và ánh xạ trường đến đúng bản ghi; giữ đơn vị và miền số; không cắt/tràn kiểu; giữ định danh duy nhất; giữ semantics của `active`; kết quả tính toán tương đương.

**Bài 4.** Một lần: A = 20 ms, B = 40 + 8 = 48 ms, A nhanh hơn về thời gian cộng gộp. Hai mươi lần: A = 400 ms, B = 40 + 20 × 8 = 200 ms, B nhanh hơn trong mô hình đơn giản. Còn thiếu chi phí bộ nhớ, chuyển đổi ngược, cập nhật, GC và biến thiên thời gian thực.

**Bài 5.** Cần biết tần suất chạy vòng cập nhật, số entity, mức biến động component, chi phí truy vấn archetype, số lần thêm/bớt component mỗi khung hình, chi phí bộ nhớ, khả năng gỡ lỗi, tính đúng đắn và mục tiêu độ trễ. Nên đo workload tổng hợp theo tỷ lệ thật và lập ngưỡng chấp nhận.

</details>

## 18. Tóm tắt và thuật ngữ

- **Representative dataset — Bộ dữ liệu mẫu đại diện:** dữ liệu giữ được những đặc điểm ảnh hưởng tới câu hỏi đánh giá.
- **Workload — Tập thao tác:** cách hệ thống đọc/ghi/xử lý dữ liệu cùng tần suất và điều kiện thực thi.
- **Profile — Hồ sơ dữ liệu:** nhóm tham số về quy mô, phân bố, vòng đời hoặc mẫu truy cập.
- **Distribution / skew — Phân bố / độ lệch:** cách các giá trị và khóa xuất hiện; có thể tập trung vào một số khóa nóng.
- **Boundary case — Ca biên:** đầu vào sát giới hạn hoặc trường hợp đặc biệt phải xử lý chính xác.
- **Invariant — Bất biến:** điều kiện phải giữ tại một giai đoạn đã xác định.
- **Seed — Hạt giống:** tham số khởi tạo bộ sinh giả ngẫu nhiên giúp tạo dữ liệu tái lập.
- **Baseline — Phương án chuẩn:** triển khai tham chiếu để kiểm tra tính đúng đắn và so sánh.
- **Benchmark — Phép đo hiệu năng có kiểm soát:** thí nghiệm đã xác định dữ liệu, workload, môi trường và phép đo.
- **Latency — Độ trễ:** thời gian hoàn thành một thao tác hoặc yêu cầu.
- **Throughput — Thông lượng:** số yêu cầu/phần tử hoàn thành trong một đơn vị thời gian.
- **Peak memory — Bộ nhớ đỉnh:** lượng bộ nhớ cao nhất quan sát trong phạm vi đo.
- **AoS / SoA — Mảng bản ghi / các mảng trường:** hai cách bố trí phục vụ mẫu truy cập khác nhau.
- **ECS / batch / SIMD:** lần lượt là tổ chức Entity–Component–System, xử lý theo lô và cơ chế một chỉ thị xử lý nhiều dữ liệu.

Phân tích dữ liệu mẫu đại diện và tiêu chí đánh giá là cầu nối giữa **hợp đồng nghiệp vụ** với **quyết định thiết kế kỹ thuật**. Bắt đầu từ đặc điểm dữ liệu, mẫu truy cập và vòng đời; kiểm chứng tính đúng đắn trước; rồi đo hiệu năng trong các điều kiện có thể tái lập. Cách làm này cho phép cân nhắc giữa mã nguồn dễ hiểu, quản lý trạng thái rõ ràng và tối ưu hiệu năng dựa trên bằng chứng.
