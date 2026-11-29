# INCRBYFLOAT, biểu diễn số và giới hạn độ chính xác trong Redis

## 1. Vì sao cần hiểu số thực khi dùng Redis?

Redis hỗ trợ kiểu String có thể chứa một dãy byte, một số nguyên ở dạng văn bản hoặc một số thực được biểu diễn bằng chuỗi ký tự. Ngoài `INCR` và `INCRBY` cho bộ đếm số nguyên, Redis cung cấp `INCRBYFLOAT` để tăng hoặc giảm một String bằng một lượng số thực. Lệnh hữu ích cho các phép cộng dồn như điều chỉnh ngưỡng, đo lường và một số thống kê.

Tuy nhiên, **số thực dấu phẩy động không phải số thập phân chính xác tuyệt đối**. Các giá trị quen thuộc như `0.1`, `0.2` có thể không có biểu diễn hữu hạn trong hệ nhị phân. Redis có thể hiển thị kết quả trông gọn gàng dưới dạng văn bản, nhưng điều đó không tạo ra bảo đảm toán học rằng mọi phép cộng thập phân đều chính xác vô hạn.

Bài học thuộc chương **Chuỗi và bộ đếm** của mô-đun Redis, kết nối kiến thức String, TTL, thiết kế key, tính nguyên tử và thao tác Java client. Sau bài này, bạn có thể:

1. Gọi `INCRBYFLOAT` đúng cú pháp, dự đoán hành vi với key mới, số âm và dữ liệu sai kiểu.
2. Phân biệt biểu diễn **số nguyên**, **số thập phân trong văn bản** và **số thực dấu phẩy động**.
3. Hiểu sự khác nhau giữa **tính nguyên tử** của phép cộng và **độ chính xác số học** của kết quả.
4. Nhận diện lỗi làm tròn, sai số tích lũy, giới hạn độ lớn, và rủi ro từ Java `double`.
5. Chọn giải pháp **fixed-point dùng số nguyên** hoặc xử lý số thập phân chính xác khi nghiệp vụ yêu cầu.

## 2. Cú pháp và hành vi cơ bản

### 2.1. Lệnh INCRBYFLOAT

Cú pháp:

~~~redis
INCRBYFLOAT key increment
~~~

Redis đọc giá trị String tại `key` như một số thực, cộng với `increment`, lưu kết quả trở lại cùng key và trả về kết quả dưới dạng **chuỗi biểu diễn số**.

Nếu key **chưa tồn tại**, Redis xem giá trị ban đầu là `0`. `increment` có thể dương hoặc âm. Giá trị có thể được truyền theo dạng thập phân thông thường hoặc ký pháp khoa học mà Redis chấp nhận, ví dụ `1e2`.

Thử trên Redis dành cho học tập:

~~~redis
DEL lab:float:score
INCRBYFLOAT lab:float:score 2.5
INCRBYFLOAT lab:float:score 0.75
INCRBYFLOAT lab:float:score -1.25
GET lab:float:score
TYPE lab:float:score
~~~

Kết quả kỳ vọng của ba lần tăng/giảm lần lượt là `2.5`, `3.25` và `2`; `GET` đọc nội dung hiện tại của String và `TYPE` trả `string`. Việc `DEL` trả 0 hay 1 chỉ phản ánh key thử nghiệm đã có tồn tại hay chưa.

Một ví dụ có ký pháp khoa học:

~~~redis
DEL lab:float:scientific
INCRBYFLOAT lab:float:scientific 1e2
INCRBYFLOAT lab:float:scientific -2.5e1
GET lab:float:scientific
~~~

Giá trị toán học mong đợi là 75. Redis có thể chuẩn hóa cách hiển thị khi ghi kết quả: không yêu cầu `GET` phải trả lại nguyên định dạng chữ `1e2` mà người dùng đã đưa vào. Nếu ứng dụng cần giữ **nguyên chuỗi định dạng nhập**, phải lưu chuỗi đó tách biệt khỏi giá trị dùng để tính toán.

### 2.2. Phân biệt các lệnh tăng số

| Lệnh | Dữ liệu được cập nhật | Đầu vào và cách tính | Tình huống thường dùng |
|---|---|---|---|
| `INCR key` | String | Tăng 1 trên số nguyên có dấu | Lượt truy cập, bộ đếm |
| `DECR key` | String | Giảm 1 trên số nguyên có dấu | Giảm số lượng |
| `INCRBY key n` | String | Tăng một lượng số nguyên | Cộng lượt, cộng đơn vị nguyên |
| `DECRBY key n` | String | Giảm một lượng số nguyên | Trừ đơn vị nguyên |
| `INCRBYFLOAT key x` | String | Cộng một lượng số thực | Đo lường, cập nhật giá trị có phần thập phân |
| `HINCRBY hash field n` | Một field trong Hash | Tăng số nguyên tại field | Đếm theo thuộc tính trong cùng Hash |
| `HINCRBYFLOAT hash field x` | Một field trong Hash | Cộng số thực tại field | Cập nhật giá trị thực của một thuộc tính |

Hai lệnh `INCRBYFLOAT` và `HINCRBYFLOAT` có những lưu ý tương tự về biểu diễn số và độ chính xác, nhưng khác cách định vị dữ liệu. Không thể gọi `INCRBYFLOAT` trực tiếp trên một Hash; Redis sẽ trả lỗi **WRONGTYPE**.

### 2.3. Những đầu vào nào không hợp lệ?

Redis phải phân tích được cả giá trị hiện có và tham số tăng thành số theo cú pháp mà lệnh chấp nhận. Ví dụ:

~~~redis
SET lab:float:bad "hello"
INCRBYFLOAT lab:float:bad 0.5
~~~

Lệnh thứ hai báo lỗi vì String hiện tại không phải số thực hợp lệ. Nếu key chứa List, Hash, Set hay Sorted Set, lỗi thường là `WRONGTYPE`. Nếu phép tính tạo ra kết quả không hữu hạn (như vô cực hoặc NaN), Redis từ chối thay vì lưu một kết quả số thực vô nghĩa.

**Không dựa vào việc Redis tự biến mọi chuỗi thành số.** Chuỗi `"12 kg"` hoặc `"1,25"` theo định dạng dấu phẩy thập phân địa phương không phải cách truyền số thực chuẩn cho lệnh này. Ở tầng giao thức, giá trị số cần dùng quy tắc mà Redis hiểu, thường có dấu chấm phân cách phần thập phân.

Trong một lần gọi thất bại vì dữ liệu không hợp lệ hoặc kết quả không hữu hạn, ứng dụng phải xử lý lỗi và không được tự giả định counter đã tăng thành công.

## 3. Giá trị lưu trong Redis là String, nhưng phép toán không phải “nối chuỗi”

Lệnh `SET lab:float:score 12.5` lưu nội dung của một String. Khi `INCRBYFLOAT ... 0.25` được gọi, Redis không nối ký tự `"0.25"` vào cuối `"12.5"`; Redis **phân tích hai chuỗi số**, thực hiện phép cộng số thực, rồi ghi lại chuỗi biểu diễn kết quả.

~~~mermaid
flowchart LR
  A["String hiện có: '12.5'"] --> C["Parse thành số"]
  B["increment: '0.25'"] --> C
  C --> D["Cộng số thực"]
  D --> E["Chuyển kết quả thành text"]
  E --> F[("Redis String: '12.75'")]
~~~

Điều cần phân biệt:

- **Đầu vào/đầu ra giao thức**: Redis nhận các tham số byte/text và trả một kết quả thể hiện bằng chuỗi.
- **Phép toán nội bộ**: Redis sử dụng tính toán số thực dấu phẩy động, không phải engine số thập phân có độ chính xác tùy ý.
- **Giá trị được lưu**: sau phép tăng, dữ liệu tiếp tục là Redis String, có thể đọc bằng `GET`.

Do đó, một client Java có thể nhận phản hồi text rồi parse thành `BigDecimal`; `BigDecimal` khi đó chỉ mô tả **chính xác các chữ số được trả về**, chứ không thể khôi phục mọi sai số đã có trong phép tính số thực ở phía Redis.

## 4. Vì sao số thập phân có thể sai số trong máy tính?

### 4.1. Hệ nhị phân không biểu diễn chính xác mọi phân số thập phân

Số 1/2 có biểu diễn hữu hạn trong hệ nhị phân: `0.1₂`. Nhưng 1/10 không có biểu diễn nhị phân hữu hạn, vì mẫu số chứa thừa số 5. Các định dạng dấu phẩy động nhị phân phải **làm tròn** 1/10 về một giá trị gần nó.

Đây là nguyên nhân khiến:

~~~java
double a = 0.1;
double b = 0.2;
System.out.println(a + b);        // Thường hiển thị 0.30000000000000004
System.out.println(a + b == 0.3); // false với Java double
~~~

Java `double` thông dụng tuân theo định dạng dấu phẩy động nhị phân 64 bit. **Đây là ví dụ minh họa cho Java, không phải cam kết rằng Redis sẽ trả chính xác chuỗi `0.30000000000000004`**. Redis có thể có độ chính xác nội bộ và cách định dạng kết quả khác.

Redis sử dụng cách tính số thực dấu phẩy động và chuyển kết quả ra chuỗi thập phân. Độ chính xác hữu hạn có nghĩa không nên xem phép cộng bằng `INCRBYFLOAT` là phép cộng **thập phân chính xác tuyệt đối**, ngay cả khi kết quả quan sát trông đẹp.

### 4.2. Hai cách nói “chính xác” rất khác nhau

Xét một bộ đếm gọi `INCRBYFLOAT key 0.1` nhiều lần:

- **Tính nguyên tử (atomicity):** mỗi lệnh được Redis xử lý như một thao tác tăng giá trị riêng, không xảy ra lost update do hai client đồng thời đọc rồi ghi đè nhau theo cách ngây thơ.
- **Độ chính xác số học (numerical accuracy):** kết quả có thể sai lệch nhỏ so với tổng lý tưởng của các số thập phân do biểu diễn và làm tròn.

Atomicity không loại bỏ sai số số học. Ngược lại, một phép cộng `BigDecimal` chính xác trong ứng dụng cũng không tự chống được race condition khi hai instance cùng đọc rồi `SET`.

### 4.3. Sai số tích lũy và thứ tự phép cộng

Các nguyên nhân ảnh hưởng kết quả khi cộng nhiều số thực:

1. **Làm tròn từng số đầu vào:** một số thập phân không biểu diễn được chính xác trong hệ nhị phân.
2. **Làm tròn sau phép cộng:** kết quả nội bộ cũng có độ chính xác hữu hạn.
3. **Chuyển lại thành chuỗi:** kết quả được định dạng thành số chữ số hữu hạn để lưu.
4. **Đọc và tính tiếp:** giá trị chuỗi được phân tích lại cho lần cập nhật tiếp theo.
5. **Thứ tự phép cộng:** phép cộng dấu phẩy động không nhất thiết có tính kết hợp khi làm tròn, đặc biệt nếu cộng lượng rất nhỏ vào giá trị rất lớn.

Ví dụ khái niệm:

~~~text
Trường hợp A: ((giá trị lớn + số rất nhỏ) + số rất nhỏ) ...
Trường hợp B: (giá trị lớn + (số rất nhỏ + số rất nhỏ)) ...
~~~

Trong số học chính xác, hai cách nhóm tương đương. Với dấu phẩy động hữu hạn, lượng nhỏ có thể bị “nuốt” khi cộng với một giá trị đủ lớn. Vì vậy, việc hai hệ thống cùng tính tổng bằng những thứ tự khác nhau có thể tạo ra chênh lệch dù không có lỗi kết nối hay lỗi concurrency.

**Không đưa ra một ngưỡng sai số “luôn bằng 0.00000001” áp dụng cho mọi lệnh.** Sai số phụ thuộc độ lớn các toán hạng, số lần cộng, thứ tự cộng, độ chính xác nội bộ, cách định dạng và đặc điểm triển khai.

## 5. Độ lớn, số chữ số và giới hạn số học

### 5.1. Độ chính xác khác phạm vi giá trị

Một định dạng dấu phẩy động có thể biểu diễn số rất lớn hoặc rất nhỏ dưới dạng gần đúng, nhưng **không giữ được vô hạn chữ số có nghĩa**. Độ chính xác hữu hạn làm cho khoảng cách giữa hai giá trị biểu diễn liên tiếp tăng khi số lớn lên.

Ví dụ riêng cho Java `double`:

~~~java
double large = 9_007_199_254_740_992d; // 2^53
System.out.println(large + 1 == large); // true
~~~

Tại cỡ đó, `double` không còn phân biệt được mọi số nguyên liền kề. Tuy nhiên, **không được lấy ngưỡng 2^53 của Java double làm giới hạn chính xác cố định của Redis INCRBYFLOAT**, vì Redis có cách tính nội bộ riêng và hành vi có thể chịu ảnh hưởng bởi nền tảng.

Nếu ứng dụng cần đếm số sự kiện chính xác, phép toán số nguyên như `INCRBY` là lựa chọn phù hợp hơn cho tới giới hạn số nguyên được hỗ trợ. Redis dùng số nguyên **có dấu 64 bit** cho các lệnh tăng số nguyên; giá trị vượt phạm vi sẽ báo lỗi thay vì im lặng cuộn vòng.

Phạm vi số nguyên có dấu 64 bit:

~~~text
Min = -9,223,372,036,854,775,808
Max =  9,223,372,036,854,775,807
~~~

Đây là giới hạn **giá trị số nguyên** cho các lệnh như `INCRBY`, không phải giới hạn số byte tối đa của một Redis String. Redis String có thể chứa văn bản dài hơn nhiều so với chuỗi chữ số của một số nguyên hợp lệ.

### 5.2. Giá trị không hữu hạn và số quá lớn

Từ phía ứng dụng, số thực có thể vượt phạm vi tính hoặc tạo giá trị không hữu hạn. Redis từ chối kết quả của `INCRBYFLOAT` nếu nó là NaN hoặc vô cực. Việc một chuỗi trông như “một con số” không có nghĩa nó nằm trong phạm vi mà Redis xử lý được.

Trong Java cần kiểm tra đầu vào trước khi gọi Redis, ví dụ:

~~~java
double delta = computeDelta();

if (!Double.isFinite(delta)) {
    throw new IllegalArgumentException("Increment must be finite");
}
~~~

Kiểm tra ở ứng dụng giúp phát hiện lỗi sớm; server vẫn phải xác thực lệnh. Đối với payload đầu vào từ người dùng, nên có thêm giới hạn nghiệp vụ (ví dụ một lần thay đổi điểm không vượt 100) và kiểm tra kiểu, đơn vị đo, số chữ số cũng như quyền cập nhật.

### 5.3. Đừng đồng nhất kích thước chuỗi với độ chính xác số

~~~redis
SET lab:float:display "000012.5000"
STRLEN lab:float:display
INCRBYFLOAT lab:float:display 0.5
GET lab:float:display
STRLEN lab:float:display
~~~

`STRLEN` đo **số byte của chuỗi lưu trữ**, không đo độ chính xác toán học. Sau khi `INCRBYFLOAT` tính và lưu lại, Redis có thể chuẩn hóa cách trình bày số, như bỏ các số 0 không cần thiết. Vì thế, chiều dài chuỗi có thể thay đổi dù kết quả số học đơn giản.

Nếu nghiệp vụ cần hiển thị `13.00` với đúng hai chữ số sau dấu thập phân, hãy lưu giá trị tính toán theo mô hình thích hợp và **format khi trình bày**. Không dùng chuỗi được trả từ `INCRBYFLOAT` làm quy tắc định dạng hóa đơn hoặc báo cáo tài chính.

## 6. TTL và vòng đời của một bộ đếm số thực

`INCRBYFLOAT` cập nhật String đang tồn tại; lệnh tăng này **không tự đặt thời gian hết hạn**. Nếu key đã có TTL, thời gian hết hạn của key được giữ khi tăng. Nếu key chưa tồn tại và được tạo từ lần tăng đầu tiên, key mới sẽ **không có TTL** cho tới khi ứng dụng đặt thời gian hết hạn.

Thực hành:

~~~redis
SET lab:float:ttl 1.25 EX 120
TTL lab:float:ttl
INCRBYFLOAT lab:float:ttl 0.5
TTL lab:float:ttl
GET lab:float:ttl
~~~

Giá trị mong đợi của `GET` là `1.75`; `TTL` ở lần thứ hai tiếp tục đếm xuống từ thời gian hết hạn ban đầu, không được tự reset về 120 giây.

Dùng một key chưa tồn tại để đối chiếu:

~~~redis
DEL lab:float:no-ttl
INCRBYFLOAT lab:float:no-ttl 0.5
TTL lab:float:no-ttl
~~~

Lệnh `TTL` trả `-1` khi key tồn tại mà không có expiration, `-2` khi key không còn. Các kết quả của `TTL` là **giây**, còn `PTTL` là **mili giây**.

### 6.1. Tránh lỗi “counter đáng lẽ hết hạn nhưng tồn tại mãi”

Giả sử ứng dụng muốn cộng các số đo vào một cửa sổ 5 phút và mong key tự hết hạn. Nếu dùng:

~~~redis
INCRBYFLOAT metrics:temp:window:123 0.1
EXPIRE metrics:temp:window:123 300
~~~

Mỗi lần gọi `EXPIRE` có thể **gia hạn cửa sổ thêm 5 phút**. Hơn nữa, nếu ứng dụng gửi `INCRBYFLOAT` thành công rồi bị ngắt trước `EXPIRE` trên key mới, key có thể không có TTL. Hai lệnh độc lập không tạo thành một thao tác nguyên tử.

Cách xử lý phụ thuộc yêu cầu:

- Nếu là **fixed window**, nên gắn danh tính key với cửa sổ thời gian và đặt expiration theo mốc kết thúc hoặc biên độ retention đã định.
- Nếu là **sliding window**, việc làm mới TTL có thể được chủ ý thiết kế, nhưng phải nói rõ đó là semantics của nghiệp vụ.
- Nếu bắt buộc **tăng và đặt TTL cùng nguyên tử**, có thể dùng script Redis ngắn hoặc transaction/CAS theo thiết kế, và kiểm thử cả trường hợp key vừa được tạo.
- Nếu số đo là dữ liệu quan trọng cần giữ lâu dài, TTL của cache không thay cho kho lưu trữ dữ liệu nguồn.

Ví dụ `EXPIRE key 300 NX` trên Redis hỗ trợ tùy chọn `NX` chỉ đặt TTL khi key chưa có expiration; nhưng đây vẫn là một lệnh riêng sau `INCRBYFLOAT`, nên không tự giải quyết hoàn toàn khoảng lỗi nếu ứng dụng chết giữa hai lệnh.

## 7. Atomicity, concurrency và tính idempotent

### 7.1. Vì sao nên dùng lệnh tăng thay vì GET + SET?

Giả sử hai client cùng cập nhật một key:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET counter
    R-->>A: "5"
    B->>R: GET counter
    R-->>B: "5"
    A->>R: SET counter "5.5"
    B->>R: SET counter "5.25"
    Note over R: Cập nhật của A bị ghi đè
~~~

Đây là **lost update**: hai client đều đọc giá trị cũ rồi tính ở ứng dụng. Nếu thay bằng:

~~~redis
INCRBYFLOAT lab:float:shared 0.5
INCRBYFLOAT lab:float:shared 0.25
~~~

Redis xử lý từng lệnh như một thao tác tăng nguyên tử. Hai lệnh có thể thực thi theo thứ tự khác nhau, nhưng không có khoảng đọc–ghi của mỗi lệnh để client khác chen vào.

**Giới hạn:** nguyên tử ở đây là nguyên tử của **một lệnh trên một key**, không đảm bảo transaction liên hệ với cơ sở dữ liệu khác, không thay thế điều kiện nghiệp vụ, và không biến phép cộng số thực thành cộng thập phân chính xác.

### 7.2. Retry sau timeout có thể cộng hai lần

Một request `INCRBYFLOAT key 0.5` được gửi đi, Redis xử lý thành công, nhưng phản hồi mất trên đường mạng. Java client timeout rồi retry. Redis sẽ cộng **thêm 0.5 lần nữa** vì lệnh tăng không idempotent.

~~~text
Ứng dụng -> Redis: INCRBYFLOAT key 0.5
Redis: đã cộng 0.5
Mạng: mất phản hồi
Ứng dụng: retry cùng lệnh
Redis: lại cộng 0.5
~~~

Đối với thống kê chịu được đếm trùng, có thể chấp nhận mô hình at-least-once. Với sự kiện phải áp dụng đúng một lần, cần ID nghiệp vụ cho mỗi sự kiện và cơ chế deduplication có tính nguyên tử (chẳng hạn script kiểm tra ID đã xử lý rồi cập nhật), hoặc một nguồn giao dịch có thẩm quyền.

**Không đánh đồng “atomic increment” với “exactly-once processing”.** Giới hạn số học và tính idempotent là hai vấn đề độc lập, đều cần giải quyết khi thiết kế counter.

### 7.3. Replication và AOF

Để tránh khác biệt phép toán số thực ở các Redis instance, Redis phổ biến truyền/lưu hiệu ứng của `INCRBYFLOAT` dưới dạng thao tác **SET với giá trị đã tính** trong luồng replication và Append Only File. Điều này giúp replica hoặc quá trình replay không cần tự chạy lại phép cộng số thực với kết quả nội bộ có thể khác.

Cơ chế này hỗ trợ tính nhất quán replication, nhưng **không tạo ra độ chính xác thập phân tuyệt đối** cho giá trị đã được tính trên primary và không bảo đảm yêu cầu ghi đã bền vững trước mọi kiểu sự cố. Mức đảm bảo lưu bền phụ thuộc RDB/AOF, cấu hình đồng bộ, replication, failover và thời điểm phản hồi.

## 8. Khi nào INCRBYFLOAT là lựa chọn phù hợp?

| Nghiệp vụ | Dùng INCRBYFLOAT? | Lý do |
|---|---|---|
| Hiệu chỉnh một ngưỡng hoặc điểm có sai số được chấp nhận | Có thể | Cần phép cộng nguyên tử, không yêu cầu số thập phân chính xác tuyệt đối |
| Tổng hợp tạm thời số đo nhiệt độ/cảm biến | Có thể | Cần nêu sai số và cách kiểm chứng, có thể tái tổng hợp từ dữ liệu gốc |
| Bộ đếm lượt xem, số lượng đơn hàng | Thường dùng `INCR` hoặc `INCRBY` | Số lượng nguyên cần chính xác và dễ kiểm soát overflow |
| Số tiền tài khoản, hoàn tiền, phân chia doanh thu | Không nên dùng số thực nhị phân | Yêu cầu số thập phân chính xác, quy tắc làm tròn, kiểm toán |
| Số lượng hàng tồn kho dạng đơn vị nguyên | Dùng `INCRBY` hoặc nguồn giao dịch | Tránh sai số phần thập phân |
| Trọng số/score tạm thời | Có thể | Xác định rõ độ chính xác chấp nhận được và quy tắc so sánh |
| Tỷ lệ phần trăm hiển thị có 2 chữ số | Tùy nghiệp vụ | Cần xem đó là số đo gần đúng hay giá trị cần tính chính xác |

**Nguyên tắc chọn:** khi sai số chấp nhận được và dữ liệu có tính đo lường/xấp xỉ, `INCRBYFLOAT` có thể tiện. Khi mỗi đơn vị nhỏ nhất phải được bảo toàn chính xác, dùng **số nguyên theo đơn vị nhỏ nhất** hoặc một hệ thống xử lý số thập phân/giao dịch đúng yêu cầu.

## 9. Fixed-point: dùng số nguyên cho số thập phân chính xác

### 9.1. Ý tưởng

Thay vì lưu `12.34` đơn vị tiền và cộng `0.01` bằng float, ứng dụng quy đổi sang **đơn vị nhỏ hơn**:

~~~text
12.34 đơn vị = 1,234 đơn vị nhỏ (scale = 100)
Tăng 0.01 đơn vị = tăng 1 đơn vị nhỏ

INCRBY balance:minor 1
~~~

Redis chỉ cộng các số nguyên. Khi đọc để trình bày:

~~~text
1,235 đơn vị nhỏ / 100 = 12.35 đơn vị
~~~

Nếu số nguyên chưa tràn phạm vi và các quy tắc scale nhất quán, phép cộng theo đơn vị nhỏ nhất là **chính xác**. Lựa chọn scale phải xuất phát từ nghiệp vụ: tiền tệ có thể cần 2 hoặc 3 chữ số thập phân tùy loại; điểm thưởng và trọng lượng có thể cần scale khác.

### 9.2. Ví dụ Redis CLI

~~~redis
DEL lab:money:balance-cents
SET lab:money:balance-cents 1234
INCRBY lab:money:balance-cents 1
INCRBY lab:money:balance-cents -50
GET lab:money:balance-cents
~~~

Giá trị cuối là `1185` đơn vị nhỏ, tương ứng `11.85` đơn vị nếu scale bằng 100. Không thêm dấu thập phân vào String Redis; chỉ chuyển đổi ở lớp hiển thị hoặc xử lý nghiệp vụ đã thống nhất.

### 9.3. Java BigDecimal + Redis INCRBY

Ví dụ Java dùng Jedis và `BigDecimal` để chuyển lượng tăng từ số thập phân sang số nguyên:

~~~java
import java.math.BigDecimal;
import redis.clients.jedis.Jedis;

public class FixedPointCounter {
    static long toMinorUnits(String decimalAmount) {
        BigDecimal amount = new BigDecimal(decimalAmount);
        return amount.movePointRight(2).longValueExact();
    }

    public static void main(String[] args) {
        long delta = toMinorUnits("12.34");  // 1_234 đơn vị nhỏ

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            long result = jedis.incrBy("lab:money:balance-cents", delta);
            BigDecimal displayed =
                BigDecimal.valueOf(result, 2); // Scale 2, ví dụ 12.34
            System.out.println(displayed.toPlainString());
        }
    }
}
~~~

Các điểm đáng chú ý:

- Dùng `new BigDecimal("12.34")` từ **chuỗi thập phân**, tránh đi qua Java `double` trước khi tính số tiền chính xác.
- `movePointRight(2)` chuyển về đơn vị nhỏ, `longValueExact()` từ chối giá trị còn phần lẻ hoặc vượt phạm vi `long`.
- `INCRBY` kiểm soát phạm vi số nguyên 64 bit; nếu cộng gây overflow, Redis báo lỗi.
- `BigDecimal.valueOf(result, 2)` đưa số nguyên đã đọc về dạng có scale 2 để trình bày.
- Demo giả định có Redis tại loopback, có quyền ghi. Với giao dịch tiền thật, phải có thêm nguồn sự thật, điều kiện số dư, nhật ký giao dịch, deduplication và kiểm soát đồng thời; một counter Redis đơn lẻ không phải sổ cái tài chính.

### 9.4. Một số lỗi fixed-point thường gặp

1. **Không thống nhất scale:** một dịch vụ lưu tiền theo cent, dịch vụ khác tưởng là đồng; kết quả sai gấp 100 lần.
2. **Làm tròn đầu vào ngầm:** chuyển `"12.345"` về scale 2 mà không có chính sách rounding. Nên quyết định từ chối, hay làm tròn theo quy tắc được phê duyệt.
3. **Overflow số nguyên:** số lượng tích lũy quá lớn, hoặc tích đơn vị × 100/1000 vượt `long`.
4. **Thay scale mà không version key:** dữ liệu cũ và mới bị đọc cùng một đơn vị. Nếu đổi từ cent sang phần nghìn, nên có phiên bản schema/key và kế hoạch migration.
5. **Dùng phép chia số nguyên để hiển thị:** `1235 / 100` ra `12` nếu chia nguyên, làm mất phần thập phân.

Một key rõ nghĩa như `billing:balance:cents:v1` giúp ngăn diễn giải nhầm đơn vị; tuy nhiên key không phải là nơi duy nhất lưu hợp đồng dữ liệu, cần tài liệu/schema phía ứng dụng.

## 10. Nếu cần thập phân chính xác nhưng không thể dùng fixed-point?

Có nghiệp vụ cần nhiều chữ số thập phân hoặc scale thay đổi theo từng bản ghi. Khi đó các lựa chọn gồm:

- **BigDecimal trong Java với String decimal**: lưu văn bản thập phân đã chuẩn hóa, parse bằng `BigDecimal`, tính với `MathContext`/`RoundingMode` rõ ràng. Để cập nhật an toàn khi nhiều writer, sử dụng cơ chế optimistic concurrency như `WATCH`/`MULTI`/`EXEC`, script được thiết kế thích hợp, hoặc thực hiện phép tính ở database có kiểu DECIMAL.
- **Lưu số theo các đơn vị nguyên phù hợp**: chọn scale theo nghiệp vụ, tách phần nguyên và phần tỷ lệ khi cần; cần kiểm tra phạm vi và độ phức tạp.
- **Nguồn dữ liệu giao dịch chuyên biệt**: với ledger, thanh toán hoặc dữ liệu đòi hỏi ACID, cân nhắc hệ quản trị hỗ trợ DECIMAL và giao dịch; Redis đóng vai trò cache hoặc chỉ mục phụ.

Không nên “sửa” `INCRBYFLOAT` bằng cách làm tròn phản hồi sau **mỗi lần cộng** rồi lưu lại qua `SET` nếu điều đó làm mất tính nguyên tử hoặc tạo sai số do chiến lược làm tròn không thống nhất. Làm tròn phải gắn với quy tắc nghiệp vụ: làm tròn theo sự kiện, theo kỳ tổng hợp hay chỉ khi hiển thị, chứ không áp dụng tùy tiện.

## 11. Dùng Java Redis client để tăng số thực

Với Jedis, một thao tác tăng đơn giản có thể viết:

~~~java
import redis.clients.jedis.Jedis;

public class FloatMetricExample {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String key = "lab:metric:temperature-adjustment";

            double result = jedis.incrByFloat(key, 0.25d);
            String stored = jedis.get(key);

            System.out.println("Client value: " + result);
            System.out.println("Redis String: " + stored);
        }
    }
}
~~~

Đoạn ví dụ dùng `0.25` (phân số 1/4) vì nó có biểu diễn nhị phân hữu hạn, giúp minh họa lệnh thuận tiện. Đây vẫn là API trả kiểu Java `double` theo phiên bản thư viện; khi có quy tắc cần kiểm soát chính xác hơn, không nên dựa vào `double`.

Khi dùng Spring Data Redis hoặc Lettuce, phải kiểm tra cách serializer/codec chuyển giá trị Number, String, binary và kết quả lệnh. Hai ứng dụng có thể dùng chung Redis nhưng serializer khác nhau; lỗi sai định dạng có thể khiến `INCRBYFLOAT` từ chối giá trị hiện có.

**Lưu ý mã hóa:** Redis String được lưu dưới dạng byte. Các lệnh tăng số đòi hỏi dữ liệu phải được diễn giải là biểu diễn số hợp lệ, không phải Java object đã tuần tự hóa nhị phân, JSON object hay dữ liệu nén.

## 12. Quan sát và chẩn đoán số thực trong Redis

### 12.1. Đừng kiểm tra chỉ bằng giá trị hiển thị

Khi một bộ đếm có vẻ “lệch vài chữ số”, hãy kiểm tra:

1. Dữ liệu đầu vào gốc là **số thập phân string**, Java `double` hay đơn vị nguyên?
2. Đã có phép chuyển đổi, làm tròn hay định dạng ở Java client, API gateway hoặc giao diện chưa?
3. Mỗi sự kiện có được xử lý một lần không, hay bị retry/cộng trùng sau timeout?
4. Có nhiều producer cộng với **đơn vị khác nhau** vào cùng key không?
5. Tần suất cộng và khoảng giá trị có khiến sai số tích lũy đáng quan tâm không?
6. Key có TTL phù hợp và có bị xóa/recreate hoặc reset ngoài ý muốn không?

Ví dụ quan sát ở môi trường học tập:

~~~redis
TYPE lab:float:score
GET lab:float:score
STRLEN lab:float:score
TTL lab:float:score
~~~

`TYPE` cho biết kiểu Redis, `GET` cho văn bản đang lưu, `STRLEN` cho số byte của văn bản, `TTL` cho vòng đời key. Không lệnh nào trong số này tự chứng minh sai số toán học so với **nguồn dữ liệu gốc**.

### 12.2. Khi có vấn đề hiệu năng

`INCRBYFLOAT` thường là thao tác tương đối nhỏ trên một String, nhưng Redis vẫn phải nhận request, phân tích số, cập nhật key và gửi phản hồi. Với throughput cao hoặc payload/chuỗi số bất thường, nên quan sát tổng tải Redis, latency p95/p99 và số lần lỗi.

Một số lệnh chẩn đoán có thể dùng khi có quyền:

~~~redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
~~~

`INFO commandstats` giúp xem thống kê thời gian thực thi theo nhóm lệnh. `SLOWLOG` phản ánh các lệnh vượt ngưỡng thời gian thực thi trên server, không bao gồm toàn bộ thời gian đợi pool hoặc mạng ở client. Với counter tần suất rất cao, cần cân nhắc thiết kế phân mảnh hoặc gom theo batch nếu nghiệp vụ cho phép; lựa chọn nào cũng cần đánh giá độ chính xác và khả năng đồng bộ.

### 12.3. Cảnh báo sai số hay cảnh báo mất sự kiện?

Hai triệu chứng có thể giống nhau nhưng nguyên nhân khác:

| Triệu chứng | Nghi vấn | Hướng xác minh |
|---|---|---|
| Tổng lệch rất nhỏ ở phần thập phân | Sai số dấu phẩy động, định dạng | So sánh với tính toán decimal chuẩn từ dữ liệu đầu vào |
| Tổng lệch đúng một vài lần tăng | Retry trùng hoặc mất sự kiện | So event ID, log, consumer ack và cơ chế dedup |
| Tổng trở về gần 0 | Key hết TTL, bị xóa hoặc eviction | Kiểm tra TTL, eviction, key namespace |
| Tổng sai đúng hệ số 100/1000 | Nhầm scale, cent/milli-unit | Kiểm tra schema và đơn vị giữa producer/consumer |
| Lệnh báo lỗi | Value không phải số, WRONGTYPE, overflow/NaN/Inf | Đọc thông báo lỗi và kiểm tra kiểu dữ liệu |
| Kết quả khác khi cộng theo thứ tự khác | Tính dấu phẩy động không kết hợp tuyệt đối | Chuẩn hóa quy tắc tính, đối chiếu dữ liệu gốc |

## 13. Bài thực hành có kiểm chứng

Thực hiện trên Redis **dành riêng cho học tập**, dùng prefix `lab:float:` để không ảnh hưởng key ứng dụng. Có thể chạy bằng `redis-cli`; chọn host/port đúng môi trường của bạn.

### Bài 1 — Tạo, tăng, giảm và xem kiểu

~~~redis
DEL lab:float:practice
INCRBYFLOAT lab:float:practice 1.25
INCRBYFLOAT lab:float:practice 0.5
INCRBYFLOAT lab:float:practice -0.75
GET lab:float:practice
TYPE lab:float:practice
~~~

**Câu hỏi:** giá trị cuối là bao nhiêu? Tại sao `TYPE` trả `string` dù đang thực hiện phép cộng số? Nếu đổi `increment` thành `-3`, bạn dự đoán kết quả thế nào?

### Bài 2 — Quan sát độ dài chuỗi và TTL

~~~redis
SET lab:float:practice-ttl 00012.500 EX 120
STRLEN lab:float:practice-ttl
TTL lab:float:practice-ttl
INCRBYFLOAT lab:float:practice-ttl 0.5
GET lab:float:practice-ttl
STRLEN lab:float:practice-ttl
TTL lab:float:practice-ttl
~~~

**Câu hỏi:** tại sao độ dài String thay đổi? TTL có khởi động lại từ 120 giây không? Trình bày khác biệt giữa **chuỗi biểu diễn** và **giá trị số**.

### Bài 3 — Nhận diện dữ liệu lỗi

~~~redis
SET lab:float:practice-error "not-a-number"
INCRBYFLOAT lab:float:practice-error 1.5
GET lab:float:practice-error
~~~

**Câu hỏi:** server xử lý thế nào? Tại sao không nên nuốt lỗi và trả mặc định `0` từ ứng dụng?

### Bài 4 — So sánh decimal và floating point trong Java

Viết đoạn Java cộng `0.1` đúng 1.000 lần bằng hai cách:

~~~java
import java.math.BigDecimal;

double binarySum = 0.0;
BigDecimal decimalSum = BigDecimal.ZERO;
for (int i = 0; i < 1_000; i++) {
    binarySum += 0.1;
    decimalSum = decimalSum.add(new BigDecimal("0.1"));
}
System.out.println("double: " + binarySum);
System.out.println("BigDecimal: " + decimalSum.toPlainString());
~~~

**Câu hỏi:** kết quả nào thể hiện tổng thập phân chính xác `100.0`? Vì sao không thể lấy chuỗi output của Redis làm bằng chứng mọi phép cộng bên trong hoàn toàn chính xác?

### Bài 5 — Thiết kế counter theo đơn vị nhỏ nhất

Một hệ thống tính cước có giá `0.035` đơn vị/lượt. Hãy xác định một scale đủ để lưu chính xác mỗi lượt, chuyển lượng tăng sang `long`, thực hiện `INCRBY` và trình bày kết quả. Nêu cách phát hiện overflow, cách quản lý thay đổi scale và điều kiện nào khiến hệ thống nên dùng database giao dịch thay cho Redis counter.

### Bài 6 — Retry và idempotency

Giả sử consumer nhận sự kiện `sensor-123/event-456` với delta `0.25`; client gọi `INCRBYFLOAT` thành công nhưng timeout trước khi thấy phản hồi. Hãy giải thích hậu quả khi retry và thiết kế cơ chế đánh dấu event đã áp dụng, bảo đảm dấu ghi và phép cộng được phối hợp nguyên tử theo yêu cầu hệ thống.

## 14. Câu hỏi tự kiểm tra

1. Nếu một key không tồn tại, `INCRBYFLOAT key -1.5` tạo giá trị gì?
2. Điểm khác nhau giữa `INCRBYFLOAT` và `HINCRBYFLOAT` về cấu trúc Redis là gì?
3. Vì sao `0.1 + 0.2` có thể không bằng chính xác `0.3` trong dấu phẩy động nhị phân?
4. Atomicity của `INCRBYFLOAT` bảo đảm điều gì và không bảo đảm điều gì?
5. Sau `INCRBYFLOAT`, vì sao `GET` vẫn trả String? Vì sao `STRLEN` không phản ánh độ chính xác toán học?
6. Khi key mới được tạo bằng `INCRBYFLOAT`, Redis có tự đặt TTL không?
7. Phân biệt ảnh hưởng của lỗi sai số thập phân với retry gây cộng trùng.
8. Vì sao nên dùng `BigDecimal("12.34")` và `INCRBY` trên đơn vị nhỏ cho số tiền?
9. Phạm vi số nguyên có dấu 64 bit gây rủi ro gì đối với fixed-point scale lớn?
10. Vì sao kết quả replication/AOF được truyền theo hiệu ứng đã tính không có nghĩa phép toán float là chính xác tuyệt đối?

**Ghi nhớ:** `INCRBYFLOAT` giúp **cộng số thực nguyên tử** trong Redis, nhưng không biến số thực dấu phẩy động thành số thập phân chính xác vô hạn. Phải phân biệt **biểu diễn, độ chính xác, atomicity, idempotency và TTL**; với tiền hoặc đơn vị đòi hỏi chính xác tuyệt đối, ưu tiên số nguyên theo scale đã định hoặc hệ thống số thập phân/giao dịch phù hợp.
