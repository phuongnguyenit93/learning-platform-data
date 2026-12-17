# Xác suất, phân phối ngẫu nhiên và hạt giống tái lập

> Ngẫu nhiên trong game là một hợp đồng giữa luật phân phối, cách lấy mẫu và những thông tin cần giữ để giải thích kết quả. Nguyên tắc cốt lõi là phân biệt “có xác suất xảy ra”, “đã xảy ra trong lần chạy này” và “có thể chạy lại đúng lần đó”; ba điều này không thay thế cho nhau.

## Mục tiêu học tập

- Mô tả không gian kết quả, biến ngẫu nhiên và xác suất của một sự kiện trong một cơ chế game cụ thể.
- Chọn phân phối phù hợp thay vì dùng một số đều cho mọi hành vi.
- Tính kỳ vọng, xác suất chuỗi và tác động của việc lấy mẫu có hoặc không hoàn lại.
- Thiết kế luồng PRNG có seed, trạng thái và thứ tự tiêu thụ rõ ràng để tái lập lỗi.
- Kiểm thử miền giá trị, trọng số, giới hạn và khả năng phát lại mà không biến một biểu đồ đẹp thành bằng chứng tuyệt đối.

## 1. Bắt đầu từ biến ngẫu nhiên, không bắt đầu từ hàm random

Giả sử một nguyên mẫu vận chuyển vật tư tạo **một gói sau mỗi yêu cầu hợp lệ**. Gói có ba loại:

| Loại | Trọng số nguyên | Xác suất mục tiêu | Điểm vật tư của gói |
| --- | ---: | ---: | ---: |
| Sỏi | 6 | 6/10 = 0,6 | 1 |
| Gỗ | 3 | 3/10 = 0,3 | 2 |
| Đèn | 1 | 1/10 = 0,1 | 4 |

Đây là thông số giả định để học lập trình, không phải kết quả cân bằng đã thử với người chơi. Không có mua lượt, tiền thật hoặc trao thưởng ngoài game.

Ta cần phân biệt:

- **Không gian kết quả**: tập `{sỏi, gỗ, đèn}` của một lần tạo gói.
- **Sự kiện**: ví dụ “gói là đèn”, hoặc “gói cho ít nhất hai điểm vật tư”.
- **Biến ngẫu nhiên X**: số điểm vật tư của một gói, nhận một trong các giá trị `1, 2, 4`.
- **Một mẫu quan sát**: kết quả cụ thể của lần gọi, chẳng hạn `gỗ`.
- **Mẫu nhiều lần**: chuỗi kết quả của những yêu cầu đã được chấp nhận.

Xác suất phải nằm trong `[0, 1]`. Các kết quả loại trừ nhau và bao phủ toàn bộ trường hợp cần có tổng xác suất bằng 1. Với bảng trên:

```text
P(gói cho ít nhất 2 điểm) = P(gỗ) + P(đèn) = 0,4
P(không phải đèn) = 1 - P(đèn) = 0,9
```

Không cộng hai sự kiện chồng nhau như thể chúng loại trừ nhau. Nếu `A` là “cho ít nhất hai điểm”, `B` là “là đèn”, thì `B` đã nằm trong `A`; `P(A hoặc B)` vẫn bằng `0,4`, không phải `0,5`.

Một đặc tả đủ để triển khai cần nói thêm:

1. Khi nào có một lần lấy mẫu: khi tiếp nhận lệnh, khi luật chấp nhận, hay khi hoạt ảnh kết thúc?
2. Kết quả trước có làm thay đổi xác suất sau không?
3. Một yêu cầu gửi lại có tạo mẫu mới không?
4. Những hệ thống nào được quyền tiêu thụ nguồn ngẫu nhiên đó?
5. Khi muốn tái lập, cần giữ seed, trạng thái hiện tại hay toàn bộ kết quả đã quyết định?

Với nguyên mẫu trong bài, luật chọn **một lần cho mỗi mã yêu cầu mới hợp lệ**, trả lại kết quả cũ khi gửi trùng và không lấy mẫu ở renderer.

## 2. Chọn đúng phân phối và đúng quan hệ giữa các lần lấy mẫu

### 2.1. Đều liên tục và đều rời rạc

Một giá trị `u` đều trong `[0, 1)` dùng để biểu diễn một vị trí trên một khoảng. Ví dụ ánh xạ `x = a + (b - a) * u` phù hợp với một tọa độ thực nếu thiết kế thật sự cần phân bố đều theo trục đó.

Một chỉ số đều trong `{0, 1, ..., n - 1}` lại là bài toán rời rạc. Hợp đồng cần ghi rõ cận trên có được lấy không. Lấy chỉ số `n` cho mảng có `n` phần tử là sai dù tất cả kết quả trước đó hợp lệ.

Không dùng `round(u * (n - 1))` để chọn đều một phần tử. Với ba phần tử, khoảng đầu và cuối chỉ rộng bằng một nửa khoảng giữa, nên xác suất không bằng nhau.

Đều theo một biến không có nghĩa đều theo mọi cách diễn giải. Ví dụ chọn bán kính đều rồi chọn góc đều sẽ tập trung điểm nhiều hơn gần tâm nếu mục tiêu là **đều theo diện tích hình tròn**. Muốn dùng phân phối không gian phải kiểm tra đại lượng mà mật độ được tính trên đó, không chỉ nhìn hình vẽ có vẻ rải rác.

### 2.2. Bernoulli: một quyết định hai kết quả

Với `u` thuộc `[0, 1)`, quy tắc `u < p` mô tả một phép thử có xác suất thành công mục tiêu là `p`:

- `p = 0`: không thành công.
- `p = 1`: luôn thành công.
- `p = 0,25`: thành công khi mẫu rơi trong phần tư đầu khoảng.

Kiểm tra `p` trước khi gọi RNG. Một giá trị `NaN`, `-0,1` hoặc `1,5` là cấu hình lỗi, không phải một mức độ may mắn mới. Mô hình trên coi nguồn `u` lý tưởng là đều; trong máy tính, nguồn là hữu hạn và thuật toán cụ thể có giới hạn riêng.

### 2.3. Phân loại có trọng số

Bảng gói vật tư dùng phân phối phân loại, không phải ba phép thử Bernoulli độc lập. Nếu tung ba lần riêng với `0,6`, `0,3`, `0,1`, có thể nhận nhiều loại cùng lúc hoặc không loại nào, trái với yêu cầu “đúng một gói”.

Với tổng trọng số `W = 10`, chọn một vé nguyên đều `r` trong `[0, 10)`:

```text
0, 1, 2, 3, 4, 5 -> sỏi
6, 7, 8          -> gỗ
9                -> đèn
```

Dùng khoảng nửa mở: sau mỗi mốc tích lũy, kiểm tra `r < upper`. Trọng số bằng 0 có khoảng rỗng và không được chọn. Trọng số âm hoặc tổng bằng 0 phải bị từ chối trước khi tiêu thụ RNG.

Trọng số là **tỷ lệ tương đối**: `[6, 3, 1]` và `[60, 30, 10]` mô tả cùng xác suất toán học. Tuy nhiên, thay biểu diễn hay thuật toán ánh xạ có thể đổi chuỗi kết quả cụ thể của một seed. “Cùng phân phối” không đồng nghĩa “cùng replay”.

### 2.4. Nhị thức, chuẩn và những công dụng khác nhau

Nếu có `n` phép thử Bernoulli độc lập với cùng xác suất `p`, số lần thành công `K` có mô hình nhị thức:

```text
P(K = k) = C(n, k) * p^k * (1 - p)^(n - k)
E[K] = n * p
```

Điều kiện độc lập và `p` không đổi là một phần của mô hình. Cơ chế bảo đảm sau chuỗi thất bại không còn đáp ứng điều kiện đó.

Phân phối chuẩn có nhiều mẫu gần trung bình hơn ở xa trung bình. Nó có thể là một mô hình cho độ lệch nhỏ của đặc tính trang trí, nhưng không tự phù hợp với mọi chỉ số game. Nếu lấy mẫu chuẩn rồi ép vào `[a, b]`, phần ở ngoài sẽ dồn thành khối xác suất tại hai đầu khi dùng `clamp`. Nếu bỏ mẫu ngoài khoảng rồi lấy lại, ta có một luật cắt cụt khác. Cả hai đều không còn là phân phối chuẩn ban đầu và không phải phân phối đều.

Chỉ thêm loại phân phối khi quyết định thiết kế cần nó. Không cần dùng chuẩn để chọn một trong ba gói có trọng số đã rõ.

### 2.5. Có hoàn lại, không hoàn lại và túi xáo trộn

Trong bảng gói của bài, mỗi lần chấp nhận lại dùng bảng `[6, 3, 1]`. Việc vừa ra sỏi không làm lượt sau “nợ” một gói đèn.

Một **túi** gồm sáu thẻ sỏi, ba thẻ gỗ và một thẻ đèn rồi rút hết trước khi nạp lại có hành vi khác:

- Sau khi rút đèn, các lần còn lại trong túi không thể là đèn.
- Trong đúng một túi đủ mười thẻ có đúng một đèn.
- Xác suất lượt sau phụ thuộc vào thành phần còn lại.
- Khi chuyển túi, một chuỗi dài không có đèn vẫn có thể vượt mười lượt: đèn ở đầu túi trước và cuối túi sau cách nhau nhiều lượt.

Với túi chỉ chứa ba thẻ `A, B, C`, đã rút `A` thì `P(B tiếp theo) = 1/2`, không còn `1/3`.

Xáo trộn Fisher–Yates cần chọn `j` đều từ `0` tới `i`, bao gồm cả `i`. Không dùng phép sắp xếp với comparator trả một dấu ngẫu nhiên: comparator đó không phải quan hệ thứ tự nhất quán và không bảo đảm các hoán vị có cùng xác suất.

## 3. Kỳ vọng không phải lịch hẹn, và chuỗi không tự sửa mình

### 3.1. Điểm trung bình và độ biến thiên

Với số điểm `X` của bảng vật tư:

```text
E[X] = 1 * 0,6 + 2 * 0,3 + 4 * 0,1 = 1,6
E[X²] = 1² * 0,6 + 2² * 0,3 + 4² * 0,1 = 3,4
Var(X) = E[X²] - E[X]² = 0,84
```

Nếu năm lần độc lập, cùng bảng và có hoàn lại, tổng `S` có:

```text
E[S] = 5 * 1,6 = 8
Var(S) = 5 * 0,84 = 4,2
```

Kỳ vọng 8 không hứa rằng ván nào cũng được 8. Riêng phép cộng kỳ vọng không cần các biến độc lập; điều kiện độc lập ở đây cần khi cộng phương sai mà không thêm các hiệp phương sai.

### 3.2. Không thấy đèn trong năm lượt không phải bằng chứng có lỗi

Nếu mỗi lượt có xác suất đèn `0,1` độc lập:

```text
P(không có đèn trong 5 lượt) = 0,9^5 = 0,59049
P(có ít nhất một đèn trong 5 lượt) = 1 - 0,9^5 = 0,40951
```

Nói “đèn có 10%, chơi năm lượt gần như phải có” là một kết luận sai. Ngược lại, thấy đèn trong ba lượt liên tiếp không chứng minh xác suất thực là 100%.

Sau bốn lượt không có đèn, xác suất lượt tiếp vẫn là `0,1` **nếu luật không thay đổi và các lượt được mô hình hóa độc lập**. Máy không có nghĩa vụ bù vận may trừ khi thiết kế đã viết một cơ chế như vậy.

### 3.3. Bảo đảm sau chuỗi thất bại là một luật mới

Xét luật khác: “Bốn lượt liên tiếp không có đèn thì lượt kế tiếp bắt buộc là đèn; sau đèn đặt lại bộ đếm”. Khi bộ đếm đã đạt bốn, xác suất đèn tiếp theo là 1, không phải `0,1`.

Số lượt chờ tới một đèn khi bắt đầu chu kỳ mới không vượt quá năm. Theo mô hình này:

```text
E[số lượt của một chu kỳ]
= 1 + 0,9 + 0,9² + 0,9³ + 0,9⁴
= 4,0951
```

Mỗi chu kỳ kết thúc bằng một đèn, nên tỷ lệ đèn dài hạn theo mô hình chu kỳ này xấp xỉ `1 / 4,0951`, cao hơn 10%. Đây không phải cách vừa bảo đảm lượt thứ năm vừa giữ nguyên mọi đặc tính của bảng độc lập ban đầu.

Nếu triển khai, phải lưu thêm bộ đếm thất bại và quy tắc tiêu thụ RNG ở lượt ép. Có hai lựa chọn: vẫn lấy rồi bỏ mẫu, hoặc bỏ hẳn lần lấy khi ép. Mỗi lựa chọn tạo đường tiêu thụ khác; chọn một, gắn phiên bản và kiểm thử. Nguyên mẫu bên dưới **không có cơ chế bảo đảm này**.

## 4. PRNG, seed và trạng thái: tái lập chính xác điều gì?

Một PRNG tạo chuỗi bằng phép biến đổi xác định trên trạng thái hữu hạn. Seed dùng để khởi tạo, còn trạng thái hiện tại chứa vị trí của nguồn trong quá trình chạy. Với một seed đã cố định, chuỗi là xác định; ta dùng ngôn ngữ xác suất để mô tả mô hình thiết kế và hành vi thống kê, không phải vì thuật toán quên mất lần gọi trước.

### 4.1. Những thứ phải giống nhau khi phát lại

Để cùng đầu vào tạo lại cùng kết quả, cần kiểm soát ít nhất:

| Thành phần | Ví dụ điều cần giữ |
| --- | --- |
| Thuật toán và phiên bản | PCG32-XSH-RR và cách khởi tạo của mẫu |
| Seed và định danh stream | Hai số được lưu bằng chuỗi thập phân |
| Luật ánh xạ | Chọn trọng số nguyên với cận trên loại trừ |
| Dữ liệu | Thứ tự gói, trọng số, đơn vị, phiên bản cấu hình |
| Đường gọi | Những lệnh nào được chấp nhận và thứ tự của chúng |
| Trạng thái khác của game | Lượt hiện tại, vật tư, bảng mã đã xử lý |

Chỉ lưu seed không đủ để khôi phục **ngay giữa ván** nếu không chạy lại toàn bộ lệnh và lần tiêu thụ trước đó. Một snapshot giữa ván cần có cả trạng thái game và trạng thái các RNG liên quan. Chỉ phục hồi RNG nhưng để tồn kho ở thời điểm khác sẽ tạo một ván mới không nhất quán.

Trong JavaScript, `Math.random()` không cung cấp API nhận seed hoặc khôi phục trạng thái do ứng dụng lựa chọn. Vì vậy không dùng nó làm nguồn duy nhất cho phần cần phát lại chính xác. Một engine có RNG riêng cũng không tự hứa chuỗi ổn định qua mọi lần nâng phiên bản; phải kiểm tra hợp đồng của engine và giữ bài kiểm tra đối chiếu.

### 4.2. Không chia sẻ nguồn luật với hiệu ứng trang trí

Nếu cùng một RNG dùng cho gói hàng và góc xoay hạt bụi, thêm hiệu ứng có thể làm gói tiếp theo đổi. Khi đó bản vá trình diễn làm thay đổi luật mà không ai chủ đích.

Tách stream theo trách nhiệm:

```mermaid
flowchart TD
    A["Seed và phiên bản ván"] --> B["Nguồn gameplay"]
    A --> C["Nguồn trang trí"]
    D["Yêu cầu người chơi"] --> E["Kiểm tra mã, giới hạn và trạng thái"]
    E -->|"Hợp lệ và mới"| B
    E -->|"Đã có kết quả"| F["Trả lại biên nhận cũ"]
    B --> G["Chọn gói theo bảng trọng số"]
    G --> H["Ghi vật tư và biên nhận"]
    H --> I["Trình bày kết quả đã xác nhận"]
    C --> I
```

Tách stream giúp tránh phụ thuộc vào **số lần gọi của hệ thống khác**. Nó không biến một PRNG thành nguồn bí mật, không tự chứng minh các biến gameplay độc lập và không thay cho việc kiểm thử chất lượng thuật toán.

### 4.3. Đừng lấy mẫu theo số khung hình nếu luật nói theo thời gian

Nếu mỗi khung hình có 1% khả năng sinh hiệu ứng, máy chạy nhiều khung hơn sẽ có nhiều cơ hội hơn trong một giây. Nếu ý định là tốc độ sự kiện theo thời gian, cần một mô hình khác.

Với mô hình thời điểm đến Poisson có tốc độ không đổi `λ`, xác suất **ít nhất một sự kiện** trong khoảng `dt` là:

```text
p(dt) = 1 - exp(-λ * dt)
```

Đây không phải công thức để mặc định sinh đúng một sự kiện rồi giữ nguyên mọi tính chất khi `dt` rất lớn. Một khoảng dài có thể chứa nhiều sự kiện; chỉ thử Bernoulli sẽ làm mất số lượng. Có thể lấy mẫu thời điểm đến tiếp theo hoặc số sự kiện theo một mô hình phù hợp. Vấn đề đó khác với năm yêu cầu rời rạc của ví dụ trong bài.

Ngay cả khi xác suất theo thời gian được giữ đúng, số lần gọi RNG giữa hai lịch khung hình vẫn có thể khác. Replay còn cần nhịp logic hoặc nhật ký sự kiện xác định.

## 5. Lấy số nguyên và trọng số mà không tự tạo lệch ánh xạ

Giả sử nguồn cho một từ đều trong `M` giá trị. Với mô hình nhỏ `M = 16`, dùng `word % 6` cho các kết quả:

```text
Dư 0, 1, 2, 3: mỗi dư có 3 từ nguồn
Dư 4, 5:       mỗi dư chỉ có 2 từ nguồn
```

Vì 16 không chia hết cho 6, phép modulo trực tiếp làm lệch xác suất. Cách khắc phục là chỉ chấp nhận một vùng có số phần tử chia hết cho 6:

```text
limit = floor(16 / 6) * 6 = 12
Giữ 0..11, bỏ 12..15 rồi lấy lại.
Trong vùng giữ lại, mỗi dư có đúng 2 từ nguồn.
```

Với nguồn 32-bit của ví dụ, `M = 2^32`. Hàm `bounded` làm tương tự. Phân tích này nói về việc **không thêm lệch do phép thu hẹp miền** khi nguồn đầu vào thỏa mô hình đều; nó không phải chứng minh mật mã hay mọi thuộc tính thống kê của nguồn.

Một lần lấy mẫu theo bảng có thể tiêu thụ nhiều hơn một từ nguồn vì có nhánh loại bỏ. Vì vậy ghi “số lần gọi RNG thô” khác với “số gói đã sinh”. Không suy ngược vị trí trạng thái chỉ bằng cách nhân số gói với một.

## 6. Ví dụ hoàn chỉnh: trạm tạo gói vật tư có thể phát lại

### 6.1. Hợp đồng của nguyên mẫu

Nguyên mẫu Node.js dưới đây có đầy đủ nguồn ngẫu nhiên, bảng trọng số, vòng yêu cầu và các assertion:

- Một ván nhận tối đa năm mã yêu cầu hợp lệ khác nhau.
- Mỗi lần mới nhận đúng một gói theo bảng `6 : 3 : 1`, có hoàn lại.
- Gửi lại cùng mã trả biên nhận cũ, không cộng vật tư hay tiêu thụ RNG lần nữa.
- Mã sai và yêu cầu vượt giới hạn không tiêu thụ RNG gameplay.
- Trang trí dùng stream khác. Thay số lần gọi trang trí không đổi chuỗi gói.
- Có bài đối chiếu từ thô đầu tiên, kiểm tra các vé ở ranh giới, nhánh rejection, trạng thái đã lưu và dữ liệu sai.
- Chỉ snapshot nguồn RNG được khôi phục trong phép thử riêng; chương trình không tuyên bố đã có bộ lưu/khôi phục toàn bộ ván.

Phần PCG32 được chuyển sang JavaScript `BigInt` từ thuật toán của Melissa O'Neill. Mẫu giữ định danh thuật toán và bài đối chiếu cụ thể; đây không phải lời hứa tương thích chuỗi với mọi RNG mang tên PCG trong engine. Chú thích nguồn/giấy phép được giữ trong mã. Phần luật trạm và dữ liệu là ví dụ riêng của bài.

Lưu nguyên khối thành `tram-goi.mjs`, rồi chạy `node tram-goi.mjs` trên một bản Node.js hỗ trợ ES modules và `BigInt`.

```javascript
import assert from "node:assert/strict";

const U32 = 2 ** 32;
const MASK64 = (1n << 64n) - 1n;
const MASK63 = (1n << 63n) - 1n;
const ALGORITHM = "pcg32-xsh-rr-js-v1";

function uint64(value, name) {
  if (typeof value !== "bigint" || value < 0n || value > MASK64) {
    throw new RangeError(`${name}: expected uint64 BigInt`);
  }
  return value;
}

function bounded(next32, n) {
  if (!Number.isSafeInteger(n) || n < 1 || n > U32) {
    throw new RangeError("n must be an integer in [1, 2^32]");
  }
  const limit = Math.floor(U32 / n) * n;
  for (;;) {
    const word = next32();
    if (!Number.isInteger(word) || word < 0 || word >= U32) {
      throw new RangeError("source must return uint32");
    }
    if (word < limit) return word % n;
  }
}

// PCG32 core adapted from Melissa O'Neill's pcg-c-basic (2014).
// Apache-2.0; https://github.com/imneme/pcg-c-basic
// License: https://www.apache.org/licenses/LICENSE-2.0
// Educational JavaScript adaptation; provided without warranty.
class Pcg32 {
  #state = 0n;
  #inc = 1n;
  #calls = 0;

  constructor(seed, stream) {
    uint64(seed, "seed");
    uint64(stream, "stream");
    if (stream > MASK63) throw new RangeError("stream must fit 63 bits");
    this.#inc = (stream << 1n) | 1n;
    this.next32();
    this.#state = (this.#state + seed) & MASK64;
    this.next32();
    this.#calls = 0; // Count outputs after initialization only.
  }

  next32() {
    if (this.#calls >= Number.MAX_SAFE_INTEGER) {
      throw new RangeError("output counter exhausted");
    }
    const old = this.#state;
    this.#state = (old * 6364136223846793005n + this.#inc) & MASK64;
    const mixed = Number(BigInt.asUintN(32, ((old >> 18n) ^ old) >> 27n));
    const rotation = Number(old >> 59n);
    this.#calls++;
    return ((mixed >>> rotation) | (mixed << ((-rotation) & 31))) >>> 0;
  }

  below(n) {
    return bounded(() => this.next32(), n);
  }

  unit() {
    return this.next32() / U32; // [0, 1), not [0, 1].
  }

  snapshot() {
    return Object.freeze({
      algorithm: ALGORITHM,
      state: this.#state.toString(),
      increment: this.#inc.toString(),
      calls: this.#calls
    });
  }

  static restore(saved) {
    if (!saved || saved.algorithm !== ALGORITHM ||
        !Number.isSafeInteger(saved.calls) || saved.calls < 0) {
      throw new TypeError("incompatible RNG snapshot");
    }
    const parse = (text) => {
      if (typeof text !== "string" || !/^(0|[1-9][0-9]*)$/.test(text)) {
        throw new TypeError("expected canonical decimal string");
      }
      return uint64(BigInt(text), "snapshot word");
    };
    const state = parse(saved.state);
    const inc = parse(saved.increment);
    if ((inc & 1n) === 0n) throw new RangeError("increment must be odd");
    const result = new Pcg32(0n, 0n);
    result.#state = state;
    result.#inc = inc;
    result.#calls = saved.calls;
    return result;
  }
}

function makeTable(rows) {
  if (!Array.isArray(rows) || rows.length === 0) {
    throw new TypeError("nonempty table required");
  }
  const ids = new Set();
  let total = 0;
  const entries = rows.map((row) => {
    if (!row || typeof row.id !== "string" ||
        !/^[a-z][a-z0-9-]{0,31}$/.test(row.id) || ids.has(row.id)) {
      throw new TypeError("unique item id required");
    }
    if (!Number.isSafeInteger(row.weight) || row.weight < 0 ||
        !Number.isSafeInteger(row.units) || row.units < 0 || row.units > 1000) {
      throw new RangeError("invalid weight or units");
    }
    ids.add(row.id);
    total += row.weight;
    if (total > U32) throw new RangeError("total weight exceeds 2^32");
    return Object.freeze({
      id: row.id, weight: row.weight, units: row.units, upper: total
    });
  });
  if (total === 0) throw new RangeError("positive total weight required");
  return Object.freeze({ total, entries: Object.freeze(entries) });
}

function pick(table, rng) {
  const ticket = rng.below(table.total);
  const item = table.entries.find((entry) => ticket < entry.upper);
  if (!item) throw new Error("RNG/table contract broken");
  return item;
}

function shuffled(items, rng) {
  if (!Array.isArray(items)) throw new TypeError("array required");
  const copy = items.slice();
  for (let i = copy.length - 1; i > 0; i--) {
    const j = rng.below(i + 1);
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

const TABLE_VERSION = "materials-6-3-1-v1";
const TABLE = makeTable([
  { id: "soi", weight: 6, units: 1 },
  { id: "go", weight: 3, units: 2 },
  { id: "den", weight: 1, units: 4 },
  { id: "disabled", weight: 0, units: 0 }
]);

function runRound(seed, cosmeticDraws = 0) {
  if (!Number.isSafeInteger(cosmeticDraws) || cosmeticDraws < 0 ||
      cosmeticDraws > 1000) throw new RangeError("invalid decoration count");
  const gameplay = new Pcg32(seed, 54n);
  const decoration = new Pcg32(seed, 99n);
  const receipts = new Map();
  const counts = { soi: 0, go: 0, den: 0 };
  let totalUnits = 0;

  function request(id) {
    if (typeof id !== "string" || !/^q[0-9]{2}$/.test(id)) {
      return Object.freeze({ accepted: false, reason: "BAD_ID" });
    }
    if (receipts.has(id)) return receipts.get(id);
    if (receipts.size === 5) {
      return Object.freeze({ accepted: false, reason: "ROUND_FULL" });
    }
    const before = gameplay.snapshot();
    const item = pick(TABLE, gameplay);
    totalUnits += item.units;
    counts[item.id]++;
    const receipt = Object.freeze({
      accepted: true, id, index: receipts.size + 1,
      item: item.id, units: item.units, totalUnits,
      rawBefore: before.calls, rawAfter: gameplay.snapshot().calls
    });
    receipts.set(id, receipt);
    for (let i = 0; i < cosmeticDraws; i++) decoration.unit();
    return receipt;
  }

  const first = request("q01");
  const second = request("q02");
  const beforeRetry = gameplay.snapshot();
  assert.equal(request("q02"), second);
  assert.equal(request("?").reason, "BAD_ID");
  assert.deepEqual(gameplay.snapshot(), beforeRetry);
  const events = [first, second, request("q03"), request("q04"), request("q05")];
  const beforeFull = gameplay.snapshot();
  assert.equal(request("q06").reason, "ROUND_FULL");
  assert.equal(request("q01"), first); // Retry remains valid after round end.
  assert.deepEqual(gameplay.snapshot(), beforeFull);

  return {
    events,
    summary: {
      table: TABLE_VERSION, seed: seed.toString(), stream: "54",
      counts: { ...counts }, totalUnits, rng: gameplay.snapshot()
    }
  };
}

// Reference vector: seed 42, stream 54, six raw outputs.
const reference = new Pcg32(42n, 54n);
assert.deepEqual(
  Array.from({ length: 6 }, () => reference.next32()),
  [0xa15c02b7, 0x7b47f409, 0xba1d3330, 0x83d2f293, 0xbfa4784b, 0xcbed606e]
);

// Every ticket is tested: mapping is not a statistical assertion.
const ticketCounts = { soi: 0, go: 0, den: 0 };
for (let ticket = 0; ticket < 10; ticket++) {
  const item = pick(TABLE, { below: (n) => { assert.equal(n, 10); return ticket; } });
  ticketCounts[item.id]++;
}
assert.deepEqual(ticketCounts, { soi: 6, go: 3, den: 1 });

// Exercise rejection without waiting for a rare live RNG value.
const scripted = [U32 - 1, 8];
let used = 0;
assert.equal(bounded(() => { used++; return scripted.shift(); }, 6), 2);
assert.equal(used, 2);
assert.throws(() => bounded(() => 0, 0));
assert.throws(() => bounded(() => U32, 6));

const baseline = runRound(42n, 0);
assert.deepEqual(runRound(42n, 0), baseline);
assert.deepEqual(runRound(42n, 12), baseline);
assert.equal(Object.values(baseline.summary.counts).reduce((a, b) => a + b, 0), 5);
assert.equal(baseline.summary.totalUnits,
  baseline.events.reduce((sum, event) => sum + event.units, 0));

const mid = new Pcg32(120n, 7n);
mid.next32();
const saved = JSON.parse(JSON.stringify(mid.snapshot()));
const tail = Array.from({ length: 12 }, () => mid.below(7));
const restored = Pcg32.restore(saved);
assert.deepEqual(Array.from({ length: 12 }, () => restored.below(7)), tail);
assert.deepEqual(restored.snapshot(), mid.snapshot());
assert.throws(() => Pcg32.restore({ ...saved, increment: "2" }));
assert.throws(() => new Pcg32(-1n, 0n));
assert.throws(() => new Pcg32(0n, 1n << 63n));
assert.throws(() => makeTable([{ id: "x", weight: 0, units: 1 }]));
assert.throws(() => makeTable([{ id: "x", weight: -1, units: 1 }]));
assert.throws(() => makeTable([
  { id: "x", weight: 1, units: 1 }, { id: "x", weight: 1, units: 1 }
]));

const bag = ["A", "B", "C", "D"];
const shuffledBag = shuffled(bag, new Pcg32(17n, 2n));
assert.deepEqual(bag, ["A", "B", "C", "D"]);
assert.deepEqual(shuffledBag.slice().sort(), bag);
assert.deepEqual(shuffled([], new Pcg32(0n, 0n)), []);

console.table(baseline.events);
console.log(JSON.stringify(baseline.summary, null, 2));
console.log("PASS: reference, boundaries, retry, streams, snapshot, validation");
```

Kết quả đã đối chiếu cho seed `42`, stream `54` và đúng mã mẫu: năm gói lần lượt là `sỏi, gỗ, sỏi, sỏi, sỏi`, tổng 6 điểm vật tư, không có đèn; trạng thái gameplay đã tiêu thụ năm từ thô. Đây là một ván tái lập cụ thể, không phải bằng chứng bác bỏ kỳ vọng 8 điểm của mô hình năm lượt.

### 6.2. Vì sao chọn cấu trúc này?

**Thứ nhất, phân phối là dữ liệu riêng.** Tỷ lệ được biểu diễn bằng trọng số nguyên, còn thuật toán duyệt mốc tích lũy không chứa nhánh riêng “10% ra đèn”. `makeTable` sao chép rồi đóng băng dữ liệu để một nơi khác không sửa trọng số giữa ván. Nếu muốn đổi bảng cho ván sau, tạo cấu hình mới và đổi `TABLE_VERSION`.

**Thứ hai, lời gọi ngẫu nhiên có chủ sở hữu.** `request` chỉ gọi `pick` sau khi kiểm tra mã và giới hạn. Phần trang trí không có quyền dùng RNG gameplay. Chạy lại với `cosmeticDraws = 12` đối chiếu **toàn bộ biên nhận và trạng thái gameplay** với bản không trang trí, chứ không chỉ so tổng điểm tình cờ trùng nhau.

**Thứ ba, kết quả được ghi trước khi hiển thị.** Một mã hợp lệ mới có biên nhận bất biến. Gửi lại đọc biên nhận cũ; không gọi `pick` rồi đoán xem có nên cộng lại không. Bộ nhớ `Map` ở đây chỉ tồn tại trong tiến trình. Muốn khôi phục sau khi đóng ứng dụng phải lưu bảng mã đã xử lý cùng trạng thái game; mẫu không cung cấp lưu trữ bền hay đồng bộ mạng.

**Thứ tư, bộ thử có các mức bằng chứng khác nhau.** Vector sáu từ giúp phát hiện thay đổi thuật toán/khởi tạo. Duyệt mười vé xác nhận ánh xạ của bảng. Nguồn có kịch bản xác nhận nhánh rejection. Các bài này không cần một seed tình cờ tạo đúng ca hiếm và cũng không tuyên bố chứng minh mọi thuộc tính thống kê của PCG32.

**Thứ năm, snapshot được gắn kiểu và phiên bản.** `BigInt` được chuyển thành chuỗi thập phân để JSON không làm mất bit. `restore` chỉ nhận đúng định danh thuật toán và increment lẻ. Đây là kiểm tra hình dạng cho snapshot do mẫu tạo, không phải xác thực nguồn đáng tin; một snapshot được sửa có thể vẫn qua kiểm tra và tạo chuỗi khác.

### 6.3. Các biên có thể quan sát trực tiếp

| Tình huống | Kết quả được yêu cầu | Dấu vết cần đối chiếu |
| --- | --- | --- |
| Vé 5 rồi vé 6 | Lần lượt sỏi và gỗ | Mốc nửa mở, không chọn cả hai |
| Vé 8 rồi vé 9 | Lần lượt gỗ và đèn | Khoảng cuối không bị bỏ quên |
| Thêm hàng trọng số 0 | Không bao giờ chọn hàng đó | Tổng vé vẫn là 10 |
| Từ nguồn `2^32 - 1` với bound 6 | Loại từ đó, lấy từ tiếp theo | Bộ đếm thô tăng thêm |
| Gửi `q02` lần nữa | Cùng biên nhận đã có | Tồn kho, lượt và RNG không đổi |
| Gửi `q06` sau năm yêu cầu | `ROUND_FULL` | Không lấy mẫu rồi mới từ chối |
| Lưu RNG rồi lấy 12 chỉ số | Phục hồi cho cùng 12 chỉ số | Snapshot cuối cũng giống |
| Tăng số hạt trang trí | Không đổi gói gameplay | Hai stream tách biệt |

Không sửa expected output chỉ để test qua khi thay hằng số PRNG. Nếu thay thuật toán có chủ đích, cần phiên bản mới, xác nhận tác động với replay cũ và chiến lược đọc dữ liệu đã lưu.

## 7. Đọc số liệu và chọn phép kiểm thử đúng mục đích

### 7.1. Bốn lớp kiểm thử khác nhau

1. **Miền và hợp đồng**: không có chỉ số ngoài mảng, không chọn trọng số 0, không chấp nhận tổng rỗng, không tiêu thụ nguồn sau lệnh sai.
2. **Tái lập**: cùng phiên bản, seed, bảng và nhật ký lệnh cho cùng kết quả; snapshot tiếp tục đúng đuôi chuỗi.
3. **Ánh xạ phân phối**: các vé đại diện có đúng số phần tử cho từng nhóm; nhánh loại bỏ được kiểm tra có chủ đích.
4. **Thống kê trên mẫu nhiều lần**: tìm dấu hiệu sai như nhầm trọng số, tương quan hoặc phân bố không đúng với mô hình. Một phép thử qua không thay thế cho ba lớp trên.

Với `N = 1000` lần độc lập và `p = 0,1`, số đèn có kỳ vọng 100 và độ lệch chuẩn theo mô hình nhị thức là:

```text
sqrt(N * p * (1 - p)) = sqrt(90) ≈ 9,49
```

Đòi luôn có đúng 100 đèn là sai. Cũng không nên chọn một khoảng chấp nhận tùy ý sau khi đã nhìn kết quả. Nếu dùng phép thử thống kê, hãy xác định giả thuyết, cỡ mẫu, mức sai lầm chấp nhận và cách xử lý nhiều phép thử trước khi chạy.

Một seed cố định giúp test lặp được, nhưng có thể che lỗi chỉ xuất hiện ở seed khác. Bộ hồi quy nên gồm nhiều seed đã ghi lại và các nguồn giả lập cho ranh giới. Tần suất gần 10% vẫn có thể đi cùng lỗi tương quan: một chuỗi cứ đúng mỗi mười lượt ra đèn có tần suất phù hợp nhưng không giống phép thử độc lập 10%.

### 7.2. Ghi dấu vết đủ dùng, không chỉ ghi “seed bị lỗi”

Một báo cáo lỗi nên có:

```json
{
  "build": "prototype-r1",
  "rngAlgorithm": "pcg32-xsh-rr-js-v1",
  "seed": "42",
  "stream": "54",
  "table": "materials-6-3-1-v1",
  "acceptedRequestIds": ["q01", "q02", "q03", "q04", "q05"],
  "note": "Giữ cả thứ tự lệnh bị từ chối hoặc gửi lại trong nhật ký đầu vào"
}
```

Đây là ví dụ hồ sơ cho việc phát lại từ đầu. Lưu thêm hash cấu hình hoặc nội dung cấu hình bất biến khi một mã phiên bản không đủ bảo đảm dữ liệu không đổi. Nếu phát lại từ giữa ván, phải lưu snapshot tương ứng của cả game và các RNG, không chỉ hồ sơ trên.

Không dùng nguồn giả ngẫu nhiên của gameplay cho token đăng nhập, bí mật phiên hay dữ liệu cần chống dự đoán. Tính tái lập có chủ đích của ví dụ phục vụ thử luật, không phục vụ bảo mật. Với game nhiều người, kết quả ảnh hưởng luật còn cần nguồn xác nhận có thẩm quyền; việc hai máy cùng seed không giải quyết việc lệnh đến khác thứ tự hoặc trạng thái bị chỉnh sửa.

## Lỗi thường gặp và cách sửa

| Cách hiểu/cách làm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| “10%” nghĩa là cứ mười lượt có đúng một lần | Gọi một chuỗi hợp lệ là lỗi hoặc thêm bù ngầm | Ghi rõ có hoàn lại, túi hay cơ chế bảo đảm |
| Reseed bằng thời gian ở mỗi lần gọi | Kết quả phụ thuộc độ phân giải đồng hồ và khó phát lại | Khởi tạo theo vòng đời ván hoặc subsystem; giữ seed và state |
| Dùng chung RNG cho loot và bụi trang trí | Thêm hiệu ứng làm đổi luật | Tách nguồn và kiểm tra log gameplay khi đổi renderer |
| Lấy mẫu trước khi kiểm tra hành động | Lệnh sai hoặc gửi trùng làm trượt chuỗi | Xác nhận quyền thực hiện rồi quyết định đúng một lần |
| Dùng `% n` trực tiếp cho mọi miền nguồn | Tự thêm lệch ánh xạ khi miền không chia hết | Dùng bounded API có hợp đồng phù hợp hoặc rejection |
| Chỉ test tần suất với một seed | Bỏ sót lỗi ranh giới, trạng thái và phụ thuộc | Kết hợp nguồn giả, vector chuẩn, replay và thống kê |
| Đổi phiên bản engine nhưng chỉ giữ seed | Replay cũ có thể đổi dù seed không đổi | Pin thuật toán/cấu hình hoặc lưu quyết định; kiểm tra tương thích |
| Ghi `BigInt` thành `Number` rồi lưu JSON | Mất bit của trạng thái 64-bit | Dùng định dạng không mất mát và kiểm tra đọc lại |

## Bài thực hành

### Bài 1. Tính trước khi chạy mô phỏng

Dùng bảng sỏi/gỗ/đèn của bài, mỗi lần độc lập và có hoàn lại. Với tám lần:

1. Tính điểm vật tư kỳ vọng.
2. Tính số đèn kỳ vọng.
3. Tính xác suất không có đèn và xác suất có ít nhất một đèn.
4. Giải thích vì sao không thể từ các số đó kết luận ván cụ thể phải nhận số đèn bằng kỳ vọng.

### Bài 2. Biến trọng số thành khoảng vé

Một bảng khác có bốn loại `A, B, C, D`, trọng số lần lượt `2, 0, 5, 3`, điểm của từng loại đều là 1. Hãy:

1. Viết các khoảng vé nửa mở.
2. Nêu kết quả của các vé `0, 1, 2, 6, 7, 9`.
3. Viết một test duyệt toàn bộ mười vé, khẳng định số lần chọn mỗi loại đúng với trọng số.
4. Nêu cần làm gì trước khi gọi RNG nếu cấu hình bị sửa thành `[0, 0, 0, 0]` hoặc có trọng số âm.

### Bài 3. Tái lập mà không lẫn hai thời điểm

Một tester có seed `120`, stream `7`, đúng phiên bản thuật toán của mẫu. Sau 17 lần gọi từ thô, họ lưu snapshot RNG và trạng thái game. Bản sửa thêm ba lần chọn góc hạt bụi ở mỗi lần nhận gói.

Hãy thiết kế hai phép thử độc lập:

- Phát lại từ đầu toàn bộ nhật ký đầu vào, gồm một mã gửi lại và một yêu cầu bị từ chối.
- Khôi phục ngay sau snapshot rồi so đuôi kết quả với lượt chạy không dừng.

Nêu dữ liệu phải lưu, những giá trị phải so sánh và cách bố trí stream để bản sửa trang trí không làm test gameplay thất bại. Không dùng một seed cố định làm lý do để bỏ lưu bảng biên nhận.

### Bài 4. Đối soát rejection, gửi lại và mốc khôi phục

Một trạm thử khác chỉ chấp nhận **ba mã mới** trong một ván. Mã hợp lệ khớp `q` rồi đúng hai chữ số. Bảng có `A` trọng số 2, được 1 vật tư; `B` trọng số 1, được 2; `C` trọng số 3, được 4. Thứ tự bảng là A, B, C. Các khoảng vé dùng cận trên loại trừ.

Để kiểm tra đường xử lý, thay PRNG bằng một nguồn có kịch bản cho các từ 4-bit theo thứ tự `14, 15, 11, 5, 12, 8`. Đây là dữ liệu test đã cố định, **không phải mẫu dùng để ước lượng tần suất**. Thu hẹp nguồn `[0, 16)` về `[0, 6)` bằng rejection: chỉ giữ từ nhỏ hơn `floor(16 / 6) * 6`; vé bằng từ được giữ modulo 6. Con trỏ nguồn bắt đầu ở 0 và tăng sau mỗi từ đã đọc, kể cả từ bị loại.

Xử lý các lời gọi theo thứ tự `q01`, `q01`, `?`, `q02`, `q03`, `q04`, `q01`. Mã trùng trả **nguyên biên nhận cũ**, có cả tổng tại thời điểm tạo biên nhận; không thay nó bằng tổng hiện tại. Kiểm tra mã rồi tra biên nhận trước khi xét giới hạn ván. Chỉ mã mới hợp lệ, còn chỗ mới được lấy mẫu và cộng vật tư.

Hãy nộp:

1. Bảng từng lời gọi gồm từ đã đọc, vé hoặc lý do từ chối, gói/biên nhận trả về, số mã đã chấp nhận, tổng vật tư hiện tại và con trỏ nguồn.
2. Một snapshot đầy đủ **ngay sau lời gọi đầu tiên**, cùng kết quả khi khôi phục rồi chạy các lời gọi còn lại. Nêu vì sao chỉ lưu con trỏ nguồn chưa đủ.
3. Bốn assertion hồi quy kiểm tra được việc gửi trùng, từ chối đầu vào, đạt giới hạn và khôi phục đúng mốc. Nếu nguồn hết trước khi có vé được giữ, báo lỗi test thay vì tự quay vòng hoặc tự thêm từ.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.** Điểm kỳ vọng là `8 * 1,6 = 12,8`; số đèn kỳ vọng là `8 * 0,1 = 0,8`. Xác suất không có đèn là `0,9^8 = 0,43046721`; xác suất có ít nhất một là `0,56953279`. Một số đèn trong ván là số nguyên, nên riêng giá trị kỳ vọng `0,8` đã cho thấy đó không phải lượng hứa nhận trong từng ván. Mô hình mô tả phân bố trên nhiều kết quả có thể xảy ra.

**Bài 2.** A dùng `[0, 2)`, B dùng `[2, 2)` nên không có vé, C dùng `[2, 7)`, D dùng `[7, 10)`. Chuỗi vé đã cho tương ứng `A, A, C, C, D, D`.

```javascript
const table = makeTable([
  { id: "a", weight: 2, units: 1 },
  { id: "b", weight: 0, units: 1 },
  { id: "c", weight: 5, units: 1 },
  { id: "d", weight: 3, units: 1 }
]);
const counts = { a: 0, b: 0, c: 0, d: 0 };
for (let ticket = 0; ticket < 10; ticket++) {
  counts[pick(table, { below: () => ticket }).id]++;
}
assert.deepEqual(counts, { a: 2, b: 0, c: 5, d: 3 });
```

Tổng 0 và trọng số âm phải bị validator chặn trước khi gọi nguồn. Không tự thay bằng bảng đều vì điều đó đổi luật mà không có quyết định thiết kế.

**Bài 3.** Phát lại từ đầu cần thuật toán/phiên bản, seed, stream, cấu hình bất biến và nhật ký lệnh theo thứ tự. So các biên nhận, số vật tư, số lượt và snapshot RNG gameplay; lệnh gửi lại phải trả cùng biên nhận và lệnh từ chối không làm đổi nguồn. Khôi phục giữa ván cần snapshot RNG sau đúng lần gọi thứ 17 cùng trạng thái game ở chính mốc đó, bao gồm mã đã xử lý. So kết quả tiếp theo và snapshot cuối với lượt không dừng. Tách stream trang trí khỏi gameplay; không chèn ba lời gọi vào RNG gameplay rồi cố giữ cùng seed. Nếu chỉ có seed và snapshot RNG nhưng không còn biên nhận cũ, hệ thống chưa biết mã nào đã được cộng vật tư nên chưa đủ dữ kiện để khôi phục ván.

**Bài 4.** Tổng trọng số bằng 6; A nhận `[0, 2)`, B nhận `[2, 3)`, C nhận `[3, 6)`. Vùng nguồn được giữ là `[0, 12)`, nên 12, 14 và 15 trong dấu vết đều bị loại. Biên nhận có thể viết gọn `mã:gói, tổng_lúc_tạo`:

| Lời gọi | Các từ đọc trong lời gọi | Vé / lý do | Biên nhận trả về | Số mã mới đã nhận | Tổng hiện tại | Con trỏ |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `q01` | 14, 15, 11 | Vé 5 | `q01:C, 4` | 1 | 4 | 3 |
| `q01` | Không đọc | Gửi lại | `q01:C, 4` | 1 | 4 | 3 |
| `?` | Không đọc | `BAD_ID` | Không có | 1 | 4 | 3 |
| `q02` | 5 | Vé 5 | `q02:C, 8` | 2 | 8 | 4 |
| `q03` | 12, 8 | Vé 2 | `q03:B, 10` | 3 | 10 | 6 |
| `q04` | Không đọc | `ROUND_FULL` | Không có | 3 | 10 | 6 |
| `q01` | Không đọc | Gửi lại sau khi đầy | `q01:C, 4` | 3 | 10 | 6 |

Ở dòng cuối, **biên nhận cũ vẫn chứa tổng 4**, còn số dư hiện tại của trạm là 10. Phân biệt hai mốc này tránh dùng dữ liệu lịch sử như một snapshot hiện tại.

Snapshot sau dòng đầu gồm: phiên bản luật/bảng và nguồn test, thứ tự A/B/C, trọng số và số vật tư mỗi loại, giới hạn ba mã, nguồn từ đã cố định, con trỏ 3, tổng hiện tại 4 và bảng biên nhận có `q01 → { gói: C, vật_tư: 4, tổng_lúc_tạo: 4 }`. Có thể lưu bằng dữ liệu JSON tương đương; các dữ kiện không đổi được tham chiếu bằng một phiên bản bất biến chỉ khi phiên bản đó thực sự trỏ tới đúng dữ liệu. Khôi phục tất cả dữ kiện cùng mốc rồi chạy từ lời gọi thứ hai sẽ cho đúng sáu dòng còn lại. Chỉ đặt con trỏ về 3 mà để bảng biên nhận trống sẽ coi lần gửi lại `q01` là mã mới, đọc từ 5 và cộng thêm C, sai ngay ở lời gọi tiếp theo.

Bốn assertion hồi quy cần chụp cả dữ liệu lẫn vị trí nguồn:

1. Gửi lại `q01` ngay sau lần đầu trả đúng biên nhận, giữ nguyên tổng 4, một mã và con trỏ 3.
2. `?` trả `BAD_ID`, không thêm biên nhận, không đổi tổng hoặc con trỏ.
3. Sau `q03`, `q04` trả `ROUND_FULL`, còn `q01` vẫn trả biên nhận cũ; cả hai không đổi tổng 10, ba mã và con trỏ 6.
4. Đuôi kết quả và snapshot cuối của bản khôi phục sau `q01` phải bằng bản chạy liên tục, gồm cả tổng 4 trong biên nhận lịch sử và tổng hiện tại 10.

Tổng 10 vật tư của chuỗi này là kết quả đối soát test, không phải kỳ vọng của ba lần lấy theo bảng. Nguồn có kịch bản giúp cố ý đi qua nhánh loại bỏ; không dùng nó để chứng minh chất lượng thống kê của PRNG.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao chọn một trong ba loại bằng một lần lấy mẫu phân loại khác với ba phép Bernoulli độc lập?
2. Vì sao “đã bốn lượt không có đèn” không làm lượt tiếp có xác suất cao hơn trong luật độc lập?
3. Vì sao cùng seed mà đổi thứ tự bảng trọng số có thể đổi loại gói dù tỷ lệ mỗi loại được giữ?
4. Vì sao số lần gọi `next32()` có thể lớn hơn số lần tạo gói?
5. Tách gameplay và trang trí thành hai stream có đủ để kết luận mọi kết quả gameplay độc lập hoặc khó dự đoán không? Vì sao?
6. Vì sao một túi mười thẻ có đúng một đèn khác với mười phép thử độc lập có xác suất đèn 10%, dù cả hai cùng nhắm tỷ lệ 1/10?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Một mẫu phân loại phân vùng một tập vé nên chọn đúng một loại; ba phép riêng có thể cùng thành công hoặc cùng thất bại.
2. Luật độc lập không dùng bộ đếm quá khứ để đổi `p`; cơ chế bù phải được đặc tả như một luật phụ thuộc trạng thái mới.
3. Cùng số vé có thể rơi vào khoảng của một loại khác khi thứ tự mốc đổi. Phân phối và ánh xạ chuỗi cụ thể là hai hợp đồng khác nhau.
4. Rejection có thể bỏ một từ nguồn trước khi có chỉ số hợp lệ. Ngoài ra, chia sẻ nguồn với nơi khác cũng làm số lần gọi tăng; đó là lý do phải kiểm soát chủ sở hữu.
5. Không. Tách stream loại bỏ một kiểu phụ thuộc vào số lần gọi của subsystem khác; các kết quả trong một stream vẫn có thể bị ràng buộc bởi luật túi, cơ chế bảo đảm, trạng thái game hoặc đặc tính PRNG. Nguồn xác định để replay cũng không tự đáp ứng yêu cầu bảo mật hay chống dự đoán.
6. Rút không hoàn lại làm xác suất điều kiện thay đổi theo thành phần còn lại và chốt đúng một đèn trong một túi đủ mười thẻ. Mười phép thử độc lập có thể cho không đèn hoặc nhiều đèn; tỷ lệ kỳ vọng giống nhau không làm phân phối số đèn và độ dài chuỗi trở nên giống nhau.

</details>

## Checklist nghiệm thu nguồn ngẫu nhiên và replay

- [ ] Ghi rõ biến ngẫu nhiên, kết quả hợp lệ, trọng số và quan hệ có/không hoàn lại.
- [ ] Kiểm tra miền, cận trên loại trừ và các khoảng vé ở mọi mốc tích lũy.
- [ ] Chặn tổng trọng số 0, trọng số âm và cấu hình không hợp lệ trước khi tiêu thụ nguồn.
- [ ] Có test điều khiển được nhánh rejection; phân biệt số từ thô với số lần quyết định.
- [ ] Lệnh sai, vượt giới hạn và gửi lại không lấy mẫu mới hoặc cộng vật tư lần nữa.
- [ ] Biên nhận gửi lại giữ đúng kết quả lịch sử, không giả thành số dư hiện tại.
- [ ] Thay số lần gọi trang trí không đổi biên nhận hay trạng thái RNG gameplay.
- [ ] Gắn thuật toán, khởi tạo, bảng và phiên bản; giữ vector đầu ra hồi quy phù hợp.
- [ ] Snapshot giữ đủ bit và cùng mốc của RNG, trạng thái game và mã đã xử lý; so được cả đuôi và snapshot cuối.
- [ ] Kết luận thống kê nêu mô hình và mẫu số; không yêu cầu tần suất đúng kỳ vọng ở mọi lượt chạy.
- [ ] Không dùng PRNG gameplay cho bí mật; ghi rõ giới hạn của mẫu khi chưa có lưu trữ bền hoặc máy chủ xác nhận.

## Ghi nhớ

Ghi nhớ ngắn: **chốt phân phối, chốt thời điểm quyết định, giữ phiên bản và dữ liệu đủ để phát lại**. Một seed không phải chứng nhận công bằng, một chuỗi bất ngờ không tự chứng minh lỗi, và một lần chạy lại giống nhau chưa chứng minh trải nghiệm đã cân bằng.

## Tài liệu tham khảo

- [Melissa O'Neill — Using the Minimal C Implementation of PCG](https://www.pcg-random.org/using-pcg-c-basic.html): đối chiếu hợp đồng seed/stream và vector đầu ra dùng cho bài kiểm tra tương thích của mẫu.
- [Melissa O'Neill — pcg-c-basic, mã nguồn chính thức](https://github.com/imneme/pcg-c-basic/blob/master/pcg_basic.c): nguồn thuật toán PCG32 và giấy phép Apache-2.0 cho phần lõi được chuyển ngôn ngữ trong bài; mã luật trạm là ví dụ riêng.
- [Godot Engine — Random number generation](https://docs.godotengine.org/en/stable/tutorials/math/random_number_generation.html): tham khảo các phân phối thường dùng và cách tổ chức nhiều RNG khi đưa kiến thức vào engine.
- [Godot Engine — RandomNumberGenerator](https://docs.godotengine.org/en/stable/classes/class_randomnumbergenerator.html): tra seed, state, miền giá trị và lưu ý thuật toán nội bộ không phải cam kết tương thích bất biến qua các phiên bản.
- [MDN — Math.random()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/random): đối chiếu miền `[0, 1)`, giới hạn điều khiển seed và lý do không dùng API này cho dữ liệu cần bảo mật.
- [NIST/SEMATECH — Binomial Distribution](https://www.itl.nist.gov/div898/handbook/eda/section3/eda366i.htm): tra mô hình số lần thành công, kỳ vọng và độ lệch chuẩn khi xác suất mỗi phép thử được giữ cố định.
- [NIST/SEMATECH — Poisson Distribution](https://www.itl.nist.gov/div898/handbook/eda/section3/eda366j.htm): tra mô hình số sự kiện trong một khoảng; trong công thức theo thời gian của bài, trung bình của khoảng là `λ * dt`.
