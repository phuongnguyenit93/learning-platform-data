# Sai số số thực và so sánh giá trị trong mô phỏng

> Sai số nhỏ chỉ trở thành lỗi gameplay khi một quyết định không có hợp đồng rõ ràng về đại lượng, độ chính xác và ranh giới. Nguyên tắc cốt lõi là chọn cách biểu diễn và phép so sánh theo ý nghĩa của luật: chấp nhận sai số có giới hạn cho phép đo liên tục, nhưng giữ danh tính, số lần cấp thưởng và thứ tự tick bằng trạng thái rời rạc chính xác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao hai phép tính biểu diễn cùng một giá trị toán học có thể cho hai kết quả số thực khác nhau.
- Chọn dung sai tuyệt đối hoặc kết hợp tuyệt đối–tương đối theo đơn vị và miền giá trị, thay vì dùng một `epsilon` cho toàn bộ game.
- Phân biệt phép kiểm tra gần bằng, luật ở trong vùng, vùng trễ chống nhấp nháy và quy tắc sắp thứ tự.
- Thiết kế một bước mô phỏng có kiểm tra số hữu hạn, tick nguyên và chuyển trạng thái chỉ cấp thưởng một lần.
- Viết ca kiểm tra sát biên, tái lập sai số và bảo vệ dữ liệu nguồn trước khi định dạng hiển thị.

## 1. Giá trị toán học, giá trị lưu và giá trị hiển thị là ba thứ khác nhau

Trong JavaScript, kiểu `Number` dùng biểu diễn dấu phẩy động nhị phân độ chính xác kép. Không phải mọi phân số thập phân đều có biểu diễn nhị phân hữu hạn. Kết quả mỗi phép toán phải nằm trong tập giá trị mà kiểu số có thể lưu, nên một giá trị toán học có thể được làm tròn tới một giá trị biểu diễn gần nó. Đây không phải hiện tượng chỉ xảy ra trong JavaScript; khi chuyển ví dụ sang engine, cần kiểm tra chính kiểu số của API đang dùng.

Ví dụ chạy trong JavaScript:

```js
console.log(0.1 + 0.2);            // 0.30000000000000004
console.log(0.1 + 0.2 === 0.3);    // false
console.log((0.1 + 0.2).toFixed(1)); // "0.3"
```

Dòng cuối tạo **chuỗi hiển thị**, không chứng minh rằng kết quả lưu trong bộ nhớ đã bằng giá trị ở vế phải dòng thứ hai. Có thể cùng thấy `0.300` trên hai nhãn nhưng dữ liệu nguồn vẫn khác nhau.

Một hệ thống game có ít nhất ba lớp cần phân biệt:

| Lớp | Ví dụ trong game | Điều phải quyết định |
| --- | --- | --- |
| Đại lượng thiết kế | Nhân vật cách trạm tối đa 0,3 m thì có thể nhận kiện | Đơn vị, biên có tính hay không, mức chấp nhận |
| Dữ liệu và thuật toán | Tọa độ cùng phép trừ cho khoảng cách `0.30000000000000004` | Biểu diễn, thứ tự tính, dung sai nếu có |
| Trình bày | HUD in khoảng cách `0.300 m` | Số chữ số, cách diễn đạt gần biên |

Nếu HUD dùng mét còn logic hiểu centimet, đó là lỗi hợp đồng đơn vị, không phải một lỗi cần chữa bằng tăng dung sai. Nếu callback cũ cấp thưởng lần hai, đó là lỗi vòng đời hoặc trạng thái, không phải lỗi số thực.

### 1.1. Độ chính xác không phân bố đều trên trục số

Các số biểu diễn được không cách đều nhau trên toàn bộ miền giá trị. Ở độ lớn lớn hơn, khoảng cách giữa các giá trị lân cận thường lớn hơn. Vì vậy, cùng sai khác `0.001` có thể rất lớn với một lượng gần 0, nhưng không còn là mức phân biệt hữu ích cho một tọa độ cực lớn trong kiểu số đã chọn.

`Number.EPSILON` là khoảng cách giữa 1 và số `Number` biểu diễn được nhỏ nhất lớn hơn 1, bằng `2^-52`. Nó không phải sai số lớn nhất của mọi phép toán, không phải dung sai mét và không tự mở rộng theo thang của bài toán. MDN minh họa chính điểm cần chọn ngưỡng theo độ lớn và độ chính xác đầu vào trong tài liệu `Number.EPSILON`.

```js
const gap = Math.abs((1000.1 + 1000.2) - 2000.3);
console.log(gap);                  // 2.2737367544323206e-13
console.log(gap < Number.EPSILON); // false
```

Hai cách tính ở ví dụ này chỉ khác một lượng rất nhỏ, nhưng ngưỡng đặt theo khoảng lân cận 1 không phù hợp. Không sửa bằng một con số tùy ý lớn hơn cho mọi đại lượng; trước hết xác định sự khác biệt nào ảnh hưởng tới luật đang xét.

### 1.2. Không phải mọi so sánh chính xác đều sai

Các giá trị rời rạc nên được giữ rời rạc. Trong ví dụ của bài, `tick === 20`, `phase === "won"` và `credits === 10` đều là các phép kiểm tra có ý nghĩa chính xác. So sánh một biến với chính hằng đã gán trực tiếp cũng không giống so sánh hai kết quả đi qua những chuỗi tính toán khác nhau.

Sai lầm là đưa một yêu cầu liên tục như “đã đến gần mục tiêu” thành `x === targetX` mà không có thuật toán bảo đảm nhân vật sẽ chạm đúng giá trị đó. Điều ngược lại cũng sai: dùng “gần bằng” để coi hai mã giao dịch hoặc hai số tick khác nhau là cùng một thứ.

## 2. Viết hợp đồng sai số trước khi viết hàm tiện ích

Với mỗi quyết định, ghi lại bốn câu hỏi:

1. Đang so sánh đại lượng nào, trong cùng không gian và cùng đơn vị chưa?
2. Miền hoạt động được hỗ trợ là gì, ví dụ bản đồ cục bộ dài 2 m hay thế giới hàng triệu mét?
3. Sai khác tối đa nào được phép bỏ qua, và do lỗi biểu diễn, đo đạc hay một lựa chọn gameplay?
4. Nếu nằm sát ranh giới, giữ trạng thái cũ, chấp nhận, từ chối hay chuyển sang một trạng thái rõ ràng khác?

Bảng sau là **quyết định minh họa**, không phải bộ ngưỡng chuẩn cho mọi game:

| Dữ kiện | Hợp đồng đề xuất cho một nguyên mẫu | Cách kiểm tra |
| --- | --- | --- |
| Tọa độ dọc đường 0–2 m | Số hữu hạn, không làm tròn mỗi bước | Kiểm tra miền ở lúc tạo và lúc cập nhật |
| Bán kính nhận kiện 0,3 m | Tính cả biên; thêm 0,000000001 m theo đặc tả của mẫu | `distance <= radius + slackMeters` |
| Nhãn quanh trạm | Bật ở 0,3 m; chỉ tắt khi xa hơn 0,32 m | Hai ngưỡng có nhớ trạng thái |
| Kiểm tra hai kết quả tính vị trí | Sai số tối đa 0,000001 m trong bộ kiểm tra này | So sánh tuyệt đối theo mét |
| So hai kết quả lớn nhỏ nhiều bậc | Có mức tuyệt đối gần 0 và mức tương đối khi lớn | Ngưỡng kết hợp, nêu rõ cả hai |
| Điểm thưởng | Nguyên, mỗi quyền nhận chỉ tăng đúng 10 | Điều kiện trạng thái và số nguyên |
| Thời hạn 20 tick | Tick là số nguyên tăng tuần tự | `tick >= deadlineTick` sau xử lý hành động |

Cần phân biệt **dung sai số học** và **khoảng hỗ trợ gameplay**. Một cửa sổ nhảy sớm 0,1 giây, một khoảng “hút” vật phẩm 5 cm hoặc một vùng va chạm dễ chịu hơn hình vẽ là lựa chọn thiết kế. Đừng giấu chúng dưới tên `EPSILON` vì người chơi, người thiết kế và người kiểm thử cần biết luật thực sự đã thay đổi.

Trong mẫu của bài, 1 nanomet là một ngưỡng có chủ đích cho phép đo 1D rất nhỏ bằng `Number`, đủ phân biệt các ca kiểm tra đã chỉ định. Nó không được tuyên bố phù hợp với vật lý engine, định dạng mạng, cảm biến thật hoặc một thế giới lớn. Khi thay môi trường, phải đánh giá lại ngân sách sai số.

## 3. Chọn phép so sánh theo câu hỏi

### 3.1. Gần bằng với dung sai tuyệt đối

Khi độ lớn bị giới hạn và yêu cầu có đơn vị rõ ràng:

```text
near(a, b) nếu |a - b| <= absTolerance
```

Ví dụ hai vị trí tính bằng mét khác nhau tối đa `0.000001 m`. Gần 0, ngưỡng tuyệt đối vẫn có ý nghĩa. Nếu dùng cùng số `0.000001` cho radian, vận tốc m/s và diện tích m², bạn đã đổi ý nghĩa mà không đổi tên biến.

Với phép kiểm tra khoảng cách bình phương, đơn vị cũng bình phương. Nếu luật gốc cho phép khoảng cách tối đa `r + e`, dạng bình phương tương ứng là:

```text
distanceSquared <= (r + e) * (r + e)
```

Không thay thành `distanceSquared <= r*r + e` khi `e` là mét. Hai biểu thức vừa khác đơn vị vừa thay biên. Với số rất lớn, bình phương có thể tràn; tối ưu bỏ căn bậc hai chỉ hợp lý sau khi đã xác định miền tính toán an toàn.

### 3.2. Kết hợp ngưỡng tuyệt đối và tương đối

Một phép kiểm tra kết quả tính toán qua nhiều thang có thể dùng:

```text
scale = max(|a|, |b|)
allowed = max(absTolerance, relTolerance * scale)
near(a, b) nếu |a - b| <= allowed
```

`absTolerance` có cùng đơn vị với `a`, `b`; `relTolerance` không có đơn vị. Gần 0, phần tuyệt đối tránh ngưỡng nhỏ đến mức không phù hợp. Ở độ lớn cao, phần tương đối cho phép xét sai khác theo tỷ lệ. Ví dụ `a = 1 000 000`, `b = 1 000 000.001`, `relTolerance = 10^-8` có ngân sách tương đối khoảng `0.01`; sai khác `0.001` nằm trong đó. Đây chỉ là “gần” theo hợp đồng ấy, không phải khẳng định chúng bằng nhau về toán học.

Không áp công thức này lên **tọa độ world tuyệt đối** để xác định hai vật có thể chạm nhau hay không. Nếu cùng một màn chơi được dịch thêm một triệu mét làm ngưỡng tương đối nới rộng, luật tương tác đã phụ thuộc vị trí gốc. Hãy so khoảng cách/độ dời cục bộ theo ngưỡng không gian của luật, đồng thời bảo đảm kiểu số còn đủ độ chính xác để tính ra độ dời ấy.

### 3.3. Một hàm gần bằng có hợp đồng hữu hạn

Hàm dưới đây là thiết kế của bài, không sao chép hành vi mặc định của engine:

```js
function nearFinite(a, b, { abs = 0, rel = 0 } = {}) {
  if (!Number.isFinite(abs) || abs < 0 ||
      !Number.isFinite(rel) || rel < 0 || rel >= 1) {
    throw new RangeError("Dung sai cần hữu hạn: abs >= 0, 0 <= rel < 1");
  }
  if (!Number.isFinite(a) || !Number.isFinite(b)) return false;
  if (a === b) return true;
  const difference = Math.abs(a - b);
  const scale = Math.max(Math.abs(a), Math.abs(b));
  return difference <= Math.max(abs, rel * scale);
}
```

- Không ép chuỗi `"1"` thành số 1.
- `NaN` và hai phía vô cực đều không hợp lệ cho phép đo hữu hạn này, kể cả `Infinity` so với `Infinity`.
- `+0` và `-0` được xem như nhau, phù hợp vị trí/vận tốc của mẫu.
- Giới hạn `rel < 1` là một phần hợp đồng, không phải định nghĩa tổng quát của mọi thư viện.
- Với đầu vào hữu hạn và `rel < 1`, tích `rel * scale` không vượt độ lớn của `scale`. Nếu phép trừ hai số trái dấu quá lớn cho ra vô cực, hàm trả `false`, thay vì tuyên bố chúng gần nhau.

Một kiểm tra gần bằng vẫn dùng phép toán làm tròn. Với các ca đúng sát biên của chính dung sai, cần kiểm chứng trên kiểu số được dùng; không diễn giải nó như một bộ số học chính xác vô hạn.

Godot có `is_equal_approx()` và `is_zero_approx()`, nhưng ngưỡng nội bộ và chính sách xử lý giá trị đặc biệt là hợp đồng của Godot. Tài liệu hiện tại còn nêu rằng hai vô cực cùng dấu được coi bằng nhau bởi `is_equal_approx()`. Đó là khác biệt có chủ đích so với `nearFinite()` ở đây. Đọc hợp đồng API trước khi thay thế hàm này bằng hàm engine, đặc biệt ở ranh giới có ý nghĩa gameplay.

### 3.4. Gần bằng không phải quan hệ đồng nhất

Với dung sai tuyệt đối `0.1`:

```text
0 gần 0.09
0.09 gần 0.18
nhưng 0 không gần 0.18
```

Quan hệ này không có tính bắc cầu. Vì vậy không dùng nó làm định nghĩa khóa duy nhất, không dùng chuỗi “gần bằng” để gộp nhiều ID, và không viết comparator sắp thứ tự trả 0 chỉ vì hai giá trị gần nhau rồi kỳ vọng luôn có một thứ tự nhất quán.

Nếu thiết kế cần xếp hạng theo ô 0,01 giây, hãy tạo **khóa lượng tử hóa** theo một quy tắc đã chốt, rồi sắp theo khóa và tiêu chí phụ như mã lượt. Ranh giới ô là ranh giới thật của quy tắc đó; lượng tử hóa không làm các số sát hai phía ranh giới tự trở thành cùng nhóm.

## 4. Đừng chỉ sửa dòng `if`: kiểm tra cả đường tạo dữ liệu

### 4.1. Thứ tự cộng và dữ liệu mất đi

Phép cộng số thực không phải lúc nào cũng kết hợp được như phép cộng số thực lý tưởng:

```js
console.log((1e16 + -1e16) + 1); // 1
console.log(1e16 + (-1e16 + 1)); // 0
```

Trong một nhánh tính, phần cộng 1 không còn làm thay đổi giá trị lớn đang lưu; đưa nó vào phép trừ tiếp theo không khôi phục thông tin đã mất. Tăng dung sai ở cuối chỉ che được chênh lệch, không làm thuật toán chính xác hơn.

Với nhiều đóng góp nhỏ, có thể xem xét đổi thứ tự cộng có kiểm soát, thuật toán cộng bù hoặc một cách biểu diễn thích hợp hơn. Ví dụ các khoản điểm nguyên không nên đi vòng qua cộng số thực và làm tròn. Các kỹ thuật cộng bù có giới hạn riêng; chúng không sửa lỗi đơn vị, tràn số, công thức sai hay dữ liệu đầu vào thiếu chính xác.

### 4.2. Trừ hai số gần nhau và miền tọa độ

Một độ dời nhỏ có thể được tính từ hai tọa độ world rất lớn. Nếu tọa độ đã bị làm tròn khi lưu, chuyển chúng sang một kiểu số chính xác hơn ở bước cuối cũng không khôi phục vị trí ban đầu. Đây là lý do cần thiết kế hệ tọa độ cục bộ, kích thước ô/khu vực hoặc cơ chế dịch gốc theo nhu cầu của dự án, chứ không chỉ đổi `==` thành gần bằng.

Tài liệu large world coordinates của Godot mô tả tác động của độ chính xác lên vật lý và hiển thị khi đi xa gốc. Khả năng dùng độ chính xác kép và chi phí phụ thuộc bản build/hệ thống, không phải một cờ bảo đảm mọi khâu nhập, lưu, shader và đồng bộ mạng đều đồng nhất.

### 4.3. Số không hợp lệ phải bị chặn sớm

`NaN` thường lan truyền qua phép tính, còn một điều kiện như `distance > radius` có thể không hoạt động như mong muốn khi `distance` là `NaN`. Ví dụ nguy hiểm:

```js
// Sai: NaN > radius là false, nên mã có thể đi vào nhánh chấp nhận.
if (!(distance > radius)) grantReward();
```

Quyết định nhận thưởng phải khẳng định dữ kiện hợp lệ, rồi khẳng định điều kiện đúng:

```js
const allowed = Number.isFinite(distance) && distance >= 0 &&
                distance <= radius + slackMeters;
```

Kiểm tra `Number.isFinite()` không ép kiểu. Với dữ liệu JSON, vẫn phải kiểm tra cấu trúc, đơn vị và miền; số hữu hạn `-1000` không phải một bán kính hợp lệ. Với kết quả tính nội bộ bất thường, nên có dấu vết để truy nguyên; đừng tự thay mọi `NaN` thành 0 rồi làm đối tượng dịch về gốc.

### 4.4. Ngưỡng bằng 0 cần có ý nghĩa

Một vector có độ dài rất nhỏ không nhất thiết nên được chuẩn hóa thành một hướng hữu dụng. Có thể chọn giữ hướng cũ hoặc trả “không có hướng” khi độ lớn dưới ngưỡng đầu vào. Ngưỡng đó phải được xét ở đúng đơn vị và không gian; đây là chính sách xử lý suy biến, không phải lý do để bỏ qua mọi vector nhỏ.

Tương tự, `speed < tiny` chỉ là điều kiện phát hiện. Nếu thiết kế muốn đứng yên, bước chuyển phải ghi `speed = 0` hoặc đổi trạng thái có chủ đích. Không đợi mọi phép suy giảm đều tình cờ đi tới đúng 0.

## 5. Ngưỡng không gian, thời gian và trạng thái rời rạc

### 5.1. Luật ở trong vùng không cần được viết thành gần bằng

“Ở cách trạm không quá 0,3 m” là phép so sánh có thứ tự. Nó không phải câu hỏi “khoảng cách có gần bằng 0,3 không?”. Nếu dùng `near(distance, radius)`, nhân vật đứng ngay giữa vùng có thể bị từ chối vì không gần **vỏ** vùng.

```js
// Sai về ý nghĩa: chỉ nhận một dải quanh vỏ, không nhận toàn bộ vùng.
nearFinite(distance, radius, { abs: 1e-9 });

// Đúng với đặc tả của mẫu: tính cả phía trong và biên mở rộng đã chốt.
Number.isFinite(distance) && distance >= 0 && distance <= radius + 1e-9;
```

Việc thêm `1e-9` mở rộng vùng một lượng thật trong phép quyết định. Nó phải dùng thống nhất cho các bên và được ghi trong đặc tả. Nếu yêu cầu không cho phép bất kỳ khoảng mở rộng nào, chọn chính sách biên khác và chấp nhận các hệ quả đã kiểm thử; không có câu lệnh gần bằng nào vừa nới biên vừa giữ nguyên tuyệt đối miền chấp nhận.

### 5.2. Vùng trễ chống nhấp nháy không mở rộng quyền nhận

Một nhãn “quanh trạm” bật/tắt liên tiếp khi dữ liệu rung quanh biên sẽ gây khó đọc. Có thể dùng hai ngưỡng:

- Đang tắt: bật khi `distance <= 0.3 + slack`.
- Đang bật: chỉ tắt khi `distance > 0.32 + slack`.

Đây là **hysteresis**, hay vùng trễ, vì quyết định phụ thuộc trạng thái trước. Với khoảng cách lần lượt `0.29`, `0.3005`, `0.319`, `0.321`, nhãn sẽ có dãy `bật, bật, bật, tắt` nếu ban đầu tắt.

Điều kiện nhận kiện vẫn là `distance <= 0.3 + slack`. Nhãn giữ lại trong vùng trễ chỉ có tính thông báo; không được dùng biến `nearIndicator` thay cho kiểm tra quyền. Nếu nhãn hiển thị lời mời “bấm để nhận”, nó phải dựa vào điều kiện quyền hiện thời hoặc đổi cách diễn đạt để không hứa sai.

### 5.3. Tick nguyên cho luật rời rạc, thời gian số thực cho phép đo

Nếu một màn có đúng 20 tick, lưu `tick` nguyên và kiểm tra hạn theo thứ tự đã chọn. Không cần cộng `0.1` hai mươi lần rồi dùng `elapsed === 2` để suy ra đã hết hạn.

```js
let elapsed = 0;
for (let i = 0; i < 10; i++) elapsed += 0.1;
console.log(elapsed);       // 0.9999999999999999
console.log(elapsed === 1); // false
```

Tick cố định giúp làm rõ thứ tự và giới hạn thời gian của mẫu, nhưng không tự biến toàn bộ vật lý số thực thành mô phỏng bit-for-bit giống nhau trên mọi nền tảng. Phép toán, đầu vào, thứ tự cập nhật, thư viện và chính sách mạng vẫn cần được thống nhất nếu dự án yêu cầu tái lập nghiêm ngặt.

### 5.4. Số nguyên cũng có giới hạn

`Number.isSafeInteger()` cần được dùng cho tick, bộ đếm và điểm nếu chúng được lưu bằng `Number`. Kiểm tra đầu vào không đủ: kết quả cộng, nhân hoặc đổi đơn vị cũng phải nằm trong miền an toàn của thiết kế. Với lượng lớn hơn, có thể cần `BigInt` hoặc một định dạng khác, đồng thời sửa cách lưu và truyền dữ liệu phù hợp.

Dùng số nguyên millimet là một lựa chọn lượng tử hóa có ích trong một số game. Nó loại bỏ một số phân số khỏi logic, nhưng cũng đặt độ phân giải 1 mm và có thể làm mất chuyển động nhỏ nếu cứ cắt bỏ phần dư mỗi tick. Tích hai số nguyên an toàn cũng không chắc là số nguyên an toàn; chẳng hạn bình phương tọa độ đòi hỏi miền lớn hơn bản thân tọa độ.

## 6. Ví dụ hoàn chỉnh: điểm nhận kiện trên đường dài 2 m

### 6.1. Mục tiêu và dữ kiện

Nguyên mẫu “Trạm 0,3 m” chỉ mô phỏng luật trên dòng lệnh, không có renderer, va chạm liên tục hoặc mạng. Mục tiêu là thể hiện một quyết định sát biên có thể kiểm tra được.

- Đường 1D từ `0` đến `2 m`; trạm ở `x = 1 m`.
- Người chơi bắt đầu tại `x = 0.7 m`.
- Mỗi tick mô phỏng `0.1 s`; tốc độ có dấu là `axis * 1 m/s`, `axis` chỉ có `-1`, `0`, `1`.
- Nhận kiện nếu khoảng cách sau chuyển động không quá `0.3 + 1e-9 m`.
- Quyền nhận tồn tại đúng một lần trong phiên; thành công cho `10` điểm nguyên và kết thúc màn.
- Nếu chưa thắng sau khi xử lý tick `20`, màn thua. Thắng ở tick cuối được ưu tiên hơn hết hạn.
- Lệnh sai hình dạng hoặc không đúng tick kế tiếp bị từ chối, không thay trạng thái.
- Lệnh hợp lệ nhưng nhấn nhận khi quá xa vẫn dùng tick đó và tạo sự kiện từ chối có lý do.
- Nhãn “quanh trạm” dùng ngưỡng ra `0.32 m`; nhãn không quyết định quyền nhận.

Ngay vị trí đầu, phép trừ cho `Math.abs(1 - 0.7)` bằng `0.30000000000000004` trên `Number`. Mẫu cố ý giữ dữ kiện này để kiểm tra chính sách biên, không sửa vị trí đầu thành một số khác cho ca thử tự biến mất.

```mermaid
flowchart TD
    A["Nhận lệnh tick kế tiếp"] --> B["Kiểm tra hình dạng và miền dữ liệu"]
    B -->|"Không hợp lệ"| C["Trả lại trạng thái cũ"]
    B -->|"Hợp lệ"| D["Tính vị trí mới trong đoạn đường"]
    D --> E["Đo khoảng cách cục bộ hữu hạn"]
    E --> F["Xét quyền nhận theo bán kính và slack"]
    F --> G["Chốt thắng hoặc tiếp tục"]
    G --> H["Nếu còn chơi thì xét hạn tick"]
    H --> I["Ghi trạng thái và sự kiện xác nhận"]
    I --> J["Định dạng nhãn từ dữ liệu mới"]
```

### 6.2. Chương trình tự chứa

Lưu khối dưới đây thành `tram-so-thuc.mjs` rồi chạy `node tram-so-thuc.mjs`. Không cần gói ngoài; có bộ assertion và kết quả minh họa. Phần kiểm tra số học được tách khỏi state machine để dễ đọc, nhưng tất cả mã đều nằm trong cùng một tệp.

```js
import assert from "node:assert/strict";

const C = Object.freeze({
  minX: 0, maxX: 2, stationX: 1,
  radiusMeters: 0.3, exitMeters: 0.32, slackMeters: 1e-9,
  dtSeconds: 0.1, speedMetersPerSecond: 1,
  deadlineTick: 20, rewardPoints: 10
});

function nearFinite(a, b, { abs = 0, rel = 0 } = {}) {
  if (!Number.isFinite(abs) || abs < 0 ||
      !Number.isFinite(rel) || rel < 0 || rel >= 1) {
    throw new RangeError("Dung sai không hợp lệ");
  }
  if (!Number.isFinite(a) || !Number.isFinite(b)) return false;
  if (a === b) return true;
  const difference = Math.abs(a - b);
  const scale = Math.max(Math.abs(a), Math.abs(b));
  return difference <= Math.max(abs, rel * scale);
}

function distanceMeters(x) {
  return Number.isFinite(x) ? Math.abs(x - C.stationX) : NaN;
}

function canClaimAt(x) {
  const d = distanceMeters(x);
  return Number.isFinite(d) && d <= C.radiusMeters + C.slackMeters;
}

function nextIndicator(wasNear, x) {
  const d = distanceMeters(x);
  if (!Number.isFinite(d)) return false;
  const threshold = wasNear ? C.exitMeters : C.radiusMeters;
  return d <= threshold + C.slackMeters;
}

function createState(x = 0.7) {
  if (!Number.isFinite(x) || x < C.minX || x > C.maxX) {
    throw new RangeError("Vị trí đầu ngoài miền hỗ trợ");
  }
  return Object.freeze({
    tick: 0, xMeters: x, phase: "playing", points: 0,
    nearIndicator: nextIndicator(false, x)
  });
}

function rejected(state, reason) {
  return Object.freeze({
    ok: false, reason, state, events: Object.freeze([])
  });
}

// state chỉ được lấy từ createState() hoặc kết quả hợp lệ của step().
// Nạp snapshot từ bên ngoài cần một validator riêng cho toàn bộ trạng thái.
function step(state, command) {
  if (state.phase !== "playing") return rejected(state, "FINISHED");
  if (command === null || typeof command !== "object" ||
      Array.isArray(command) ||
      !Number.isSafeInteger(command.tick) ||
      command.tick !== state.tick + 1 ||
      ![-1, 0, 1].includes(command.axis) ||
      typeof command.claim !== "boolean") {
    return rejected(state, "INVALID_COMMAND");
  }

  const rawX = state.xMeters +
    command.axis * C.speedMetersPerSecond * C.dtSeconds;
  if (!Number.isFinite(rawX)) return rejected(state, "NON_FINITE_RESULT");
  const x = Math.max(C.minX, Math.min(C.maxX, rawX));
  const events = [];
  let phase = "playing";
  let points = state.points;

  if (command.claim) {
    if (canClaimAt(x)) {
      points += C.rewardPoints;
      phase = "won";
      events.push(Object.freeze({
        type: "RewardGranted", tick: command.tick,
        points: C.rewardPoints
      }));
    } else {
      events.push(Object.freeze({
        type: "ClaimDenied", tick: command.tick, reason: "OUT_OF_RANGE"
      }));
    }
  }
  // Không xét hết hạn trước thành công ở cùng tick.
  if (phase === "playing" && command.tick >= C.deadlineTick) {
    phase = "lost";
    events.push(Object.freeze({ type: "TimedOut", tick: command.tick }));
  }
  if (!Number.isSafeInteger(points)) {
    return rejected(state, "UNSAFE_POINTS");
  }

  return Object.freeze({
    ok: true, reason: null,
    state: Object.freeze({
      tick: command.tick, xMeters: x, phase, points,
      nearIndicator: nextIndicator(state.nearIndicator, x)
    }),
    events: Object.freeze(events)
  });
}

function display(state) {
  return Object.freeze({
    tick: state.tick, phase: state.phase, points: state.points,
    x: state.xMeters.toFixed(3) + " m",
    distance: distanceMeters(state.xMeters).toFixed(3) + " m",
    aroundStation: state.nearIndicator,
    canClaim: state.phase === "playing" && canClaimAt(state.xMeters)
  });
}

// Kiểm tra số học theo chính sách của bài.
assert.notEqual(0.1 + 0.2, 0.3);
assert(nearFinite(0.1 + 0.2, 0.3, { abs: 1e-12 }));
assert(nearFinite(1e9 + 1, 1e9, { rel: 1e-8 }));
assert(!nearFinite(1e9 + 1, 1e9, { abs: 1e-8 }));
assert(!nearFinite(NaN, 0, { abs: 1 }));
assert(!nearFinite(Infinity, Infinity, { rel: 1e-6 }));
assert(!nearFinite("1", 1));
assert.throws(() => nearFinite(1, 1, { abs: -1 }), RangeError);
assert(nearFinite(0, 0.09, { abs: 0.1 }));
assert(nearFinite(0.09, 0.18, { abs: 0.1 }));
assert(!nearFinite(0, 0.18, { abs: 0.1 }));

// Biên nhận: khoảng cách nguồn không bị sửa hay làm tròn.
assert(distanceMeters(0.7) > C.radiusMeters);
assert(canClaimAt(0.7));
assert(canClaimAt(0.700001));
assert(!canClaimAt(0.699999));
assert(!canClaimAt(NaN));
assert(nextIndicator(true, 0.69));  // Còn nhãn ở 0,31 m.
assert(!canClaimAt(0.69));          // Nhưng chưa có quyền nhận.
assert(!nextIndicator(true, 0.679)); // Xa 0,321 m: tắt nhãn.

const initial = createState();
const boundary = step(initial, { tick: 1, axis: 0, claim: true });
assert.equal(boundary.ok, true);
assert.equal(boundary.state.phase, "won");
assert.equal(boundary.state.points, 10);
assert.equal(boundary.events[0].type, "RewardGranted");
assert.equal(initial.points, 0);
const repeated = step(boundary.state, { tick: 2, axis: 0, claim: true });
assert.equal(repeated.ok, false);
assert.equal(repeated.state, boundary.state);
assert.equal(repeated.state.points, 10);

// Lệnh sai không dùng tick hoặc sửa snapshot.
for (const bad of [
  null, { tick: 2, axis: 0, claim: true },
  { tick: 1, axis: NaN, claim: false },
  { tick: 1, axis: "0", claim: true },
  { tick: 1, axis: 0, claim: 1 }
]) {
  const result = step(initial, bad);
  assert.equal(result.ok, false);
  assert.equal(result.state, initial);
}

// Một lần thử quá xa không thành công; sau chuyển động có thể thử lại.
let moving = createState();
const trace = [];
for (const [axis, claim] of [
  [-1, false], [1, false], [1, false],
  [-1, false], [-1, true], [1, true]
]) {
  const result = step(moving, { tick: moving.tick + 1, axis, claim });
  assert.equal(result.ok, true);
  moving = result.state;
  trace.push({ ...display(moving), event: result.events[0]?.type ?? "none" });
}
assert.equal(moving.phase, "won");
assert.equal(moving.points, 10);
assert.equal(trace[4].event, "ClaimDenied");

// Một ván thắng đúng tick cuối, một ván không nhận nên hết hạn.
let lastTick = createState();
let timeout = createState(0);
for (let tick = 1; tick <= C.deadlineTick; tick++) {
  lastTick = step(lastTick, { tick, axis: 0, claim: tick === 20 }).state;
  timeout = step(timeout, { tick, axis: 0, claim: false }).state;
}
assert.equal(lastTick.phase, "won");
assert.equal(lastTick.points, 10);
assert.equal(timeout.phase, "lost");
assert.equal(timeout.points, 0);

console.log("Khoang cach goc:", distanceMeters(initial.xMeters));
console.table(trace);
console.log("Bien:", display(boundary.state));
console.log("PASS: so hoc, bien, lenh sai, cap mot lan va han tick");
```

### 6.3. Đọc kết quả thay vì chỉ thấy chữ PASS

Dấu vết chuyển động có kết quả sau khi định dạng ba chữ số thập phân:

| Tick | Vị trí m | Khoảng cách m | Nhấn nhận | Kết quả chính |
| --- | ---: | ---: | --- | --- |
| 1 | 0.600 | 0.400 | Không | Tiếp tục |
| 2 | 0.700 | 0.300 | Không | Tiếp tục |
| 3 | 0.800 | 0.200 | Không | Tiếp tục |
| 4 | 0.700 | 0.300 | Không | Tiếp tục |
| 5 | 0.600 | 0.400 | Có | `ClaimDenied`, chưa tăng điểm |
| 6 | 0.700 | 0.300 | Có | `RewardGranted`, thắng và có 10 điểm |

Bảng là lớp trình bày. Assertion chạy trên các số nguồn và trạng thái, không chuyển chuỗi `"0.300 m"` trở lại thành dữ liệu để xét luật.

Các lựa chọn thiết kế đáng chú ý:

1. **Khoảng cách là phép đo cục bộ**: chỉ dùng chênh lệch với trạm trong đoạn đường đã giới hạn, không lấy tọa độ world để nới dung sai tương đối.
2. **Slack thuộc luật nhận, không thuộc mọi phép tính**: vị trí không được làm tròn về 0,7 chỉ để được nhận; dữ kiện nguồn vẫn có thể được đọc và kiểm tra.
3. **Một quyền nhận được chốt bằng trạng thái**: sau `won`, mọi lệnh tiếp theo bị từ chối. Không trông đợi sai số khoảng cách tự chống cấp trùng.
4. **Thời gian rời rạc có thứ tự rõ**: chuyển động → xét nhận → nếu còn chơi mới xét hạn. Sự kiện ở tick cuối không phụ thuộc phép cộng thời gian thập phân.
5. **Đầu ra không có thẩm quyền sửa luật**: `display()` chỉ định dạng; nhãn và âm thanh trong một bản có renderer phải phản ánh các sự kiện xác nhận.

Nhánh biên ở `x = 0.699999` quan trọng không kém ca được nhận tại `0.7`. Nếu chỉ chứng minh trường hợp lỗi cũ đã qua, một bản sửa với slack quá lớn cũng có thể cho PASS. Cặp ca “đúng sát biên” và “rõ ràng ngoài biên” giúp bảo vệ ý nghĩa luật.

### 6.4. Giới hạn của mô hình

Mẫu không kiểm tra vật thể đi xuyên qua một vùng giữa hai tick; nó đo vị trí sau bước. Nếu game yêu cầu nhận khi đường đi quét qua trạm, phải thêm phép kiểm tra đoạn quét và điều kiện cấp một lần, không tăng slack cho tới khi bắt được mọi lần đi nhanh.

Mẫu không nhận snapshot bất kỳ từ JSON. `step()` giả định trạng thái được tạo bởi `createState()` hoặc một bước hợp lệ trước đó. Một hệ thống lưu game cần validator cho tick, phase, vị trí, điểm và các quan hệ giữa chúng; có số hữu hạn thôi không chứng minh snapshot hợp lệ.

Việc đóng băng các object nông đủ cho mẫu chỉ có trường nguyên thủy. Nếu state được mở rộng chứa mảng hoặc object lồng, `Object.freeze()` ngoài cùng không tự bảo vệ toàn bộ đồ thị dữ liệu.

## 7. Kiểm tra sai số bằng các ca có lý do

Nên xây bộ kiểm tra từ hợp đồng, không từ số chữ số thấy trong console:

| Nhóm | Ca cần có | Điều bảo vệ |
| --- | --- | --- |
| Đại lượng đúng | Cùng đơn vị, cùng hệ tọa độ và đúng thời điểm | Không chữa lỗi quy đổi bằng dung sai |
| Gần 0 | Hai giá trị nhỏ, dấu đối nhau và giá trị đúng 0 | Vai trò của ngưỡng tuyệt đối |
| Nhiều thang | Độ lớn vừa, lớn trong miền hỗ trợ và lớn ngoài miền | Ngưỡng tương đối và kiểm tra giới hạn |
| Ranh giới | Bên trong, đúng biên theo thiết kế, bên ngoài rõ ràng | Không nới vùng vô hạn để sửa một ca |
| Dữ liệu đặc biệt | `NaN`, vô cực, chuỗi và tham số âm | Không chấp nhận dữ kiện không hợp lệ |
| Thứ tự | Hai cách nhóm phép cộng; cùng input nhưng khác thứ tự callback | Phân biệt vấn đề số học với điều phối |
| Vòng đời | Nhận lại sau thắng, lệnh trễ, chơi lại một phiên mới | Không cấp trùng bằng một phép so số |
| Biến đổi hợp lệ | Đổi đơn vị và đổi ngưỡng tương ứng; dịch gốc trong miền đủ chính xác | Luật không thay đổi chỉ vì cách đặt dữ liệu |

Một assertion hình học có thể gần bằng, nhưng assertion trạng thái vẫn nên chính xác:

```js
assert(nearFinite(actualX, expectedX, { abs: 1e-6 }));
assert.equal(result.phase, "won");
assert.equal(rewardEvents.length, 1);
assert.equal(result.points, 10);
```

Không dùng gần bằng cho `rewardEvents.length`. Nếu kỳ vọng đúng một sự kiện mà nhận hai, đó là vi phạm luật cần phát hiện dứt khoát.

Khi ghi lỗi, lưu dữ liệu nguồn với độ chính xác đủ để tái lập, kèm đơn vị, loại số, cấu hình tolerance, input, tick và nhánh đã chọn. Có thể dùng `toPrecision(17)` cho bản ghi chẩn đoán `Number`, nhưng không để định dạng log trở thành bước làm tròn trạng thái. Khi nối tới engine có kiểu vector khác, lưu rõ kiểu số thực sự tại nơi xảy ra quyết định, không chỉ kiểu của biến ở lớp script.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Cách sửa có phạm vi |
| --- | --- | --- |
| Dùng `Number.EPSILON` cho mọi khoảng cách | Ngưỡng không khớp đơn vị hoặc độ lớn | Ghi `positionToleranceMeters` theo miền của phép tính và kiểm tra hai phía biên |
| Làm tròn vị trí sau mọi tick | Sai số bị đưa trở lại tích lũy và chuyển động nhỏ có thể mất | Giữ dữ liệu mô phỏng; chỉ định dạng ở lớp hiển thị hoặc lượng tử hóa theo một đặc tả riêng |
| Dùng gần bằng để kiểm tra “ở trong vùng” | Chỉ chấp nhận dải quanh vỏ, bỏ người đứng sâu trong vùng | Dùng phép so có thứ tự và nêu chính sách biên |
| Dùng biến nhãn còn sáng làm quyền nhận | Vùng trễ giao diện biến thành mở rộng quyền | Tính quyền theo trạng thái hiện thời và giữ riêng hai khái niệm |
| Cộng thời gian rồi đợi bằng đúng thời hạn | Hết giờ có thể bị bỏ lỡ hoặc phụ thuộc đường tính | Dùng `>=` theo hợp đồng thời gian, hoặc tick nguyên nếu luật đã rời rạc |
| Thay `NaN` bằng 0 ở cuối chuỗi | Vật thể dịch về gốc hoặc nhận thưởng sai | Chặn đầu vào/kết quả không hữu hạn và giữ trạng thái trước khi có lỗi |
| Tăng tolerance để sửa việc đi xuyên vật | Che lỗi lấy mẫu theo thời gian, làm vùng nhận rộng sai | Kiểm tra quét, bước mô phỏng và hợp đồng phát sự kiện; không dùng epsilon thay vật lý |
| Đổi sang độ chính xác cao ở bước cuối | Dữ liệu bị mất từ trước không trở lại | Xem toàn bộ đường nhập, lưu, tính, truyền và chọn không gian cục bộ phù hợp |

## Bài thực hành

### Bài 1. Chọn đúng phép kiểm tra

Một bản demo dùng mét, đoạn đường từ 0 đến 10. Các yêu cầu độc lập:

1. So kết quả tính vị trí `a = 2.0000002`, `b = 2` với sai khác cho phép `0.000001 m`.
2. Nhận vật khi khoảng cách không quá `0.5 m`, slack được phê duyệt `0.000001 m`. Kiểm tra các khoảng cách `0.1`, `0.5000005`, `0.50001`.
3. Một quyền chỉ được ghi đúng 20 điểm, kết quả hiện là 21.
4. Hạn cuối là tick 80, phiên đang ở tick 80 và chưa hoàn tất mục tiêu.

Với từng yêu cầu, viết biểu thức quyết định và kết quả. Giải thích vì sao không dùng cùng một hàm gần bằng cho cả bốn.

### Bài 2. Đọc dấu vết tick mà không lấy HUD làm nguồn chuẩn

Dùng đúng chương trình “Trạm 0,3 m”, bắt đầu `createState(0.69)`. Gửi lần lượt:

| Lần gửi | `tick` | `axis` | `claim` |
| --- | ---: | ---: | --- |
| A | 1 | 0 | true |
| B | 1 | 1 | true |
| C | 2 | 1 | true |
| D | 3 | 0 | true |

Lập bảng `ok`, lý do/sự kiện, tick lưu, vị trí nguồn có thể ghi xấp xỉ, phase và points sau mỗi lần gửi. Lưu ý B dùng lại tick 1 sau A, không phải bắt đầu một ván mới. Chỉ rõ lần nào có thẩm quyền cấp thưởng và lần nào không sửa state.

### Bài 3. Sửa một hợp đồng bị trộn đơn vị và quyền

Nhóm có đoạn giả mã sau:

```text
d2 = dx*dx + dy*dy
if abs(d2 - radius*radius) < 0.01:
    nearLabel = true
if nearLabel:
    credits += 10
x = round(x, 2)
```

Giả sử `dx`, `dy`, `radius` tính bằng mét; radius là `0.5 m`. Luật mong muốn là nhận được ở toàn bộ vùng bán kính đó, slack `0.001 m`, và mỗi phiên chỉ cấp một lần. HUD có thể giữ nhãn bằng vùng trễ nhưng không quyết định quyền. Tọa độ mô phỏng phải giữ nguyên, HUD được hiển thị hai chữ số.

Đưa ra một bản giả mã thay thế đủ thứ tự kiểm tra, quyết định và cập nhật trạng thái. Viết ít nhất bốn ca thử với dữ kiện rõ ràng, trong đó có một ca ở giữa vùng, một ca ngoài vùng, một ca cấp lại và một ca dữ liệu không hữu hạn.

### Bài 4. Giữ nguyên luật khi dịch gốc và đổi đơn vị

Một công cụ thử nhận kiện lưu tọa độ world bằng JavaScript `Number`. Bán kính là `0.5 m`, slack của luật là `0.001 m`, tính cả biên. Mỗi dòng là một ca độc lập; chưa xét điểm thưởng hay thời gian:

| Ca | Tọa độ trạm `stationX` m | Tọa độ vật `itemX` m |
| --- | ---: | ---: |
| P | 0 | 0.6 |
| Q | 1000000000 | 1000000000.6 |
| R | 0 | 0.5005 |
| S | 1000000000 | 1000000000.5005 |
| T | 0 | `NaN` |

Bản cũ dùng `nearFinite(itemX, stationX, { abs: 0.001, rel: 1e-8 })` làm điều kiện nhận. Hãy:

1. Tính khoảng cách cục bộ `abs(itemX - stationX)` và quyết định đúng theo luật ở từng dòng. Có thể ghi xấp xỉ để đọc nhưng không làm tròn trước khi quyết định.
2. So kết quả với bản cũ. Chỉ rõ ca nào bị chấp nhận sai hoặc từ chối sai và vì sao dịch gốc lại làm phép thử tương đối thay đổi.
3. Đổi **khoảng cách cục bộ đã tính**, bán kính và slack sang millimet bằng hệ số 1000; viết lại phép kiểm tra và xác nhận nó phải cho cùng quyết định. Không lấy số `0.001` làm slack millimet.
4. Đề xuất tối thiểu bốn ca hồi quy để bảo vệ phép sửa. Nêu vì sao đổi sang tọa độ cục bộ ở cuối không thể khôi phục chi tiết nếu định dạng lưu world trước đó đã làm mất chi tiết ấy.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

**Bài 1.**

| Yêu cầu | Biểu thức và kết quả | Lý do |
| --- | --- | --- |
| Vị trí | `abs(a-b) <= 1e-6`: đúng | Đại lượng liên tục với dung sai theo mét đã xác định |
| Nhận vật | `finite(d) && d >= 0 && d <= 0.500001`: đúng, đúng, sai theo ba dữ kiện | Xét toàn vùng và ngưỡng mở rộng, không xét gần bằng vỏ |
| Điểm | `points === 20`: sai vì kết quả 21 | Điểm nguyên là luật chính xác; gần bằng sẽ che lỗi cấp |
| Hạn tick | `tick >= 80` và chưa hoàn tất: hết hạn theo thứ tự đã chốt | Mốc thời gian rời rạc cần kiểm tra có thứ tự, không cần tolerance |

Các con số ngưỡng là yêu cầu riêng của từng dòng. Dung sai vị trí không được dùng để dung thứ một điểm hoặc một tick.

**Bài 2.**

| Gửi | `ok` | Lý do/sự kiện | Tick lưu | Vị trí m xấp xỉ | Phase | Điểm |
| --- | --- | --- | ---: | ---: | --- | ---: |
| A | true | `ClaimDenied`, `OUT_OF_RANGE` | 1 | 0.69 | playing | 0 |
| B | false | `INVALID_COMMAND` | 1 | 0.69 | playing | 0 |
| C | true | `RewardGranted` | 2 | 0.79 | won | 10 |
| D | false | `FINISHED` | 2 | 0.79 | won | 10 |

A ở khoảng cách 0,31 m, vượt bán kính nhận cộng slack. Việc đó có dùng tick vì lệnh có hình dạng và thứ tự hợp lệ. B không khớp tick kế tiếp 2 nên không di chuyển. C chuyển động rồi xét nhận, khoảng cách còn khoảng 0,21 m nên hợp lệ. D không thể cấp lại sau thắng. Từ chuỗi `0.310 m` trên HUD không được tự suy quyền nếu đã định nghĩa một slack khác; logic luôn dùng dữ liệu nguồn và cấu hình.

**Bài 3.** Một bản thay thế cho miền tọa độ nhỏ đã xác định:

```text
if not finite(dx) or not finite(dy):
    reject without changing authoritative state
else:
    d2 = dx*dx + dy*dy
    limit = radius + slackMeters
    if not finite(d2) or not finite(limit*limit):
        reject and report unsupported numeric range
    else:
        eligible = d2 <= limit*limit
        update label with its own enter/exit thresholds
        if claimRequested and eligible and not alreadyGranted:
            alreadyGranted = true
            credits = credits + 10
            emit RewardGranted
        render x with two fractional digits, without assigning back to x
```

Trong hệ thống có khả năng ghi lỗi ở giữa chốt quyền và tăng điểm, hai thay đổi này cần cùng một thao tác nguyên khối; việc phát âm thanh/nhãn xảy ra sau khi kết quả đã chốt. Cũng phải kiểm tra `credits` nguyên và còn trong miền hỗ trợ của phép cộng, không lấy đoạn giả mã ngắn làm toàn bộ validator lưu game.

Các ca thử độc lập, bắt đầu từ `credits = 0`, `alreadyGranted = false` nếu không ghi khác:

1. `dx = 0`, `dy = 0`, có yêu cầu nhận: `d2 = 0`, nhận và điểm thành 10. Ca này bắt được lỗi chỉ xét gần vỏ.
2. `dx = 0.5011`, `dy = 0`, có yêu cầu: vượt `0.501 m`, không cấp, điểm 0.
3. `dx = 0.5`, `dy = 0`, yêu cầu hai lần cùng phiên: lần đầu nhận, lần sau không tạo bút toán hoặc sự kiện thưởng mới, điểm vẫn 10.
4. `dx = NaN`, `dy = 0`: từ chối đầu vào, không biến `NaN` thành 0, điểm và quyền cũ giữ nguyên.
5. `dx = 0.5005`, `dy = 0`: được nhận vì nằm trong slack 0,001 m đã phê duyệt; khoảng mở rộng là một phần chính sách chứ không phải sai số tùy tiện.

**Bài 4.** Luật đúng đo độ dời cục bộ, chấp nhận khi hữu hạn và không quá `0.501 m`. Cột số ở dưới chỉ để đọc; assertion nên dùng số nguồn:

| Ca | Khoảng cách m xấp xỉ | Luật đúng | Bản cũ gần bằng world | Lý do |
| --- | ---: | --- | --- | --- |
| P | 0.6 | Không | Không | Ngoài giới hạn 0,501 m |
| Q | 0.6000000238418579 | Không | Có, sai | Ngưỡng tương đối theo world khoảng 10 m, không còn là phạm vi nhận kiện |
| R | 0.5005 | Có | Không, sai | “Gần trạm” theo 0,001 m chỉ nhận một dải rất sát trạm, không phải toàn vùng bán kính 0,5 m |
| S | 0.500499963760376 | Có | Có | Bản cũ cho đúng kết quả một cách tình cờ do nới ngưỡng world |
| T | `NaN` | Không | Không | Phải từ chối dữ kiện không hữu hạn trước khi xét quyền |

Ở Q/S, việc biểu diễn tọa độ world đã làm độ dời hơi khác P/R, nhưng sai khác ấy chưa vượt ngân sách của các ca này. Không vì vậy mà kết luận mọi tọa độ world lớn đều đủ chính xác.

```js
const distanceMeters = Math.abs(itemX - stationX);
const allowedMeters = Number.isFinite(distanceMeters) &&
                      distanceMeters <= 0.5 + 0.001;
const distanceMillimeters = distanceMeters * 1000;
const allowedMillimeters = Number.isFinite(distanceMillimeters) &&
                           distanceMillimeters <= 500 + 1;
```

Các khoảng cách sau đổi đơn vị lần lượt khoảng `600`, `600.0000238418579`, `500.5`, `500.499963760376` mm và `NaN`. Cả hai dạng của luật đúng cho `không, không, có, có, không`. Trong bài này không có dòng nào ở sát mức làm tròn của chính biên 501 mm. Với ca biên sát hơn, thêm kiểm tra trên đường đổi đơn vị thực tế; việc nhân hệ số không làm số học máy thành số học chính xác vô hạn.

Bộ hồi quy tối thiểu nên có: cặp P/Q không được nhận dù dịch gốc; cặp R/S được nhận; tâm vùng `itemX = stationX` được nhận; `d = 0.5011 m` bị từ chối; `NaN` bị từ chối; và đối chiếu m/mm của mỗi ca. Muốn kiểm tra quyền một lần, dùng thêm bài 3 chứ không suy ra quyền từ kết quả gần bằng. Nếu dữ liệu world đã lưu hai vị trí khác nhau thành cùng một giá trị, phép trừ sau đó chỉ thấy 0; cần bảo toàn vị trí cục bộ hoặc định dạng đủ chính xác ngay từ đường tạo/lưu dữ liệu, không tăng tolerance để che mất mát.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao hai nhãn cùng hiển thị `0.300 m` không đủ chứng minh hai phép tính nguồn bằng nhau?
2. Nếu vật đứng tại tâm vùng nhận, phép kiểm tra gần bằng bán kính có thể sai theo cách nào?
3. Vì sao dung sai tương đối theo tọa độ world có thể đổi luật khi chỉ dịch gốc của màn chơi?
4. Nhãn giữ sáng nhờ hysteresis có cho phép dùng thêm vùng trễ để nhận thưởng không? Vì sao?
5. Vì sao tick nguyên và điểm nguyên vẫn cần kiểm tra miền, còn tick cố định chưa bảo đảm mô phỏng giống hệt trên mọi nền tảng?
6. Có thể dùng một hàm gần bằng làm comparator hoặc định nghĩa “cùng ID” không? Nêu giới hạn quyết định.

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. `toFixed()` định dạng chuỗi và có thể che các chữ số khác nhau phía sau. Luật phải đọc dữ liệu nguồn cùng hợp đồng dung sai, không đọc ngược chữ trên HUD.
2. Khoảng cách 0 không gần vỏ bán kính 0,5 m nếu tolerance nhỏ, dù vật ở sâu trong vùng. Câu hỏi vùng cần phép so có thứ tự `distance <= radius + slack`, sau kiểm tra hữu hạn.
3. Độ lớn tọa độ làm phần `rel * scale` tăng dù khoảng cách giữa hai vật không đổi đáng kể. Dùng khoảng cách/độ dời cục bộ và ngưỡng theo đơn vị của luật; đồng thời bảo toàn đủ chính xác từ lúc lưu tọa độ.
4. Không. Hai ngưỡng của nhãn nhằm tránh nhấp nháy, có nhớ trạng thái cũ; quyền nhận phải xét dữ kiện và giới hạn hiện thời. Dùng nhãn làm quyền sẽ thay đổi phạm vi thật của luật.
5. `Number` chỉ biểu diễn chính xác các số nguyên trong miền an toàn, và kết quả cộng/nhân cũng có thể ra ngoài miền ấy. Tick cố định giúp thống nhất bước và thứ tự, nhưng phép toán số thực, đầu vào, nền tảng và lịch cập nhật vẫn có thể khác.
6. Không nên dùng gần bằng thay quan hệ đồng nhất hoặc thứ tự tổng quát vì nó không bắc cầu: 0 gần 0,09; 0,09 gần 0,18; nhưng 0 không gần 0,18 với ngưỡng 0,1. Nếu cần phân nhóm, định nghĩa khóa lượng tử hóa và tiêu chí phụ chính xác; giữ ID rời rạc.

</details>

## Checklist nghiệm thu so sánh số trong mô phỏng

- [ ] Ghi rõ đơn vị, không gian và miền hoạt động của mọi phép quyết định khoảng cách/thời gian.
- [ ] Phân biệt dữ liệu nguồn với chuỗi hiển thị; không gán kết quả làm tròn HUD về state.
- [ ] Mỗi tolerance có tên, đơn vị, lý do và giá trị phù hợp chính đại lượng ấy.
- [ ] Dùng phép so có thứ tự cho vùng/hạn thay vì chỉ so gần bằng biên.
- [ ] Kiểm tra phía trong, sát biên được nhận và phía ngoài rõ ràng của vùng có slack.
- [ ] Chặn `NaN`, vô cực, ép kiểu ngoài ý muốn và miền đầu vào không được hỗ trợ.
- [ ] Tách ngưỡng hysteresis của nhãn khỏi quyền nhận thưởng.
- [ ] Giữ tick, điểm, danh tính và số lần cấp bằng trạng thái rời rạc trong miền an toàn.
- [ ] Đối chiếu dịch gốc/đổi đơn vị trong miền đã cam kết; không lấy tolerance che dữ liệu đã mất.
- [ ] Xác nhận một lần nhận, lệnh lặp/cũ và thành công sát hạn đều có kết quả đúng thứ tự.
- [ ] Lưu dữ liệu nguồn, kiểu số, cấu hình và input đủ để tái lập lỗi; assertion không dựa vào chữ PASS hoặc HUD.

## Ghi nhớ trước khi đổi một điều kiện số

Một bản sửa đáng tin cần trả lời được: sai số xuất hiện ở đâu, luật nào bị ảnh hưởng và bao nhiêu sai khác được phép bỏ qua. Sau đó mới chọn kiểu số, công thức và phép so sánh.

Giữ riêng ba lớp: **dữ liệu liên tục**, **quyết định có ngưỡng**, **trạng thái rời rạc**. Kiểm tra số hữu hạn ở ranh giới dữ liệu; ghi đơn vị trong tên; dùng ngưỡng phù hợp miền; chỉ làm tròn ở điểm đã có ý nghĩa trong thiết kế. Khi đối tượng đã kết thúc, đã nhận thưởng hoặc đã chuyển phiên, bảo vệ bằng danh tính/trạng thái chính xác chứ không bằng hy vọng rằng hai số thực sẽ khác nhau.

## Tài liệu tham khảo

- [TC39 — ECMAScript Language Specification: The Number Type](https://tc39.es/ecma262/multipage/ecmascript-data-types-and-values.html#sec-ecmascript-language-types-number-type): đặc tả nguồn của kiểu `Number`, các giá trị đặc biệt và mô hình số học. Các ngưỡng và luật “Trạm 0,3 m” là thiết kế minh họa riêng của bài.
- [MDN — Number.EPSILON](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/EPSILON): tra ý nghĩa khoảng lân cận 1 và ví dụ chọn mức so sánh theo độ lớn cùng độ chính xác dữ liệu.
- [MDN — Number.isFinite()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isFinite): tra kiểm tra số hữu hạn không ép kiểu, dùng ở ranh giới của phép đo trong JavaScript.
- [MDN — Number.isSafeInteger()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Number/isSafeInteger): tra miền số nguyên an toàn khi lưu tick, điểm và bộ đếm bằng `Number`.
- [Godot Engine — @GlobalScope: is_equal_approx, is_zero_approx và is_finite](https://docs.godotengine.org/en/stable/classes/class_%40globalscope.html): đối chiếu hợp đồng hàm của engine và cách xử lý vô cực, không mặc định hàm engine giống `nearFinite()` của mẫu.
- [Godot Engine — Large world coordinates](https://docs.godotengine.org/en/stable/tutorials/physics/large_world_coordinates.html): tham khảo tác động của độ lớn tọa độ tới độ chính xác, vật lý và hiển thị, cùng các giới hạn khi chọn giải pháp thế giới lớn.
