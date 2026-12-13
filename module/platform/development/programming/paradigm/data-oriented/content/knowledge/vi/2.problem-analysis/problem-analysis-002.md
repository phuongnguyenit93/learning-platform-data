# Phân loại dữ liệu theo hình dạng, số lượng và vòng đời

> **Thuộc chương:** Phân tích bài toán  
> **Phạm vi:** Data Oriented Programming (DOP) — phân tích dữ liệu trước khi chọn mô hình, cấu trúc và cách xử lý.

## 1. Mục tiêu học tập

Khi hoàn thành bài này, bạn có thể:

1. Phân loại dữ liệu theo **hình dạng** (*shape*): giá trị đơn, bản ghi, tập hợp đồng nhất, dữ liệu phân cấp, quan hệ, dữ liệu thưa hoặc dày đặc.
2. Ước lượng **số lượng và quy mô** (*cardinality and volume*): dữ liệu có giới hạn hay tăng liên tục, kích thước điển hình và cực đại, phân bố đều hay lệch.
3. Mô tả **vòng đời dữ liệu** (*data lifecycle*): dữ liệu được tạo ở đâu, ai sở hữu, đọc và cập nhật khi nào, có thể thay đổi hay chỉ bổ sung, tồn tại bao lâu và được loại bỏ ra sao.
4. Kết hợp ba góc nhìn để nhận diện mẫu truy cập, ràng buộc và rủi ro trước khi chọn cấu trúc dữ liệu hoặc chiến lược lưu trữ.
5. Giải thích tác động của việc phân loại dữ liệu tới hợp đồng, phép biến đổi, quản lý trạng thái, bố trí bộ nhớ và hiệu năng.

## 2. Vì sao phải phân loại dữ liệu trước khi thiết kế?

Một yêu cầu như “lưu trạng thái cảm biến” hoặc “quản lý các đối tượng trong trò chơi” chưa đủ để chọn cấu trúc dữ liệu. Hai hệ thống cùng lưu số thực có thể có đặc tính rất khác nhau:

- Một thiết bị gửi vài giá trị cấu hình, mỗi giá trị chỉ thay đổi khi người quản trị cập nhật.
- Một cụm thiết bị gửi hàng triệu phép đo mỗi phút, dữ liệu cũ gần như không sửa và cần truy vấn theo khoảng thời gian.

Cả hai đều chứa số thực, nhưng khác nhau về số lượng, tần suất ghi, cách đọc, thời gian lưu và mức độ chấp nhận mất dữ liệu. Dùng cùng một cách lưu và xử lý có thể làm hệ thống tốn bộ nhớ, khó truy vấn hoặc không đáp ứng độ trễ.

Trong Data Oriented Programming, phân loại dữ liệu là bước phân tích để trả lời những câu hỏi cụ thể:

- **Hình dạng:** Một phần tử gồm những trường nào? Có đồng nhất không? Có quan hệ lồng nhau hoặc liên kết chéo không?
- **Số lượng:** Có bao nhiêu phần tử hiện tại, dự kiến bao nhiêu trong tương lai và mức cực đại có thể xảy ra là bao nhiêu?
- **Vòng đời:** Dữ liệu được tạo, đọc, cập nhật, chia sẻ, lưu giữ và hủy bỏ như thế nào?
- **Mẫu truy cập:** Thành phần nào đọc trường nào, theo thứ tự nào, với tần suất ra sao?

Ba trục hình dạng, số lượng và vòng đời độc lập tương đối. Không thể suy ra vòng đời chỉ từ hình dạng: một danh sách có thể là danh sách cấu hình ít thay đổi hoặc luồng sự kiện tăng liên tục. Cũng không thể suy ra số lượng từ tên kiểu: một tập hợp có thể chỉ chứa vài phần tử hoặc hàng tỷ phần tử.

## 3. Trục thứ nhất: hình dạng dữ liệu

**Hình dạng dữ liệu** (*data shape*) mô tả cách dữ liệu được cấu thành về mặt logic: số trường, kiểu trường, tính đồng nhất, mức lồng nhau và quan hệ giữa các phần tử.

### 3.1. Giá trị đơn (*scalar*)

Giá trị đơn là một giá trị không được chia thành các trường con trong mô hình đang xét, ví dụ:

- Số nguyên: số lần thử, mã trạng thái.
- Số thực: nhiệt độ, tọa độ.
- Boolean: thiết bị đang hoạt động hay không.
- Chuỗi: mã định danh, tên.
- Thời điểm: thời gian sự kiện xảy ra.

Một giá trị đơn vẫn có thể cần quy tắc miền. Ví dụ, nhiệt độ là số thực nhưng không được là `NaN` hoặc vô cực; số lần thử là số nguyên không âm. Kiểu dữ liệu cơ bản chưa mô tả đầy đủ ý nghĩa và bất biến.

### 3.2. Bản ghi có cấu trúc (*record*)

Bản ghi gom các trường có ý nghĩa với nhau:

```ts
type SensorReading = {
  sensorId: string;
  measuredAt: string;
  temperatureC: number;
  humidityPercent: number;
};
```

Bản ghi phù hợp khi các trường cùng mô tả một thực thể hoặc một sự kiện. Cần xác định trường nào bắt buộc, trường nào có thể thiếu, đơn vị đo, giá trị mặc định và quan hệ giữa các trường.

Ví dụ, `temperatureC` và `humidityPercent` cùng thuộc một phép đo. Nếu chúng có thể đến từ hai thời điểm khác nhau, mô hình nên thể hiện hai sự kiện riêng hoặc có dấu thời gian riêng; gộp chúng vào một bản ghi duy nhất mà không nói rõ thời điểm sẽ tạo ra dữ liệu có vẻ hợp lệ nhưng sai ngữ nghĩa.

### 3.3. Tập hợp đồng nhất (*homogeneous collection*)

Tập hợp đồng nhất chứa nhiều phần tử có cùng hình dạng và hợp đồng:

```ts
type SensorReading = {
  sensorId: string;
  measuredAt: string;
  temperatureC: number;
};

type ReadingBatch = readonly SensorReading[];
```

Ví dụ: danh sách phép đo, các dòng hàng của đơn hàng, hoặc tập vị trí của các hạt mô phỏng. Mẫu này thuận tiện khi áp dụng cùng một phép biến đổi cho mọi phần tử: lọc, ánh xạ, tổng hợp, sắp xếp hoặc xử lý theo lô.

Tuy vậy, “cùng kiểu” không có nghĩa mọi phần tử đều có cùng giá trị, cùng độ lớn hoặc cùng trạng thái hợp lệ. Cần quy định thứ tự có ý nghĩa hay không, phần tử trùng lặp có được phép không và thao tác nào cần bảo toàn thứ tự.

### 3.4. Tập hợp không đồng nhất và kiểu biến thể (*heterogeneous collection / tagged union*)

Một tập hợp không đồng nhất có thể chứa nhiều dạng phần tử. Ví dụ một luồng hoạt động gồm sự kiện đăng nhập, thanh toán và hủy đơn:

```ts
type Activity =
  | {
      kind: "login";
      userId: string;
      occurredAt: string;
    }
  | {
      kind: "payment";
      orderId: string;
      amountVnd: number;
      occurredAt: string;
    }
  | {
      kind: "cancellation";
      orderId: string;
      reason: string;
      occurredAt: string;
    };
```

Trường phân biệt `kind` cho biết cách diễn giải phần còn lại. Đây là **kiểu hợp có gắn thẻ** (*tagged/discriminated union*). Khi xử lý, cần phân nhánh theo loại sự kiện và xác định hành vi khi gặp loại mới hoặc không được hỗ trợ.

Nếu dữ liệu được lưu dưới dạng mảng các đối tượng biến thể, mỗi lần duyệt có thể cần kiểm tra loại. Nếu một tác vụ chỉ xử lý sự kiện thanh toán, có thể lọc hoặc phân vùng chúng trước khi tính toán. Quyết định đó phụ thuộc tần suất truy vấn, kích thước dữ liệu và chi phí chuyển đổi.

### 3.5. Dữ liệu phân cấp (*hierarchical / nested data*)

Dữ liệu phân cấp thể hiện quan hệ cha–con:

```json
{
  "department": "Engineering",
  "teams": [
    {
      "name": "Platform",
      "members": ["A12", "B34"]
    },
    {
      "name": "Data",
      "members": ["C56"]
    }
  ]
}
```

Cấu trúc lồng nhau thường tự nhiên khi đọc/ghi một đơn vị hoàn chỉnh như tài liệu JSON hoặc cây cấu hình. Nhưng nếu cần truy vấn thành viên thuộc nhiều nhóm, tổng hợp trên tất cả nhóm hoặc cập nhật một thành viên độc lập, cấu trúc lồng nhau sâu có thể dẫn đến việc duyệt nhiều tầng hoặc cập nhật khó kiểm soát.

Hãy xem xét:

- Độ sâu tối đa và khả năng có chu trình.
- Một phần tử con có thể thuộc nhiều cha hay không.
- Thao tác thường thực hiện trên toàn cây hay trên một nút riêng lẻ.
- Có cần cập nhật đồng thời các nhánh hay không.

### 3.6. Dữ liệu quan hệ và đồ thị (*relational / graph data*)

Khi một phần tử liên kết với nhiều phần tử khác, dữ liệu có thể được mô hình hóa bằng bảng liên kết, danh sách kề hoặc cấu trúc đồ thị.

Ví dụ mạng xã hội: người dùng có thể theo dõi nhiều người và được nhiều người theo dõi. Đây là quan hệ nhiều-nhiều. Một cây đơn giản không thể biểu diễn quan hệ này mà không lặp dữ liệu hoặc tạo tham chiếu bổ sung.

Các câu hỏi quan trọng:

- Quan hệ một-một, một-nhiều hay nhiều-nhiều?
- Có cần tìm đường đi hoặc láng giềng nhiều bước không?
- Cạnh có hướng hay vô hướng? Có trọng số hoặc thuộc tính không?
- Liên kết có thể thay đổi thường xuyên không?
- Cần bảo đảm tham chiếu luôn trỏ tới phần tử tồn tại hay chấp nhận tham chiếu trễ?

### 3.7. Dữ liệu dày đặc và thưa (*dense and sparse data*)

- **Dày đặc:** phần lớn vị trí trong miền dữ liệu đều có giá trị. Ví dụ lưới ảnh mà gần như mọi pixel đều được ghi nhận.
- **Thưa:** chỉ một tỷ lệ nhỏ vị trí có giá trị khác mặc định hoặc có liên kết. Ví dụ ma trận tương tác mà mỗi người dùng chỉ tương tác với một phần rất nhỏ trong tổng số người dùng.

Nếu dùng một mảng lớn để lưu dữ liệu thưa, nhiều ô có thể chiếm bộ nhớ dù không chứa thông tin hữu ích. Cấu trúc thưa như danh sách các cặp chỉ số–giá trị, bảng băm hoặc danh sách kề có thể giảm bộ nhớ, nhưng thường làm truy cập tuần tự hoặc truy cập theo chỉ số tốn thêm thao tác.

Không có ngưỡng phần trăm cố định để quyết định dày hay thưa. Cần xét kích thước miền, chi phí lưu mỗi giá trị, chi phí chỉ mục và kiểu truy vấn.

### 3.8. Hình dạng logic không phải bố trí vật lý

Một kiểu `SensorReading[]` mô tả danh sách bản ghi ở mức logic. Nó chưa cho biết các trường nằm liên tục trong RAM, đối tượng được cấp phát riêng hay dữ liệu được lưu theo cột.

Một mô hình logic có thể được biểu diễn vật lý theo nhiều cách:

- Danh sách bản ghi trong bộ nhớ ứng dụng.
- Các bảng quan hệ có khóa và chỉ mục.
- Các cột liên tục trong định dạng phân tích.
- Các mảng typed array cho vòng lặp số.
- Các bản ghi JSON trong kho tài liệu.

Đây là ranh giới quan trọng: phân tích hình dạng giúp hiểu cấu trúc và ý nghĩa; chọn bố trí cần thêm thông tin về mẫu truy cập và đặc tính nền tảng.

## 4. Trục thứ hai: số lượng, cardinality và quy mô

**Cardinality** thường chỉ số lượng giá trị hoặc phần tử phân biệt trong một tập hợp hay miền thuộc tính. Trong phân tích hệ thống, ta cũng cần nói rõ số phần tử của tập dữ liệu, số quan hệ và quy mô byte. Các đại lượng này liên quan nhưng không đồng nghĩa.

Ví dụ:

- Có 10 triệu bản ghi phép đo.
- Chỉ có 500 mã cảm biến phân biệt.
- Mỗi bản ghi có kích thước trung bình 80 byte.
- Mỗi cảm biến phát sinh trung bình 20.000 bản ghi mỗi ngày.

Số bản ghi, số cảm biến và kích thước bản ghi là ba con số khác nhau. Không thể thay thế chúng bằng một nhận xét chung như “dữ liệu lớn”.

### 4.1. Phân biệt số lượng phần tử và cardinality của thuộc tính

Giả sử bảng giao dịch có 5 triệu dòng:

| Thuộc tính | Số giá trị phân biệt (ví dụ) | Ý nghĩa |
| --- | ---: | --- |
| `transactionId` | Gần 5 triệu | Gần như mỗi dòng có mã riêng |
| `countryCode` | 30 | Số quốc gia có giao dịch |
| `status` | 5 | Số trạng thái giao dịch |
| `customerId` | 800 nghìn | Số khách hàng xuất hiện |

Cardinality của thuộc tính ảnh hưởng tới chỉ mục, nhóm, nén và phân vùng. Ví dụ, nhóm theo 5 trạng thái tạo ra ít nhóm; nhóm theo mã giao dịch tạo ra gần như một nhóm cho mỗi dòng và thường không hữu ích cho tổng hợp.

### 4.2. Dữ liệu có giới hạn và dữ liệu tăng không giới hạn

Một tập dữ liệu có thể thuộc các dạng:

- **Có giới hạn nhỏ:** cấu hình, danh sách loại trạng thái, danh mục cố định.
- **Có giới hạn nhưng tăng:** tài khoản, đơn hàng, thiết bị đã đăng ký.
- **Tăng theo thời gian:** log, sự kiện, phép đo cảm biến.
- **Miền lớn nhưng thưa:** đồ thị liên kết, ma trận tương tác, tọa độ trong không gian.
- **Có cửa sổ hoạt động:** dữ liệu cần giữ trong 24 giờ gần nhất hoặc 30 ngày gần nhất.

Với dữ liệu tăng liên tục, phải xác định chính sách phân vùng, lưu trữ lâu dài, xóa/ẩn danh, nén, tổng hợp và xử lý dữ liệu đến trễ. Một mảng trong RAM không thể tăng vô hạn; một bảng cơ sở dữ liệu cũng cần chiến lược lưu giữ và vận hành.

### 4.3. Đừng chỉ ước lượng trung bình

Khi thiết kế, cần quan sát ít nhất:

- **Điển hình:** số phần tử và kích thước trong điều kiện bình thường.
- **Cực đại dự kiến:** tải cao theo mùa, theo chiến dịch hoặc giờ cao điểm.
- **Đỉnh đột biến:** số lượng có thể đến trong thời gian ngắn.
- **Phân bố:** đều, lệch về một vài khóa (*skew*), hoặc có nhiều giá trị hiếm.
- **Tốc độ tăng:** phần tử mới mỗi giây, mỗi ngày hoặc mỗi tháng.
- **Tỷ lệ đọc/ghi:** có bao nhiêu lần đọc trên mỗi lần cập nhật.

Ví dụ một hệ thống có 1 triệu người dùng nhưng 40% yêu cầu có thể đến từ 1% người dùng hoạt động nhất. Trung bình toàn hệ thống sẽ che khuất điểm nóng theo khóa. Nếu mọi yêu cầu của một khách hàng đều bị xử lý tuần tự ở cùng một phân vùng, khóa nóng có thể gây nghẽn dù tổng tải vẫn nằm trong mức dự kiến.

### 4.4. Ước lượng bộ nhớ sơ bộ

Một phép ước lượng ban đầu:

\[
\text{Dung lượng thô} \approx
\text{số phần tử} \times \text{kích thước trung bình mỗi phần tử}
\]

Nếu có 2 triệu bản ghi, mỗi bản ghi có dữ liệu số và mã định danh với kích thước thô trung bình 64 byte:

\[
2.000.000 \times 64 = 128.000.000 \text{ byte}
\]

Tức khoảng 128 MB theo hệ thập phân, chưa tính phần đệm, con trỏ, metadata, chỉ mục, bản sao, bộ đệm và chi phí quản lý của runtime. Con số thực tế có thể cao hơn đáng kể, đặc biệt với đối tượng có nhiều cấp phát nhỏ.

Đối với luồng dữ liệu, ước lượng lưu lượng thô:

\[
\text{Byte/giây} \approx
\text{sự kiện/giây} \times \text{byte/sự kiện}
\]

Ví dụ 10.000 sự kiện/giây, trung bình 200 byte/sự kiện tương đương khoảng 2 MB/giây dữ liệu thô. Khi nhân với thời gian lưu, số bản sao và overhead, dung lượng cần thiết tăng nhanh. Đây là phép tính sơ bộ để đặt câu hỏi và lập ngân sách, không thay thế đo đạc.

### 4.5. Số lượng quyết định giới hạn và chiến lược

Số lượng nhỏ, có giới hạn có thể dùng danh sách đơn giản, tải toàn bộ vào bộ nhớ và kiểm tra trực tiếp. Dữ liệu lớn hoặc tăng liên tục có thể cần:

- Phân trang thay vì tải toàn bộ.
- Xử lý theo luồng hoặc theo lô.
- Chỉ mục hoặc phân vùng theo khóa/thời gian.
- Cấu trúc thưa cho miền giá trị lớn nhưng ít phần tử thực.
- Giới hạn kích thước đầu vào và chống trường hợp dữ liệu tăng bất thường.
- Chính sách backpressure khi tốc độ sản xuất vượt tốc độ tiêu thụ.

Số lượng không tự quyết định một cấu trúc duy nhất. Một triệu phần tử được đọc tuần tự khác với một triệu phần tử được tra cứu ngẫu nhiên; cùng số lượng nhưng mẫu truy cập khác có thể cần cách tổ chức khác.

## 5. Trục thứ ba: vòng đời dữ liệu

**Vòng đời dữ liệu** (*data lifecycle*) mô tả hành trình của dữ liệu từ lúc được tạo ra đến khi được lưu giữ, biến đổi, chia sẻ, lưu trữ dài hạn và cuối cùng được xóa hoặc thay thế.

Một mô tả vòng đời có ích cần trả lời: ai tạo dữ liệu, ai sở hữu, ai được đọc/ghi, dữ liệu thay đổi thế nào, bản cũ có cần giữ không và điều kiện kết thúc vòng đời là gì.

### 5.1. Dữ liệu bất biến, có thể thay đổi và chỉ bổ sung

| Kiểu vòng đời | Đặc điểm | Ví dụ | Cách xử lý thường gặp |
| --- | --- | --- | --- |
| **Bất biến sau khi tạo** (*immutable*) | Giá trị đã phát hành không bị sửa | Bản ghi hóa đơn đã chốt, phiên bản cấu hình | Tạo phiên bản mới khi có thay đổi; giữ liên kết tới bản cũ nếu cần |
| **Có thể thay đổi** (*mutable*) | Một hoặc nhiều trường được cập nhật theo thời gian | Trạng thái giỏ hàng, vị trí hiện tại | Xác định chủ sở hữu, quy tắc cập nhật và đồng bộ |
| **Chỉ bổ sung** (*append-only*) | Ghi thêm bản ghi; bản cũ không bị sửa trong luồng thông thường | Nhật ký kiểm toán, sự kiện thanh toán | Ghi sự kiện mới; sửa sai bằng sự kiện bù hoặc quy trình điều chỉnh |
| **Tạm thời** (*ephemeral*) | Chỉ tồn tại trong một tác vụ hoặc cửa sổ ngắn | Bộ đệm yêu cầu, kết quả trung gian | Giới hạn dung lượng, hết hạn hoặc giải phóng sau khi dùng |
| **Dẫn xuất** (*derived*) | Tính từ nguồn khác, có thể tái tạo theo quy tắc | Tổng doanh thu ngày, cache kết quả | Xác định nguồn gốc, thời điểm tính và cách làm mới |

Các nhóm này không tuyệt đối loại trừ nhau. Một sự kiện có thể bất biến và chỉ bổ sung; một bản tổng hợp có thể là dữ liệu dẫn xuất nhưng được lưu giữ lâu dài để phục vụ truy vấn.

### 5.2. Nguồn sự thật và dữ liệu dẫn xuất

**Nguồn sự thật** (*source of truth*) là nơi hoặc bản ghi có thẩm quyền để xác định trạng thái chính thức. Dữ liệu dẫn xuất được tính từ nguồn đó để tăng tốc truy vấn hoặc phục vụ một mục đích khác.

Ví dụ, tổng số đơn đã thanh toán trong ngày có thể được tính từ các sự kiện thanh toán. Nếu lưu tổng này như một bộ đếm, cần biết:

- Sự kiện nào được tính và sự kiện trùng lặp được xử lý ra sao?
- Khi sự kiện đến trễ hoặc bị hủy, bộ đếm được điều chỉnh thế nào?
- Có thể xây dựng lại bộ đếm từ dữ liệu gốc không?
- Kết quả là nhất quán tức thời hay có độ trễ cập nhật?

Nếu không xác định nguồn sự thật, nhiều bản sao trạng thái có thể mâu thuẫn và không rõ nơi nào cần sửa.

### 5.3. Chủ sở hữu và quyền thay đổi (*ownership*)

Một phần quan trọng của vòng đời là xác định thành phần nào được phép thay đổi dữ liệu.

- Một module có thể sở hữu trạng thái và cung cấp hàm cập nhật công khai.
- Các module khác chỉ nhận bản chụp bất biến hoặc kết quả truy vấn.
- Một hàng đợi có thể chuyển quyền sở hữu thông điệp cho consumer khi nhận.
- Một bộ đệm có thể thuộc riêng một worker trong suốt thời gian xử lý.

Quyền sở hữu rõ giúp tránh hai thành phần cùng sửa một cấu trúc mà không có quy tắc đồng bộ. Nó cũng làm rõ thời điểm dữ liệu có thể được giải phóng, tái sử dụng hoặc ghi đè.

Trong ngôn ngữ có hỗ trợ ownership ở mức kiểu, trình biên dịch có thể kiểm tra một số quy tắc. Trong môi trường khác, cần quy ước API, bản sao, tham chiếu chỉ đọc, khóa hoặc cơ chế đồng bộ tương ứng.

### 5.4. Tần suất đọc, ghi và thời gian tồn tại

Vòng đời không chỉ là “có sửa hay không”. Hãy mô tả:

- Dữ liệu được tạo một lần hay liên tục?
- Đọc nhiều, ghi ít hay ghi liên tục?
- Cập nhật tại chỗ hay tạo phiên bản mới?
- Có cần đọc trạng thái mới nhất hay chấp nhận dữ liệu hơi cũ?
- Có cần lưu lịch sử mọi lần thay đổi?
- Dữ liệu sống trong mili giây, vài giờ, vài năm hay theo yêu cầu pháp lý/nghiệp vụ?

Ví dụ cache có thể được đọc hàng triệu lần nhưng chỉ tồn tại vài phút; dữ liệu kiểm toán có thể ít được đọc nhưng phải lưu lâu. Tần suất đọc cao không có nghĩa dữ liệu cần cập nhật thường xuyên.

### 5.5. Vòng đời sự kiện và trạng thái hiện tại

Một **sự kiện** ghi lại điều đã xảy ra tại một thời điểm: `PaymentAuthorized`, `OrderShipped`, `SensorMeasured`. Một **trạng thái** mô tả tình hình hiện tại: đơn hàng đang giao, cảm biến có nhiệt độ hiện tại là bao nhiêu.

Hai cách nhìn có mục đích khác nhau:

- Nhật ký sự kiện có thể giữ lịch sử và hỗ trợ kiểm toán, tái dựng hoặc phân tích.
- Bản trạng thái hiện tại giúp truy vấn nhanh tình hình mới nhất.
- Một hệ thống có thể duy trì trạng thái hiện tại bằng cách áp dụng các sự kiện theo thứ tự phù hợp.

Nếu lưu cả hai, phải quy định cách khôi phục khi bản trạng thái bị lỗi, xử lý sự kiện trùng lặp, thứ tự đến khác thứ tự phát sinh và sự kiện đến muộn. Không phải mọi ứng dụng đều cần Event Sourcing; chỉ nên dùng khi lợi ích của lịch sử và khả năng tái dựng bù được chi phí vận hành.

### 5.6. Kết thúc vòng đời: lưu trữ, lưu giữ và xóa

Với mỗi loại dữ liệu, xác định:

- Thời hạn lưu giữ và điều kiện hết hạn.
- Có được lưu trữ lạnh, tổng hợp hoặc ẩn danh sau một thời điểm không?
- Khi xóa một thực thể, dữ liệu liên quan, bản sao, cache và chỉ mục được xử lý ra sao?
- Có cần giữ bằng chứng kiểm toán hoặc lịch sử theo yêu cầu nghiệp vụ không?
- Dữ liệu đã xóa có thể được phục hồi từ bản sao lưu trong bao lâu?

Xóa một bản ghi khỏi bảng chính không nhất thiết loại bỏ dữ liệu khỏi log, bản sao, cache hoặc hệ thống phân tích. Vòng đời phải bao phủ toàn bộ nơi dữ liệu đi qua.

## 6. Ghép ba trục để mô tả một loại dữ liệu

Không nên ghi chú dữ liệu chỉ bằng tên kiểu như “mảng số” hoặc “đối tượng đơn hàng”. Một mô tả tốt kết hợp hình dạng, số lượng, vòng đời và mẫu truy cập.

| Loại dữ liệu | Hình dạng | Số lượng | Vòng đời | Mẫu truy cập đáng chú ý |
| --- | --- | --- | --- | --- |
| Cấu hình dịch vụ | Bản ghi nhỏ, có phiên bản | Ít, có giới hạn | Đọc nhiều, thay đổi khi triển khai/quản trị | Đọc toàn bộ hoặc đọc theo khóa |
| Dòng hàng đơn hàng | Bản ghi đồng nhất trong một đơn | Ít đến vừa cho mỗi đơn | Tạo khi đặt hàng; thường ổn định sau khi chốt | Đọc/ghi theo đơn; tính tổng theo dòng |
| Phép đo cảm biến | Sự kiện bản ghi đồng nhất | Tăng liên tục, phân vùng theo thời gian/thiết bị | Chỉ bổ sung; lưu theo thời hạn | Ghi liên tục; truy vấn theo thiết bị và khoảng thời gian |
| Trạng thái vị trí trong mô phỏng | Nhiều thành phần số | Có thể rất lớn nhưng thường có giới hạn theo phiên | Cập nhật liên tục, sống trong phiên mô phỏng | Quét hàng loạt các trường ở mỗi khung hình |
| Quan hệ theo dõi | Đồ thị hoặc danh sách kề | Miền người dùng lớn, mỗi nút có số cạnh khác nhau | Thêm/xóa cạnh thường xuyên | Tra cứu láng giềng, duyệt nhiều bước |
| Nhật ký kiểm toán | Sự kiện có nhiều loại | Tăng liên tục | Chỉ bổ sung, lưu lâu | Ghi tuần tự; truy vấn theo thời gian/đối tượng |

Bảng cho thấy cùng một hệ thống thường có nhiều nhóm dữ liệu. Không cần ép toàn bộ dữ liệu vào một mô hình lưu trữ hoặc một quy tắc cập nhật.

## 7. Ví dụ phân tích: hệ thống giám sát cảm biến

Một hệ thống nhận phép đo nhiệt độ và độ ẩm từ nhiều cảm biến. Thay vì bắt đầu bằng câu hỏi “dùng SQL hay NoSQL?”, ta phân tích dữ liệu trước.

### 7.1. Xác định hình dạng

Mỗi phép đo là một sự kiện đồng nhất:

```ts
type Measurement = Readonly<{
  deviceId: string;
  measuredAt: number;
  temperatureC: number;
  humidityPercent: number;
}>;
```

Các quy tắc cần công bố:

- `deviceId` không rỗng và phải tham chiếu thiết bị đã đăng ký hoặc thiết bị được phép gửi dữ liệu.
- `measuredAt` là thời điểm theo một quy ước thống nhất, ví dụ Unix epoch milliseconds.
- Nhiệt độ và độ ẩm phải là số hữu hạn.
- Độ ẩm nằm trong miền 0–100%.
- Cần quyết định có chấp nhận bản ghi trùng hoặc đến trễ không.

Mảng `Measurement[]` là hình dạng logic cho một lô. Khi truyền qua mạng, có thể là JSON; khi lưu phân tích, có thể chuyển thành các cột.

### 7.2. Ước lượng số lượng

Giả sử có 4.000 cảm biến, mỗi cảm biến gửi một phép đo mỗi 10 giây:

\[
4.000 \div 10 = 400 \text{ sự kiện/giây}
\]

Trong một ngày:

\[
400 \times 86.400 = 34.560.000 \text{ sự kiện/ngày}
\]

Nếu kích thước thô trung bình là 100 byte, lượng dữ liệu thô mỗi ngày xấp xỉ 3,456 GB theo hệ thập phân. Chưa tính chỉ mục, bản sao, metadata, nén và overhead. Nếu tần suất gửi tăng gấp đôi, số sự kiện và dung lượng thô cũng tăng gấp đôi.

Cần tính thêm trường hợp đột biến: thiết bị mất mạng rồi gửi bù hàng nghìn bản ghi cùng lúc. Tốc độ trung bình 400 sự kiện/giây không mô tả được đỉnh tải khi kết nối phục hồi.

### 7.3. Mô tả vòng đời

- **Nguồn tạo:** thiết bị cảm biến.
- **Điểm tiếp nhận:** gateway hoặc API xác thực thiết bị và kiểm tra dữ liệu.
- **Tính chất:** phép đo là sự kiện; trong luồng thông thường chỉ bổ sung.
- **Truy vấn:** lấy dữ liệu theo thiết bị và khoảng thời gian; tính trung bình theo phút/giờ.
- **Lưu giữ:** dữ liệu thô giữ trong thời hạn đã định; dữ liệu tổng hợp có thể lưu lâu hơn.
- **Dữ liệu dẫn xuất:** nhiệt độ trung bình, giá trị cực đại, cảnh báo vượt ngưỡng.
- **Dữ liệu đến trễ:** xác định cửa sổ cho phép cập nhật kết quả tổng hợp.

### 7.4. Chọn cách xử lý theo tác vụ

Một pipeline có thể là:

```mermaid
flowchart TD
    A["Thiết bị gửi phép đo"] --> B["Xác thực và kiểm tra hợp đồng"]
    B --> C["Chuẩn hóa thời điểm và đơn vị"]
    C --> D["Ghi sự kiện theo lô"]
    D --> E["Tổng hợp theo thiết bị / khoảng thời gian"]
    E --> F["Lưu kết quả dẫn xuất"]
    D --> G["Kho dữ liệu thô theo thời gian"]
```

Một số quyết định thiết kế có thể suy ra:

- Dữ liệu đến theo lô nên API cần giới hạn kích thước lô và có backpressure.
- Truy vấn theo thời gian gợi ý phân vùng hoặc chỉ mục theo thời điểm và thiết bị.
- Sự kiện chỉ bổ sung giúp lưu lịch sử rõ ràng; dữ liệu tổng hợp có thể tính lại nếu còn nguồn gốc.
- Nếu cần cập nhật bản ghi tổng hợp khi sự kiện đến muộn, quy tắc xử lý phải xác định cửa sổ và cách tính lại.
- Không cần đưa toàn bộ lịch sử nhiều tháng vào RAM chỉ để hiển thị vài giờ gần nhất.

## 8. Từ phân loại dữ liệu đến cấu trúc và chiến lược xử lý

Phân loại không tự động chọn cấu trúc, nhưng giúp thu hẹp lựa chọn.

| Đặc tính quan sát được | Cấu trúc/chiến lược đáng cân nhắc | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| Ít phần tử, duyệt tuần tự | Mảng hoặc danh sách đơn giản | Có cần tra cứu theo khóa không? |
| Tra cứu thường xuyên theo khóa duy nhất | Map/hash table hoặc chỉ mục | Khóa có ổn định, phân bố đều và duy nhất không? |
| Thành viên chỉ có/không có trong tập | Set hoặc bitmap | Miền khóa có đủ nhỏ để bitmap hiệu quả không? |
| Dữ liệu số dày đặc, xử lý tuần tự | Mảng liên tục, typed array, SoA | Những trường nào được đọc cùng nhau? |
| Dữ liệu thưa trên miền rất lớn | Cặp chỉ số–giá trị, sparse set, danh sách kề | Chi phí chỉ mục có thấp hơn phần bộ nhớ tiết kiệm không? |
| Ghi theo thời gian, đọc theo cửa sổ | Phân vùng thời gian, append log, xử lý luồng | Cần xử lý sự kiện đến trễ và hết hạn ra sao? |
| Cần giữ lịch sử thay đổi | Nhật ký sự kiện hoặc phiên bản | Có cần tái dựng trạng thái và kiểm toán không? |
| Tác vụ lặp trên nhiều thực thể có cùng thành phần | Xử lý theo lô; có thể cân nhắc ECS | Truy vấn thành phần và cập nhật động tốn bao nhiêu? |

### 8.1. Cấu trúc dữ liệu gắn với thao tác

Đừng chọn cấu trúc chỉ vì tên miền có vẻ phù hợp. Hãy mô tả thao tác chính:

- **Duyệt toàn bộ:** cần thứ tự tuần tự và dữ liệu liên tục.
- **Tra cứu theo khóa:** cần chỉ mục, bảng băm hoặc cấu trúc tìm kiếm.
- **Thêm/xóa thường xuyên:** cần xem chi phí cập nhật và tính ổn định của tham chiếu.
- **Lấy phần tử đầu/cuối:** hàng đợi hoặc deque có thể thích hợp.
- **Truy vấn quan hệ nhiều bước:** cấu trúc đồ thị và chỉ mục cạnh có thể cần thiết.
- **Tổng hợp theo cột:** bố trí theo cột có thể giảm dữ liệu phải đọc.
- **Duyệt cửa sổ gần nhất:** vòng đệm (*ring buffer*) có thể giới hạn bộ nhớ nếu lịch sử cũ không còn cần thiết.

Một cấu trúc nhanh cho một thao tác có thể chậm cho thao tác khác. Cần xác định tập thao tác đại diện và trọng số tương đối của chúng.

### 8.2. Liên hệ với AoS, SoA, ECS, batch và SIMD

Khi dữ liệu có nhiều phần tử đồng nhất và được xử lý theo vòng lặp:

- **AoS** (Array of Structures) có thể hợp với thao tác thường dùng nhiều trường của cùng một phần tử.
- **SoA** (Structure of Arrays) có thể hợp với tác vụ quét một vài trường trên nhiều phần tử.
- **ECS** hữu ích khi hệ thống có nhiều thực thể với tập component thay đổi và các system xử lý theo nhóm component.
- **Batch processing** có thể giảm overhead điều phối và giúp truy cập tuần tự.
- **SIMD** có thể xử lý nhiều phần tử trong một chỉ thị nếu dữ liệu, thuật toán, trình biên dịch và phần cứng cho phép.

Ba trục phân loại giúp đặt giả thuyết: dữ liệu đồng nhất, số lượng lớn, được quét lặp lại và có vòng đời theo phiên có thể là ứng viên cho mảng liên tục hoặc SoA. Nhưng cần đo hiệu năng thực tế và tính cả chi phí chuyển đổi, cập nhật, đồng bộ và bảo trì.

## 9. Mẫu mô tả dữ liệu cho một bài toán

Khi nhận một yêu cầu mới, hãy lập một bản mô tả ngắn cho từng nhóm dữ liệu. Có thể dùng các trường sau trong tài liệu thiết kế:

| Trường mô tả | Câu hỏi cần trả lời |
| --- | --- |
| Tên và ý nghĩa | Dữ liệu biểu diễn khái niệm hoặc sự kiện nào? |
| Hình dạng | Scalar, record, collection, nested, graph, sparse hay dense? |
| Hợp đồng | Trường bắt buộc, kiểu, đơn vị, miền giá trị và bất biến là gì? |
| Cardinality | Có bao nhiêu phần tử? Có bao nhiêu khóa phân biệt? |
| Quy mô | Kích thước điển hình, cực đại, tốc độ tăng và đỉnh tải? |
| Nguồn tạo | Người dùng, dịch vụ, thiết bị hay phép tính nội bộ? |
| Chủ sở hữu | Thành phần nào có quyền cập nhật và giải phóng? |
| Vòng đời | Bất biến, mutable, append-only, tạm thời hay dẫn xuất? |
| Truy cập | Ai đọc/ghi, trường nào, thứ tự nào, tần suất bao nhiêu? |
| Lưu giữ | Giữ bao lâu, xóa/ẩn danh/di trú theo điều kiện nào? |
| Tính đúng đắn | Xử lý trùng lặp, đến trễ, thiếu trường, sai thứ tự và lỗi ra sao? |
| Hiệu năng | Giới hạn độ trễ, throughput, bộ nhớ và chi phí cấp phát? |

Ví dụ mô tả ngắn:

```text
Tên: Measurement
Ý nghĩa: Một phép đo do cảm biến phát ra tại một thời điểm
Hình dạng: Record đồng nhất
Cardinality: Khoảng 34,56 triệu bản ghi/ngày
Quy mô: Tăng theo thời gian; có đợt gửi bù khi thiết bị kết nối lại
Vòng đời: Append-only ở kho dữ liệu thô; tổng hợp là dữ liệu dẫn xuất
Truy cập: Ghi theo lô; đọc theo deviceId và khoảng thời gian
Bất biến: Đơn vị thống nhất, timestamp hợp lệ, độ ẩm từ 0 đến 100
Lưu giữ: Dữ liệu thô theo thời hạn; tổng hợp giữ lâu hơn
Rủi ro: Trùng lặp, đến trễ, tải đột biến và sai đồng hồ thiết bị
```

Bản mô tả này giúp nhiều nhóm thống nhất giả định trước khi chọn công nghệ. Khi giả định thay đổi, ta có thể cập nhật có chủ đích và đánh giá ảnh hưởng tới hợp đồng, lưu trữ, phép biến đổi và vận hành.

## 10. Những sai lầm thường gặp

| Sai lầm | Vì sao gây vấn đề | Cách khắc phục |
| --- | --- | --- |
| Chỉ mô tả dữ liệu bằng kiểu ngôn ngữ | Kiểu không nói rõ đơn vị, giới hạn, số lượng hoặc vòng đời | Ghi hợp đồng và bất biến cùng đặc tính vận hành |
| Gọi mọi tập hợp là “danh sách” | Bỏ qua tính duy nhất, thứ tự, quan hệ và phân bố | Xác định thao tác cần hỗ trợ: list, set, map, graph hay sequence |
| Ước lượng chỉ bằng số phần tử trung bình | Bỏ qua đỉnh tải, khóa nóng và dữ liệu đến theo cụm | Đo phân vị, tải cực đại và phân bố theo khóa/thời gian |
| Giữ mọi dữ liệu mãi mãi | Dung lượng, chi phí và rủi ro dữ liệu tăng không kiểm soát | Quy định thời hạn, phân tầng lưu trữ và quy trình xóa |
| Sửa trực tiếp mọi bản sao trạng thái | Dễ tạo ra các trạng thái mâu thuẫn | Xác định nguồn sự thật và quyền sở hữu cập nhật |
| Dùng cấu trúc thưa cho mọi tập hợp | Chỉ mục và tra cứu có thể tốn hơn phần bộ nhớ tiết kiệm | So sánh mật độ, kích thước miền và mẫu truy cập |
| Chuyển sang SoA/ECS trước khi hiểu workload | Tăng độ phức tạp và chi phí chuyển đổi mà chưa chắc nhanh hơn | Đo tác vụ thực tế, tối ưu điểm nghẽn có bằng chứng |
| Đồng nhất sự kiện với trạng thái hiện tại | Mất lịch sử hoặc không biết cách tái dựng trạng thái | Xác định rõ nhu cầu lịch sử, trạng thái và quy tắc đồng bộ |

## 11. Bài tập tự kiểm tra

### Bài 1 — Phân loại ba trục

Một ứng dụng theo dõi vận chuyển lưu vị trí xe, trạng thái chuyến đi và các sự kiện giao nhận. Hãy mô tả hình dạng, số lượng và vòng đời cho từng nhóm dữ liệu. Nhóm nào tăng liên tục? Nhóm nào cần trạng thái mới nhất?

### Bài 2 — Nhận diện cardinality

Một bảng có 20 triệu bản ghi, gồm `eventId`, `deviceId`, `eventType` và `region`. Số giá trị phân biệt tương ứng là 20 triệu, 2.000, 8 và 12. Thuộc tính nào có cardinality cao nhất/thấp nhất? Điều đó gợi ý gì khi nhóm dữ liệu hoặc tạo chỉ mục?

### Bài 3 — Lựa chọn cho dữ liệu thưa

Một bản đồ lưới có kích thước 100.000 × 100.000 ô, nhưng chỉ 0,01% ô có vật thể. Nêu hai cách biểu diễn có thể cân nhắc. Cần biết thêm điều gì về thao tác truy cập trước khi chọn?

### Bài 4 — Phân tích vòng đời

Một đơn hàng có trạng thái hiện tại và lịch sử các lần chuyển trạng thái. Hãy xác định nguồn sự thật, loại dữ liệu nào có thể append-only, dữ liệu nào là dẫn xuất và cách xử lý khi một sự kiện chuyển trạng thái đến trễ hoặc trùng lặp.

### Bài 5 — Ước lượng quy mô

Một dịch vụ nhận 2.500 sự kiện/giây, mỗi sự kiện trung bình 240 byte. Ước lượng dung lượng dữ liệu thô trong một giờ và một ngày theo hệ thập phân. Liệt kê ít nhất ba khoản overhead cần cộng thêm khi lập kế hoạch lưu trữ.

<details>
<summary>Gợi ý đáp án</summary>

- **Bài 1:** Vị trí xe có thể là bản ghi trạng thái mutable, số lượng theo xe đang hoạt động và cập nhật liên tục; trạng thái chuyến đi là bản ghi có các trạng thái hợp lệ, thay đổi theo sự kiện; sự kiện giao nhận là bản ghi append-only tăng theo thời gian. Vị trí cần trạng thái mới nhất; lịch sử sự kiện cần giữ theo chính sách.
- **Bài 2:** `eventId` có cardinality cao nhất (20 triệu); `eventType` thấp nhất (8). Nhóm theo loại sự kiện tạo ít nhóm; chỉ mục cần xét độ chọn lọc, tần suất truy vấn và chi phí cập nhật, không chỉ cardinality.
- **Bài 3:** Có thể dùng ma trận dày đặc hoặc lưu danh sách các cặp tọa độ–vật thể/bảng băm. Cần biết có thường xuyên truy cập một ô tùy ý không, có duyệt toàn bộ ô không, mật độ thay đổi thế nào và có cần truy vấn vùng không.
- **Bài 4:** Lịch sử chuyển trạng thái có thể là nhật ký append-only; trạng thái hiện tại có thể là bản chiếu dẫn xuất hoặc bản ghi được cập nhật theo quy tắc. Dùng mã sự kiện duy nhất để nhận diện trùng lặp; xác định thứ tự theo phiên bản hoặc thời điểm nghiệp vụ và chính sách tái tính khi đến trễ.
- **Bài 5:** Mỗi giây: 600.000 byte. Một giờ: 2,16 GB. Một ngày: 51,84 GB dữ liệu thô. Cộng overhead chỉ mục, metadata, bản sao, log, bộ đệm, nén/giải nén và dữ liệu dẫn xuất.

</details>

## 12. Thuật ngữ cần nhớ

- **Data shape — Hình dạng dữ liệu:** cấu trúc logic, trường và quan hệ giữa các phần tử.
- **Cardinality — Lực lượng/số lượng giá trị phân biệt:** số phần tử hoặc giá trị phân biệt trong tập đang xét; cần nêu rõ tập nào được đo.
- **Data volume — Quy mô dữ liệu:** lượng dữ liệu tính theo số phần tử, byte, tốc độ phát sinh hoặc thời gian lưu.
- **Dense data — Dữ liệu dày đặc:** phần lớn vị trí trong miền có giá trị.
- **Sparse data — Dữ liệu thưa:** chỉ một phần nhỏ vị trí có giá trị hoặc liên kết.
- **Lifecycle — Vòng đời dữ liệu:** hành trình tạo, sử dụng, cập nhật, lưu giữ và kết thúc dữ liệu.
- **Immutable — Bất biến:** giá trị đã tạo không bị sửa; thay đổi được biểu diễn bằng giá trị/phiên bản mới.
- **Mutable — Có thể thay đổi:** dữ liệu được cập nhật trong vòng đời.
- **Append-only — Chỉ bổ sung:** ghi thêm mục mới mà không sửa mục cũ trong luồng thông thường.
- **Source of truth — Nguồn sự thật:** nguồn dữ liệu có thẩm quyền xác định giá trị/trạng thái chính thức.
- **Derived data — Dữ liệu dẫn xuất:** dữ liệu được tính từ một hoặc nhiều nguồn khác.
- **Ownership — Quyền sở hữu:** trách nhiệm và quyền kiểm soát việc đọc, cập nhật, chia sẻ hoặc giải phóng dữ liệu.
- **Access pattern — Mẫu truy cập:** cách dữ liệu được đọc/ghi theo khóa, thứ tự, phạm vi và tần suất.
- **Skew — Phân bố lệch:** tải hoặc số lượng tập trung vào một số khóa/nhóm thay vì phân bố đều.

Khi phân tích một bài toán theo hướng dữ liệu, hãy mô tả **dữ liệu có hình dạng gì, có bao nhiêu và sống như thế nào** trước khi quyết định cách lưu hoặc xử lý. Kết hợp ba trục ấy với mẫu truy cập giúp chọn hợp đồng, cấu trúc và phép biến đổi phù hợp, đồng thời chỉ ra nơi cần đo hiệu năng và quản lý trạng thái chặt chẽ.
