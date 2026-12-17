# Bộ lịch hẹn dùng chung phòng, nhân sự và thiết bị

> **Trọng tâm bài học:** Đối chiếu việc một lịch hẹn cần đồng thời các nhãn phòng, nhân sự và thiết bị; phân biệt bản lặp nguyên yêu cầu với yêu cầu khác có nhãn dùng chung. **Nguyên tắc cốt lõi:** Đếm theo đối tượng và bằng chứng trong bộ phiếu: bản lặp nhận lại cùng `LH7`, còn `YC2` không được xác nhận vì trùng `M1` tại `T09`, dù phòng khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao yêu cầu cần đồng thời ba nhãn vẫn chưa đủ điều kiện xác nhận chỉ nhờ có nhãn phòng khác.
2. Phân biệt hai lần xuất hiện của cùng `YC1` với hai yêu cầu `YC1` và `YC2`.
3. Lập bảng kết quả có một xác nhận gốc cho `LH7`, không thêm xác nhận khi lặp nguyên `YC1`.
4. Giữ đúng một `LK7` đã xác nhận trong tập kết quả của fixture, không đồng nhất lượt khám với số thông điệp đã ghi nhận.
5. Tách dữ kiện đã biết khỏi dữ kiện chưa được cung cấp khi giải thích kết quả của `YC2`, không tự điền các nhãn còn thiếu.

> **Phạm vi bài học:** Đây là bộ phiếu giấy giả lập trong lớp học về nghiệp vụ y tế. `P1`, `NS1`, `M1` chỉ là ba nhãn tài nguyên mờ, không đại diện cho phòng, nhân sự hay thiết bị có thật. `T09` là một dấu đánh số của ô đồ chơi, không phải 09:00, ngày hẹn hoặc khoảng thời gian thực. Bài học chỉ xét việc một yêu cầu được chấp nhận vào fixture hay không. Không dùng bộ dữ liệu này để bố trí nhân sự, thiết bị, hướng dẫn thao tác thực tế, quyết định chăm sóc hoặc đánh giá khoản thu chi.

## 1. Mục đích của bộ dữ liệu

Trong phân tích nghiệp vụ cơ sở y tế, một lịch hẹn có thể liên quan nhiều nhóm tài nguyên. Nếu bộ dữ liệu chỉ ghi tên phòng, người đọc có thể bỏ sót việc hai yêu cầu cùng tham chiếu một tài nguyên dùng chung. Bài này thu nhỏ vấn đề thành một ô trên giấy để kiểm chứng quan hệ đó, không mô phỏng lịch làm việc thực tế.

Bộ dữ liệu thuộc chương **Dữ liệu thực hành** của mô-đun phân tích nghiệp vụ y tế. Trọng tâm là phân biệt yêu cầu, lịch hẹn và lượt khám; nhận diện xung đột qua nhãn dùng chung; và chứng minh việc gửi lại nguyên một yêu cầu không làm phát sinh thêm xác nhận.

Đây là bài về dữ liệu nghiệp vụ, không trình bày cách lập trình cơ chế giữ chỗ, khóa dữ liệu, xây dựng hệ thống đặt lịch hoặc xử lý tranh chấp kỹ thuật.

## 2. Từ điển nhãn và ranh giới đối tượng

### 2.1. Các nhãn có trong đề

| Nhãn | Ý nghĩa trong fixture | Không được suy diễn thành |
|---|---|---|
| `YC1` | Yêu cầu được xét và xác nhận trước | Một người bệnh có thật hoặc một lần sử dụng dịch vụ thực tế |
| `YC2` | Yêu cầu khác, được xét sau `YC1` | Một lần gửi lại `YC1` |
| `LH7` | Nhãn lịch hẹn của fixture, gắn với một ô đồ chơi tại `T09` | Toàn bộ lịch của cơ sở hoặc bằng chứng có mặt |
| `T09` | Dấu đánh số ô dùng để so sánh trong bài | Giờ hành chính, giờ hẹn, thời lượng hoặc mốc cần thực hiện hành động |
| `P1` | Nhãn mờ thuộc nhóm phòng của yêu cầu `YC1` | Địa chỉ, vị trí phòng, hướng dẫn đi lại |
| `NS1` | Nhãn mờ thuộc nhóm nhân sự của yêu cầu `YC1` | Danh tính, năng lực chuyên môn hoặc lịch làm việc của một người |
| `M1` | Nhãn mờ thuộc nhóm thiết bị, dùng chung giữa hai yêu cầu | Một loại thiết bị cụ thể hoặc hướng dẫn sử dụng thiết bị |
| `LK7` | Nhãn lượt khám đã xác nhận trong tập kết quả giả lập | Bằng chứng tiếp nhận, khám, thực hiện chỉ định hoặc trả kết quả ngoài đời |

`YC2` dùng một nhãn phòng khác `P1` và cũng yêu cầu `M1` tại `T09`. Đề không đặt mã cụ thể cho nhãn phòng khác đó và không nêu nhãn nhân sự của `YC2`. Khi lập phiếu, giữ đúng mức thông tin này; không tự thêm tên phòng, người phụ trách hoặc một nhãn nhân sự được cho là còn trống.

### 2.2. Phân biệt lịch hẹn với lượt khám

Trong bài, có hai quan hệ riêng:

- Quan hệ yêu cầu với xác nhận: `YC1` nhận xác nhận của `LH7`; lần lặp nguyên `YC1` nhận lại chính xác nhận ấy.
- Quan hệ lịch hẹn với tập kết quả lượt khám: fixture chỉ có một `LK7` đã xác nhận, liên kết với `LH7`.

Không lập luận rằng cứ xuất hiện một thông điệp xác nhận lịch hẹn là phải tạo một lượt khám. `LH7` và `LK7` là hai đối tượng khác nhau. Việc fixture nêu sẵn một `LK7` là dữ kiện kết quả của bài, không mô tả một quy trình tiếp nhận thực tế.

Bài không cung cấp hồ sơ người bệnh, chỉ định hoặc kết quả dịch vụ. Vì vậy:

- Không lấy `YC1` làm mã hồ sơ người bệnh.
- Không suy số lượt khám từ số lần yêu cầu được gửi đến.
- Không tạo chỉ định, kết quả, khoản thu hoặc nghĩa vụ thanh toán từ việc xác nhận `LH7`.
- Không dùng nhãn hiển thị để kết luận về danh tính hay quyền truy cập hồ sơ thật.

## 3. Các giả định đóng của fixture

Một bộ dữ liệu thực hành cần ghi rõ điều kiện để người học không phải tự lấp chỗ trống. Bài này dùng các điều kiện sau, chỉ có giá trị trong ô đồ chơi:

| Mã quy ước | Nội dung |
|---|---|
| Q1 | Ban đầu, chưa có xác nhận nào được ghi cho `T09` trong phiếu đang xét. |
| Q2 | `YC1` cần đồng thời bộ nhãn `{P1, NS1, M1}` tại `T09`. |
| Q3 | Mỗi nhãn trong ô `T09` chỉ được gắn với tối đa một lịch hẹn đã xác nhận của fixture. Không xét sức chứa lớn hơn một hoặc chia nhỏ nhãn. |
| Q4 | `YC1` được xác nhận trước, gắn với `LH7`. Sau xác nhận này, bộ ba nhãn ở Q2 đã được gắn với `LH7` tại `T09`. |
| Q5 | Một kênh giả lập khác lặp lại **nguyên `YC1`**, không sửa nội dung. Kết quả phải là chính xác nhận đã có, không phải một xác nhận mới. |
| Q6 | `YC2` được xét sau khi `YC1` đã được xác nhận. `YC2` có phòng khác `P1`, nhưng vẫn yêu cầu `M1` tại `T09`, nên không được xác nhận. |
| Q7 | Tập kết quả cuối của bài có đúng một `LK7` đã xác nhận, liên kết với `LH7`. Không thêm một lượt khám cho lần lặp `YC1` hoặc cho `YC2`. |

Q3 là quy ước độc quyền của mô hình giấy, không phải khẳng định về sức chứa, khả năng vận hành hay chính sách đặt lịch của cơ sở y tế thật. Đề cũng không có độ dài ô, thời gian chuẩn bị, thời gian di chuyển, ca trực hoặc tiêu chí chuyên môn. Không bổ sung các dữ kiện đó để biến bài thành phương án tổ chức hoạt động.

Thứ tự của đề đã cố định. Không cần chọn yêu cầu nào ưu tiên khi hai yêu cầu đến cùng lúc; cũng không được dùng kết quả này để đề xuất chính sách ưu tiên cho người bệnh.

## 4. Bộ phiếu đầu vào

### 4.1. Phiếu yêu cầu

Ba dòng dưới đây là ba lần ghi nhận đầu vào, nhưng chỉ có hai yêu cầu khác nhau.

| Lần ghi nhận | Kênh giả lập | Nhãn yêu cầu | Ô đồ chơi | Nhóm phòng | Nhóm nhân sự | Nhóm thiết bị | Quan hệ với dòng trước |
|---|---|---|---|---|---|---|---|
| A | Kênh thứ nhất | `YC1` | `T09` | `P1` | `NS1` | `M1` | Yêu cầu gốc, được xác nhận trước |
| B | Kênh giả lập khác | `YC1` | `T09` | `P1` | `NS1` | `M1` | Lặp nguyên yêu cầu A |
| C | Kênh thứ nhất | `YC2` | `T09` | Khác `P1` | Đề không cung cấp | `M1` | Yêu cầu khác, không phải bản lặp A |

Tên kênh chỉ giúp kiểm tra việc lặp yêu cầu từ một nơi ghi nhận khác. Nó không chỉ một website, số điện thoại, tài khoản hoặc kênh liên lạc thật. Không cần thu thập thông tin cá nhân để làm bài.

Dòng C cố ý chỉ cung cấp lượng thông tin cần để thấy xung đột `M1`. Không được ghi “nhân sự còn trống” cho ô chưa có dữ kiện. Dù chưa đánh giá được những điều kiện không nêu, riêng xung đột `M1` đã đủ kết luận `YC2` không được xác nhận trong fixture này. Chiều ngược lại không đúng: không thấy xung đột ở một nhãn chưa đủ để kết luận mọi điều kiện đều đạt.

### 4.2. Phiếu theo dõi gắn nhãn

Người học có thể chép bảng này ra giấy và chỉ cập nhật theo thứ tự A, B, C.

| Điểm dừng | `P1` tại `T09` | `NS1` tại `T09` | `M1` tại `T09` | Số lịch hẹn đã xác nhận |
|---|---|---|---|---:|
| Trước A | Chưa gắn | Chưa gắn | Chưa gắn | 0 |
| Sau A | `LH7` | `LH7` | `LH7` | 1 |
| Sau B | `LH7` | `LH7` | `LH7` | 1 |
| Sau C | `LH7` | `LH7` | `LH7` | 1 |

Bảng này không phải bảng phân công hay bảng điều phối thiết bị. Các ô chỉ ghi quan hệ giữa nhãn đồ chơi và lịch hẹn giả lập. Không có bước di chuyển, vận hành hoặc thực hiện dịch vụ.

## 5. Phân tích từng lần ghi nhận

### 5.1. A: xác nhận yêu cầu gốc

Ở điểm bắt đầu của phiếu, ba nhãn của `YC1` đều chưa gắn với xác nhận khác tại `T09`. Theo dữ kiện đề, `YC1` được xác nhận và lịch hẹn mang nhãn `LH7`.

Cần ghi ba quan hệ cùng thuộc một xác nhận:

```text
YC1 -> xác nhận LH7
LH7 -> ô T09
LH7 -> bộ nhãn {P1, NS1, M1}
```

Không tách thành ba lịch hẹn độc lập, mỗi lịch cho một nhãn. Yêu cầu A cần đủ bộ ba; việc một nhãn có thể xét riêng trên bảng không làm thay đổi yêu cầu chung đó.

Kết quả có thể kiểm chứng: cả ba ô trong hàng “Sau A” đều trỏ đến `LH7`, còn số lịch hẹn xác nhận chỉ là một.

### 5.2. B: nhận lại nguyên yêu cầu đã xác nhận

Dòng B có cùng nhãn `YC1` và cùng nội dung với dòng A. Đề xác định đây là việc lặp nguyên yêu cầu từ kênh giả lập khác. Do đó, phiếu phản hồi ghi lại chính xác nhận `LH7`.

Có hai lỗi cần tránh:

- Tạo một lịch hẹn mới vì cho rằng đổi kênh đồng nghĩa với có nhu cầu mới.
- Từ chối bản lặp như một yêu cầu cạnh tranh với `LH7`, mặc dù đề đã xác định đó chính là yêu cầu gốc đang được phản hồi lại.

Bản lặp không làm tăng số xác nhận và không gắn thêm một lượt khám. Có thể ghi thêm một dòng lịch sử “đã nhận lại nguyên `YC1`, đã trả lại xác nhận `LH7`” để giải thích vì sao đầu vào có ba dòng nhưng kết quả không có ba lịch hẹn.

Nếu một đề khác chỉ trùng nhãn `YC1` nhưng nội dung khác, không được lấy kết luận của B áp sang. Đó không còn là dữ kiện “lặp nguyên” của bài này và phải được làm rõ trong đề riêng.

### 5.3. C: phòng khác nhưng vẫn dùng chung `M1`

Sau A, `M1` tại `T09` đã gắn với `LH7`. `YC2` cũng yêu cầu `M1` tại chính `T09`. Theo Q3, nhãn đó không thể đồng thời gắn với một lịch hẹn khác đã xác nhận trong cùng ô.

Phòng khác chỉ cho thấy một khác biệt ở nhóm phòng. Nó không loại bỏ việc trùng nhãn ở nhóm thiết bị. Kết quả của C là **không được xác nhận**, với lý do giới hạn trong dữ kiện: `M1` tại `T09` đã thuộc xác nhận `LH7`.

Không tự thêm các hành động sau:

- Đổi `M1` sang một nhãn thiết bị khác.
- Dời `YC2` sang một ô khác.
- Ghi một xác nhận một phần cho phòng trước rồi coi toàn bộ yêu cầu đã được chấp nhận.
- Suy ra mọi nhân sự, mọi phòng hoặc mọi ô khác đều không sử dụng được.

Những thay đổi đó đều cần dữ kiện và một bài riêng. Với đề hiện tại, chỉ cần giữ `YC2` ở kết quả chưa được xác nhận; không gắn `YC2` với `LK7` như thể đã tạo thêm lượt khám.

## 6. Mô hình đối chiếu trên giấy

Sơ đồ sau chỉ diễn tả quan hệ nhãn của bộ phiếu, không phải luồng điều phối ngoài thực tế.

```mermaid
flowchart TD
    A["A: YC1 cần P1, NS1, M1 tại T09"] --> B["Xác nhận LH7"]
    C["B: lặp nguyên YC1 qua kênh giả lập khác"] --> D["Trả lại chính xác nhận LH7"]
    B --> E["Một LH7 gắn bộ nhãn tại T09"]
    D --> E
    F["C: YC2 dùng phòng khác nhưng cần M1 tại T09"] --> G["M1 đã gắn LH7"]
    G --> H["YC2 không được xác nhận"]
    E --> I["Tập kết quả chỉ có một LK7 đã xác nhận, liên kết LH7"]
```

Mũi tên cuối biểu diễn quan hệ trong tập kết quả đã cho. Nó không có nghĩa việc xác nhận lịch tự động chứng minh một người bệnh đã được tiếp nhận hoặc được cung cấp dịch vụ.

Có thể kiểm tra xung đột bằng một phép đối chiếu tập nhãn đơn giản:

- Bộ nhãn đã gắn với `LH7` tại `T09`: `{P1, NS1, M1}`.
- Phần nhãn biết chắc của `YC2` tại `T09`: có `M1` và một nhãn phòng khác `P1`.
- Phần giao biết chắc giữa hai bộ: có `M1`.
- Theo Q3, chỉ một nhãn chung như vậy đã đủ để không xác nhận thêm `YC2`.

Không tính tỷ lệ sử dụng hay công suất từ phép giao này. Bộ nhãn thiếu thông tin của `YC2` cũng không được biến thành một danh sách đầy đủ bằng cách tự điền các giá trị thuận tiện.

## 7. Sản phẩm mẫu: bộ phiếu đối chiếu hoàn chỉnh

Người đối chiếu nhận ba dòng A, B, C ở mục 4 cùng các quy ước Q1–Q7. Trên giấy, người đó ghi quan hệ nhãn sau A, giữ nguyên khi gặp bản lặp B và ghi lý do không xác nhận C. Sản phẩm bàn giao gồm bảng phản hồi, bảng lượt khám và bản tổng hợp dưới đây; đi cùng phiếu đầu vào và bảng theo dõi gắn nhãn, chúng giải thích trọn vẹn từ đầu vào đến kết quả cuối.

### 7.1. Bảng kết quả tối thiểu

| Đầu vào | Kết quả phản hồi | Số xác nhận lịch hẹn mới phát sinh ở dòng đó | Bằng chứng |
|---|---|---:|---|
| A: `YC1` gốc | Xác nhận `LH7` | 1 | `LH7` gắn `T09` và đủ `{P1, NS1, M1}` |
| B: lặp nguyên `YC1` | Chính xác nhận `LH7` đã có | 0 | Nhãn yêu cầu và nội dung giữ nguyên; bộ nhãn không đổi |
| C: `YC2` | Không được xác nhận | 0 | `M1` tại `T09` đã gắn với `LH7` |

Bảng lượt khám của fixture giữ một dòng:

| Lượt khám giả lập | Liên kết lịch hẹn | Trạng thái trong tập kết quả |
|---|---|---|
| `LK7` | `LH7` | Đã xác nhận |

Tổng hợp cuối bài:

```text
Số lần ghi nhận đầu vào: 3
Số yêu cầu khác nhau: 2 (YC1, YC2)
Số lịch hẹn đã xác nhận: 1 (LH7)
Số lượt khám đã xác nhận trong tập kết quả: 1 (LK7)
Số lịch hẹn mới do lặp nguyên YC1: 0
Số xác nhận cho YC2: 0
```

Ba lần ghi nhận có thể tồn tại trong lịch sử mà không làm thay đổi các tổng số nghiệp vụ còn lại. Chúng đếm những đối tượng khác nhau, nên không được cộng hoặc thay thế cho nhau.

### 7.2. Tiêu chí nghiệm thu bộ phiếu

Bộ phiếu đạt mục đích khi người đối chiếu tìm được đầy đủ các dấu hiệu sau:

- `YC1` có đúng một xác nhận gốc `LH7`.
- Dòng B trả lại cùng xác nhận, không xuất hiện một lịch hẹn mới chỉ vì khác kênh giả lập.
- `LH7` vẫn gắn đủ ba nhãn tại `T09`, không bị tách thành các xác nhận độc lập.
- `YC2` không được xác nhận; lý do nêu đúng `M1`, không quy kết cho nhãn nhân sự chưa được đề cung cấp.
- `LK7` chỉ xuất hiện một lần trong tập kết quả lượt khám đã xác nhận.
- Bảng lịch sử vẫn giải thích được cả A, B, C mà không xóa dấu vết của lần lặp hoặc yêu cầu chưa được xác nhận.

Nếu bảng chỉ ghi “YC2 thất bại” mà không chỉ ra nhãn chung, bộ dữ liệu chưa chứng minh được mục tiêu dùng chung tài nguyên. Nếu chỉ có tổng số bằng một nhưng không truy ra `LH7` và `LK7`, người đọc chưa phân biệt được lịch hẹn với lượt khám.

### 7.3. Vì sao chọn cách trình bày này?

| Điểm phân tích thiết kế bộ phiếu | Lý do chọn | Bằng chứng kiểm tra được |
|---|---|---|
| Giữ ba dòng lịch sử nhưng tách số yêu cầu và số xác nhận | Đổi kênh lớp học không tạo nhu cầu mới khi nội dung vẫn là nguyên `YC1` | A và B cùng trả về `LH7`; tổng lịch hẹn xác nhận vẫn bằng một |
| Ghi cả bộ `{P1, NS1, M1}` dưới cùng `LH7` | Một xác nhận phải biểu diễn yêu cầu đồng thời, không phải ba xác nhận rời | Hàng “Sau A” của cả ba nhãn đều ghi `LH7` |
| Nêu đích danh `M1` tại `T09` trong lý do của C | Phòng khác không xóa xung đột ở nhóm thiết bị; lý do cần có căn cứ cụ thể | C không được xác nhận do nhãn chung đã biết, không viện dẫn nhân sự chưa rõ |
| Giữ bảng lượt khám riêng | Số lần ghi nhận không phải số lượt khám; quan hệ giữa hai loại đối tượng phải đọc được | Chỉ một dòng `LK7` liên kết `LH7`, không nhân bản theo A, B, C |

### 7.4. Nhánh ngoại lệ và phần dữ kiện chưa có

C là nhánh không xác nhận của chính kịch bản: dù khác phòng, yêu cầu vẫn tham chiếu `M1` tại `T09` đã gắn với `LH7`. Phiếu giữ dòng C, ghi kết quả không được xác nhận và không thay đổi các quan hệ đã có; không xóa C để làm bảng trông như chỉ có yêu cầu thành công.

Phần nhân sự của C vẫn ghi “đề không cung cấp”, nhãn phòng chỉ ghi “khác `P1`”. Thiếu dữ kiện này không làm mất bằng chứng xung đột `M1`, nhưng cũng không cho phép kết luận các điều kiện còn lại đạt hay không đạt. Nếu bản chép làm mất chú thích “lặp nguyên” của B, người đối chiếu phải đánh dấu thiếu căn cứ và yêu cầu người quản lý bộ đề đối chiếu bản gốc; không đoán quan hệ lặp chỉ từ tên nhãn hoặc khác kênh. Đây là kiểm tra chất lượng phiếu giấy, không thêm một đầu vào hay một kết quả mới vào fixture.

## 8. Quyền xem và sửa phiếu giả lập

Quyền trong bài được giới hạn ở dữ liệu lớp học, không mô phỏng đầy đủ quyền của một cơ sở y tế.

| Vai trò giả lập | Được làm trên bộ phiếu | Giới hạn |
|---|---|---|
| Người nhập phiếu | Chép các dòng A, B, C đúng đề; ghi lại phản hồi kỳ vọng | Không tự thêm dữ liệu định danh hoặc đổi nhãn để làm hết xung đột |
| Người đối chiếu | Xem các nhãn, kết quả và lịch sử của fixture để kiểm tra | Không suy ra quyền truy cập hồ sơ người bệnh thật |
| Người quản lý bộ đề | Phát hành một bản fixture mới nếu muốn thay đổi giả định | Không sửa ngầm bản đang đối chiếu rồi giữ nguyên kết luận cũ |

Nếu cần sửa một lỗi chép nhãn, giữ lại ghi chú ngắn về giá trị trước, giá trị sau và lý do sửa trên phiếu lớp học. Đây là dấu vết sửa bộ dữ liệu, không phải thao tác điều chỉnh kết quả chuyên môn hoặc gộp hồ sơ người bệnh.

Không có viện phí, bảo hiểm hoặc bên chịu tiền nào trong fixture này. Xác nhận `LH7`, bản lặp `YC1` và kết quả không xác nhận `YC2` không cho phép kết luận đã thu tiền, phải hoàn tiền hay bên nào chịu chi phí. Muốn thực hành phân bổ tài chính phải có bộ đề riêng với dữ kiện giả lập và quy tắc riêng; không tự thêm số tiền vào bài này.

## Lỗi thường gặp và cách sửa

| Sai lệch | Vì sao làm sai mục tiêu | Cách sửa trong fixture |
|---|---|---|
| Ghi `T09` thành một giờ hẹn có thật | Biến ký hiệu ô thành lịch vận hành ngoài phạm vi | Giữ nguyên ký hiệu `T09` và chú thích đây là dấu đánh số |
| Thay nhãn mờ bằng tên người hoặc thiết bị thật | Thêm dữ liệu không cần thiết và gây hiểu nhầm về sử dụng thực tế | Chỉ giữ `P1`, `NS1`, `M1` |
| Tạo xác nhận mới cho dòng B | Đếm số lần nhận thành số lịch hẹn | Trả lại `LH7`, giữ số xác nhận bằng một |
| Chấp nhận `YC2` vì phòng khác | Bỏ qua nhãn thiết bị dùng chung | Đối chiếu `M1` tại cùng `T09` |
| Ghi nhãn nhân sự `YC2` là “rảnh” | Đổi một dữ kiện chưa có thành một khẳng định | Giữ “đề không cung cấp”; kết luận dựa riêng vào xung đột đã biết |
| Tạo ba `LK7` vì có ba dòng lịch sử | Trộn lần ghi nhận với đối tượng lượt khám | Giữ một dòng `LK7` trong bảng kết quả riêng |
| Đổi đầu vào C để làm mọi dòng đều được xác nhận | Mất ca kiểm chứng xung đột | Giữ nguyên đầu vào và kết quả không xác nhận |
| Suy ra khoản thu từ lịch hẹn | Tự sinh dữ kiện tài chính | Để tài chính ngoài bộ phiếu này |

## Bài thực hành

Bốn bài dưới đây là các nhiệm vụ độc lập trên những phần dữ kiện được trích rõ từ cùng fixture giấy. Mỗi bài tự đủ đầu vào cần dùng, không cần kết quả của bài trước. Không đổi nhãn, thêm ô hoặc gán thêm tài nguyên.

1. **Đếm đúng bản lặp.** Đầu vào: A là `YC1` cần đồng thời `{P1, NS1, M1}` tại `T09` và đã được xác nhận bằng `LH7`; B là lần lặp nguyên A qua kênh lớp học khác. Đầu ra: một bảng hai dòng A, B, ghi phản hồi, số xác nhận mới của từng dòng và tổng số xác nhận sau từng dòng. Ghi riêng số lần ghi nhận và số yêu cầu khác nhau trong phần đầu vào này, kèm một câu giải thích B.
2. **Phân loại bằng chứng khi thiếu dữ kiện.** Đầu vào: `M1` tại `T09` đã gắn với `LH7` của `YC1`; mỗi nhãn chỉ thuộc tối đa một lịch hẹn đã xác nhận trong ô. `YC2` cần `M1` tại `T09`, dùng phòng khác `P1`, không được nêu mã phòng cụ thể hay nhãn nhân sự. Đầu ra: bảng hai cột “Đã biết” và “Chưa được cung cấp”, kết luận có xác nhận `YC2` hay không, nhãn gây xung đột và một câu giải thích vì sao khác phòng chưa đủ. Không đánh giá nhân sự bằng suy đoán.
3. **Tách lịch sử với tập lượt khám.** Đầu vào: A nhận xác nhận `LH7` cho `YC1`; B lặp nguyên `YC1` và nhận lại `LH7`; C là `YC2` không được xác nhận do `M1` tại `T09` đã gắn với `LH7`. Tập kết quả được cho có duy nhất `LK7`, đã xác nhận và liên kết `LH7`. Đầu ra: bảng lịch sử có ba dòng A, B, C và bảng lượt khám riêng; ghi tổng số lần ghi nhận, yêu cầu khác nhau, lịch hẹn đã xác nhận và lượt khám đã xác nhận. Giải thích vì sao ba dòng lịch sử không tạo ba `LK7`.
4. **Rà soát biên bản bàn giao.** Đầu vào: `YC1` cần `{P1, NS1, M1}` tại `T09` và đã xác nhận `LH7`; bản lặp nguyên `YC1` phải nhận lại cùng `LH7`; `YC2` dùng phòng khác `P1`, cần `M1` tại `T09` và không có dữ kiện nhân sự; tập kết quả chỉ có một `LK7`. Một biên bản sai viết: (a) “YC2 không được xác nhận vì NS1 bị trùng”; (b) “lần lặp YC1 cần thêm một lượt khám”; (c) “không xác nhận YC2 chứng minh mọi phòng đều không dùng được”. Đầu ra: bảng sửa cả ba nhận định, mỗi dòng có kết luận đúng và lý do dựa trên dữ kiện; thêm bốn điều kiện nghiệm thu ngắn để người khác kiểm lại biên bản đã sửa.

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

1. **Bảng đếm bản lặp:**

   | Dòng | Phản hồi | Số xác nhận mới | Tổng xác nhận sau dòng |
   |---|---|---:|---:|
   | A | `LH7` | 1 | 1 |
   | B | Chính `LH7` đã có | 0 | 1 |

   Phần đầu vào này có hai lần ghi nhận nhưng chỉ một yêu cầu khác nhau là `YC1`. B lặp nguyên A nên không sinh thêm xác nhận chỉ vì đổi kênh.

2. **Bảng bằng chứng:**

   | Đã biết | Chưa được cung cấp |
   |---|---|
   | `YC2` có phòng khác `P1`; cùng cần `M1` tại `T09`; `M1` đã gắn `LH7`; có quy ước độc quyền nhãn trong ô | Mã cụ thể của phòng khác và nhãn nhân sự của `YC2` |

   `YC2` không được xác nhận vì trùng `M1` tại `T09`. Phòng khác chỉ loại được việc trùng chính nhãn `P1`, không loại xung đột ở nhóm thiết bị. Không có căn cứ ghi nhân sự rảnh hoặc trùng.

3. **Hai bảng tách biệt:**

   | Dòng lịch sử | Yêu cầu | Kết quả |
   |---|---|---|
   | A | `YC1` | Xác nhận `LH7` |
   | B | Lặp nguyên `YC1` | Nhận lại `LH7` |
   | C | `YC2` | Không được xác nhận do `M1` tại `T09` đã gắn `LH7` |

   | Lượt khám trong tập kết quả | Liên kết | Trạng thái được cho |
   |---|---|---|
   | `LK7` | `LH7` | Đã xác nhận |

   Các tổng tương ứng là `3` lần ghi nhận, `2` yêu cầu khác nhau, `1` lịch hẹn đã xác nhận và `1` lượt khám đã xác nhận. Lịch sử đếm lần nhận, còn bảng lượt khám đếm đối tượng `LK7` được đề cho; không nhân bản đối tượng theo số dòng lịch sử.

4. **Biên bản sửa:**

   | Nhận định sai | Kết luận sửa và lý do |
   |---|---|
   | (a) Trùng `NS1` | Không được xác nhận do trùng `M1` tại `T09`; nhãn nhân sự của `YC2` chưa được cung cấp nên không thể viện dẫn `NS1` |
   | (b) Bản lặp cần thêm lượt khám | Bản lặp nhận lại `LH7`, tập kết quả giữ một `LK7`; số lần nhận không quyết định số lượt khám |
   | (c) Mọi phòng đều không dùng được | Chỉ có kết luận về xung đột `M1` tại `T09` trong fixture; đề không cung cấp căn cứ đánh giá mọi phòng |

   Bốn điều kiện nghiệm thu có thể là: lý do của C nêu đúng `M1` tại `T09`; nhân sự của C giữ ở mức chưa cung cấp; bản lặp chỉ trả lại `LH7`; bảng lượt khám chỉ chứa một `LK7` liên kết `LH7`. Mỗi điều kiện đều kiểm tra trực tiếp được, không đòi dữ kiện bổ sung.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao không được tách `{P1, NS1, M1}` của `YC1` thành ba xác nhận lịch hẹn độc lập?
2. Nếu chỉ nhìn thấy nhãn `YC1` giống nhau nhưng không biết nội dung có được lặp nguyên không, có đủ căn cứ áp dụng kết quả của B không?
3. Có thể dùng `T09` để suy ra giờ bắt đầu hoặc độ dài một lịch hẹn không? Vì sao?
4. Trạng thái “đã xác nhận” của `LK7` trong bộ đề có chứng minh việc có mặt hoặc thực hiện dịch vụ ngoài đời không?
5. Vai trò người đối chiếu phiếu lớp học có tự mang lại quyền xem hồ sơ người bệnh thật không?
6. Vì sao cần giữ cả dòng B và C trong lịch sử dù chúng không làm tăng số lịch hẹn đã xác nhận?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. `YC1` cần đồng thời đủ bộ ba nhãn dưới cùng một lịch hẹn `LH7`. Tách thành ba xác nhận làm mất quan hệ chung và đếm sai số đối tượng.
2. Chưa đủ. Kết quả của B dựa trên dữ kiện lặp nguyên cả yêu cầu, không chỉ nhãn hiển thị; thiếu dữ kiện đó thì cần đối chiếu bản đề trước khi kết luận.
3. Không. `T09` chỉ là dấu đánh số ô đồ chơi, không chứa giờ hay thời lượng; suy ra các giá trị đó sẽ thêm dữ kiện ngoài đề.
4. Không. Đây là trạng thái được định nghĩa trong tập kết quả giả lập; nó không cung cấp bằng chứng về một sự kiện chăm sóc hoặc sử dụng dịch vụ thực tế.
5. Không. Quyền được nêu chỉ áp dụng cho bộ phiếu có nhãn mờ trong lớp học, không xác lập quyền với hồ sơ thật hay danh tính thật.
6. B giải thích vì sao cùng yêu cầu được phản hồi lại; C giữ bằng chứng nhánh không xác nhận vì xung đột. Xóa hai dòng này làm mất căn cứ đối chiếu đầu vào với kết quả, dù tổng số cuối không đổi.

</details>

## Checklist nghiệm thu

- [ ] Giữ đúng `T09` là ký hiệu ô giấy, không gán giờ, ngày hoặc thời lượng thật.
- [ ] Nêu rõ quy ước mỗi nhãn chỉ thuộc tối đa một lịch hẹn đã xác nhận tại ô này và thứ tự A–B–C cố định.
- [ ] Gắn đủ `{P1, NS1, M1}` với cùng `LH7`, không tách thành ba xác nhận.
- [ ] Ghi B là lặp nguyên `YC1` qua kênh giả lập khác và trả lại chính `LH7`, không thêm lịch hẹn.
- [ ] Giữ C không được xác nhận với lý do đúng là `M1` tại `T09` đã gắn `LH7`.
- [ ] Ghi phòng C ở mức “khác `P1`”, nhân sự ở mức “đề không cung cấp”; không tự điền nhãn hoặc đánh giá các phần còn thiếu.
- [ ] Đối chiếu được ba dòng lịch sử với hai yêu cầu khác nhau và một lịch hẹn đã xác nhận.
- [ ] Giữ bảng lượt khám riêng, chỉ có một `LK7` đã xác nhận liên kết `LH7`, không sao chép theo các dòng lịch sử.
- [ ] Giữ quyền lớp học đúng phạm vi; nếu sửa lỗi chép, ghi giá trị trước, sau và lý do, không đổi ngầm dữ kiện để loại xung đột.
- [ ] Không thêm hồ sơ định danh, chỉ định, kết quả dịch vụ, khoản tiền, cách triển khai hoặc phương án điều phối thực tế vào bộ phiếu.

## Tổng kết

Giá trị của bộ lịch hẹn dùng chung trong bài nằm ở khả năng giải thích kết quả bằng các quan hệ nhãn: `YC1` tạo một xác nhận `LH7`; lặp nguyên `YC1` nhận lại chính xác nhận đó; `YC2` không được xác nhận vì cùng cần `M1` tại `T09`, dù phòng khác. Tập kết quả giữ đúng một `LK7`, tách biệt với số dòng lịch sử.

Khi bàn giao bộ phiếu, giữ nguyên từ điển nhãn, giả định độc quyền, thứ tự A–B–C và bảng kết quả kỳ vọng. Bốn thành phần này giúp người học kiểm chứng đúng bài về dữ liệu nghiệp vụ, không vô tình biến nhãn giả lập thành phương án đặt lịch, phân công hay quyết định chăm sóc ngoài thực tế.

## Tài liệu tham khảo

Các nguồn dưới đây dùng bản HL7 FHIR R4 cố định để tra cứu ranh giới khái niệm. Chỉ đọc phần phạm vi và quan hệ được chỉ rõ; bài không hướng dẫn triển khai chuẩn, không ánh xạ trạng thái lớp học sang mã FHIR. Quy ước độc quyền Q3 và đúng một `LK7` là dữ kiện riêng của fixture, không phải quy tắc phổ quát từ các nguồn.

1. [HL7 FHIR R4 — Appointment](https://hl7.org/fhir/R4/appointment.html): Tra cứu mục “Scope and Usage” và “Appointment Locations and Participation” về lịch hẹn liên quan đến nhiều bên hoặc nhóm tài nguyên, thay vì chỉ một phòng.
2. [HL7 FHIR R4 — Schedule](https://hl7.org/fhir/R4/schedule.html): Tra cứu mục “Actor — What the schedule applies to” để nhận diện các nhóm người, địa điểm, thiết bị có thể cùng liên quan; xem ranh giới giữa thông tin khả dụng và chi tiết lịch hẹn ở “Scope and Usage”.
3. [HL7 FHIR R4 — Encounter](https://hl7.org/fhir/R4/encounter.html): Tra cứu “Boundaries and Relationships” để phân biệt thông tin lượt khám với thông tin lịch hẹn; không dùng số thông điệp xác nhận để suy số lượt khám.
