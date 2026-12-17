# Đối chiếu cổng thanh toán theo mã giao dịch và trạng thái cuối

> **Trọng tâm bài học:** Đối chiếu từng mã trong hai bảng của nguồn lớp học đóng để phân biệt khớp, chưa có trạng thái cuối, thiếu vế và mâu thuẫn nguồn. **Nguyên tắc cốt lõi:** Chỉ chọn dòng đại diện sau khi kiểm tra chuỗi hợp lệ, rồi so cả nhãn cuối lẫn điểm; mọi kết luận phải dẫn lại được dòng bằng chứng và phiên bản nguồn.

## Mục tiêu học tập

- Tách mã giao dịch mô hình khỏi mã hồ sơ người bệnh, lịch hẹn, lượt khám, chỉ định và kết quả.
- Chọn dòng đại diện của chuỗi hợp lệ theo bậc trong từng mã, thay vì theo thứ tự in bảng.
- Phân loại đủ chín mã của SX05-V1, nêu bằng chứng cho từng kết luận và giữ riêng các loại ngoại lệ.
- Lập kết luận có phiên bản nguồn, dòng tham chiếu, quy tắc áp dụng và giới hạn diễn giải.
- Phân định quyền đọc nguồn, ghi nhận xét và rà soát kết luận giữa các vai trò lớp học.

## 1. Giới hạn của bài học

Trong bài này, cụm “cổng thanh toán” trong tiêu đề chỉ **một hộp dữ liệu giả lập của lớp học**. Người học không kết nối cổng thật, không dùng dữ liệu thanh toán thật và không thực hiện nghiệp vụ thu tiền, ghi nhận kế toán hay quyết định tài chính. Mọi mã, nhãn và điểm bên dưới đều được tác giả tạo riêng cho tình huống.

Bài học tập trung vào một vấn đề vận hành dữ liệu trong cơ sở y tế giả lập: hai bảng cùng nhắc tới một mã giao dịch mô hình, nhưng có thể khác nhau về dòng được chọn làm trạng thái cuối. Làm thế nào phân biệt trường hợp khớp, chưa có trạng thái cuối, thiếu đối tác và mâu thuẫn nguồn mà không tự suy diễn?

Các con số là **điểm kiểm thử không quy đổi**, không phải tiền, giá dịch vụ, số dư hay quyền lợi bảo hiểm. Không có tỷ lệ chuyển đổi điểm ra bất cứ giá trị tài chính nào. Nhãn kết thúc của mô hình không chứng minh đã thu, đã chi, đã hoàn hay đã hoàn tất một nghĩa vụ thực tế.

Không áp dụng các quy ước giả lập dưới đây cho hệ thống, nhà cung cấp hay quy trình thực tế. Bài không hướng dẫn chẩn đoán, điều trị, kế toán, tài chính hoặc pháp lý.

## 2. Nguồn lớp học đóng SX05-V1

### 2.1. “Nguồn đóng” nghĩa là gì?

**SX05-V1** là toàn bộ nguồn có thẩm quyền cho tình huống trong bài. Nó gồm từ điển nhãn, quy tắc diễn giải, bảng quan sát nội bộ và bảng sự kiện in ngay bên dưới. Người học chỉ sử dụng những dữ kiện đó; không gán ý nghĩa nhãn dựa vào tên gọi quen thuộc ở một sản phẩm khác.

Nguồn đã được chốt để làm bài: không có sự kiện mới sẽ đến sau, không có màn hình hoặc tệp ẩn cần tìm. “Chờ” trong kết quả bài tập là một loại kết luận dữ liệu, không phải lời hứa một sự kiện tương lai sẽ xuất hiện. Nếu đề thiếu bằng chứng cho một mã, ghi rõ thiếu bằng chứng, không tự bổ sung.

| Thành phần | Quy ước của SX05-V1 |
|---|---|
| Phạm vi | Một tình huống lớp học duy nhất, phiên bản SX05-V1 |
| Mã giao dịch mô hình | Dạng `GD-xx`; so khớp chính xác ký tự trong cùng phiên bản nguồn |
| Mã chỉ định giả lập | Dạng `CD-xx`; chỉ là đối tượng nghiệp vụ được dòng nội bộ tham chiếu |
| Mã sự kiện | Dạng `EV-xx`; định danh một sự kiện trong bảng nguồn |
| Bậc | Số thứ tự do đề gán riêng trong chuỗi của từng `GD-xx`; không phải thời gian |
| Điểm | Số nguyên không âm, không quy đổi, chỉ dùng kiểm tra bằng nhau |
| Dấu `∅` | Bảng nội bộ chưa ghi nhãn cuối; không có nghĩa tương đương bất kỳ nhãn nào |

SX05-V1 không chứa tên người bệnh thật, thông tin trả tiền, tài khoản, thông tin truy cập hoặc dữ liệu kết quả chuyên môn. Không cần thu thập thêm những thông tin đó để giải bài.

### 2.2. Từ điển nhãn duy nhất được phép dùng

| Nhãn mờ | Diễn giải duy nhất trong đề | Có phải nhãn cuối? |
|---|---|---|
| `T0` | Chuỗi mô hình còn mở | Không |
| `T7` | Chuỗi mô hình đóng theo nhánh 7 | Có |
| `T9` | Chuỗi mô hình đóng theo nhánh 9 | Có |

`T7` và `T9` chỉ là hai nhánh khác nhau. Không nhãn nào biểu thị thành công, thất bại hoặc tình trạng tiền thực tế. Không suy ra nhánh 7 “tốt hơn” nhánh 9.

Quy tắc chuỗi hợp lệ của đề:

1. Một chuỗi có thể chỉ có `T0`, chỉ có một nhãn cuối `T7` hay `T9`, hoặc có các dòng `T0` rồi kết thúc bằng một nhãn `T7` hay `T9` ở bậc lớn hơn. Trường hợp chỉ có một nhãn cuối chính là dạng chuỗi của `GD-08` được giải thích ở phần 6.1; không cần tự thêm sự kiện `T0`.
2. Không có hai sự kiện khác nhau cùng mã giao dịch và cùng bậc. Ngoại lệ duy nhất là một dòng bị lặp **nguyên vẹn cùng mã sự kiện**, được nhận diện là bản in trùng của chính sự kiện đó.
3. Một mã giao dịch không được mang hai nhãn cuối khác nhau. Bậc lớn hơn không cho phép tự ghi đè một nhãn cuối đã mâu thuẫn.
4. Không có `T0` ở bậc lớn hơn nhãn cuối. Nếu gặp, chuỗi vi phạm quy ước của đề và cần tách ra xem xét.
5. Trong chuỗi hợp lệ, dòng có bậc lớn nhất là dòng đại diện. Nếu nó mang `T0`, mã đó **chưa có trạng thái cuối**.

Đây là luật riêng của SX05-V1, không phải đặc tả của bất kỳ cổng thực nào.

## 3. Các đối tượng không được đánh đồng

Một hồ sơ người bệnh giả lập có thể liên quan nhiều lịch hẹn. Một lịch hẹn không phải một lượt khám; một lượt khám có thể tham chiếu nhiều chỉ định. Kết quả là đối tượng riêng, có phiên bản riêng. Mã giao dịch mô hình cũng là một đối tượng riêng trong bài đối chiếu.

| Đối tượng giả lập | Điều nó trả lời | Không được dùng để thay thế |
|---|---|---|
| Hồ sơ `HS-01` | Đang nói tới hồ sơ nào? | Không thay mã giao dịch |
| Lịch hẹn `LH-01` | Đang nói tới lần hẹn nào? | Không chứng minh có lượt khám |
| Lượt khám `LK-01` | Đang nói tới lần tiếp nhận nào? | Không đại diện toàn bộ chỉ định |
| Chỉ định `CD-01` | Dòng nghiệp vụ nào đang được tham chiếu? | Không phải một kết quả |
| Kết quả `KQ-01.v1` | Bản kết quả giả lập và phiên bản nào? | Không quyết định trạng thái chuỗi `GD-01` |
| Giao dịch mô hình `GD-01` | Chuỗi sự kiện nào cần đối chiếu? | Không phải danh tính người bệnh |

Ví dụ bối cảnh riêng của `CD-01`: nó thuộc lượt `LK-01`, được liên kết với hồ sơ `HS-01`; lịch `LH-01` là tham chiếu đặt hẹn của lượt này. Nếu có bản `KQ-01.v2` thay thế bản `KQ-01.v1`, quan hệ phiên bản kết quả phải được lưu riêng. Không sửa `GD-01` chỉ để phản ánh việc xuất hiện phiên bản kết quả mới.

Tương tự, đặt trùng lịch hoặc phát hiện hai hồ sơ có thể trùng không cho phép gộp chuỗi giao dịch mô hình theo tên hay theo hồ sơ. Việc gộp hồ sơ giả lập cần một quy trình phê duyệt riêng và giữ lại ánh xạ trước/sau; bài này không thực hiện thao tác gộp. Một sự kiện hủy dịch vụ hoặc thông tin về bên chịu viện phí cũng không được suy ra từ `T7`, `T9` hay số điểm. Những chủ đề đó nằm ngoài dữ kiện và quyền quyết định của tình huống.

## 4. Hai bảng dữ liệu của tình huống

### 4.1. Bảng A: quan sát nội bộ đã chốt

“Nhãn cuối nội bộ” chỉ là giá trị đang được ghi trong bảng giả lập. Nó là một vế cần đối chiếu, không mặc nhiên đúng.

| Dòng | Mã giao dịch mô hình | Tham chiếu chỉ định | Điểm nội bộ | Nhãn cuối nội bộ |
|---|---|---|---:|---|
| A01 | GD-01 | CD-01 | 8 | T7 |
| A02 | GD-02 | CD-02 | 13 | T9 |
| A03 | GD-03 | CD-03 | 5 | T7 |
| A04 | GD-04 | CD-04 | 3 | ∅ |
| A05 | GD-05 | CD-05 | 2 | T7 |
| A06 | GD-06 | CD-06 | 11 | T9 |
| A07 | GD-07 | CD-07 | 7 | T7 |
| A08 | GD-08 | CD-08 | 4 | T7 |

Trong SX05-V1, mỗi mã giao dịch của bảng A chỉ có một dòng và một tham chiếu chỉ định. Đây là giả định lớp học, không phải quy tắc thiết kế chung cho các hệ thống khác.

### 4.2. Bảng B: sự kiện của hộp dữ liệu mô hình

Thứ tự in bảng được cố ý làm khác thứ tự bậc của `GD-01`. Hai dòng `EV-03` được cố ý in lặp nguyên vẹn.

| Dòng in | Mã sự kiện | Mã giao dịch mô hình | Bậc | Nhãn | Điểm nguồn |
|---|---|---|---:|---|---:|
| B01 | EV-02 | GD-01 | 2 | T7 | 8 |
| B02 | EV-01 | GD-01 | 1 | T0 | 8 |
| B03 | EV-03 | GD-02 | 1 | T9 | 13 |
| B04 | EV-03 | GD-02 | 1 | T9 | 13 |
| B05 | EV-04 | GD-03 | 1 | T9 | 5 |
| B06 | EV-05 | GD-04 | 1 | T0 | 3 |
| B07 | EV-06 | GD-06 | 2 | T7 | 11 |
| B08 | EV-07 | GD-06 | 2 | T9 | 11 |
| B09 | EV-08 | GD-07 | 1 | T7 | 9 |
| B10 | EV-09 | GD-08 | 1 | T7 | 4 |
| B11 | EV-10 | GD-09 | 1 | T9 | 6 |

Bảng B có 11 dòng in nhưng chỉ 10 mã sự kiện phân biệt. Không có sự kiện cho `GD-05`. Có `GD-09` ở bảng B nhưng không có dòng tương ứng ở bảng A. Những điểm này là dữ kiện cố định của đề, không phải lời mời tìm một nguồn khác để lấp chỗ trống.

## 5. Quy trình đối chiếu theo từng mã

### 5.1. Giữ nguyên bằng chứng trước khi kết luận

Người phân tích làm việc với hai bảng của cùng SX05-V1. Dòng in gốc phải còn nhìn thấy được trong kết quả đối chiếu. “Nhận diện bản in trùng” không có nghĩa xóa dấu vết `B04`; kết quả vẫn ghi rằng `B03` và `B04` cùng biểu diễn `EV-03`.

Mỗi nhận định cần trả lời được bốn câu hỏi:

- Đã dùng mã giao dịch nào và phiên bản nguồn nào?
- Những dòng gốc nào là bằng chứng?
- Quy tắc nào cho phép chọn hoặc không chọn một dòng đại diện?
- Kết luận còn hạn chế gì?

### 5.2. Kiểm tra danh tính trước, trạng thái sau

Lập tập mã xuất hiện ở **ít nhất một** trong hai bảng. Với SX05-V1, tập này gồm `GD-01` đến `GD-09`, tức chín mã cần phân loại. Nếu chỉ bắt đầu từ bảng A, người học sẽ bỏ sót `GD-09`.

Với mỗi mã:

1. Xác định có hay không có dòng ở từng bảng. Thiếu một vế là một kết luận riêng, không gán điểm bằng 0 hoặc nhãn mặc định.
2. Kiểm tra một mã sự kiện có bị dùng cho các nội dung khác nhau không. Chỉ coi là bản in trùng khi mã sự kiện và toàn bộ các trường còn lại giống nhau.
3. Nhận diện dòng in trùng nhưng giữ tham chiếu tới tất cả dòng in gốc.
4. Kiểm tra tính hợp lệ của chuỗi theo từ điển và quy tắc SX05-V1. Nếu mâu thuẫn, không bầu chọn một dòng để làm trạng thái cuối.
5. Khi chuỗi hợp lệ, chọn dòng có bậc lớn nhất trong **chính mã đang xét**. Không so bậc giữa hai mã giao dịch khác nhau.
6. Nếu dòng đại diện là `T0`, ghi “chưa có trạng thái cuối”. Nếu là `T7` hoặc `T9`, mới so nhãn cuối và điểm với bảng A.

Không lấy dòng in sau cùng, nhãn có tên dễ hiểu hơn hoặc giá trị giống bảng A hơn để giải quyết một mâu thuẫn nguồn.

### 5.3. Thế nào là “khớp” trong bài?

Một mã chỉ được phân loại **khớp mô hình** khi đồng thời thỏa cả các điều kiện:

- Có dòng nội bộ và có sự kiện nguồn thuộc cùng SX05-V1.
- Không có mâu thuẫn danh tính hoặc chuỗi sự kiện chưa giải thích được.
- Nguồn có một dòng đại diện mang nhãn cuối hợp lệ.
- Nhãn cuối nguồn bằng nhãn cuối nội bộ.
- Điểm của dòng đại diện bằng điểm nội bộ.

“Khớp mô hình” chỉ khẳng định hai vế của bài tập phù hợp theo các điều kiện trên. Nó không phải xác nhận bất kỳ trạng thái thanh toán, quyền lợi, nghĩa vụ hay tình trạng chuyên môn nào ngoài mô hình.

```mermaid
flowchart TD
    A["Chọn một mã trong tập hợp hai bảng"] --> B{"Đủ hai vế?"}
    B -- Không --> C["Ghi thiếu vế và giữ bằng chứng"]
    B -- Có --> D["Nhận diện bản in trùng nguyên vẹn"]
    D --> E{"Chuỗi hợp lệ theo SX05-V1?"}
    E -- Không --> F["Tách ngoại lệ nguồn, không chọn nhãn cuối"]
    E -- Có --> G["Chọn bậc lớn nhất của mã"]
    G --> H{"Nhãn đại diện là nhãn cuối?"}
    H -- Không --> I["Ghi chưa có trạng thái cuối"]
    H -- Có --> J["So nhãn và điểm với bảng A"]
    J --> K["Ghi khớp hoặc loại sai khác cụ thể"]
```

## 6. Sản phẩm mẫu: đi hết tình huống SX05-V1

**Đầu vào:** giữ nguyên hai bảng A/B ở phần 4 và quy tắc của SX05-V1. **Đầu ra:** bộ kết luận cho đủ chín mã, gồm bằng chứng và dòng đại diện nếu đủ điều kiện; bảng độ phủ ở phần 6.3; ghi nhận ngoại lệ và quyền rà soát ở phần 7. Trình tự là chốt phiên bản nguồn, lập tập mã hai bảng, đánh giá từng chuỗi, ghi kết luận rồi bàn giao cho người rà soát độc lập; không có bước sửa bảng nguồn để làm khớp.

### 6.1. Ba mã khớp có bằng chứng khác nhau

**GD-01:** `B01` có bậc 2 và `B02` có bậc 1. Chuỗi theo bậc là `T0` rồi `T7`, hợp lệ. Dòng đại diện là `B01`, mặc dù `B02` được in phía sau. So với `A01`, nhãn cùng là `T7` và điểm cùng là 8. Kết luận: khớp mô hình.

**GD-02:** `B03` và `B04` cùng là `EV-03` và giống toàn bộ các trường. Chúng là hai bản in của một sự kiện, không phải hai sự kiện để đếm điểm hai lần. Dòng đại diện mang `T9`, điểm 13, khớp `A02`. Kết quả giữ cả `B03/B04` làm tham chiếu và ghi rõ cách xử lý bản in trùng.

**GD-08:** Chỉ có một sự kiện `B10`, mang nhãn cuối `T7`, điểm 4. Nó phù hợp với `A08`. Không cần tự thêm một dòng `T0` để hợp thức hóa chuỗi, vì quy ước cho phép một chuỗi có duy nhất một nhãn cuối.

### 6.2. Sáu mã còn lại không được ép thành khớp

| Mã | Bằng chứng | Kết luận trong bài | Điều không được tự làm |
|---|---|---|---|
| GD-03 | A03 là T7; B05 là T9; điểm đều 5 | Lệch nhãn cuối | Không đổi B05 thành T7 chỉ vì A03 đang như vậy |
| GD-04 | A04 là ∅; B06 là T0 | Chưa có trạng thái cuối | Không coi ∅ bằng T0 để kết luận đã khớp cuối |
| GD-05 | Có A05, không có dòng B tương ứng | Thiếu vế nguồn | Không tự tạo một sự kiện T7 |
| GD-06 | B07/B08 cùng bậc 2 nhưng khác sự kiện và khác nhãn cuối | Mâu thuẫn nguồn; chưa chọn được trạng thái cuối đáng tin trong đề | Không ưu tiên B08 vì giống A06, cũng không lấy dòng in sau |
| GD-07 | A07 có 7 điểm; B09 có 9 điểm; cùng T7 | Lệch điểm kiểm thử | Không sửa điểm để làm bảng đẹp hoặc bù bằng một mã khác |
| GD-09 | Có B11, không có dòng A tương ứng | Chỉ có vế nguồn | Không tự gán CD-09 hay gắn vào một hồ sơ bất kỳ |

`GD-06` khác `GD-03`: ở `GD-03`, nguồn tự nó hợp lệ nhưng khác bảng nội bộ; ở `GD-06`, nguồn đã mâu thuẫn ngay trong chính nó. Nếu gọi cả hai là “lệch trạng thái” mà bỏ khác biệt này, người xem sẽ không biết có thể so hai nhãn hay trước hết phải giải thích lại nguồn.

### 6.3. Bản kết luận ở cấp mã

| Nhóm kết luận | Mã | Số mã |
|---|---|---:|
| Khớp mô hình | GD-01, GD-02, GD-08 | 3 |
| Lệch nhãn cuối giữa hai vế | GD-03 | 1 |
| Chưa có trạng thái cuối | GD-04 | 1 |
| Thiếu vế nguồn | GD-05 | 1 |
| Mâu thuẫn nội tại nguồn | GD-06 | 1 |
| Lệch điểm kiểm thử | GD-07 | 1 |
| Chỉ có vế nguồn | GD-09 | 1 |
| Tổng số mã đã được phân loại | GD-01 đến GD-09 | 9 |

Đếm mã, dòng in và sự kiện là ba phép đếm khác nhau: chín mã trong tập hợp hai bảng; 11 dòng in ở bảng B; 10 sự kiện phân biệt ở bảng B. Việc đếm này chỉ kiểm tra độ phủ dữ liệu của bài học, không phải hướng dẫn lập báo cáo kế toán. Không cộng các điểm thành tiền hoặc suy ra trách nhiệm chi trả.

### 6.4. Điểm thiết kế và tiêu chí nghiệm thu sản phẩm mẫu

1. **Dùng tập mã của cả hai bảng:** giữ được `GD-09`, thay vì bỏ mất một ngoại lệ chỉ vì nó không có ở bảng A. Tiêu chí độ phủ là mỗi mã có đúng một kết luận cấp mã, không phải mọi mã đều phải khớp.
2. **Tách dòng in, sự kiện và mã giao dịch:** giữ cả `B03/B04` làm dấu vết nhưng chỉ nhận diện một `EV-03`. Nhờ đó, bản in trùng không bị đánh đồng với hai sự kiện khác nhau ở `GD-06`.
3. **Kiểm tra chuỗi trước khi chọn đại diện:** ngăn việc chọn `B08` chỉ vì nó trùng nhãn nội bộ. Một nguồn mâu thuẫn không cung cấp nhãn cuối đáng tin chỉ bằng cách xếp lại dòng.
4. **Tách bằng chứng và nhận xét:** sửa một kết luận phải tạo phiên bản nhận xét mới, có lý do và người duyệt; SX05-V1 không đổi. Điều này cho phép kiểm tra lại vì sao người học thay đổi cách diễn giải mà không mất nhận xét trước.

| Tiêu chí | Cho trước | Khi | Thì sản phẩm phải ghi |
|---|---|---|---|
| Chọn đại diện đúng bậc | A01, B01, B02 của GD-01 | Kiểm tra chuỗi T0 rồi T7 theo bậc | B01 là đại diện, nhãn T7 và 8 điểm bằng A01; khớp mô hình dù B02 in sau |
| Bản in trùng có dấu vết | A02, B03/B04 cùng EV-03 | So toàn bộ các trường, không chỉ mã giao dịch | Một sự kiện, giữ cả hai tham chiếu dòng; T9 và 13 điểm khớp A02 |
| Chặn nhãn cuối không đủ điều kiện | A04 là ∅; B06 là T0 | Đánh giá điều kiện khớp cuối của GD-04 | Chưa có trạng thái cuối, không đồng nhất ∅ với T0 để kết luận khớp |
| Chặn nguồn mâu thuẫn | A06, B07/EV-06 và B08/EV-07 | Phát hiện cùng bậc 2, khác sự kiện và khác nhãn cuối | Không chọn dòng đại diện; ghi mâu thuẫn nội tại nguồn, không đổi A/B |
| Kiểm tra đủ hai điều kiện so sánh | A07 và B09 cùng T7 | So 7 điểm với 9 điểm | Lệch điểm kiểm thử, không dùng việc cùng nhãn để bỏ qua sai khác |
| Không bịa vế thiếu | GD-05 chỉ có A05; GD-09 chỉ có B11 | Lập tập mã từ cả hai bảng | Hai kết luận riêng: thiếu vế nguồn và chỉ có vế nguồn; không gán 0 điểm, nhãn hay chỉ định mới |

Người rà soát đối chiếu các kết luận với dòng gốc và các tiêu chí này. Nếu bài làm cho `GD-06` là khớp, nhánh ngoại lệ chưa đạt và sản phẩm phải được trả lại để sửa **nhận xét**, không sửa bằng chứng. Rà soát xong chỉ xác nhận tính đúng của bài làm trên SX05-V1, không xác nhận trạng thái thực tế nào bên ngoài đề.

## 7. Kết quả bàn giao và quyền thao tác

### 7.1. Một dòng kết luận cần lưu gì?

Ví dụ ghi nhận cho `GD-06`:

| Trường | Giá trị trong bài |
|---|---|
| Nguồn | SX05-V1 |
| Mã cần đối chiếu | GD-06 |
| Dòng nội bộ | A06 |
| Dòng sự kiện liên quan | B07/EV-06 và B08/EV-07 |
| Dòng đại diện được chấp nhận | Không có |
| Quy tắc bị vi phạm | Hai sự kiện cùng mã, cùng bậc; hai nhãn cuối khác nhau |
| Kết luận | Mâu thuẫn nội tại nguồn |
| Phạm vi kết luận | Chỉ tình huống lớp học, không suy ra trạng thái thực tế |

Nếu người học muốn thay một kết luận đã nộp, ghi một phiên bản nhận xét mới, lý do và người duyệt, thay vì xóa nhận xét cũ. Những bảng nguồn SX05-V1 vẫn giữ nguyên. Một bộ dữ liệu giả lập được giảng viên sửa sau đó phải mang phiên bản nguồn khác; kết luận mới không được viết như thể nó đã được rút ra từ SX05-V1.

### 7.2. Phân quyền lớp học

| Vai trò | Được làm | Không được làm |
|---|---|---|
| Người học phân tích vận hành | Đọc các mã giả cần thiết; lập kết luận và dẫn dòng nguồn | Sửa dữ liệu gốc, tự gán danh tính hoặc tự tuyên bố nghĩa vụ thực tế |
| Người rà soát độc lập | Đọc bằng chứng cùng phiên bản; ghi nhận đồng ý hoặc chỉ ra quy tắc áp dụng sai | Chọn nhãn theo cảm tính hoặc bỏ ngoại lệ để đạt tỷ lệ khớp cao |
| Giảng viên quản lý đề | Giải thích quy ước; phát hành phiên bản dữ liệu giả lập mới nếu cần | Âm thầm sửa SX05-V1 trong khi vẫn yêu cầu dùng kết quả cũ |
| Người xem kết quả lớp học | Xem kết luận và phạm vi của nó theo quyền được giao | Đòi thêm dữ liệu người bệnh, chuyên môn hoặc thông tin chi trả không có trong bài |

Một mã `GD-xx` không tự cấp quyền xem hồ sơ, lịch hẹn hay kết quả. Đủ quyền đọc bảng đối chiếu không đồng nghĩa đủ quyền truy cập những đối tượng nghiệp vụ khác. Bài chỉ cần mã giả và tham chiếu tối thiểu để kiểm tra quan hệ, không cần nội dung chuyên môn của kết quả.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả trong SX05-V1 | Cách sửa cụ thể |
|---|---|---|
| Dòng cuối bảng là trạng thái cuối | Nhầm thứ tự in với bậc, khiến GD-01 bị chọn sai thành T0 | Nhóm theo mã, kiểm tra chuỗi rồi chọn bậc lớn nhất: GD-01 chọn B01, không chọn B02 |
| Nhãn cuối chắc chắn nói về tiền | Nhãn chỉ có nghĩa do đề định nghĩa | Viết “đóng nhánh 7/9 của mô hình”, không diễn dịch thêm |
| Bản in trùng làm tăng điểm | Hai dòng giống nhau vẫn là một sự kiện; đếm theo dòng in làm sai bản chất bằng chứng | Với GD-02, dẫn cả B03/B04 nhưng nhận diện một EV-03, so 13 với 13 thay vì đếm điểm hai lần |
| Cùng nhãn là đủ khớp | GD-07 cùng T7 nhưng khác điểm; bỏ so điểm làm mất ngoại lệ | Kiểm tra toàn bộ điều kiện: A07 có 7, B09 có 9 nên ghi lệch điểm kiểm thử |
| Cùng điểm cho phép bỏ qua nhãn | GD-03 cùng 5 điểm nhưng khác nhánh cuối | Ghi lệch nhãn, không lấy điểm làm bằng chứng thay thế |
| Hai nhãn cuối mâu thuẫn thì chọn nhãn giống bảng A | Làm vậy dùng vế cần kiểm tra để hợp thức hóa nguồn | Giữ GD-06 ở nhóm mâu thuẫn nguồn |
| Thiếu dòng tương ứng nghĩa là không có đối tượng | Đề chỉ cho thấy thiếu bằng chứng ở một vế | Ghi thiếu vế, không tuyên bố đối tượng chưa từng tồn tại |
| Khớp theo tên người bệnh sẽ tiện hơn | Một hồ sơ có thể có nhiều đối tượng và nhiều mã; cách ghép này làm lẫn các chuỗi độc lập | Dùng đúng mã trong SX05-V1, giữ các quan hệ riêng; không tìm thêm dữ liệu danh tính ngoài đề |
| Một mã khớp có thể bù cho mã lệch khác | Mỗi kết luận phải có bằng chứng theo từng mã | Không gộp điểm hoặc trao đổi nhãn giữa các mã |

## Bài thực hành

Năm bài dưới đây độc lập, tăng từ chọn bằng chứng đến tổng hợp sản phẩm. Mỗi bài đều dùng đúng SX05-V1 ở phần 2 và 4, không cần kết quả bài trước. Không thay số liệu, không tạo nhãn mới; có thể che phần sản phẩm mẫu trước khi tự giải.

1. **Chọn đại diện:** Dùng A01, B01 và B02. Một bạn chọn B02 cho GD-01 vì được in sau B01. Viết một dòng kết luận gồm quy tắc bị áp dụng sai, dòng đại diện đúng, nhãn/điểm và kết quả so với A01.
2. **Phân biệt hai kiểu lặp:** Dùng A02, B03/B04 và A06, B07/B08. Lập hai dòng đối chiếu GD-02 và GD-06, mỗi dòng nêu số sự kiện phân biệt, tính hợp lệ chuỗi, dòng đại diện nếu có và kết luận. Giải thích vì sao không được coi cả hai là cùng một loại “dòng trùng”.
3. **Nhánh chưa có trạng thái cuối:** Dùng A04 và B06. Một bạn ghi GD-04 đã khớp vì cả hai vế đều “chưa xong”. Viết nhận xét sửa gồm ý nghĩa ∅, ý nghĩa T0, điều kiện khớp còn thiếu và kết luận phù hợp.
4. **Thiếu một vế và giới hạn truy cập:** Dùng B11 và toàn bộ tập mã bảng A. Viết nhận xét ngắn cho GD-09 gồm phiên bản nguồn, bằng chứng có/thiếu, kết luận và điều không được tự gán. Nêu một quyền người học có và một quyền không có khi lập nhận xét này; không gán mã chỉ định hoặc người bệnh.
5. **Tổng hợp có thể rà soát:** Chỉ dùng hai bảng A/B của SX05-V1, lập bảng chín dòng cho GD-01 đến GD-09. Mỗi dòng gồm mã, dòng bằng chứng, dòng đại diện nếu hợp lệ, có hay không nhãn cuối đủ điều kiện và loại kết luận. Kèm phép kiểm độ phủ số mã/dòng in/sự kiện, rồi nêu cách thay một nhận xét sai đã nộp mà không sửa nguồn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **GD-01:** Thứ tự in không phải thứ tự bậc. B02/EV-01 là T0, bậc 1; B01/EV-02 là T7, bậc 2. Chuỗi hợp lệ nên đại diện là B01; T7 và 8 điểm bằng A01, kết luận khớp mô hình. Sửa nhận xét chọn B02, không đảo hay sửa dòng nguồn.
2. **GD-02:** B03/B04 cùng EV-03, mọi trường giống nhau nên có một sự kiện phân biệt; chuỗi hợp lệ, đại diện EV-03 được in ở cả B03/B04; T9 và 13 điểm bằng A02, khớp mô hình. **GD-06:** B07/EV-06 và B08/EV-07 là hai sự kiện phân biệt, cùng bậc 2 nhưng khác nhãn cuối, chuỗi không hợp lệ; không chấp nhận đại diện, kết luận mâu thuẫn nội tại nguồn. Không lấy B08 chỉ vì T9 giống A06: đó là dùng vế cần kiểm tra để hợp thức hóa nguồn.
3. **GD-04:** ∅ chỉ là bảng A chưa ghi nhãn cuối, không phải tên khác của T0. B06/EV-05 là T0, 3 điểm và là dòng đại diện của chuỗi hợp lệ nhưng không phải nhãn cuối. Thiếu nhãn cuối đủ điều kiện nên ghi “chưa có trạng thái cuối”; việc cả hai vế được mô tả bằng từ “chưa” không đáp ứng điều kiện khớp cuối.
4. **GD-09:** “Nguồn SX05-V1; có B11/EV-10, T9, 6 điểm; không có dòng mang GD-09 ở bảng A. Kết luận: chỉ có vế nguồn, chưa có vế nội bộ để so khớp; không tự gán chỉ định hoặc người bệnh.” Người học được đọc mã giả và ghi kết luận dẫn nguồn trong phạm vi được giao, không được sửa A/B hoặc mở rộng quyền sang hồ sơ người bệnh. Nhãn cuối ở B11 không tự tạo ra vế nội bộ đang thiếu.
5. **Bảng tổng hợp:** “Có nhãn cuối” dưới đây chỉ đánh giá nguồn của đúng mã, không đồng nghĩa đã khớp hai vế.

| Mã | Dòng bằng chứng | Đại diện nguồn | Có nhãn cuối nguồn đủ điều kiện? | Kết luận |
|---|---|---|---|---|
| GD-01 | A01; B01/B02 | B01/EV-02 | Có, T7 | Khớp mô hình |
| GD-02 | A02; B03/B04 | EV-03, cả hai bản in | Có, T9 | Khớp mô hình |
| GD-03 | A03; B05 | B05/EV-04 | Có, T9 | Lệch nhãn cuối với A03 là T7 |
| GD-04 | A04; B06 | B06/EV-05 | Không, T0 chưa phải nhãn cuối | Chưa có trạng thái cuối |
| GD-05 | A05; không có B tương ứng | Không có | Không có bằng chứng nguồn | Thiếu vế nguồn |
| GD-06 | A06; B07/B08 | Không chấp nhận | Không, các nhãn cuối mâu thuẫn | Mâu thuẫn nội tại nguồn |
| GD-07 | A07; B09 | B09/EV-08 | Có, T7 | Lệch điểm kiểm thử: 7 so với 9 |
| GD-08 | A08; B10 | B10/EV-09 | Có, T7 | Khớp mô hình |
| GD-09 | Không có A tương ứng; B11 | B11/EV-10 | Có, T9; thiếu vế nội bộ để so | Chỉ có vế nguồn |

   Kiểm độ phủ: 9 mã được phân loại đúng một lần; bảng B có 11 dòng in nhưng 10 sự kiện phân biệt vì EV-03 được in hai lần. Có 3 mã khớp và 6 mã thuộc các loại còn lại. Nếu sửa một nhận xét sai, giữ nhận xét cũ, ghi bản nhận xét mới kèm lý do, bằng chứng SX05-V1 và người duyệt; không sửa SX05-V1 hoặc biến bản nhận xét mới thành sự kiện nguồn. Phép đếm này kiểm tra độ phủ chứ không thay thế việc kiểm từng dòng bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. “Bậc” có phải thời gian toàn cục để so GD-01 với GD-06 không? Vì sao?
2. Vì sao không cần tự thêm T0 trước sự kiện duy nhất của GD-08?
3. Khác biệt quan trọng giữa “nguồn hợp lệ nhưng lệch nhãn nội bộ” và “nguồn tự mâu thuẫn” là gì?
4. Nếu các điểm của một mã bằng nhau, có được bỏ qua khác biệt T7/T9 không? Vì sao?
5. SX05-V1 không còn sự kiện sẽ đến sau. Cụm “chưa có trạng thái cuối” có cho phép hứa rằng chờ thêm sẽ có nhãn cuối không?
6. Biết mã GD-01 hoặc được đọc bảng đối chiếu có đủ để xem KQ-01.v1 và suy ra bên chịu viện phí không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Bậc là thứ tự do đề gán trong chuỗi của từng mã, không phải thời gian; so bậc giữa hai mã khác nhau không giúp chọn đại diện của một mã.
2. Quy ước cho phép chuỗi có duy nhất một nhãn cuối. B10/EV-09 mang T7, 4 điểm đã là chuỗi hợp lệ; thêm một T0 là tự tạo bằng chứng không có trong nguồn đóng.
3. Với nguồn hợp lệ, có thể chọn đại diện rồi xác định khác biệt giữa hai vế, như GD-03. Với nguồn tự mâu thuẫn, như GD-06, chưa thể chấp nhận đại diện; phải ghi ngoại lệ nguồn thay vì gọi đó chỉ là lệch giữa hai bảng.
4. Không. Khớp đòi hỏi cả nhãn cuối lẫn điểm bằng nhau sau khi đủ điều kiện nguồn. GD-03 cùng 5 điểm vẫn lệch nhãn T7/T9; điểm không thay thế nghĩa của nhãn.
5. Không. Đó là giới hạn bằng chứng trong SX05-V1 đã chốt, không dự báo một sự kiện mới. Bài làm kết thúc bằng kết luận chưa có trạng thái cuối, không bằng cam kết chờ một nguồn ngoài đề.
6. Không. Mã giao dịch, phiên bản kết quả và quyền đọc là các khái niệm riêng; quyền đọc bảng mã giả không cấp quyền đọc hồ sơ hay kết quả. T7/T9 và điểm kiểm thử cũng không xác định bên chịu viện phí hoặc nghĩa vụ thực tế.

</details>

## Checklist nghiệm thu

- [ ] Ghi đúng SX05-V1 và giữ nguyên từ điển T0/T7/T9, điểm không quy đổi, bảng A/B.
- [ ] Bao phủ đủ GD-01 đến GD-09 từ tập mã hai bảng, mỗi mã có đúng một kết luận cấp mã.
- [ ] Dẫn được dòng A/B và mã sự kiện cho từng nhận định, ghi rõ khi thiếu một vế.
- [ ] Phân biệt 11 dòng in với 10 sự kiện nguồn, giữ B03/B04 cùng tham chiếu tới EV-03.
- [ ] Chọn đại diện GD-01 theo bậc trong chuỗi hợp lệ, không theo thứ tự in.
- [ ] Giữ GD-04 ở nhóm chưa có trạng thái cuối, không coi ∅ tương đương T0.
- [ ] Không chấp nhận đại diện cho GD-06 và không sửa nguồn để chọn T9 giống A06.
- [ ] Kiểm cả nhãn và điểm, giữ riêng lệch nhãn GD-03 với lệch điểm GD-07.
- [ ] Không tự thêm vế thiếu cho GD-05/GD-09, không gán thêm chỉ định hoặc danh tính.
- [ ] Giữ nhận xét cũ khi sửa kết luận, ghi lý do, bằng chứng và người duyệt cho bản mới.
- [ ] Phân quyền đọc, ghi nhận xét và rà soát riêng; không mở rộng sang hồ sơ hoặc kết quả ngoài đề.
- [ ] Chỉ khẳng định tính khớp mô hình; không quy điểm thành tiền, diễn giải nhãn thành nghĩa vụ thực tế hay đề xuất thao tác cổng thật.

## 8. Ranh giới cần giữ khi kết thúc bài

Kết quả của bài là một bảng phân loại có thể kiểm tra lại trên SX05-V1: ba mã khớp mô hình, sáu mã thuộc những nhóm còn lại và không mã nào bị bỏ qua. Nó không phải một hướng dẫn xử lý cổng thật hay quyết định thu, chi, hoàn, phân bổ viện phí hoặc quyền lợi của bất kỳ bên nào.

Giữ riêng ba tầng: **đối tượng nghiệp vụ y tế**, **chuỗi sự kiện giả lập** và **kết luận đối chiếu**. Có quan hệ tham chiếu giữa chúng không có nghĩa được đổi trạng thái của tầng này chỉ vì tầng khác thay đổi. Khi bằng chứng không đủ hoặc mâu thuẫn, một kết luận nêu đúng giới hạn có giá trị hơn một nhãn “khớp” không chứng minh được.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây chỉ hỗ trợ khái niệm chuyển giao về xuất xứ dữ liệu, phiên bản và dấu vết rà soát. SX05-V1 là nguồn duy nhất cho mã, nhãn, điểm và luật chọn dòng đại diện của bài; không nguồn nào dưới đây định nghĩa T0/T7/T9 hay xác nhận mô hình này là quy trình của một cổng thực.

1. [HL7 FHIR R4 — Provenance, Scope and Usage; Boundaries and Relationships](https://hl7.org/fhir/R4/provenance.html): Tra cứu cách gắn nguồn gốc, hoạt động và tác nhân với một phiên bản dữ liệu, để phân biệt bằng chứng nguồn với nhận xét về bằng chứng.
2. [HL7 FHIR R4 — AuditEvent, Background and Context](https://hl7.org/fhir/R4/auditevent.html): Tra cứu khái niệm bản ghi sự kiện phục vụ rà soát và bảo toàn dấu vết; không dùng quy tắc sự kiện của tài liệu này thay quy tắc bản in trùng riêng của SX05-V1.
3. [W3C — PROV-Overview, Introduction](https://www.w3.org/TR/prov-overview/): Tra cứu tổng quan về thực thể, hoạt động, tác nhân, khả năng truy nguyên và phiên bản; dùng để giải thích vì sao kết luận cần chỉ rõ nguồn và cách tạo ra nó.
