# Xác định công thức số lượng có thể nhận đơn theo từng mô hình tồn

> **Trọng tâm bài học:** Chọn công thức nhận thêm theo ý nghĩa gộp/ròng của nguồn, quyền giữ, phạm vi giao và thời hạn cam kết. **Nguyên tắc cốt lõi:** Chỉ hứa lượng có nguồn hợp lệ mà không dùng hai lần hàng hoặc nghĩa vụ; số kiểm tra được chưa phải quyền giữ đã cấp.

## Mục tiêu học tập

- Phân biệt nguồn gộp, tồn tự do đã ròng và mức bảo vệ để không trừ cùng nghĩa vụ hai lần.
- Tính lượng nhận mới cho tồn hiện có, nhiều kho, đa kênh, nguồn theo lịch và combo dùng chung linh kiện.
- Kiểm chứng một phương án giỏ hàng theo nguồn, đơn vị bán, hạn giao và các cam kết cũ.
- Đặc tả điểm chốt giữ hàng khi tranh sản phẩm cuối, gửi lại yêu cầu hoặc nguồn tương lai đổi ngày.
- Đối chiếu lượng trước/sau xuất, trả và hoàn tiền bằng bằng chứng kho cùng phân bổ tiền đã chốt.

## 1. Không có một trường “tồn” dùng được cho mọi lời hứa bán

Trang sản phẩm hiện “còn 8”, giỏ cho nhập 5, nhưng khi đặt lại báo chỉ mua được 2. Có thể hệ thống sai; cũng có thể ba màn hình đang dùng ba ý nghĩa khác nhau của tồn kho. Người phân tích phải làm rõ số nào là hàng hiện có, số nào đã dành cho người khác và số nào thực sự có thể dùng để chấp nhận một cam kết mới.

**Số lượng có thể nhận đơn** trong bài là số đơn vị tối đa hệ thống được phép cam kết thêm, cho đúng mặt hàng, phạm vi phục vụ và thời hạn giao đã xác định, tại thời điểm chốt quyết định. Đây không nhất thiết là số đếm vật lý, cũng không luôn là một con số cố định cho mọi khách.

Một chiếc bình có thể vẫn nằm trên kệ nhưng đã được giữ cho đơn khác. Một lô áo đang về có thể bán dưới hình thức đặt trước cho tuần sau nhưng không thể dùng cho lời hứa giao hôm nay. Năm sản phẩm ở kho xa không giúp hoàn tất một đơn buộc giao chung từ kho gần. Vì vậy, công thức phải đi cùng mô hình tồn và mô hình cam kết, không chỉ là phép trừ ở đầu đơn.

Bài tập trung vào đầu ra phân tích nghiệp vụ: định nghĩa đại lượng, công thức, điều kiện áp dụng, bảng quyết định và tiêu chí kiểm chứng. Các thuật ngữ hay tên trường trong ví dụ là quy ước của bài; khi làm với một nền tảng cụ thể phải ánh xạ theo ý nghĩa thật của trường, không suy ra công thức từ tên gọi.

## 2. Chốt đơn vị, phạm vi và thời điểm trước khi tính

### 2.1. Hạt tính tối thiểu

Một công thức tồn cần trả lời ít nhất các câu hỏi sau:

| Trục | Điều phải xác định | Ví dụ dễ làm sai |
| :--- | :--- | :--- |
| Mặt hàng | SKU/biến thể, phiên bản cấu hình nếu có | Cộng áo size M và size L thành một lượng bán được |
| Đơn vị | Cái, hộp, bộ; hệ số quy đổi và quy tắc làm tròn | Dùng 12 cái để hứa 12 hộp, mỗi hộp 6 cái |
| Vị trí | Kho, cửa hàng, nguồn giao được phép | Cộng hàng ở kho không phục vụ địa chỉ khách |
| Tình trạng | Bán được, cách ly, lỗi, chờ kiểm tra, hàng mẫu | Tính hàng trả chưa kiểm tra như hàng mới |
| Quyền sử dụng | Thuộc đơn vị/người bán nào, có được dùng chung không | Dùng tồn ký gửi bị hạn chế cho kênh không được phép |
| Thời gian | Sẵn sàng ngay hay đáp ứng vào ngày nào | Lấy lô nhập tuần sau cho đơn giao trong ngày |
| Kênh/chính sách | Pool chung, hạn mức, mức bảo vệ, đặt trước | Cộng hạn mức kênh vào tồn vật lý |
| Bằng chứng | Nguồn nào có quyền chốt, số liệu có hiệu lực đến đâu | Coi bản sao chậm vài phút là quyết định giữ hàng chắc chắn |

Đơn giản hóa không có nghĩa là bỏ các trục này. Có thể gộp các nguồn thực sự thay thế được cho nhau, nhưng cần ghi rõ điều kiện gộp. Hai mặt hàng cùng tên nhưng khác hạn sử dụng tối thiểu hoặc quy cách có thể không thay thế được cho đơn đang xét.

### 2.2. Phân biệt bốn mốc sử dụng số lượng

1. **Hiển thị:** thông tin giúp khách chọn hàng, thường dựa trên bản tổng hợp có độ trễ.
2. **Kiểm tra giỏ/báo giá:** đánh giá theo địa chỉ, số lượng và phiên bản giỏ; chưa chắc đã phát sinh quyền giữ.
3. **Giữ chỗ:** cấp quyền cho một ý định mua trong phạm vi và thời hạn cụ thể.
4. **Chấp nhận đơn:** xác nhận cửa hàng đã nhận nghĩa vụ theo mô hình kinh doanh đã công bố.

Cửa hàng có thể giữ ở checkout trước khi chấp nhận, hoặc tạo yêu cầu rồi chỉ giữ khi xác nhận. Không mặc định cứ có mã đơn là đã giữ hàng. Nếu chấp nhận đơn trước khi bảo đảm nguồn, phải gọi đúng đó là mô hình chờ nguồn/đặt trước và nêu rõ lời hứa, không báo chắc “có sẵn” như bán từ tồn hiện tại.

Số hiển thị “còn 1” không phải quyền độc chiếm sản phẩm cuối. Khả năng chấp nhận phải được kiểm tra tại điểm chốt có thẩm quyền; hai yêu cầu cùng đọc một số cũ không được cùng giành một đơn vị.

Sơ đồ sau là luồng quyết định nghiệp vụ, không quy định thuật toán lưu trữ của nền tảng:

```mermaid
flowchart TD
    A["Nhận bản xác nhận mua và hạn đáp ứng"] --> B["Chốt SKU, đơn vị, vùng và nguồn hợp lệ"]
    B --> C["Xác định đầu vào gộp hay đã ròng"]
    C --> D["Tính quyền giữ và bảo vệ chưa được phản ánh"]
    D --> E{"Mô hình nguồn nào?"}
    E --> F["Tồn hiện có và giới hạn kênh"]
    E --> G["Nguồn theo lịch và cam kết về sau"]
    E --> H["Cấu phần, năng lực hoặc nguồn nhà cung cấp"]
    F --> I["Gộp nhu cầu cả giỏ và tìm phương án giao"]
    G --> I
    H --> I
    I --> J{"Đủ điều kiện tại điểm chốt?"}
    J -- "Không" --> K["Báo phần thiếu hoặc đề nghị cam kết mới"]
    J -- "Có" --> L["Cấp hoặc nhận lại đúng một quyền giữ"]
    L --> M["Trả kết quả có phạm vi, lượng và bằng chứng"]
```

## 3. Từ điển đại lượng và cách tránh trừ hai lần

### 3.1. Bộ đại lượng cho tồn hiện có

Trong mô hình cơ bản, dùng các ký hiệu theo cùng SKU, vị trí và đơn vị:

| Ký hiệu | Nghĩa được dùng trong bài | Không được đồng nhất với |
| :--- | :--- | :--- |
| `P` | Lượng vật lý đã ghi nhận tại nguồn đang xét | Lượng được bán ngay |
| `U` | Phần trong `P` không đủ điều kiện bán: cách ly, lỗi, chờ kiểm tra | Giữ cho đơn đã có |
| `S` | Hàng hiện có đủ điều kiện bán, `S = P − U` khi hai tập được định nghĩa đầy đủ | Tồn tự do sau giữ chỗ |
| `R` | Quyền giữ/đã phân bổ còn hiệu lực đang chiếm chính nguồn `S` | Mọi dòng từng có trạng thái giữ trong lịch sử |
| `B` | Mức bảo vệ còn phải giữ lại theo chính sách trong phạm vi đó | Hàng lỗi hoặc một khoản giữ đã nằm trong `R` |
| `A_raw` | Chênh lệch chưa chặn dưới: `S − R − B` | Số âm được phép bán |
| `A` | Khả năng nhận mới từ nguồn, `max(0, A_raw)` | Toàn bộ khả năng bán của mọi mô hình |

Nếu `P` là tổng vật lý nhưng hàng không bán được chia thành nhiều nhãn chồng lấn, không được cộng các nhãn rồi trừ. Một đơn vị vừa “hàng trả” vừa “chờ kiểm tra” chỉ bị loại một lần. Mô hình dữ liệu nên dùng phân loại loại trừ nhau hoặc quy tắc hợp nhất tập đủ rõ.

`R` chỉ bao gồm các quyền đang chiếm nguồn của phép tính. Đơn đặt trước được phân bổ cho một lô tương lai không tự nhiên được trừ thêm khỏi tồn hiện tại nếu mô hình đã tách hai nguồn. Ngược lại, đơn đang chờ xuất nhưng đã được cam kết từ tồn hiện tại không thể bỏ ra khỏi `R` chỉ vì chưa giao.

### 3.2. Hai đầu vào khác nhau, cùng kết quả đúng

Một kho có `P = 12`, trong đó `U = 2`, nên `S = 10`. Đã giữ cho các đơn còn hiệu lực 3 đơn vị và bảo vệ 1 đơn vị:

```text
Nếu đầu vào là hàng đủ điều kiện trước giữ:
A = max(0, 10 − 3 − 1) = 6

Nếu đầu vào là tồn tự do đã trừ giữ:
F = S − R = 7
A = max(0, F − B) = max(0, 7 − 1) = 6

Sai: lấy F rồi trừ R lần nữa
max(0, 7 − 3 − 1) = 3
```

Trường có tên `available`, `sellable` hoặc `stock` có thể đã trừ giữ hoặc đã trừ mức bảo vệ. Không chọn công thức trước khi biết đầu vào là số gộp hay số ròng. Mỗi thành phần cần có ghi chú “đã bao gồm/đã loại trừ” và nguồn chịu trách nhiệm cập nhật.

### 3.3. Số âm là tín hiệu, không phải lượng để chấp nhận

Giả sử `S = 4`, `R = 5`, `B = 1`, thì `A_raw = −2`, còn `A = 0`. Chặn dưới để trả về lượng nhận mới không âm là đúng, nhưng không được xóa dấu vết thiếu 2 đơn vị trong đối soát.

Hai kết quả phục vụ hai việc khác nhau:

- `A = 0`: không nhận thêm từ nguồn này theo chính sách hiện tại.
- `A_raw = −2`: có thiếu hụt hoặc vi phạm mức bảo vệ cần xử lý; phải xác định đơn nào bị ảnh hưởng, nguồn bù và người quyết định.

Không âm thầm hủy quyền giữ cũ để làm số mới đẹp hơn. Cũng không tự bật cho phép bán âm chỉ vì tồn đã âm.

## 4. Mô hình bán từ tồn hiện tại

### 4.1. Một pool, không bán vượt nguồn

Với hàng có sẵn và cấm nhận vượt, công thức tham chiếu là:

```text
A = max(0, S − R − B)

Điều kiện chấp nhận thêm q đơn vị:
q là số hợp lệ theo đơn vị bán
q > 0
q ≤ A tại thời điểm chốt
```

Nếu có bước đóng gói, ví dụ chỉ bán hộp 6 cái, đầu tiên tính nguồn tự do bằng cái rồi quy đổi xuống:

```text
Tồn tự do sau mức bảo vệ: 17 cái
Số hộp nguyên có thể nhận = floor(17 / 6) = 2 hộp
Không làm tròn 2,83 thành 3 hộp.
```

Giới hạn mua mỗi khách hoặc mỗi đơn là ràng buộc khác. Với `A = 20` nhưng chính sách mỗi khách chỉ được mua thêm 2, số chấp nhận cho khách là `min(20, 2) = 2`. Không ghi đè tồn dùng chung thành 2 vì một khách bị giới hạn.

### 4.2. Quyền giữ thay đổi như thế nào qua vòng đời

Một quyền giữ checkout có thể được chuyển sang quyền phân bổ của đơn. Nếu vẫn là cùng nguồn và cùng 2 đơn vị, đó là thay chủ thể/trạng thái quyền, không phải một khoản giữ mới cộng thêm 2.

| Sự kiện | `S` | `R` | Ảnh hưởng thông thường đến `A` theo mô hình |
| :--- | :--- | :--- | :--- |
| Cấp quyền giữ mới `q` | Không đổi | Tăng `q` | Giảm `q`, nếu nguồn không thay đổi |
| Gửi lại cùng yêu cầu đã giữ thành công | Không đổi | Không đổi | Không đổi |
| Chuyển giữ checkout sang phân bổ đơn | Không đổi | Không đổi tổng | Không đổi |
| Nhặt/đóng gói nhưng hàng vẫn thuộc tồn kho `S` | Không đổi | Vẫn chiếm `q` | Không tự tăng |
| Xuất kho và giải phóng phân bổ tương ứng `q` | Giảm `q` | Giảm `q` | Không tăng do chính thao tác xuất |
| Hủy quyền giữ chưa xuất `q` có hiệu lực | Không đổi | Giảm `q` | Có thể tăng `q` |
| Hàng chuyển cách ly khi vẫn còn trong kho | Giảm phần đủ điều kiện | Theo quyết định xử lý quyền đã cấp | Có thể thiếu nguồn; cần đối soát |
| Hoàn tiền cho khách | Không tự đổi | Không tự đổi | Không tự tăng tồn |

Bảng giả định `S` vẫn bao gồm hàng đã nhặt nhưng chưa xuất. Nếu hệ thống đã chuyển hàng nhặt ra khỏi `S`, phải tách lượng phân bổ tương ứng để không trừ hai lần. Ý nghĩa nguồn quyết định công thức, không phải trạng thái hiển thị đơn hàng.

### 4.3. Hết hạn không đồng nghĩa đã giải phóng thành công

Một quyền giữ có thời hạn 10 phút không tự biến mất chỉ vì đồng hồ giao diện về 0. Cần có quy tắc quyết định hiệu lực khi thanh toán, chấp nhận đơn và hết hạn cạnh tranh. Hệ thống phải biết quyền nào còn hiệu lực tại thời điểm chốt, không vừa cấp cho người mới vừa xác nhận người cũ dựa vào cùng đơn vị.

Đặc tả cần phân biệt:

- Mốc hết hạn theo chính sách.
- Quyết định quyền đã hết hiệu lực hay đã chuyển thành cam kết đơn.
- Tác động giải phóng nguồn đã thực hiện.
- Sự kiện được gửi lại hoặc đến muộn.

Khoản thu đến sau khi quyền giữ đã hết không làm tồn tăng hay tái chiếm hàng của người khác. Phải đi theo chính sách tiền muộn và khả năng nguồn tại thời điểm đó, giữ riêng nghĩa vụ xử lý khoản tiền.

## 5. Nhiều kho: cộng số tự do chưa chắc nhận được cả dòng

### 5.1. Lọc nguồn trước khi cộng

Với mỗi nguồn đủ điều kiện `i`, tính `A_i` theo cùng định nghĩa. Nếu cho phép chia dòng sang nhiều nguồn và các nguồn đều đáp ứng cam kết, lượng nhận theo nguồn hàng có thể là:

```text
A_total = Σ A_i với i thuộc tập nguồn đủ điều kiện
```

Tập đủ điều kiện phải xét địa chỉ giao, vùng phục vụ, loại hàng, hạn dùng, quyền sử dụng, thời gian chuẩn bị và hạn giao. Không cộng kho không thể tham gia thực hiện đơn.

Ví dụ:

| Nguồn | `S_i` | `R_i` | `B_i` | `A_i` | Phục vụ yêu cầu đang xét? |
| :--- | ---: | ---: | ---: | ---: | :--- |
| A | 8 | 3 | 1 | 4 | Có |
| B | 5 | 1 | 1 | 3 | Có |
| C | 9 | 0 | 1 | 8 | Không, không kịp hạn giao |

Nếu được chia dòng, nguồn đáp ứng là `4 + 3 = 7`, không phải 15. Với yêu cầu 6 đơn vị, cần chứng minh được phương án thực hiện, chẳng hạn 4 từ A và 2 từ B.

Nếu một dòng phải đi từ đúng một nguồn, lượng tối đa của dòng ở đây là `max(4, 3) = 4`, không phải 7. Khách yêu cầu 6 sẽ không được chấp nhận theo ràng buộc đó, trừ khi họ đồng ý thay đổi cách giao hoặc cam kết.

### 5.2. Nhiều dòng cùng một kho làm phép tính phức tạp hơn

Một giỏ có áo và bình; kho A có áo nhưng không có bình, kho B có bình nhưng không có áo. Tổng từng SKU đều đủ chưa chứng minh tồn tại một kho giao chung. Nếu chính sách bắt buộc giao cả giỏ từ một nơi, phải tìm một phương án nguồn đáp ứng mọi dòng cùng lúc.

Đầu ra phân tích nên có hai lớp:

1. Khả năng theo từng SKU và nguồn.
2. Khả năng của **cấu hình giỏ + cách giao** dưới các ràng buộc phối hợp.

Phí giao và hạn giao của phương án chia phải được báo cho khách trước khi chốt. Sự thiếu nguồn không cho phép hệ thống tự tách giao kèm phí mới mà coi như khách đã đồng ý.

### 5.3. Mức bảo vệ ở cấp nào thì áp dụng ở cấp đó

Nếu chính sách bảo vệ mỗi kho 1 đơn vị thì trừ riêng ở mỗi kho như bảng trên. Nếu bảo vệ 2 đơn vị cho toàn mạng lưới có thể điều chuyển, không đồng thời trừ 2 tại mạng lưới rồi trừ thêm 1 tại từng kho mà không có chủ đích chính sách.

Mức bảo vệ toàn mạng lưới cũng không tự giải quyết thiếu ở một khu vực. Nếu điều chuyển không kịp cam kết, cần áp dụng ràng buộc vị trí trước. Mỗi mức bảo vệ phải ghi rõ phạm vi, ưu tiên khi thiếu và có cho phép người có quyền vượt mức hay không.

## 6. Đa kênh: phân biệt pool chung với hạn mức riêng

### 6.1. Pool chung cho web, sàn và cửa hàng

Một pool có 10 đơn vị nhận mới có thể được công bố lên ba kênh nhưng không trở thành 30 đơn vị. Cả ba cùng tiêu thụ một nguồn chung. Nếu các kênh chỉ nhận bản sao có độ trễ mà không có cơ chế chốt chung hoặc phân bổ hạn mức bảo vệ, cùng sản phẩm cuối có thể được hứa nhiều lần.

Với pool chung, công thức dùng tổng quyền giữ đã có của tất cả kênh trong đúng nguồn:

```text
A_pool = max(0, S_pool − R_tất_cả_kênh − B_pool)
```

Kênh có thể có giới hạn bán thêm, nhưng giới hạn không tạo ra hàng. Ví dụ `A_pool = 6`, web còn hạn mức 4, sàn còn 5. Web tối đa được nhận `min(6, 4) = 4`; sàn tối đa theo ảnh chụp là `min(6, 5) = 5`, nhưng hai kết quả không độc lập và không được cộng thành 9 cam kết chắc chắn.

### 6.2. Phân bổ cứng thành các pool không giao nhau

Nếu dành cứng 4 đơn vị cho web và 3 cho sàn, phải nêu 7 đơn vị này đã được lấy ra từ đâu và các quyền giữ nằm trong pool nào. Với pool riêng `c`:

```text
A_c = max(0, S_c − R_c − B_c)
```

Các `S_c` chỉ được cộng khi không cùng đại diện cho một đơn vị vật lý. Chuyển hạn mức từ sàn sang web là điều chỉnh quyền sử dụng nguồn có kiểm soát, không phải nhập thêm hàng. Không tăng web trước khi đã giảm được phần sàn và xử lý các cam kết đang cạnh tranh theo quy tắc.

### 6.3. Hạn mức mềm cần thêm cửa kiểm tra nguồn chung

Nếu `Q_c` là tổng hạn mức đã cấp cho kênh và `C_c` là phần đã tiêu thụ/chiếm theo chính sách, thì phần hạn mức còn lại là `max(0, Q_c − C_c)`. Nếu hệ thống đã cung cấp trường “hạn mức còn lại”, không trừ `C_c` lần nữa.

Với hạn mức mềm nằm trên pool chung:

```text
A_c = min(A_pool, hạn_mức_còn_lại_của_kênh)
```

Phải chốt cả nguồn chung và hạn mức. Chỉ giảm hạn mức web nhưng chưa chiếm nguồn chung không bảo vệ được web trước đơn từ cửa hàng. Chỉ chiếm nguồn chung nhưng không ghi tiêu thụ hạn mức có thể làm vượt chính sách kênh.

## 7. Đặt trước theo lịch nguồn: công thức phải bảo vệ các lời hứa tương lai

### 7.1. Không cộng mọi hàng đang mua vào lượng sẵn sàng ngay

Hàng nhập chưa nhận không thuộc `S` hiện tại. Muốn dùng làm căn cứ bán trước phải có mô hình riêng: nguồn nào được tính, thời điểm sẵn sàng bán, mức tin cậy cần có và cam kết đối với khách khi nguồn chậm.

Ngày hàng tới cổng kho chưa chắc là ngày giao được. Cần thêm thời gian nhận, kiểm tra, xử lý, đóng gói và vận chuyển phù hợp. Một lô đã đặt mua nhưng chưa được nhà cung cấp xác nhận không nên được mặc định có cùng mức chắc chắn với lô đã xác nhận và đang thực hiện.

### 7.2. Hồ sơ nguồn–nhu cầu theo mốc thời gian

Quy ước `t` là một mốc hàng có thể sẵn sàng đáp ứng, không chỉ ngày khách nhấn mua:

- `S_0`: nguồn hiện có đủ điều kiện ban đầu.
- `I_≤t`: nguồn nhập tương lai đủ điều kiện đã chấp nhận đưa vào kế hoạch, có thể dùng chậm nhất tại `t`.
- `D_≤t`: lượng nghĩa vụ đã cam kết phải đáp ứng không muộn hơn `t`, chưa được loại khỏi mô hình cơ sở này.
- `B(t)`: mức bảo vệ cần giữ tại `t`.

```text
F(t) = S_0 + I_≤t − D_≤t − B(t)
```

Đây là mô hình cộng dồn dùng cùng một điểm gốc. Nếu bắt đầu lại bằng tồn hiện tại sau khi đã xuất các đơn trước đó, phải loại các nhu cầu đã xuất khỏi `D`; không vừa dùng tồn sau xuất vừa trừ lần nữa lượng đã giao.

`F(t)` cho biết chênh lệch nguồn–nghĩa vụ của kế hoạch tại mốc `t`. Nó chưa luôn là số có thể hứa thêm cho một đơn mới tại chính mốc đó, vì hàng đang rảnh hôm nay có thể đã cần bảo vệ cho một lời hứa ở mốc sau.

### 7.3. Ví dụ vì sao chỉ nhìn một ngày sẽ hứa quá mức

Giả định cùng SKU và nguồn, `S_0 = 5`, bảo vệ 1 đơn vị ở mọi mốc; ngày D3 có 4 đơn vị nhập đủ điều kiện. Các nghĩa vụ đã chốt là 3 đơn vị đến D1 và 4 đơn vị đến D5. Không có nguồn hay nghĩa vụ khác trong phạm vi kế hoạch.

| Mốc | Nguồn cộng dồn | Nghĩa vụ cũ cộng dồn | Bảo vệ | `F(t)` |
| :--- | ---: | ---: | ---: | ---: |
| D1 | 5 | 3 | 1 | 1 |
| D3 | 9 | 3 | 1 | 5 |
| D5 | 9 | 7 | 1 | 1 |

Nếu nhận thêm 5 để đáp ứng tại D3, chênh lệch tại D5 giảm từ 1 xuống −4; nguồn không còn bảo vệ được kế hoạch đã chốt. Với mô hình không đổi các lời hứa cũ và đã xét đủ các mốc bị ảnh hưởng, giới hạn nhận thêm tại D3 phải thỏa:

```text
q ≤ F(t) với mọi mốc t từ D3 trở đi có thể bị ảnh hưởng

A(D3) = max(0, min(F(D3), F(D5)))
       = min(5, 1) = 1
```

Phép lấy nhỏ nhất ở các mốc về sau bảo vệ phần nguồn cần cho nghĩa vụ tương lai. Đây là công thức của mô hình minh họa đã chọn, không phải khẳng định mọi phần mềm dùng đúng một thuật toán ATP. Một hệ thống phân bổ theo lô hoặc kỳ có thể tính khác về cấu trúc, nhưng phải chứng minh cùng nguyên tắc: lời hứa mới không chiếm mất nguồn đã bảo đảm cho lời hứa cũ nếu chưa có quyết định thay đổi hợp lệ.

Đường chân trời tính phải bao phủ các nghĩa vụ đang dùng nguồn liên quan. Không được bỏ D5 ra ngoài chỉ để nhận được 5 ở D3. Nếu một mốc `F(t)` âm, cần xử lý thiếu hụt của kế hoạch cũ trước khi nói có thể nhận thêm.

### 7.4. Khi lô nhập thay đổi

Lô 4 đơn vị bị lùi từ D3 sang D6 có thể làm các cam kết D5 mất căn cứ. Cập nhật số nhận mới về 0 không hoàn tất trách nhiệm với đơn đã nhận. Cần danh sách nghĩa vụ bị ảnh hưởng, phương án thay nguồn, hạn mới hoặc hủy/hoàn theo chính sách và thông tin gửi đúng khách.

Không tự đổi trạng thái đơn sang “đã đủ hàng” chỉ vì tổng cuối tháng vẫn dương. Cam kết là khả năng vào đúng hạn, không phải tổng số có thể đến vào một lúc nào đó.

## 8. Cho nợ hàng, đặt sản xuất và giao từ nhà cung cấp

### 8.1. Cho đặt khi hết hàng không có nghĩa tồn khả dụng là vô hạn

Mô hình cho nợ hàng cần phân biệt:

- Phần có thể đáp ứng từ tồn/nguồn đã có căn cứ.
- Phần nhận vào hàng chờ nguồn theo chính sách riêng.
- Giới hạn lượng hoặc thời gian chờ được phép.
- Cách thể hiện cam kết: ngày chắc chắn, khoảng dự kiến hay chưa có ngày xác nhận.

Ví dụ nguồn có sẵn nhận thêm được 2; cửa hàng cho tối đa 10 đơn vị nợ hàng còn mở, hiện đã có 7 đơn vị chiếm hạn mức đó. Nếu chính sách cho một đơn dùng cả hai phần, tối đa nhận mới theo hai nguồn quyền riêng là `2 + (10 − 7) = 5`. Phải ghi 2 có sẵn và 3 chờ, không hiển thị “có sẵn 5”.

Phép cộng chỉ hợp lệ vì hai phần không đếm trùng và chính sách cho phép phối hợp. Không cộng thêm phần nợ 3 nếu chúng đã nằm trong một chỉ tiêu tổng “có thể hứa” do hệ thống cung cấp. Nếu hàng chờ cũ được chuyển sang nguồn có sẵn, phải điều chỉnh hai lớp nhất quán, không làm tăng khả năng bán hai lần.

### 8.2. Sản xuất theo đơn cần ràng buộc năng lực và nguyên liệu

Với sản phẩm chỉ tạo ra sau khi nhận đơn, tồn thành phẩm bằng 0 vẫn có thể nhận cam kết nếu năng lực, nguyên liệu và thời gian cho phép. Một mô hình đơn giản cho một cấu hình, một hạn đáp ứng:

```text
A_sản_xuất = min(
    số_sản_phẩm_năng_lực_còn_lại_đáp_ứng_được,
    giới_hạn_từ_nguyên_liệu_1,
    giới_hạn_từ_nguyên_liệu_2,
    hạn_mức_nhận_đơn_còn_lại
)
```

Nếu năng lực còn lại đến hạn là 5 sản phẩm, nguyên liệu đủ cho 4 và hạn mức kinh doanh còn 6, kết quả là 4, trước các ràng buộc cấu hình/lịch chi tiết khác. Các số đầu vào đều phải là phần còn lại sau cam kết cũ và mức bảo vệ tương ứng.

Không cộng “4 có thể sản xuất” vào tồn thành phẩm 4 nếu năng lực/nguồn nguyên liệu đó đã được dùng để tạo ra hoặc cam kết cho chính 4 thành phẩm đang tính. Với nhiều cấu hình dùng chung máy và vật tư, tính riêng từng cấu hình rồi cộng các cực đại cũng có thể vượt nguồn chung.

### 8.3. Giao thẳng từ nhà cung cấp

Nếu nhà cung cấp báo `ATS_supplier` đã là số ròng họ cho phép bán, chỉ trừ thêm các quyền của cửa hàng **chưa được phản ánh trong số báo đó**, cùng mức bảo vệ riêng nếu chính sách yêu cầu:

```text
A_nguồn_NCC = max(0,
    ATS_supplier
    − quyền_của_ta_chưa_được_phản_ánh
    − mức_bảo_vệ_riêng_chưa_nằm_trong_ATS
)
```

Cần biết bản tin báo tại thời điểm nào, có bao gồm yêu cầu đã gửi nhưng chưa xác nhận không, nhà cung cấp có cam kết giữ độc quyền không và có thể phục vụ địa chỉ/hạn giao của khách không. Không mặc định trừ toàn bộ đơn cũ của ta khỏi một số đã trừ các đơn đó ở phía nhà cung cấp.

Nếu chỉ nhận một bản tin cũ từ nguồn bán cho nhiều bên, công thức có thể là ước tính thận trọng chứ không phải bảo đảm sản phẩm cuối. Trước khi cam kết chắc cần cơ chế xác nhận nguồn phù hợp; khi chưa có, phải thể hiện đúng mô hình chờ xác nhận thay vì che rủi ro bằng chữ “có hàng”.

## 9. Combo và các dòng dùng chung linh kiện

### 9.1. Combo không có tồn thành phẩm riêng

Một bộ quà gồm 2 cốc và 1 khay, đóng khi có đơn. Nếu nguồn tự do sau giữ/bảo vệ của cốc là 7, của khay là 4, số bộ có thể nhận thêm là:

```text
A_bộ = min(floor(7 / 2), floor(4 / 1)) = min(3, 4) = 3
```

Phải dùng cùng vị trí hoặc một phương án gom nguồn có thể thực hiện kịp hạn. Bốn khay ở một nơi không đóng được bộ với cốc ở nơi khác nếu cửa hàng không cho điều chuyển hoặc không kịp đóng gói.

### 9.2. Tính cả giỏ để tránh dùng hai lần một linh kiện

Nếu khách mua 2 bộ trên và mua lẻ thêm 4 cốc, tổng nhu cầu cốc là `2 × 2 + 4 = 8`, vượt 7. Việc từng dòng đều “đủ tồn khi đứng riêng” không làm cả giỏ đủ.

Điều kiện cần theo mỗi linh kiện `j`:

```text
Σ (số_lượng_dòng_k × định_mức_linh_kiện_j_trong_dòng_k)
≤ nguồn_tự_do_linh_kiện_j
```

Nếu một SKU xuất hiện vừa trong combo vừa ở dòng bán lẻ, phải gộp đúng nhu cầu nguồn trước khi chốt. Giảm giá combo là quyền tiền, không tự tạo thêm linh kiện. Giá sau giảm và phân bổ xuống từng món dùng cho hoàn tiền, còn giữ tồn phải theo số lượng thật của cấu phần.

### 9.3. Combo đóng sẵn và combo lắp từ linh kiện không dùng cùng công thức

Bộ đã đóng sẵn có thể được quản lý như thành phẩm riêng. Khi đó không đồng thời tính các cốc bên trong bộ là cốc rời bán được. Tháo bộ là nghiệp vụ chuyển đổi được kiểm soát, có lượng đầu vào/đầu ra và điều kiện chất lượng; không phải thay một công thức ở màn hình.

Một cấu hình cho phép dùng cả bộ đóng sẵn lẫn lắp mới cần chỉ rõ hai nguồn không giao nhau, lựa chọn nguồn và thứ tự ưu tiên. Công thức tổng chỉ hợp lệ khi không có đơn vị nào xuất hiện ở cả hai phần.

## 10. Ví dụ hoàn chỉnh: nhận đơn có bình cuối và trả một phần sau hai lần giao

### 10.1. Dữ kiện ban đầu

Ví dụ độc lập, giá và chính sách đều là giả định để phân tích. Cửa hàng bán từ tồn hiện tại, không cho nợ hàng, có thể chia giao nhưng phải chọn được nguồn hợp lệ. Trong ca này kho A có thể thực hiện trọn đơn và cam kết giao không đổi.

Các số `S` dưới đây đã loại hàng lỗi/cách ly, nhưng chưa trừ quyền giữ và mức bảo vệ. Mức bảo vệ áp dụng riêng tại mỗi kho:

| Kho | SKU | Hàng đủ điều kiện `S` | Giữ cũ `R` | Bảo vệ `B` | Nhận thêm `A` |
| :--- | :--- | ---: | ---: | ---: | ---: |
| A | AO | 6 | 2 | 1 | 3 |
| B | AO | 4 | 2 | 1 | 1 |
| A | BINH | 1 | 0 | 0 | 1 |
| B | BINH | 0 | 0 | 0 | 0 |

Khách X xác nhận mua `AO × 2` và `BINH × 1`. Cả hai mặt hàng lấy từ A. Khách Y cũng đang xem chiếc bình cuối; việc Y đã cho vào giỏ không tạo quyền giữ trong chính sách này.

Giỏ X có đơn giá áo 300.000 đồng, bình 200.000 đồng. Tổng hàng 800.000 đồng; ưu đãi cấp đơn 80.000 được chốt phân bổ 60.000 cho hai áo và 20.000 cho bình. Mỗi áo thực trả 270.000, bình 180.000; phí giao toàn đơn 30.000. Tổng thanh toán là 750.000 đồng. Chính sách giả định không thu hồi ưu đãi phần giữ và không hoàn phí giao khi trả một áo.

Trong ca chính, cửa hàng chỉ chấp nhận đơn sau khi giữ đủ nguồn và ghi nhận đúng một khoản thu thành công 750.000 đồng. Việc chấp nhận chuyển tiếp quyền giữ đã có sang phân bổ của đơn, không cộng một khoản giữ mới. Các phần tính thu ròng bên dưới dùng kết quả thu thành công này, không coi một lần mở trang thanh toán là bằng chứng đã thu.

### 10.2. Chốt quyền cho X và phản hồi cho Y

| Bước | Quyết định cần có | Tác động hợp lệ |
| :--- | :--- | :--- |
| Kiểm tra bản xác nhận X | Đúng SKU, số lượng, địa chỉ, nguồn, giá và quyền ưu đãi | Chưa tự làm tăng nguồn hay phát sinh giữ trùng |
| Chốt quyền của X | Nguồn A đủ cả 2 áo và 1 bình, thao tác giữ được công nhận | `R_AO,A` từ 2 thành 4; `R_BINH,A` từ 0 thành 1 |
| X gửi lại vì mất phản hồi | Cùng danh tính và cùng nội dung xác nhận | Trả lại kết quả cũ; tổng giữ không tăng |
| Y xin giữ 1 bình sau khi X đã giữ hiệu lực | Nguồn bình nhận mới bằng 0 | Không chấp nhận giữ bình; không có giữ âm hoặc đơn được báo chắc đủ hàng |
| Chấp nhận đơn X | Theo cửa tiền và nguồn đã công bố, không tạo quyền giữ thứ hai | Giữ giá/ưu đãi/nguồn đúng phiên bản đã chốt |

Sau khi X giữ, áo A còn nhận thêm `6 − 4 − 1 = 1`; áo B vẫn 1, tổng áo có thể phân phối thêm là 2. Bình A nhận thêm `1 − 1 = 0`.

Quyền dùng mã cũng cần được giữ/tiêu thụ một lần theo luồng tương ứng; không vì tồn đã chống trùng mà bỏ qua ưu đãi. Nếu một tác động bắt buộc chưa rõ kết quả, không tạo thêm ý định mới để thử lại rồi làm nhân đôi giữ hàng hoặc hạn mức mã.

### 10.3. Hai lần giao không làm tồn tự do tăng sai

Kho A giao lần 1 gồm 1 áo và bình; lần 2 giao áo còn lại. Các giữ cũ của đơn khác không đổi, mức bảo vệ không đổi. Ca chọn mốc xuất kho là lúc trừ `S` và giải phần `R` tương ứng:

| Mốc | `S_AO,A` | `R_AO,A` | `A_AO,A` | `S_BINH,A` | `R_BINH,A` | `A_BINH,A` |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Trước X | 6 | 2 | 3 | 1 | 0 | 1 |
| X giữ đủ | 6 | 4 | 1 | 1 | 1 | 0 |
| Xuất lần 1 | 5 | 3 | 1 | 0 | 0 | 0 |
| Xuất lần 2 | 4 | 2 | 1 | 0 | 0 | 0 |

Nếu chỉ giảm `R` khi xuất nhưng chưa giảm `S`, áo A sẽ tạm bị hiển thị tăng khả năng bán thêm. Nếu chỉ giảm `S` mà không giải đúng phần phân bổ đã xuất, hệ thống lại trừ hai lần. Đặc tả phải giữ nhất quán ý nghĩa nguồn và quyền tại các mốc chốt; màn hình có thể chậm, nhưng không được dùng trạng thái trung gian sai để cấp nguồn lần nữa.

### 10.4. Trả áo và hoàn tiền là hai bằng chứng khác nhau

X trả 1 áo. Quyền trả phải nối về một đơn vị đã giao của dòng AO, không vượt số lượng đủ quyền sau các lần trả trước. Tiền hoàn là 270.000 đồng theo phân bổ đã chốt, không dùng giá niêm yết 300.000 hoặc giá mới hiện tại.

| Sự kiện hậu mãi | Ảnh hưởng đến lượng nhận mới của AO tại A |
| :--- | :--- |
| Khách gửi yêu cầu trả 1 áo | Chưa tăng |
| Cửa hàng chấp nhận cho gửi trả | Chưa tăng |
| Kho nhận áo, đang kiểm tra | Chưa tăng; lượng này thuộc phần không bán được trong mô hình |
| Kiểm tra đạt và được nhập lại nguồn bán | `S` từ 4 thành 5; `R = 2`, `B = 1`, nên `A` từ 1 thành 2 |
| Hoàn thành công 270.000 | Không tự tăng thêm lần nữa |
| Gửi lại thông báo nhận trả/hoàn | Không nhập thêm áo hoặc hoàn thêm tiền |

Nhánh khác: nếu áo lỗi phải cách ly, `S` đủ điều kiện vẫn là 4 và `A` vẫn 1 dù khách có thể được hoàn 270.000 theo chính sách. Tiền và quyền hàng cùng liên kết hồ sơ trả nhưng không thay thế bằng chứng của nhau.

Sau hoàn thành công, thu ròng là `750.000 − 270.000 = 480.000`, bằng áo giữ lại 270.000 + bình 180.000 + phí giao không hoàn 30.000. Đối chiếu tiền này không được dùng để suy ra có bao nhiêu hàng bán lại; phải có kết quả kiểm tra kho riêng.

### 10.5. Bản bàn giao và lý do chọn thiết kế

Đầu ra dưới đây nối được quyết định nhận đơn với công thức tại từng mốc. Ca này gọi đơn của X là O-X; các ký hiệu là nhãn phân tích, không bắt buộc tên trường của hệ thống:

| Điểm bàn giao | Quy tắc đã chốt | Kết quả phải chứng minh |
| :--- | :--- | :--- |
| Báo lượng trước giữ | `S` gộp trước giữ, bảo vệ theo kho; một kho A đáp ứng cả giỏ | AO tại A nhận thêm 3, BINH tại A nhận thêm 1; chưa hứa độc quyền khi chỉ xem |
| Chốt O-X | Cùng bản xác nhận giữ AO 2 và BINH 1 ở A; chấp nhận sau đúng một khoản thu 750.000 | AO nhận thêm còn 1; BINH còn 0; Y không được giữ chính bình đó |
| Gửi lại bản xác nhận X | Trả quyền và kết quả cũ, đối chiếu riêng hàng, mã và tiền | Không thêm đơn, giữ hàng, lượt mã hoặc khoản thu |
| Hai lần xuất | Mỗi phần xuất đồng thời làm giảm nguồn và giải đúng phân bổ đã xuất | Sau cả hai lần, AO ở A là `S=4, R=2, B=1, A=1`; không bán lại hàng đang đóng gói |
| Trả một áo | Chốt quyền hoàn 270.000 theo phân bổ cũ; nguồn chỉ tăng sau kiểm tra/nhập lại hợp lệ | Nếu đạt: `S=5, A=2`; nếu cách ly: `S=4, A=1`; cả hai nhánh đều không suy lượng từ tiền hoàn |
| Kết thúc đối chiếu | Thu 750.000, hoàn thành công 270.000, phí 30.000 không hoàn theo ca | Thu ròng 480.000; các bản tin lặp không đổi kết quả kho hoặc tiền |

Bốn lựa chọn cần giải thích khi duyệt thiết kế:

1. **Giữ rõ đầu vào gộp:** chọn `S` chưa trừ giữ để các biến kiểm đếm được từ bảng kho; nếu đổi sang trường ròng thì phải đổi phép trừ, không giữ nguyên công thức theo thói quen.
2. **Chọn phương án cho cả giỏ tại A:** tổng áo toàn mạng không đủ chứng minh bình và áo đi theo đúng cam kết. Phương án cụ thể bảo vệ hạn giao và tránh tự thêm phí tách nguồn.
3. **Giữ tổng chiếm nguồn khi chuyển sang đơn:** quyền checkout và phân bổ đơn nối tiếp cùng lượng, nên không trừ hai lần. Bằng chứng chuyển tiếp còn giúp trả đúng kết quả khi X gửi lại.
4. **Tách đầu vào kho và đầu vào tiền của hàng trả:** áo đang cách ly vẫn có thể thuộc một quyền hoàn đã duyệt; vì vậy dùng khoản hoàn làm sự kiện tăng tồn sẽ cho bán hàng chưa đủ điều kiện.

Nhánh ngoại lệ bắt buộc giữ trong bản bàn giao: nếu Y đã giữ bình hợp lệ trước, không chấp nhận O-X theo lời hứa có sẵn chỉ vì X đã có báo giá. Cần trả thiếu bình hoặc đề nghị bản mua mới được X đồng ý; khoản tiền đã thu nếu có đi vào luồng xử lý tiền riêng, không tước quyền của Y. Khi dữ liệu nguồn không còn đáng tin, trả trạng thái cần xác minh thay vì báo chắc đã giữ.

## 11. Hợp đồng đầu ra để đội sản phẩm và vận hành dùng được

### 11.1. Không trả một số trơ trọi

Đối với mỗi yêu cầu kiểm tra, cần mô tả được:

| Nhóm | Nội dung cần có |
| :--- | :--- |
| Phạm vi | SKU, biến thể, đơn vị bán, địa chỉ/vùng, kênh, thời hạn đáp ứng |
| Phiên bản | Bản giỏ/xác nhận, chính sách tồn, dữ liệu nguồn dùng để quyết định |
| Mô hình | Có sẵn, đặt trước theo lịch, chờ nguồn, sản xuất, nguồn nhà cung cấp hoặc hỗn hợp |
| Cấu phần | Nguồn gộp/ròng, phần đã giữ, phần bảo vệ, hạn mức và phần không đủ điều kiện |
| Kết quả | Số kiểm tra được, cách giao/hạn giao, điều kiện còn phải xác nhận |
| Quyền | Chỉ là báo giá hay đã giữ; định danh giữ, lượng, chủ thể và hiệu lực nếu có |
| Ngoại lệ | Lý do giới hạn, phần thiếu, số liệu âm, nguồn lỗi/thông tin hết độ tin cậy |

Ví dụ bản diễn giải nghiệp vụ trước giữ:

```json
{
  "sku": "BINH",
  "unit": "cai",
  "model": "on_hand_only",
  "requested_quantity": 1,
  "eligible_location": "A",
  "sellable_before_holds": 1,
  "effective_holds": 0,
  "protection_not_already_deducted": 0,
  "quantity_for_new_commitment_at_check": 1,
  "reservation_created": false,
  "decision_meaning": "can_attempt_reservation_not_exclusive_ownership"
}
```

Đây là mẫu trao đổi yêu cầu, không phải chuẩn API bắt buộc. Sau khi giữ thành công, phản hồi cần nói rõ quyền đã được tạo và kết quả cũ phải được nhận diện khi gửi lại. Không gọi một kết quả kiểm tra trước giữ là “đã đặt thành công”.

### 11.2. Bảng ánh xạ mô hình–công thức tham chiếu

| Mô hình | Cách tính tham chiếu | Cửa kiểm tra không được bỏ |
| :--- | :--- | :--- |
| Tồn hiện có, đầu vào gộp | `max(0, S − R − B)` | `S` chưa trừ `R/B`; quyền giữ hiệu lực; chốt cạnh tranh |
| Tồn tự do đã trừ giữ | `max(0, F − B)` | Không trừ `R` lần nữa; xem `B` đã nằm trong `F` chưa |
| Nhiều kho, cho chia dòng | Tổng `A_i` của nguồn đủ điều kiện | Phương án giao, hạn giao, các dòng dùng chung nguồn |
| Một dòng một kho | Cực đại `A_i` trong nguồn đủ điều kiện | Nếu cả giỏ một kho phải kiểm tra tất cả dòng đồng thời |
| Kênh hạn mức mềm trên pool chung | `min(A_pool, hạn mức kênh còn lại)` | Chốt cả pool lẫn hạn mức, không cộng các cực đại kênh |
| Nguồn theo lịch | Giới hạn nhận mới không làm âm các mốc bị ảnh hưởng | Cam kết cũ, độ tin cậy và thời điểm nguồn dùng được |
| Có sẵn cộng hàng chờ có giới hạn | Phần có sẵn + phần chờ còn được phép, nếu không trùng | Tách lời hứa, lượng chờ, thời hạn và chính sách phối hợp |
| Sản xuất theo đơn | Nhỏ nhất của nguồn năng lực/vật tư/hạn mức phù hợp | Dùng chung tài nguyên, cấu hình, thời gian hoàn tất |
| Nhà cung cấp giao thẳng | Nguồn ròng NCC trừ phần chiếm chưa phản ánh và bảo vệ riêng | Tuổi dữ liệu, xác nhận độc quyền, phạm vi phục vụ |
| Combo lắp từ cấu phần | Nhỏ nhất `floor(nguồn_j / định mức_j)` | Gộp nhu cầu cả giỏ; địa điểm và nguồn không trùng |

Không áp dụng một dòng bảng cho mọi mặt hàng chỉ vì chung module. Một đơn hỗn hợp có thể gồm hàng có sẵn và đặt trước; việc có cho tách cam kết, thu tiền/giao một phần hoặc chờ chung phải là quyết định sản phẩm rõ ràng.

## 12. Ngoại lệ và tiêu chí nghiệm thu theo từng dòng hàng

Một bộ kiểm thử hữu ích không chỉ thay con số trong phép trừ. Cần kiểm chứng các ý nghĩa và điểm chốt sau:

| Tình huống | Kết quả nghiệp vụ phải quan sát được |
| :--- | :--- |
| Trường đầu vào đã trừ quyền giữ | Công thức không trừ giữ lần nữa; kết quả khớp phép tính từ nguồn gộp |
| Một đơn vị mang hai nhãn không bán được | Chỉ bị loại một lần theo phân loại đã công bố |
| Hai người mua đơn vị cuối | Tổng quyền hiệu lực không vượt nguồn được phép; người thua không được báo đã giữ thành công |
| Cùng yêu cầu giữ được gửi lại | Một quyền với một lượng; không thêm giữ, đơn hoặc tiêu thụ mã |
| Cùng mã nhưng đổi lượng | Không sửa ngầm quyền gốc; xử lý xung đột/thay đổi qua luồng đã quy định |
| Giữ checkout chuyển thành đơn | Tổng lượng chiếm nguồn không tăng hai lần |
| Xuất một phần | Giảm hàng và giải phân bổ tương ứng; phần chưa xuất vẫn được bảo vệ |
| Hủy cạnh tranh bàn giao | Chỉ một quyết định có hiệu lực cho cùng phần số lượng; không vừa giải nguồn vừa xuất theo quyền cũ |
| Nguồn có lượng ròng âm | Nhận mới bằng 0, đồng thời hiện thiếu hụt để xử lý; không che bằng chặn dưới |
| Kho không phục vụ địa chỉ | Không tham gia tổng nhận được của khách này |
| Yêu cầu một dòng một nguồn | Không nhận lượng vượt cực đại nguồn dù tổng mạng lưới đủ |
| Hai kênh dùng pool chung | Tổng cấp cho các kênh không vượt pool; hạn mức không tạo hàng mới |
| Lời hứa tương lai dùng nguồn chung | Nhận mới không làm thiếu tại một mốc về sau đã có cam kết |
| Lô nhập bị lùi | Ngừng hứa mới sai hạn và xác định đơn cũ bị ảnh hưởng |
| Combo cùng giỏ có bán lẻ cấu phần | Cộng đúng nhu cầu linh kiện trước khi cấp, không kiểm tra từng dòng riêng rồi cho qua |
| Hàng trả và khoản hoàn | Chỉ hàng kiểm tra đủ điều kiện mới tăng nguồn bán; hoàn không tự nhập kho |

Mẫu tiêu chí Given–When–Then cho hàng cuối:

- **Given** BINH tại A có `S = 1`, không giữ và không bảo vệ, X/Y cùng yêu cầu 1; **When** X được cấp quyền hiệu lực trước; **Then** Y không được cấp thêm quyền trên cùng đơn vị, lượng nhận mới bằng 0 và X gửi lại không tạo tác động thứ hai.
- **Given** hai kho có `A_A = 4`, `A_B = 3` nhưng một dòng phải đi từ một nguồn; **When** khách yêu cầu 6; **Then** không chấp nhận với lời hứa hiện tại chỉ vì tổng bằng 7; nếu đề nghị chia phải báo phương án và chỉ chốt sau sự đồng ý cần thiết.
- **Given** một áo đã giao được trả và đang cách ly, khoản hoàn đã thành công; **When** tính tồn nhận mới; **Then** áo chưa làm tăng nguồn bán cho tới khi có quyết định chất lượng/nhập lại hợp lệ, thông báo hoàn lặp không làm phát sinh hàng.
- **Given** bảng nguồn D1/D3/D5 của mục 7; **When** có yêu cầu thêm 2 đáp ứng tại D3 mà không được đổi các cam kết cũ; **Then** không nhận đủ 2 chỉ vì `F(D3) = 5`, vì sau nhận mốc D5 sẽ thiếu mức bảo vệ hoặc nghĩa vụ đã có.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả | Hướng sửa cụ thể |
| :--- | :--- | :--- |
| Dùng tồn vật lý làm tồn nhận đơn | Bán cả hàng đã giữ, lỗi hoặc cách ly | Xác định nguồn đủ điều kiện và trừ đúng quyền còn hiệu lực |
| Trừ giữ khỏi số đã ròng | Báo hết hàng giả, mất doanh thu | Lập ánh xạ gộp/ròng và đối chiếu hai cách tính |
| Chỉ kiểm tra số tổng toàn mạng | Hứa hàng không thể giao đúng địa chỉ/hạn | Lọc nguồn và chứng minh phương án phân bổ khả thi |
| Cộng số công bố ở mọi kênh | Biến một nguồn thành nhiều lời hứa | Chốt pool chung hoặc pool cứng không giao nhau |
| Giải giữ khi nhặt hàng nhưng hàng vẫn nằm trong nguồn | Cùng hàng được bán thêm trước khi xuất | Giữ nhất quán nguồn và phân bổ theo mốc vật lý đã chọn |
| Trừ hàng khi xuất nhưng giữ mãi phân bổ đã xuất | Thiếu tồn tự do giả | Giải đúng lượng phân bổ cùng nghiệp vụ xuất, bảo vệ phần còn lại |
| Tự cộng lô nhập vào “có sẵn” | Cam kết sai ngày, khách trả tiền rồi mới biết chờ | Tách nguồn hiện tại và nguồn theo lịch cùng mức tin cậy |
| Tính `F(ngày giao)` mà bỏ nghĩa vụ về sau | Lấy hàng dành cho đơn cũ giao sau | Kiểm tra các mốc ảnh hưởng hoặc phân bổ nguồn độc lập có chứng minh |
| Coi bật nợ hàng là nhận vô hạn | Backlog không có khả năng đáp ứng | Nêu hạn mức, thời gian chờ, cơ chế dừng nhận và cách báo khách |
| Tính combo và dòng lẻ riêng | Cùng linh kiện bị sử dụng hai lần | Quy đổi rồi gộp tổng nhu cầu cấu phần của cả giỏ |
| Hoàn tiền là tăng tồn | Bán hàng chưa về hoặc đang lỗi | Tách tiền, quyền trả, nhận hàng và quyết định bán lại |
| Gửi lại làm giữ lần nữa | Một ý định chiếm nhiều hàng/mã | Dùng kết quả đã chốt theo danh tính và dữ kiện; đối chiếu từng sổ tác động |

## Bài thực hành

### Bài 1. Hai nguồn dữ liệu cho cùng một kho

Một SKU có 20 cái vật lý, trong đó 3 cái cách ly, 2 cái hàng mẫu không được bán. Hai nhóm này không chồng nhau. Có 6 cái giữ hiệu lực; mức bảo vệ là 2 cái. Một dịch vụ khác trả về trường `free_to_allocate = 9`, đã trừ 6 cái giữ nhưng chưa trừ bảo vệ.

Yêu cầu:

1. Tính lượng nhận mới theo dữ liệu gộp và theo `free_to_allocate`.
2. Chỉ ra điểm không khớp nếu hai nguồn không cho cùng kết quả.
3. Nếu chỉ bán hộp 4 cái, có thể nhận thêm bao nhiêu hộp nguyên?
4. Sau khi một quyền giữ 2 cái được chuyển sang phân bổ đơn, lượng nhận mới có thay đổi không, nếu không có sự kiện khác?

<details>
<summary>Tự đối chiếu bài 1</summary>

Nguồn đủ điều kiện là `S = 20 − 3 − 2 = 15`. Từ dữ liệu gộp, nhận mới `15 − 6 − 2 = 7`. Từ số tự do, `9 − 2 = 7`. Hai cách khớp vì `9 = 15 − 6`; nếu lấy 9 trừ thêm 6 sẽ trừ giữ hai lần.

Số hộp nguyên là `floor(7 / 4) = 1`, không phải 2. Chuyển 2 cái từ giữ checkout sang phân bổ đơn không thay tổng `R`, nên khả năng nhận mới vẫn 7 cái hoặc 1 hộp theo quy cách bán. Cần giữ quan hệ chuyển tiếp để một nguồn không đồng thời có hai khoản chiếm cho cùng ý định.

</details>

### Bài 2. Đủ tổng nhưng không đủ phương án giao

Khách muốn 5 áo cùng biến thể. Kho A có nguồn đủ điều kiện 7, giữ 3, bảo vệ 1; kho B có nguồn đủ điều kiện 6, giữ 2, bảo vệ 1. Cả hai kho phục vụ địa chỉ và kịp hạn. Kho C còn tự do 20 nhưng không giao tới vùng khách.

Yêu cầu:

1. Tính khả năng nhận nếu cho chia một dòng qua A/B.
2. Nếu một dòng bắt buộc đi từ một kho, có nhận 5 không?
3. Giả sử kênh web chỉ còn hạn mức nhận thêm 4 trên pool A/B, kết quả cho yêu cầu 5 thay đổi thế nào?
4. Nếu cho khách chọn chia giao, cần xác nhận thêm những gì ngoài con số tồn?

<details>
<summary>Tự đối chiếu bài 2</summary>

`A_A = 7 − 3 − 1 = 3`, `A_B = 6 − 2 − 1 = 3`. Cho chia dòng thì nguồn là 6 và có thể tìm phương án 3+2 để đáp ứng 5. Kho C không tham gia vì không đủ điều kiện phục vụ.

Một dòng một kho thì tối đa 3, nên không nhận 5 theo cam kết đó. Nếu web còn hạn mức mềm 4, cửa web tối đa `min(6, 4) = 4` ngay cả khi cho chia; không tự vượt hạn mức hoặc ghi tồn mạng lưới chỉ còn 4 cho mọi kênh.

Khi đề nghị chia, phải nêu nguồn/nhóm giao, ngày hoặc khoảng giao, phí và cách áp dụng quyền lợi liên quan; có sự đồng ý cần thiết trước khi chốt phiên bản mua. Tồn đủ không có nghĩa khách đã chấp nhận phí hoặc lịch mới.

</details>

### Bài 3. Nguồn ngày sau đang bảo vệ một đơn đã hứa

Đầu kỳ có 8 đơn vị đủ điều kiện. Bảo vệ cố định 1. Có lô 5 đơn vị đủ điều kiện dùng ở D4. Nghĩa vụ đã chốt: 4 đơn vị đến D2 và 6 đơn vị đến D7. Không có nguồn hoặc nghĩa vụ khác; các lời hứa cũ không được đổi.

Yêu cầu:

1. Lập `F(D2)`, `F(D4)`, `F(D7)` theo cùng điểm gốc.
2. Có nhận thêm 4 để đáp ứng ở D4 không?
3. Tối đa nhận mới ở D4 theo mô hình kiểm tra mọi mốc bị ảnh hưởng là bao nhiêu?
4. Nếu lô 5 bị lùi sang D8, chỉ đổi lượng hiển thị thành 0 đã đủ chưa?

<details>
<summary>Tự đối chiếu bài 3</summary>

| Mốc | Nguồn cộng dồn | Nghĩa vụ cũ cộng dồn | Bảo vệ | `F(t)` |
| :--- | ---: | ---: | ---: | ---: |
| D2 | 8 | 4 | 1 | 3 |
| D4 | 13 | 4 | 1 | 8 |
| D7 | 13 | 10 | 1 | 2 |

Không nhận thêm 4 tại D4 vì lượng này sẽ tiêu nguồn làm `F(D7)` giảm từ 2 xuống −2. Tối đa theo các mốc D4 trở đi là `min(8, 2) = 2`. Không chỉ dùng con số 8 ở D4.

Nếu lô về D8, tại D7 nguồn cộng dồn còn 8 và nghĩa vụ cũ là 10, nên `F(D7) = −3`. Kế hoạch cũ đã thiếu, không chỉ mất khả năng nhận mới. Cần xác định đơn chịu tác động, phương án bù/đổi hạn/hủy theo quyền và chính sách, đồng thời cập nhật thông tin liên quan. Không âm thầm coi ngày nhập trễ là lời hứa mới mà khách đã đồng ý.

</details>

### Bài 4. Combo dùng chung linh kiện và hoàn một phần

Cửa hàng chỉ bán từ nguồn hiện có. Combo K gồm 2 cốc và 1 khay, được lắp khi có đơn. Sau tất cả quyền giữ và mức bảo vệ cũ, nguồn linh kiện tự do là 9 cốc và 4 khay tại cùng kho. Khách xác nhận mua 3 combo K và thêm 4 cốc lẻ. Một combo có giá hàng thực trả đã chốt 180.000 đồng, phân bổ 60.000 cho mỗi cốc và 60.000 cho khay; cốc lẻ có giá thực trả 70.000. Phí giao là 20.000 toàn đơn. Không có thuế/phí khác trong ca.

Yêu cầu:

1. Tính số combo tối đa nếu không có dòng cốc lẻ.
2. Kiểm tra cả giỏ, nêu phần thiếu; không tự thay số khách đã xác nhận.
3. Khách đồng ý sửa dòng lẻ còn 3 cốc, có bản xác nhận mới và giữ thành công cả giỏ. Tính lượng linh kiện bị giữ và tổng tiền.
4. Sau giao đủ, khách được duyệt trả một cốc lẻ, tiền hoàn 70.000; cốc đang chờ kiểm tra. Xác định tác động tồn và tiền. Khi kiểm tra đạt rồi nhận lại cùng thông báo hai lần, tác động đúng là gì?
5. Nêu ba điều phải kiểm chứng khi khách gửi lại yêu cầu đặt vì mất phản hồi.

<details>
<summary>Tự đối chiếu bài 4</summary>

Nếu chỉ mua combo, tối đa `min(floor(9/2), floor(4/1)) = 4` bộ. Nhưng giỏ ban đầu cần `3×2 + 4 = 10` cốc và 3 khay, thiếu 1 cốc. Không được chấp nhận cả giỏ chỉ vì 3 combo và 4 cốc đều đủ khi kiểm riêng. Có thể đề nghị phương án khác nhưng không tự sửa cam kết của khách.

Sau khi khách xác nhận mới 3 combo và 3 cốc lẻ, nhu cầu là 9 cốc và 3 khay, vừa đủ. Giữ một lần cho bản xác nhận này; nguồn tự do còn 0 cốc và 1 khay. Tổng hàng `3×180.000 + 3×70.000 = 750.000`; cộng phí 20.000, tổng thu 770.000 đồng.

Hoàn một cốc lẻ theo quyền đã duyệt là 70.000, thu ròng sau hoàn thành công 700.000. Cốc chưa kiểm tra không tăng nguồn bán. Khi kiểm tra đạt và nhập lại hợp lệ, nguồn bán tăng đúng 1 cốc; nhận cùng thông báo hai lần không tăng thành 2. Không lấy phân bổ cốc trong combo 60.000 để hoàn cho dòng cốc lẻ, cũng không nhập thêm khay vì trả một cốc.

Ba nhóm kiểm chứng tối thiểu khi gửi lại:

- Vẫn đúng một kết quả đặt cho bản xác nhận mới, không phát sinh đơn thứ hai.
- Vẫn đúng 9 cốc và 3 khay bị chiếm cho lần mua, không cộng giữ thêm; nếu có luồng chuyển giữ sang đơn thì không tính hai lần.
- Tiền, ưu đãi nếu có và thông báo theo đúng kết quả đã có, không khởi tạo thêm khoản thu hoặc tiêu thụ quyền lần nữa. Một đơn duy nhất không tự chứng minh các sổ tác động khác đã chống trùng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng tên trường `available` nhưng hai nguồn có thể cần hai công thức khác nhau?
2. Lượng nhận mới đã chặn dưới bằng 0 có đủ để kết luận kế hoạch không bị thiếu hàng không?
3. Vì sao tổng số đủ ở nhiều kho chưa chứng minh một đơn giao chung có thể được nhận?
4. Tại sao giới hạn nhận thêm ở D3 phải xét cả nghĩa vụ D5 trong mô hình cộng dồn của bài?
5. Có thể cộng các cực đại web và sàn trên cùng một pool để làm kế hoạch cam kết chắc chắn không?
6. Một quyền giữ chuyển từ checkout sang đơn và một khoản hoàn thành công có tự làm tăng lượng bán được không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Tên không cho biết trường đã trừ giữ, bảo vệ hoặc loại nguồn nào. Phải ánh xạ ý nghĩa và mốc cập nhật; nguồn gộp trừ `R/B` chưa phản ánh, nguồn ròng không trừ lại những phần đã nằm trong nó.
2. Không. `max(0, A_raw)` chỉ chặn quyền nhận mới; `A_raw < 0` vẫn chỉ ra thiếu hụt hoặc vi phạm bảo vệ. Phải giữ sai lệch để tìm nghĩa vụ chịu ảnh hưởng và phương án xử lý.
3. Từng kho có thể chỉ đủ một phần hoặc không phục vụ đúng vùng/hạn. Giao chung đòi một phương án đồng thời đáp ứng các dòng dưới ràng buộc đã công bố; cộng từng cực đại có thể tạo một phương án không tồn tại.
4. Nhận mới ở D3 làm tiêu nguồn mà cam kết D5 cũng đang dựa vào. Kiểm tra mọi mốc bị ảnh hưởng ngăn lời hứa mới lấy nguồn của nghĩa vụ cũ; chỉ nhìn D3 bỏ qua tác động này.
5. Không. Hai cực đại cùng dựa vào nguồn chung, nên cộng chúng có thể hứa một đơn vị hai lần. Mỗi lần cấp phải kiểm tra pool và hạn mức; chỉ các pool cứng thực sự không giao nhau mới có thể cộng theo phạm vi phù hợp.
6. Không tự tăng. Chuyển quyền cùng nguồn/lượng không đổi tổng chiếm; hoàn xác nhận tiền chứ không xác nhận hàng bán lại. Nguồn chỉ đổi theo nghiệp vụ kho hoặc giải quyền có hiệu lực và bằng chứng tương ứng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi biến có SKU/biến thể, đơn vị bán, vị trí, kênh và mốc hiệu lực rõ ràng.
- [ ] Ánh xạ đầu vào gộp/ròng chứng minh không trừ lại quyền giữ hoặc bảo vệ đã phản ánh.
- [ ] Loại hàng lỗi/cách ly bằng tập không chồng lấn; không loại cùng đơn vị hai lần.
- [ ] Lưu cả lượng nhận mới không âm và sai lệch nguồn âm để đối soát cam kết cũ.
- [ ] Chọn đúng tổng nguồn đủ điều kiện hoặc cực đại một nguồn theo cách giao đã chốt.
- [ ] Hạn mức kênh không tạo thêm hàng; cấp quyền kiểm tra cả hạn mức lẫn pool dùng chung.
- [ ] Lời hứa theo lịch bảo vệ mọi mốc nghĩa vụ bị ảnh hưởng, có phương án khi nguồn về trễ.
- [ ] Combo và dòng lẻ dùng chung linh kiện được quy đổi và cộng nhu cầu của cả giỏ trước khi giữ.
- [ ] Hai người xin sản phẩm cuối chỉ có lượng giữ hiệu lực không vượt nguồn; gửi lại không thêm giữ, đơn, mã hoặc thu.
- [ ] Chuyển quyền checkout sang đơn không cộng chiếm lần hai; xuất giảm nguồn và giải đúng phần đã xuất.
- [ ] Đối chiếu ca O-X: thu 750.000, hoàn 270.000, ròng 480.000; áo chỉ tăng nguồn sau quyết định nhập bán lại hợp lệ.
- [ ] Phản hồi phân biệt kiểm tra với đã giữ, nêu phần thiếu và không tự sửa phí, ngày hoặc giỏ khách đã xác nhận.

## 13. Cách chốt công thức trong một đặc tả thực tế

Trước khi ký duyệt một công thức, người phân tích nên yêu cầu đội nghiệp vụ đi qua một đơn vị hàng từ lúc có thể bán tới khi giữ, xuất, hủy hoặc nhận trả. Ở mỗi bước, chỉ rõ đơn vị đó đang nằm trong nguồn nào, quyền nào đang chiếm nó và sự kiện nào có quyền thay đổi hai bên.

Một bản chốt dùng được cần nêu:

1. Công thức và định nghĩa gộp/ròng của từng biến, cùng đơn vị và phạm vi.
2. Ràng buộc nguồn, kênh, ngày hứa và cách phối hợp các dòng của giỏ.
3. Quyền giữ nào tính vào công thức, quyền nào đã được phản ánh và cách xử lý hết hạn/chuyển tiếp.
4. Điểm chốt đủ thẩm quyền khi cạnh tranh, gửi lại, nguồn chậm hoặc kết quả chưa rõ.
5. Cách trình bày phần có sẵn/chờ nguồn và phương án thay đổi phải được khách đồng ý.
6. Bằng chứng đối chiếu khi kết quả âm hoặc nguồn không còn bảo đảm các đơn cũ.

Mục tiêu không phải có một công thức thật ngắn dùng cho mọi mô hình. Mục tiêu là mỗi lượng được nhận thêm đều có nguồn và quyền tương ứng, không dùng một đơn vị hai lần, không trừ một nghĩa vụ hai lần và không biến một ước tính thành lời hứa vượt khả năng thực hiện.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra các trạng thái hàng để lập ánh xạ giữa số hiện có, số đã cam kết và số chưa thể bán; không suy công thức chung chỉ từ tên trường.
2. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra quan hệ nguồn, lượng có thể bán và các khoản giữ để đối chiếu thời điểm giữ/giải với mô hình của bài.
3. [Microsoft Learn — Order promising](https://learn.microsoft.com/en-us/dynamics365/supply-chain/sales-marketing/delivery-dates-available-promise-calculations): Tra khái niệm hứa hàng theo ngày, nguồn và nhu cầu khi phân biệt tồn hiện tại với khả năng đáp ứng theo lịch. Công thức minh họa và chính sách nhận đơn trong bài là giả định đã nêu, không khẳng định mọi nền tảng triển khai giống nhau.
