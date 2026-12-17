# Đối chiếu tổng thu, tổng hoàn và số phân bổ vào tài khoản viện phí

> **Trọng tâm bài học:** Đối chiếu một tập điểm mô phỏng từ danh sách nguồn đến từng thẻ và ô đích gắn với lượt khám giả lập, thay vì chỉ so hai tổng. **Nguyên tắc cốt lõi:** Chỉ kết luận khớp khi phạm vi, danh tính, phiên bản, dấu điểm và liên kết đều có bằng chứng; hai tổng bằng nhau không thay thế được đường truy nguyên.

## Mục tiêu học tập

- Xác định đủ mã bộ dữ liệu, ảnh chụp, danh sách thành viên và phiên bản hiện hành trước khi tính tổng.
- Tính chính xác T, H, N, G, chênh lệch và các tổng theo ô đích bằng điểm không quy đổi.
- Truy nguyên từng thẻ qua mã nguồn và mã lượt khám về ô đích được đề chỉ định.
- Phân loại ít nhất năm kiểu sai lệch mà không sửa dữ kiện do giảng viên cung cấp.
- Viết bảng tiêu chí nghiệm thu và kết luận phân biệt số học khớp, liên kết khớp và chưa đủ dữ kiện.

## 1. Phạm vi bài học và cách đọc các thuật ngữ

Bài thuộc chương **Đối soát thu ngân**, trong nội dung phân tích nghiệp vụ vận hành cơ sở y tế. Trọng tâm là kiểm tra tính nhất quán của dữ liệu: các dòng đầu vào, các tổng được tính từ chúng và liên kết về đúng đối tượng nghiệp vụ giả lập.

> Toàn bộ ví dụ là bộ dữ liệu lớp học do giảng viên tạo. Đơn vị duy nhất là **điểm mô phỏng không quy đổi**; điểm không đại diện cho tiền, giá dịch vụ hay quyền lợi của bất kỳ bên nào. Mọi mã trong bài đều là mã giả lập, không mang thông tin người thật. Bài không hướng dẫn thu, hoàn, thanh toán, hạch toán hoặc phân bổ thực tế; không xác định nghĩa vụ tài chính, không sử dụng tỷ lệ hay đơn giá và không đưa ra hướng dẫn pháp lý hoặc lâm sàng.

Để giữ liên hệ với tên đề bài nhưng không biến bài tập thành hướng dẫn nghiệp vụ tài chính, sử dụng quy ước sau:

| Thuật ngữ trong đề bài | Ý nghĩa duy nhất trong bài tập |
|---|---|
| “Tổng thu” | Tổng điểm của những dòng có nhãn `THU_GIA_LAP` trong tập đầu vào được giao |
| “Tổng hoàn” | Tổng điểm của những dòng có nhãn `HOAN_GIA_LAP` trong cùng tập đầu vào |
| “Số phân bổ” | Tổng có dấu của các thẻ gắn nhãn do giảng viên cung cấp để luyện kiểm tra liên kết; người học không thực hiện phân bổ |
| “Tài khoản viện phí” | Một ô đích mô phỏng có mã riêng, gắn với một lượt khám giả lập; không phải tài khoản thật hoặc nơi lưu giữ giá trị |
| “Đối chiếu” | So sánh phép cộng, thành viên của tập dữ liệu và đường truy nguyên giữa các mã |

Những quy ước này chỉ áp dụng cho bài tập. Không dùng công thức điểm bên dưới để suy diễn cách một cơ sở y tế xử lý tài chính ngoài thực tế.

Vấn đề cần giải quyết là: **hai báo cáo cùng có tổng 600 điểm vẫn có thể đang gắn dòng dữ liệu vào hai lượt khám khác nhau**. Vì vậy, kết luận cần đi từ tổng xuống từng mã nguồn và từng liên kết, thay vì dừng ở một con số bằng nhau.

Sau khi học, người đọc có thể:

- Chỉ ra tập dòng và phiên bản đã tạo nên một tổng điểm.
- Tính riêng hai tổng đầu vào, hiệu của chúng và tổng thẻ gắn nhãn.
- Phân biệt sai phép cộng, thiếu dòng, lặp dòng và sai ô đích.
- Viết kết luận có giới hạn: khớp về số học, khớp về liên kết hay chưa đủ dữ kiện.

## 2. Các đối tượng cần phân biệt trước khi cộng

Trong mô hình lớp học, một hồ sơ người bệnh có thể liên quan đến nhiều lịch hẹn và nhiều lượt khám. Mỗi lượt khám lại có thể liên quan đến nhiều chỉ định; kết quả là đối tượng riêng và có thể có nhiều phiên bản. Đây là quan hệ được quy định cho bộ đề, không phải mô tả bắt buộc của mọi hệ thống y tế.

| Đối tượng giả lập | Câu hỏi đối tượng trả lời | Điều không được suy ra |
|---|---|---|
| Hồ sơ người bệnh | Các đối tượng trong bộ đề đang quy về hồ sơ nào? | Cùng hồ sơ không có nghĩa cùng lượt khám |
| Lịch hẹn | Dòng đặt lịch đang nói đến cuộc hẹn nào? | Hai dòng lịch hẹn không tự tạo thành hai dòng điểm |
| Lượt khám | Đối tượng lượt nào làm ngữ cảnh của các liên kết trong đề? | Đổi liên kết hồ sơ không tự đổi giá trị điểm |
| Chỉ định dịch vụ | Đối tượng yêu cầu dịch vụ giả lập nào được tham chiếu? | Trạng thái hủy không tự sinh dòng `HOAN_GIA_LAP` |
| Kết quả | Phiên bản kết quả nào gắn với chỉ định? | Một phiên bản kết quả mới không tự sinh dòng điểm mới |
| Ô đích mô phỏng | Nhãn đích nào đang gắn với lượt khám giả lập? | Đây không phải tài khoản thật hoặc căn cứ xác định bên chịu phí |

Ví dụ, giảng viên cho sẵn liên kết:

```text
Hồ sơ Q4N7
  └── Lịch hẹn F8C2
       └── Lượt khám V3N8
            ├── Chỉ định P6J4
            │    └── Kết quả T3R8, phiên bản 1 và 2
            └── Ô đích mô phỏng U8J3
```

Hai phiên bản của `T3R8` cùng thuộc một đối tượng kết quả. Nếu đề chỉ định phiên bản 2 là phiên bản hiện hành, phiên bản 1 vẫn có thể xuất hiện trong lịch sử nhưng không trở thành kết quả thứ hai hoặc sự kiện điểm thứ hai.

Tương tự, nếu `Q4N7` và một hồ sơ khác được giảng viên đánh dấu là trùng, người học chỉ đọc bảng ánh xạ giả lập đã được giảng viên duyệt. Bài không yêu cầu thực hiện gộp hồ sơ. Các mã lịch hẹn, lượt khám, chỉ định, kết quả và dòng điểm vẫn phải truy nguyên được, thay vì bị cộng lại chỉ vì xuất hiện dưới cùng một hồ sơ.

## 3. Chốt hợp đồng dữ liệu của bài tập

Một tổng chỉ có thể so sánh với tổng khác khi hai bên nói về cùng phạm vi. Trong bài này, phạm vi được xác định bằng **mã bộ dữ liệu**, **mã ảnh chụp dữ liệu** và **danh sách mã dòng được tính**. “Ảnh chụp” là bản dữ liệu cố định dùng cho một lần làm bài, không phải ảnh chụp màn hình.

### 3.1. Những thông tin cần có

| Thành phần | Quy định của bộ đề |
|---|---|
| Mã bộ dữ liệu | Nhận diện tình huống độc lập, không cộng với tình huống khác |
| Mã ảnh chụp | Chỉ định tập dòng đã cố định cho lần đối chiếu |
| Mã dòng nguồn | Định danh duy nhất của một sự kiện điểm giả lập |
| Nhãn loại | Chỉ nhận `THU_GIA_LAP` hoặc `HOAN_GIA_LAP` trong bài này |
| Điểm | Số nguyên dương, đơn vị điểm không quy đổi |
| Mã tham chiếu | Với dòng `HOAN_GIA_LAP`, chỉ ra dòng nguồn liên quan theo bộ đề |
| Mã lượt khám | Liên kết nghiệp vụ giả lập được giảng viên cho sẵn |
| Mã thẻ | Định danh duy nhất của một thẻ gắn nhãn mô phỏng |
| Mã ô đích | Đích liên kết được ghi trong thẻ |
| Phiên bản | Phân biệt bản hiện hành với lịch sử của cùng một dòng hoặc thẻ |

Bài tập quy định mỗi dòng nguồn có đúng một thẻ hiện hành, mang cùng độ lớn điểm. Dấu của thẻ do loại dòng nguồn quyết định: `THU_GIA_LAP` mang dấu cộng, `HOAN_GIA_LAP` mang dấu trừ. Đây là quy tắc của mô hình lớp học đơn giản, không phải quy tắc áp dụng cho hệ thống tài chính thật.

### 3.2. Ba ranh giới cần giữ riêng

**Thành viên của tập:** Dòng có thuộc ảnh chụp được giao không? Dòng nằm trong bản xuất khác chưa chắc thuộc tập cần tính.

**Danh tính:** Hai lần nhìn thấy cùng mã và cùng phiên bản có phải hai bản sao của một dòng không? Số dòng hiển thị không đủ để kết luận có thêm sự kiện.

**Phiên bản:** Cùng mã nhưng khác phiên bản là lịch sử hay hai sự kiện độc lập? Chỉ dùng phiên bản được đề chỉ định là hiện hành; giữ phiên bản cũ làm đường truy nguyên, không cộng tất cả phiên bản.

Nếu cùng một mã và cùng phiên bản xuất hiện với hai giá trị khác nhau, dữ kiện đang mâu thuẫn. Người học ghi rõ hai vị trí và xin giảng viên làm rõ, không tự chọn giá trị thuận tiện để hai tổng bằng nhau.

## 4. Các đẳng thức của mô hình điểm

Đặt:

- `T`: tổng điểm các dòng `THU_GIA_LAP` được tính.
- `H`: tổng điểm các dòng `HOAN_GIA_LAP` được tính.
- `N`: hiệu điểm `T − H`.
- `G`: tổng có dấu của các thẻ gắn nhãn hiện hành.
- `G[k]`: tổng có dấu của các thẻ thuộc ô đích `k`.

Quan hệ số học của bộ đề:

```text
N = T − H
G = tổng các G[k]
Chênh lệch tổng = N − G
```

Theo quy định mỗi dòng có đúng một thẻ khớp, kết quả mong đợi là:

```text
N = G
```

Điều kiện này chỉ là một tầng kiểm tra. Với từng dòng nguồn còn phải kiểm tra:

```text
Một mã nguồn trong tập được tính
  → đúng một thẻ hiện hành
  → đúng độ lớn điểm và đúng dấu
  → đúng ô đích theo bảng liên kết được giao
```

Do vậy, `N − G = 0` không tự chứng minh toàn bộ bài tập đã khớp. Hai thẻ có thể bị gắn nhầm ô đích mà tổng chung vẫn giữ nguyên. Ngược lại, nếu tổng khác nhau, chưa thể kết luận nguyên nhân là thiếu điểm; trước hết phải kiểm tra phạm vi, mã dòng, phiên bản và liên kết.

## 5. Sản phẩm mẫu: ca xuyên suốt ảnh chụp A6K9

### 5.1. Dữ kiện đầu vào

Bộ dữ liệu `W2D8`, ảnh chụp `A6K9`, gồm đúng năm dòng nguồn hiện hành dưới đây. Tất cả đều là phiên bản 1. Các điểm được giảng viên gán trực tiếp, không được tính từ giá, tỷ lệ hoặc đơn vị tiền tệ.

| Mã dòng nguồn | Nhãn loại | Điểm | Tham chiếu dòng nguồn | Lượt khám giả lập |
|---|---|---:|---|---|
| X7K2 | `THU_GIA_LAP` | 300 | Không có | V3N8 |
| M4V8 | `THU_GIA_LAP` | 220 | Không có | B6H4 |
| R9P5 | `THU_GIA_LAP` | 180 | Không có | L2W7 |
| C3D6 | `HOAN_GIA_LAP` | 80 | X7K2 | V3N8 |
| Z5T9 | `HOAN_GIA_LAP` | 20 | M4V8 | B6H4 |

Trong bộ đề, hai dòng mang nhãn `HOAN_GIA_LAP` chỉ là dữ kiện để luyện phép trừ và truy nguyên. Chúng không biểu thị một yêu cầu thực hiện hoàn trả.

Bảng liên kết do giảng viên cung cấp:

| Lượt khám giả lập | Ô đích mô phỏng |
|---|---|
| V3N8 | U8J3 |
| B6H4 | E2Q6 |
| L2W7 | N7A4 |

Năm thẻ gắn nhãn hiện hành được giao để đối chiếu:

| Mã thẻ | Mã nguồn | Ô đích ghi trên thẻ | Điểm có dấu | Phiên bản |
|---|---|---|---:|---:|
| K6M3 | X7K2 | U8J3 | +300 | 1 |
| D9F2 | M4V8 | E2Q6 | +220 | 1 |
| H4W7 | R9P5 | N7A4 | +180 | 1 |
| J2C8 | C3D6 | U8J3 | −80 | 1 |
| P5L6 | Z5T9 | E2Q6 | −20 | 1 |

Không có dòng hoặc thẻ nào khác trong ảnh chụp `A6K9`. Cả ba ô đích đều là ô lớp học; không có số tài khoản, danh tính người bệnh, dữ liệu thanh toán hoặc thông tin nhạy cảm.

### 5.2. Đối chiếu tổng

```text
T = 300 + 220 + 180 = 700 điểm
H = 80 + 20 = 100 điểm
N = 700 − 100 = 600 điểm
```

Tổng theo ô đích:

```text
G[U8J3] = 300 − 80 = 220 điểm
G[E2Q6] = 220 − 20 = 200 điểm
G[N7A4] = 180 = 180 điểm

G = 220 + 200 + 180 = 600 điểm
N − G = 600 − 600 = 0 điểm
```

Ở tầng tổng, hai phía bằng nhau. Để kết luận về liên kết, cần tiếp tục đối chiếu năm mã nguồn với năm thẻ.

### 5.3. Đối chiếu thành viên và đường truy nguyên

| Mã nguồn | Kiểm tra thẻ | Kiểm tra điểm | Kiểm tra đích |
|---|---|---|---|
| X7K2 | Có đúng K6M3 hiện hành | `+300` khớp loại và độ lớn | V3N8 → U8J3 khớp |
| M4V8 | Có đúng D9F2 hiện hành | `+220` khớp | B6H4 → E2Q6 khớp |
| R9P5 | Có đúng H4W7 hiện hành | `+180` khớp | L2W7 → N7A4 khớp |
| C3D6 | Có đúng J2C8 hiện hành | `−80` khớp | V3N8 → U8J3 khớp; tham chiếu X7K2 tồn tại |
| Z5T9 | Có đúng P5L6 hiện hành | `−20` khớp | B6H4 → E2Q6 khớp; tham chiếu M4V8 tồn tại |

Không còn thẻ nào nằm ngoài năm mã nguồn. Đây là kiểm tra ngược cần thiết: chỉ hỏi “mỗi nguồn có thẻ chưa?” có thể bỏ sót một thẻ thừa không tham chiếu tới nguồn nào trong tập.

```mermaid
flowchart LR
    A[Ảnh chụp A6K9] --> B[Năm mã nguồn hiện hành]
    B --> C[T bằng 700; H bằng 100]
    C --> D[N bằng 600]
    B --> E[Năm thẻ hiện hành]
    E --> F[Kiểm tra mã nguồn, dấu, điểm và ô đích]
    F --> G[G bằng 600]
    D --> H[So sánh tổng và liên kết]
    G --> H
```

Kết luận phù hợp:

> Trong bộ dữ liệu W2D8, ảnh chụp A6K9, năm dòng nguồn và năm thẻ hiện hành khớp về thành viên, độ lớn điểm, dấu và ô đích. T = 700, H = 100, N = G = 600 điểm không quy đổi. Kết luận chỉ áp dụng cho bộ dữ liệu lớp học này.

Không đổi kết luận đó thành “đã thu đủ”, “đã hoàn xong” hoặc “mọi bên đã hoàn thành trách nhiệm”. Dữ liệu điểm không chứng minh bất kỳ việc thực hiện nào ngoài bài tập.

### 5.4. Các lựa chọn thiết kế và lý do

1. **Định danh phạm vi trước tổng:** Bản giải luôn ghi W2D8/A6K9 và đúng năm nguồn hiện hành. Nhờ đó, người đọc có thể tái lập phép cộng, không vô tình trộn một bản đề khác có cùng tổng 600.
2. **Kiểm tra hai chiều giữa nguồn và thẻ:** Bảng mục 5.3 kiểm tra mỗi nguồn có đúng một thẻ, rồi kiểm tra mọi thẻ đều thuộc tập nguồn. Chiều ngược phát hiện thẻ thừa mà danh sách nguồn tự nó không chỉ ra được.
3. **Tách số học khỏi liên kết:** T và H được tính từ nguồn; G tính riêng từ thẻ; ô đích được kiểm tra qua lượt khám. Không dùng việc hai tổng bằng nhau để tự chứng thực cho bảng liên kết đang cần kiểm tra.
4. **Giữ bản đề bất biến:** Ghi nhận sai lệch không phải quyền sửa ô đích. Khi cần giải thích lịch sử, bản giải dẫn phiên bản do giảng viên chỉ định; điều này giữ được chứng cứ ban đầu và tránh cộng lặp.

### 5.5. Bộ tiêu chí nghiệm thu của sản phẩm mẫu

Sản phẩm bàn giao của người học là **bảng tổng mục 5.2 + bảng từng mã mục 5.3 + kết luận có phạm vi**, không phải một thao tác trên tài khoản. Bảng sau là bộ kiểm tra đầu vào–đầu ra dùng để chấm bản giải; các biến thể là những nhánh độc lập từ A6K9.

| Mã tiêu chí | Cho trước (Given) | Khi kiểm tra (When) | Kết quả bản giải phải ghi (Then) |
|---|---|---|---|
| TC1 | Toàn bộ A6K9 gốc | Tính riêng nguồn và thẻ | T = 700, H = 100, N = G = 600; ba ô đích lần lượt 220, 200, 180 điểm |
| TC2 | A6K9 gốc và bảng liên kết được cho | Truy nguyên đủ năm nguồn và năm thẻ hai chiều | Không nguồn thiếu thẻ, không thẻ thừa; dấu, độ lớn và đích đều khớp; kết luận chỉ cho W2D8/A6K9 |
| TC3 | Biến thể J2C8 ghi E2Q6 như mục 6.3 | So đường C3D6 → V3N8 → U8J3 | Số học vẫn khớp 600 nhưng liên kết không đạt; nêu J2C8 và giữ nguyên dữ kiện |
| TC4 | Biến thể thiếu P5L6 như mục 6.2 | Đối chiếu Z5T9 với danh sách thẻ | G = 620, N − G = −20; ghi thiếu thẻ trong bản đang đọc, không suy diễn hoạt động ngoài lớp học |
| TC5 | Hai bản có mã ảnh chụp khác nhau | Kiểm tra điều kiện bắt đầu so sánh | Ghi chưa thống nhất phạm vi; không ghép dòng để tạo một tổng thay thế |
| TC6 | Lịch sử một thẻ có nhiều phiên bản nhưng đề chưa chỉ định bản hiện hành | Kiểm tra tính đầy đủ của dữ kiện | Ghi chưa đủ dữ kiện phiên bản và nêu câu hỏi cho giảng viên; không tự chọn số phiên bản lớn nhất |

TC3 là nhánh ngoại lệ quan trọng: nếu bản giải chỉ ghi chênh lệch bằng 0 thì chưa đạt, dù phép cộng chính xác. TC5 và TC6 là trường hợp biên về khả năng kết luận, không phải lý do để tự điền dữ kiện thiếu.

## 6. Những nhánh sai lệch cần phân biệt

Các nhánh dưới đây độc lập với nhau. Mỗi nhánh bắt đầu từ ảnh chụp gốc `A6K9`; không cộng dồn tác động của nhiều nhánh.

### 6.1. Thấy cùng một dòng hai lần

Một bản trình bày của bộ đề hiển thị `M4V8`, phiên bản 1, hai lần với cùng 220 điểm. Nếu cộng theo số dòng hiển thị, người học tính nhầm:

```text
T_hiển_thị = 700 + 220 = 920
N_hiển_thị = 920 − 100 = 820
```

Danh sách thành viên chính thức của `A6K9` vẫn có đúng năm mã nguồn. Hai bản hiển thị của cùng `M4V8` không tạo thêm sự kiện điểm. Kết quả của ảnh chụp vẫn là `N = 600`.

Bằng chứng để giải thích sai lệch là mã, phiên bản và sự trùng nhau của nội dung. Không dựa riêng vào việc hai dòng cùng có 220 điểm: hai mã độc lập vẫn có thể tình cờ cùng độ lớn.

### 6.2. Thiếu thẻ nhưng vẫn có đủ nguồn

Giả sử bản thẻ được giao thiếu `P5L6`, trong khi `Z5T9` vẫn thuộc danh sách nguồn của ảnh chụp.

```text
G_thiếu_thẻ = 300 + 220 + 180 − 80 = 620
N − G_thiếu_thẻ = 600 − 620 = −20
```

Dấu âm của chênh lệch không phải lỗi phép trừ. Nó cho biết tổng thẻ đang lớn hơn hiệu điểm nguồn 20 điểm. Bảng đối chiếu từng mã chỉ ra `Z5T9` chưa có thẻ tương ứng trong bản được giao.

Kết luận nên ghi: “Thiếu dữ kiện thẻ cho Z5T9 trong bản bài tập đang đọc”. Không kết luận đã có hoặc chưa có một hoạt động hoàn trả thực tế.

### 6.3. Tổng bằng nhau nhưng sai ô đích

Giả sử thẻ `J2C8` vẫn mang `−80` điểm nhưng ô đích trên thẻ bị ghi là `E2Q6`, trái với bảng liên kết `V3N8 → U8J3`.

```text
G[U8J3] = 300
G[E2Q6] = 220 − 20 − 80 = 120
G[N7A4] = 180
G = 300 + 120 + 180 = 600
```

`N = G = 600` vẫn đúng. Tuy nhiên, phân bố nhãn theo ba ô đích không khớp với dữ kiện gốc: `U8J3` đáng lẽ có 220 điểm và `E2Q6` đáng lẽ có 200 điểm.

Đường truy nguyên ngắn nhất để chỉ ra lỗi là:

```text
J2C8 → C3D6 → V3N8 → U8J3
Ô đích ghi trên J2C8: E2Q6
Kết quả: khác với ô đích được chỉ định trong bảng đề bài
```

Người học ghi nhận mâu thuẫn để giảng viên kiểm tra. Không tự sửa ô đích hoặc tạo thêm thẻ để làm bảng trông cân bằng.

### 6.4. Dùng hai ảnh chụp khác nhau

Một dòng xuất hiện trong ảnh chụp mới không có nghĩa dòng đó bị thiếu trong ảnh chụp cũ. Nếu một bên là `A6K9` còn bên kia là ảnh chụp khác, chưa thể sử dụng chênh lệch tổng để kết luận về lỗi của `A6K9`.

Cần nêu rõ đang có hai phạm vi khác nhau. Chỉ so sánh tiếp sau khi giảng viên cung cấp một cặp tập dữ liệu cùng phạm vi, hoặc giao riêng bài tập giải thích sự thay đổi giữa hai ảnh chụp. Không tự ghép các dòng từ hai ảnh chụp vào một tổng mới.

### 6.5. Đọc lịch sử như dữ liệu hiện hành

Giả sử giảng viên đưa thêm bản lịch sử của một thẻ để giải thích lỗi ghi ô đích. Nếu bản lịch sử và bản hiện hành cùng mang một mã thẻ nhưng khác phiên bản, cộng cả hai sẽ đếm hai lần.

Để đọc đúng, ghi riêng:

- Phiên bản nào thuộc tập hiện hành của ảnh chụp.
- Phiên bản nào chỉ được dùng làm bằng chứng thay đổi.
- Quan hệ thay thế giữa hai phiên bản theo thông tin giảng viên đã cung cấp.

Nếu đề không xác định được phiên bản hiện hành, kết luận là chưa đủ dữ kiện, không tự dùng quy tắc “số phiên bản lớn hơn luôn thắng”.

## 7. Liên hệ với các thay đổi trong dữ liệu y tế giả lập

Mục đích của phần này là giữ đúng danh tính đối tượng khi truy nguyên. Không có hướng dẫn thao tác trên hồ sơ hoặc tài chính thực tế.

| Tình huống giảng viên đưa vào đề | Cần giữ rõ trong bài phân tích | Điều không được tự suy diễn |
|---|---|---|
| Hai lịch hẹn bị đánh dấu trùng | Mã từng lịch hẹn và liên kết được đề chấp nhận | Cứ có hai lịch là cộng hai dòng điểm |
| Hai hồ sơ được đánh dấu trùng | Bảng ánh xạ đã duyệt, mã lượt khám và lịch sử liên kết | Cộng lặp các lượt khám đã xuất hiện dưới cả hai hồ sơ |
| Chỉ định được gắn trạng thái hủy | Mã chỉ định và tập dòng điểm thật sự được cung cấp trong đề | Trạng thái hủy tự làm thay đổi T hoặc H |
| Kết quả được giảng viên thay bằng phiên bản mới | Cùng mã kết quả, phiên bản hiện hành và quan hệ với chỉ định | Phiên bản kết quả mới tạo thêm một dòng điểm |
| Bảng liên kết ô đích được bổ sung bản mới | Phiên bản bảng nào thuộc ảnh chụp đang phân tích | Lấy bảng mới để diễn giải lại ảnh chụp cũ mà không nêu thay đổi |

Đối với ca hủy chỉ định, chỉ khi bộ đề **có sẵn** một dòng `HOAN_GIA_LAP` thuộc ảnh chụp, dòng đó mới tham gia `H`. Người học không tạo dòng mới, quyết định số điểm hoặc suy ra việc hoàn trả. Với ca điều chỉnh kết quả, bài chỉ xem xét danh tính và phiên bản, không đọc nội dung lâm sàng.

## 8. Quyền xem dữ liệu và dấu vết của bài tập

Phân quyền trong lớp học cũng cần phục vụ đúng câu hỏi đang giải:

- Bản dành cho người học chỉ chứa các mã giả lập, điểm, nhãn loại, phiên bản và liên kết cần thiết.
- Giảng viên giữ bộ đề chuẩn và lịch sử thay đổi; việc sửa dữ kiện đầu vào thuộc quyền của giảng viên.
- Người học ghi nhận sai lệch bằng mã dòng, mã thẻ, phiên bản và mã ảnh chụp, không bổ sung thông tin nhận dạng.
- Một bản giải được chia sẻ phải kèm mã bộ dữ liệu và mã ảnh chụp để người khác không áp dụng nhầm kết luận.

Một ghi nhận thay đổi đủ để học truy nguyên có thể chỉ gồm:

```text
Mã thay đổi giả lập: R4B7
Đối tượng: thẻ J2C8
Phiên bản trước / sau: theo bộ đề giảng viên cung cấp
Trường có khác biệt: mã ô đích
Nguồn xác nhận: bản đề đã được giảng viên duyệt
Ảnh chụp áp dụng: phải nêu rõ
```

Không cần tên người bệnh, thông tin liên hệ, dữ liệu thanh toán, giấy tờ hoặc số tài khoản để giải bài. Mã ô đích không được dùng thay cho thông tin về người chịu phí. Bài này không có dữ kiện để xác định phần trách nhiệm tài chính của bất kỳ bên nào.

## 9. Cách trình bày kết luận đối chiếu

Một câu “đã khớp” thiếu phạm vi dễ bị hiểu rộng hơn dữ liệu cho phép. Bản giải nên tách các lớp kết luận:

| Lớp kết luận | Bằng chứng cần nêu |
|---|---|
| Phạm vi thống nhất | Cùng bộ dữ liệu, ảnh chụp và quy ước phiên bản |
| Thành viên đầy đủ | Danh sách mã nguồn, danh sách thẻ; không có mã thừa hoặc thiếu theo đề |
| Số học khớp | T, H, N, G và chênh lệch tổng |
| Liên kết khớp | Mỗi nguồn có đúng thẻ, đúng dấu, đúng điểm và đúng ô đích |
| Giới hạn | Chỉ xác nhận bài tập; không xác nhận hoạt động ngoài bộ đề |

Ví dụ kết luận cho nhánh sai ô đích:

> Bộ W2D8, biến thể của ảnh chụp A6K9: tổng điểm vẫn khớp, N = G = 600. Liên kết chưa khớp vì J2C8 ghi E2Q6, trong khi C3D6 liên quan V3N8 và bảng đề chỉ định U8J3. Không kết luận hoàn tất đối chiếu. Chưa thay đổi dữ kiện; cần giảng viên xác nhận bản đề áp dụng.

Khi thiếu bảng ánh xạ hoặc thiếu chỉ định phiên bản, ghi “chưa đủ dữ kiện” cho phần liên kết ngay cả khi phép cộng đã đúng. Đây là cách giữ kết luận trung thực với điều đã quan sát được.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả trong bài tập | Cách sửa cụ thể |
|---|---|---|
| Chấp nhận chỉ vì N = G | Nhầm bằng nhau về tổng với đúng từng liên kết; lỗi J2C8 ghi E2Q6 không bị phát hiện | Thêm đối chiếu từng mã và ô đích; ghi riêng kết quả số học và kết quả liên kết |
| Cộng hai bản hiển thị M4V8 thành hai nguồn | Dùng số hàng thay cho danh tính; N bị đẩy từ 600 thành 820 | Đối chiếu mã + phiên bản + nội dung với danh sách thành viên A6K9; đánh dấu bản sao hiển thị trong lời giải, không sửa bộ đề |
| Thấy thiếu thẻ âm rồi ghi chênh lệch dương theo cảm giác | Không giữ quy ước N − G; bỏ P5L6 làm G tăng lên 620 | Viết công thức trước khi thay số: 600 − 620 = −20; sau đó truy nguyên Z5T9 để giải thích dấu |
| Chỉ kiểm tra nguồn có thẻ, bỏ chiều thẻ về nguồn | Giả định thẻ nào xuất hiện cũng thuộc ảnh chụp; thẻ thừa có thể bị cộng nhầm | Kiểm tra mọi mã thẻ có nguồn thuộc tập được giao và chỉ một thẻ hiện hành cho mỗi nguồn |
| Cộng cả lịch sử hoặc chọn phiên bản lớn nhất | Nhầm phiên bản với sự kiện độc lập hay thứ tự chắc chắn; tổng có thể vẫn bằng nhau nhưng sai phạm vi | Tách bảng lịch sử khỏi bảng tính, dùng đúng chỉ định hiện hành; thiếu chỉ định thì ghi chưa đủ dữ kiện |
| Tự chuyển ô đích cho cân bằng hoặc tự thêm dòng khi chỉ định hủy | Biến nhận xét dữ liệu thành thay đổi đầu vào; mất dấu nguyên nhân và không còn tái lập bản giải | Giữ nguyên dữ kiện, ghi đường truy nguyên và câu hỏi xác nhận; trạng thái hủy chỉ tác động tổng khi đề đã có dòng điểm tương ứng |

## Bài thực hành

Mỗi bài dưới đây độc lập và sử dụng dữ kiện gốc ở mục 5, trừ thay đổi được nêu rõ. Không gộp các bài với nhau.

### Bài A: một ô đích bị ghi nhầm

Giữ nguyên năm dòng nguồn và mọi thẻ, ngoại trừ `H4W7` ghi ô đích `U8J3` thay vì `N7A4`.

Yêu cầu:

1. Tính T, H, N và G.
2. Tính tổng theo từng ô đích.
3. Chỉ ra vì sao tổng chung chưa đủ để chấp nhận bài giải.
4. Viết một đường truy nguyên bằng mã để giải thích sai lệch.

### Bài B: bản xem thiếu một thẻ

Giữ nguyên năm dòng nguồn. Bản thẻ đang xem thiếu `J2C8`, các thẻ khác không đổi.

Yêu cầu:

1. Tính G của bản đang xem và `N − G`.
2. Chỉ ra mã nguồn chưa có thẻ tương ứng.
3. Phân biệt điều quan sát được trong bản bài tập với điều không thể kết luận về thực tế.

### Bài C: phiên bản và hai tổng cùng sai

Bài C dùng bộ riêng R6F2, ảnh chụp H7L4, không sử dụng dữ kiện A6K9. Các mã và điểm sau đều do giảng viên tạo. Đề chỉ định Q8M2 phiên bản 2 và E5J7 phiên bản 1 là hai nguồn hiện hành; các bản khác chỉ là lịch sử.

| Mã nguồn | Phiên bản | Nhãn loại | Điểm | Tham chiếu | Lượt khám giả lập | Vai trò |
|---|---:|---|---:|---|---|---|
| Q8M2 | 1 | THU_GIA_LAP | 35 | Không có | T9W3 | Lịch sử |
| Q8M2 | 2 | THU_GIA_LAP | 40 | Không có | T9W3 | Hiện hành |
| E5J7 | 1 | HOAN_GIA_LAP | 15 | Q8M2 | T9W3 | Hiện hành |

Bảng liên kết cố định: T9W3 → V4N8. Thẻ L2K6 phiên bản 1 là +35 cho Q8M2 và chỉ là lịch sử; L2K6 phiên bản 2 là +40 cho Q8M2 và hiện hành. Thẻ F3D9 phiên bản 1 là −15 cho E5J7 và hiện hành. Cả ba bản thẻ đều ghi V4N8. Mỗi bản thẻ bám đúng bản nguồn có vai trò tương ứng nêu trên.

Yêu cầu: lập danh sách được tính, tính T, H, N, G; tính lại nếu ai đó cộng cả lịch sử ở cả hai phía; giải thích vì sao hai tổng cùng bằng nhau vẫn không cứu được cách tính sai. Không thay đổi vai trò phiên bản do đề chỉ định.

### Bài D: thiết kế bản giải và tiêu chí nghiệm thu

Bài D dùng bộ độc lập B3L8, ảnh chụp M6Q2, gồm đúng ba nguồn và ba thẻ dưới đây, tất cả hiện hành phiên bản 1. Bảng liên kết được giao: P4V7 → U9F2 và J8N5 → C2R6. Không có dòng hoặc thẻ khác; đơn vị vẫn là điểm không quy đổi.

| Mã nguồn | Loại | Điểm | Tham chiếu | Lượt khám | Thẻ | Điểm trên thẻ | Ô đích trên thẻ |
|---|---|---:|---|---|---|---:|---|
| W7D4 | THU_GIA_LAP | 90 | Không có | P4V7 | H6K9 | +90 | U9F2 |
| N2C8 | THU_GIA_LAP | 60 | Không có | J8N5 | A4T3 | +60 | C2R6 |
| R5E6 | HOAN_GIA_LAP | 20 | W7D4 | P4V7 | G8M2 | −20 | C2R6 |

Yêu cầu: tính đủ tổng và tổng theo ô đích; ghi một đường truy nguyên sai lệch; viết kết luận tách số học và liên kết, nêu rõ phạm vi và điều chưa được phép suy ra. Viết ít nhất bốn tiêu chí Given–When–Then để chấm bản giải, trong đó có kiểm tra hai chiều và một tiêu chí giữ nguyên dữ kiện. Không sửa ô đích trong đề.

<details>
<summary>Đáp án gợi ý cho Bài A–D</summary>

**Bài A:** `T = 700`, `H = 100`, `N = G = 600`. Tổng theo ô đích lần lượt là `U8J3 = 400`, `E2Q6 = 200`, `N7A4 = 0`. Thẻ `H4W7` có độ lớn và dấu đúng nhưng sai ô đích. Đường truy nguyên: `H4W7 → R9P5 → L2W7 → N7A4`. Vì thẻ ghi `U8J3`, lớp kiểm tra liên kết không đạt dù tổng chung bằng nhau.

**Bài B:** `G = 300 + 220 + 180 − 20 = 680`, nên `N − G = 600 − 680 = −80`. Dòng `C3D6` chưa có thẻ trong bản đang xem. Chỉ có thể xác nhận bản thẻ được giao thiếu liên kết tương ứng; không suy ra một hành động tài chính đã xảy ra hay chưa xảy ra.

**Bài C:** Danh sách được tính là Q8M2/v2 và E5J7/v1; thẻ L2K6/v2 và F3D9/v1. T = 40, H = 15, N = G = 25 điểm, đều ở V4N8. Nếu cộng thêm Q8M2/v1 và L2K6/v1, T sai thành 75, N và G cùng sai thành 60. Chênh lệch 0 chỉ cho biết hai bên sai theo cùng một cách; chỉ định hiện hành và danh tính đối tượng mới loại được lịch sử khỏi phép cộng.

**Bài D:** T = 90 + 60 = 150, H = 20, N = G = 130 điểm. Theo thẻ đang được giao, G[U9F2] = 90 và G[C2R6] = 60 − 20 = 40. Theo liên kết của nguồn, tổng kỳ vọng theo hai ô phải là 70 và 60; đây chỉ là hai giá trị đối chiếu trên giấy, không phải yêu cầu chuyển điểm. Đường truy nguyên: G8M2 → R5E6 → P4V7 → U9F2, trái với C2R6 ghi trên thẻ. Kết luận: “Trong B3L8/M6Q2, ba nguồn và ba thẻ khớp về tổng 130 điểm; liên kết G8M2 chưa khớp, nên chưa hoàn tất đối chiếu. Dữ kiện được giữ nguyên để giảng viên xác nhận. Không có kết luận về hoạt động hoặc nghĩa vụ ngoài bài tập.”

Bốn tiêu chí gợi ý cho Bài D:

1. **Given** ba nguồn hiện hành của M6Q2, **When** tính riêng từng loại, **Then** bản giải ghi T = 150, H = 20, N = 130 và không dùng dòng ngoài bộ.
2. **Given** ba nguồn và ba thẻ, **When** kiểm tra hai chiều, **Then** bản giải liệt kê mỗi nguồn đúng một thẻ và mọi thẻ có nguồn; không chỉ nêu số lượng 3 = 3.
3. **Given** bảng P4V7 → U9F2, **When** truy nguyên G8M2, **Then** bản giải nhận diện ô C2R6 không khớp dù G = N.
4. **Given** sai lệch ô đích, **When** viết kết luận, **Then** bản giải giữ nguyên đề, nêu B3L8/M6Q2 và câu hỏi cho giảng viên, không tạo thẻ hay suy diễn việc thực hiện ngoài lớp học.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã ảnh chụp cần xuất hiện trong kết luận, ngay cả khi đã có mã bộ dữ liệu?
2. Hai dòng có cùng điểm nhưng khác mã có đủ căn cứ để coi là bản sao không? Vì sao?
3. Nguồn nào cũng tìm được một thẻ có bảo đảm không có thẻ thừa không?
4. Nếu N − G bằng 0, có thể bỏ kiểm tra ô đích không? Tầng kiểm tra nào vẫn cần thực hiện?
5. Khi bản đề thiếu chỉ định phiên bản hiện hành, tại sao không chọn phiên bản có số lớn nhất?
6. Trạng thái hủy chỉ định hoặc phiên bản kết quả mới có tự thay đổi T và H trong mô hình này không?

<details>
<summary>Đáp án gợi ý cho câu hỏi 1–6</summary>

1. Mã bộ nhận diện tình huống, còn ảnh chụp chỉ định tập cố định đang được giải. Thiếu ảnh chụp có thể khiến người đọc áp dụng kết luận của một tập dòng cho một bản khác.
2. Không. Hai mã độc lập có thể tình cờ cùng điểm; cần danh tính, phiên bản, nội dung và danh sách thành viên để nhận diện bản sao hiển thị.
3. Không. Một thẻ thừa có thể tham chiếu nguồn ngoài ảnh chụp hoặc không có nguồn; phải kiểm tra cả chiều thẻ về nguồn và số thẻ hiện hành trên từng nguồn.
4. Không. Phép cộng không phát hiện việc gắn sai đích mà giữ nguyên dấu và độ lớn. Vẫn cần truy nguyên mã thẻ → nguồn → lượt khám → ô đích theo bảng được giao.
5. Chỉ định hiện hành là dữ kiện của đề, không phải phỏng đoán từ nhãn phiên bản. Chọn tùy ý có thể đổi tập đang tính; kết luận đúng khi thiếu dữ kiện là ghi phần chưa xác định và hỏi giảng viên.
6. Không. Chúng là trạng thái hoặc phiên bản của các đối tượng khác với dòng điểm. Chỉ những dòng điểm hiện hành thuộc ảnh chụp được giao mới tham gia T và H; người học không tự tạo dòng tương ứng.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đúng mã bộ dữ liệu, mã ảnh chụp và đơn vị điểm không quy đổi ở bản giải.
- [ ] Liệt kê danh sách nguồn thuộc tập và phiên bản hiện hành do đề chỉ định.
- [ ] Tách bản sao hiển thị và lịch sử khỏi phép cộng mà không sửa dữ kiện gốc.
- [ ] Tính riêng T và H, sau đó ghi rõ công thức N = T − H.
- [ ] Tính G từ thẻ và ghi chênh lệch đúng quy ước N − G, kể cả khi âm.
- [ ] Kiểm tra mỗi nguồn có đúng một thẻ hiện hành và mọi thẻ đều có nguồn trong tập.
- [ ] Đối chiếu đủ dấu, độ lớn điểm và tham chiếu của từng thẻ với nguồn tương ứng.
- [ ] Kiểm tra ô đích qua đúng mã lượt khám và bảng liên kết thuộc ảnh chụp.
- [ ] Giữ riêng kết luận số học, liên kết và phần chưa đủ dữ kiện; không sửa cho hai tổng cân bằng.
- [ ] Xác nhận lịch hẹn trùng, hồ sơ trùng, hủy chỉ định hoặc kết quả mới không bị tự chuyển thành dòng điểm.
- [ ] Chỉ dùng mã giả lập; bản giải không chứa dữ liệu thật, thao tác thực tế hoặc suy diễn trách nhiệm của các bên.
- [ ] Đáp án đủ A–D và 1–6 được ẩn trong thẻ chi tiết, các tình huống độc lập không bị cộng dồn.

## 10. Điểm cần nhớ

Đối chiếu trong bài học này gồm ba việc gắn liền với nhau: xác định đúng tập dữ liệu, kiểm tra các phép cộng và truy nguyên từng dòng về đúng đối tượng giả lập. Tổng bằng nhau là một bằng chứng số học, không thay thế bằng chứng về danh tính hoặc liên kết.

Các nhãn “thu”, “hoàn”, “phân bổ” và “tài khoản viện phí” chỉ giúp đặt bài toán dữ liệu vào ngữ cảnh chương học. Kết quả cuối cùng vẫn là một nhận xét có giới hạn về điểm không quy đổi và đường truy nguyên của bộ đề do giảng viên tạo.

## Tài liệu tham khảo

Các nguồn sau phục vụ đọc về danh tính, phiên bản và đường truy nguyên khi đối chiếu dữ liệu y tế; không quy định phép tính điểm của bài và không phải hướng dẫn thu, hoàn hay phân bổ thực tế. Mô hình nguồn–thẻ một-một và các điểm số là quy ước riêng của lớp học, không phải yêu cầu của FHIR.

1. [HL7 FHIR R4 — Encounter, Boundaries and Relationships](https://hl7.org/fhir/R4/encounter.html)
   - Tra cứu ranh giới giữa lượt khám và lịch hẹn để tránh gộp nhầm đối tượng khi truy nguyên dòng điểm về lượt khám.
2. [HL7 FHIR R4 — Base Resource Definitions, Resource Identity và Meta](https://hl7.org/fhir/R4/resource.html)
   - Tra cứu danh tính tài nguyên và mã phiên bản; đặc tả không cho phép suy thứ tự mới–cũ chỉ từ thứ tự số hoặc chữ của versionId. Đây là đối chiếu tham khảo cho việc không tự chọn phiên bản trong bài.
3. [HL7 FHIR R4 — Provenance, Scope and Usage](https://hl7.org/fhir/R4/provenance.html)
   - Tra cứu cách diễn đạt nguồn gốc của một phiên bản và quan hệ tham chiếu tới đối tượng được tạo hoặc sửa; dùng để đọc lý do cần giữ dấu vết đề cũ, không dùng để xác nhận một hoạt động ngoài bộ dữ liệu.
