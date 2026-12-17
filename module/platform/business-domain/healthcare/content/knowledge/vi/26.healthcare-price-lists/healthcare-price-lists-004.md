# Định giá gói dịch vụ và phân bổ giá cho các thành phần

> **Trọng tâm bài học:** Mô hình hóa tổng giá gói đã được duyệt và phân bổ xuống từng dòng, từng đơn vị thành phần để tái lập được giá trị khi sử dụng hoặc hủy một phần. **Nguyên tắc cốt lõi:** Giữ nguyên bản chụp đã chốt, bảo toàn tổng qua từng cấp làm tròn và tách giá phân bổ, trách nhiệm từng bên, quyết định duyệt hoàn và dòng tiền đã hoàn thành.

## Mục tiêu học tập

1. Phân biệt giá gói, giá tham chiếu thành phần, giá phân bổ và trách nhiệm chi trả.
2. Xác định dữ liệu phải được chụp lại khi một giao dịch gói được chốt.
3. Tính phân bổ có trọng số, xử lý số lượng và làm tròn mà không lệch tổng.
4. Mô tả nhánh hủy thành phần đã thu tiền theo một chính sách giả lập được nêu rõ.
5. Thiết kế kiểm tra và quyền thao tác để giải thích lại mỗi con số sau điều chỉnh.

## 1. Phạm vi và mục đích

Trong vận hành cơ sở y tế, một gói có thể được quản lý với một giá chung nhưng lại chứa nhiều thành phần được đặt, thực hiện, hủy hoặc đối soát vào những thời điểm khác nhau. Nếu hệ thống chỉ lưu giá gói, người vận hành khó xác định phần giá trị gắn với thành phần còn hiệu lực, phần cần xem xét hoàn và phần từng bên chịu. Nếu chỉ lưu giá từng thành phần, hệ thống có thể không tái lập được tổng giá gói đã được chốt.

Bài này phân tích cách mô hình hóa giá gói và phân bổ tổng giá đó xuống các thành phần để truy vết nghiệp vụ. Hai quyết định cần tách biệt:

- **Định giá gói:** xác lập tổng giá của một phiên bản gói theo phương án được người có thẩm quyền nghiệp vụ phê duyệt.
- **Phân bổ giá:** chia tổng giá đã chốt cho các dòng hoặc từng đơn vị thành phần bằng quy tắc xác định trước.

Toàn bộ mã, số liệu và quy tắc dưới đây đều là **giả lập**. Đơn vị tính là **đơn vị mô phỏng (ĐVMP)**, không phải mức giá thực tế hay khuyến nghị giá. Các mã `CMP-A`, `CMP-B`, `CMP-C` không chỉ định dịch vụ chuyên môn nào. Các bảng là sổ theo dõi nội bộ phục vụ học tập, **không phải hóa đơn**. Bài không lựa chọn dịch vụ lâm sàng, không diễn giải pháp luật, không xác định quyền lợi bảo hiểm và không hướng dẫn chẩn đoán hoặc điều trị.

## 2. Bốn lớp số liệu không được đánh đồng

| Lớp | Ý nghĩa trong bài | Không được suy ra tự động |
|---|---|---|
| Giá tham chiếu của thành phần | Cơ sở tạo trọng số tại một phiên bản bảng tham chiếu | Không phải số tiền đương nhiên phải thu khi bán trong gói |
| Tổng giá gói được chốt | Giá trị giao dịch gói theo cấu hình và điều kiện giả lập đã duyệt | Không phải tổng của các giá tham chiếu nếu gói có chênh lệch giá |
| Giá phân bổ | Phần tổng giá gói gắn với một dòng hoặc một đơn vị thành phần | Không tự tạo quyền được hoàn, nghĩa vụ thanh toán hay chứng từ |
| Trách nhiệm của từng bên | Phần nghĩa vụ giả lập được gán cho người bệnh và bên chi trả mô phỏng | Không đồng nghĩa với tiền đã nhận hoặc khoản đã được bên khác chấp thuận |

Ví dụ, một dòng có giá phân bổ 340.000 ĐVMP. Trách nhiệm giả lập của người bệnh là 204.000 và của bên chi trả là 136.000. Dù người bệnh đã thanh toán đủ phần của mình, vẫn không được kết luận toàn bộ dòng đã thu đủ nếu bên chi trả chưa chuyển tiền.

Cũng không được dùng một giá trị cho nhiều mục đích mà không chỉ rõ tên. Nếu hệ thống còn cần phân bổ để báo cáo kế toán, tính chi phí nội bộ hoặc đo hiệu quả, đó là các mô hình riêng cần yêu cầu và phê duyệt riêng. Phân bổ phục vụ truy vết vận hành trong bài này không tự thay thế các mô hình đó.

## 3. Chốt giá gói là một quyết định có phiên bản

### 3.1. Đầu vào cần được thống nhất

BA cần làm rõ với người phụ trách nghiệp vụ các dữ kiện sau, thay vì tự chọn mức giá:

- Mã gói, phiên bản, thời gian hiệu lực và nhóm giao dịch được áp dụng.
- Danh sách mã thành phần, số lượng được bao gồm và đơn vị đếm.
- Các khoản nào nằm trong tổng giá và các khoản nào nằm ngoài phạm vi mô phỏng.
- Tổng giá gói do ai đề xuất, ai duyệt và điều kiện nào phải được thỏa mãn trước khi sử dụng.
- Giá tham chiếu chỉ làm trọng số hay còn có một vai trò khác đã được duyệt.
- Có cho phép thay thành phần, hủy một phần hoặc chuyển phần chưa sử dụng hay không.
- Khi điều chỉnh, giữ giá phân bổ ban đầu hay tính lại phần còn lại theo một phương án mới.
- Cách tách trách nhiệm chi trả, cách làm tròn và cách xử lý khi dữ liệu bên chi trả còn chờ xác nhận.

Các điều kiện này phải được biểu diễn rõ trong cấu hình hoặc quy trình duyệt. Không để nhân viên tự suy từ tên gói như “ưu đãi”, “trọn gói” hoặc “miễn phí”.

### 3.2. Quan hệ giữa cấu hình và giao dịch

Một phiên bản cấu hình gói có thể được nhiều giao dịch sử dụng. Mỗi giao dịch cần lưu bản chụp thông tin đã áp dụng. Sau khi chốt giao dịch, sửa bảng tham chiếu hiện hành không được âm thầm thay các số đã chốt.

Ví dụ:

- `PKG-SIM-01/V1`: gói gồm ba loại mã, tổng bốn đơn vị thành phần.
- `PRICE-SIM-01/V1`: tổng giá giả lập được duyệt là 850.000 ĐVMP.
- `ALLOC-WEIGHT/V1`: dùng tổng giá tham chiếu theo số lượng làm trọng số.
- `CANCEL-KEEP/V1`: giữ giá phân bổ gốc của phần còn lại khi hủy một đơn vị chưa thực hiện.
- `TX-SIM-001`: giao dịch đã chốt các phiên bản trên.

Khi có `PRICE-SIM-01/V2`, giao dịch cũ vẫn giải thích được bằng `V1`. Muốn áp dụng cách tính mới cho giao dịch cũ phải có một nghiệp vụ điều chỉnh được duyệt và có lưu vết; không ghi đè bản chụp cũ.

## 4. Mô hình dữ liệu tối thiểu

| Đối tượng | Trường quan trọng | Vai trò |
|---|---|---|
| Cấu hình gói | `package_id`, `package_version`, trạng thái, khoảng hiệu lực | Xác định gói nào được phép đưa vào giao dịch |
| Dòng cấu hình | `component_id`, `line_id`, `quantity`, đơn vị đếm | Xác định thành phần và số lượng bao gồm |
| Phiên bản giá | `price_version`, `package_total`, `simulation_unit` | Lưu tổng giá được duyệt |
| Quy tắc phân bổ | `allocation_rule_version`, cơ sở trọng số, quy tắc làm tròn | Cho phép tính lại từ dữ kiện đã chốt |
| Giao dịch gói | `transaction_id`, các mã phiên bản, trạng thái, người chốt | Gắn một bản chụp giá với một giao dịch cụ thể |
| Dòng phân bổ | `allocation_line_id`, trọng số, giá trước và sau làm tròn | Giải thích giá trị gắn với từng loại thành phần |
| Đơn vị thành phần | `component_instance_id`, trạng thái thực hiện, giá phân bổ | Theo dõi từng đơn vị khi dòng có số lượng lớn hơn một |
| Phân chia trách nhiệm | bên chịu, số tiền, trạng thái xác nhận, phiên bản quy tắc | Tách nghĩa vụ giả lập khỏi phân bổ theo thành phần |
| Thu, hoàn và điều chỉnh | mã sự kiện, số tiền, bên, sự kiện gốc, trạng thái | Phân biệt dự kiến, được duyệt và đã hoàn thành |
| Nhật ký | người thao tác, thời điểm, lý do, bản trước/sau, mã yêu cầu | Kiểm tra việc thay đổi và xử lý gửi lặp |

Không dùng vị trí dòng trên màn hình làm định danh. Một dòng có hai đơn vị cần hai `component_instance_id` ổn định nếu hệ thống cho phép hủy hoặc thực hiện riêng từng đơn vị.

### Phân biệt với các đối tượng y tế khác

- **Hồ sơ người bệnh** xác định chủ thể của giao dịch, không phải bản thân gói.
- **Lịch hẹn** là việc bố trí một thời điểm. Đổi lịch không tự nhân đôi quyền sử dụng gói.
- **Lượt khám** là ngữ cảnh vận hành. Nếu cho phép một gói được sử dụng qua nhiều lượt, phải có liên kết rõ thay vì suy đoán từ lịch hẹn.
- **Chỉ định** là đối tượng yêu cầu thực hiện trong quy trình đã được xác lập. Liên kết chỉ định với một đơn vị thành phần không có nghĩa mô hình giá được quyền tự tạo hoặc lựa chọn chỉ định.
- **Kết quả** là đầu ra có thể có phiên bản. Điều chỉnh kết quả không tự phát sinh thay đổi giá hoặc tự khôi phục một đơn vị gói đã dùng.

## 5. Phân bổ tổng giá theo trọng số

### 5.1. Công thức cho dòng có số lượng

Trong mô hình giả lập này:

- `P`: tổng giá gói đã chốt.
- `q_i`: số lượng thành phần của dòng `i`.
- `r_i`: giá tham chiếu cho một đơn vị thành phần ở bản chụp đã chọn.
- `w_i = q_i × r_i`: trọng số của dòng.
- `W = tổng(w_i)`: tổng trọng số.
- `a_i* = P × w_i / W`: giá phân bổ chưa làm tròn của dòng.
- `a_i`: giá phân bổ sau làm tròn và điều chỉnh phần dư.

Điều kiện của ví dụ: `P` là số nguyên không âm theo ĐVMP, `q_i` là số nguyên dương, `r_i ≥ 0`, `W > 0`, đơn vị tiền mô phỏng nhỏ nhất là 1 ĐVMP. Bài không mô hình hóa số lượng phân số hoặc số tiền âm. Các trường hợp đó cần quy tắc riêng, không được tự đưa vào công thức.

Các bất biến bắt buộc:

```text
Tổng a_i = P
Tổng giá các đơn vị thuộc dòng i = a_i
Giá phân bổ của mỗi dòng và mỗi đơn vị không âm
Mỗi đơn vị thành phần xuất hiện đúng một lần trong bản phân bổ đang hiệu lực
```

Nếu mọi trọng số đều bằng 0 mà `P > 0`, không chia đều ngầm định. Chặn chốt giao dịch và yêu cầu sửa cấu hình hoặc chọn một phương pháp được duyệt. Nếu một dòng có trọng số 0, công thức cho dòng đó giá phân bổ 0; phải ghi rõ đây có phải chủ ý của mô hình không, vì điều đó ảnh hưởng đến nhánh hủy.

### 5.2. Ví dụ phân bổ chính

Giao dịch `TX-SIM-001` có tổng giá gói **850.000 ĐVMP**. Không có khoản khác trong phạm vi ví dụ.

| Dòng | Mã chung | Số lượng | Tham chiếu một đơn vị | Trọng số dòng | Tỷ trọng | Phân bổ dòng |
|---|---|---:|---:|---:|---:|---:|
| `L-A` | `CMP-A` | 1 | 400.000 | 400.000 | 40% | 340.000 |
| `L-B` | `CMP-B` | 2 | 150.000 | 300.000 | 30% | 255.000 |
| `L-C` | `CMP-C` | 1 | 300.000 | 300.000 | 30% | 255.000 |
| **Tổng** | | **4** | | **1.000.000** | **100%** | **850.000** |

Tổng giá tham chiếu lớn hơn tổng giá gói 150.000 ĐVMP. Đây chỉ là chênh lệch giữa hai tập số giả lập, không phải nhận định mức giảm phù hợp trên thị trường.

Phân bổ tiếp xuống từng đơn vị:

| Đơn vị thành phần | Dòng gốc | Giá phân bổ |
|---|---|---:|
| `A-01` | `L-A` | 340.000 |
| `B-01` | `L-B` | 127.500 |
| `B-02` | `L-B` | 127.500 |
| `C-01` | `L-C` | 255.000 |
| **Tổng** | | **850.000** |

Không chia tổng 850.000 cho bốn đơn vị để được 212.500 mỗi đơn vị, vì đó là một phương pháp phân bổ khác, không còn dùng trọng số đã chốt. Cũng không dùng giá tham chiếu 150.000 của `CMP-B` làm số hoàn mặc định khi hủy một đơn vị.

## 6. Làm tròn không được làm lệch tổng

Phải nêu rõ làm tròn ở cấp nào. Trong bài này, tính và phân bổ phần dư ở cấp dòng trước, sau đó chia dòng xuống đơn vị thành phần. Kết quả có thể khác cách phân bổ trực tiếp toàn bộ gói xuống từng đơn vị, nên cấp tính là một phần của phiên bản quy tắc.

Với số tiền không âm, một cách xác định là phương pháp phần dư lớn nhất:

1. Tính chính xác tỷ lệ của từng dòng, chưa làm tròn sớm trọng số.
2. Lấy phần nguyên dưới của từng số phân bổ.
3. Lấy tổng giá gói trừ tổng các phần nguyên, được số đơn vị còn dư.
4. Cộng 1 ĐVMP cho các dòng có phần lẻ lớn nhất cho đến khi hết dư.
5. Nếu bằng phần lẻ, ưu tiên theo khóa ổn định đã quy định, chẳng hạn `allocation_line_id` tăng dần.
6. Lưu người nhận phần dư và phiên bản quy tắc. Không chọn theo thứ tự hiển thị có thể thay đổi.

**Ví dụ làm tròn độc lập, không cộng vào ca chính:** tổng giá 1.000.000 ĐVMP, trọng số ba dòng là `5 : 6 : 2`.

| Dòng | Giá chưa làm tròn | Phần nguyên dưới | Phần lẻ | Giá cuối |
|---|---:|---:|---:|---:|
| `R-A` | 384.615,384615… | 384.615 | 0,384615… | 384.615 |
| `R-B` | 461.538,461538… | 461.538 | 0,461538… | 461.539 |
| `R-C` | 153.846,153846… | 153.846 | 0,153846… | 153.846 |
| **Tổng** | **1.000.000** | **999.999** | | **1.000.000** |

Còn dư 1 ĐVMP, nên `R-B` nhận thêm 1 vì có phần lẻ lớn nhất. Nếu `R-B` chứa hai đơn vị bằng nhau, 461.539 được chia thành 230.770 và 230.769; đơn vị có khóa ổn định nhỏ hơn nhận thêm 1 khi hai phần lẻ bằng nhau. Giá thực tế lưu cho mỗi đơn vị phải là các giá trị này; không chỉ hiển thị hai đơn vị đều 230.769,5 rồi để nhánh hủy tự làm tròn lại.

Khi triển khai, dùng biểu diễn số chính xác thích hợp cho phép tính này, chẳng hạn số nguyên cho đơn vị nhỏ nhất và tỷ số chính xác cho phần dư. Không dựa vào sai số số thực nhị phân để quyết định dòng nào nhận 1 ĐVMP.

## 7. Phân bổ giá khác với phân chia trách nhiệm chi trả

Ca chính quy định giả lập: với **mọi đơn vị**, người bệnh chịu 60% và bên chi trả mô phỏng chịu 40%. Đây là giả định học tập đã được chốt, không phải tỷ lệ bảo hiểm thực tế hoặc kết luận một bên sẽ chấp nhận thanh toán.

| Dòng | Giá phân bổ | Người bệnh 60% | Bên chi trả mô phỏng 40% |
|---|---:|---:|---:|
| `L-A` | 340.000 | 204.000 | 136.000 |
| `L-B` | 255.000 | 153.000 | 102.000 |
| `L-C` | 255.000 | 153.000 | 102.000 |
| **Tổng** | **850.000** | **510.000** | **340.000** |

Mỗi đơn vị `B-01` và `B-02` mang trách nhiệm 76.500 của người bệnh và 51.000 của bên chi trả. Trong ca này các số chia hết nên không cần làm tròn trách nhiệm.

Nếu không chia hết, phải chốt quy tắc làm tròn trách nhiệm riêng. Một lựa chọn mô hình hóa là tính phần của một bên ở cấp đơn vị rồi gán phần còn lại cho bên kia để tổng từng đơn vị luôn khớp. Khi đó tổng toàn gói của mỗi bên được cộng từ các đơn vị, không tính lại độc lập bằng một phép làm tròn khác. Nếu nghiệp vụ yêu cầu giữ đồng thời cả tổng của từng bên và tổng của từng dòng, cần một quy tắc phân bổ có ràng buộc cho cả hai chiều; không được sửa tay các ô để ép khớp.

Tách các số theo từng bên:

```text
Nghĩa vụ giả lập còn hiệu lực
Tiền đã nhận thành công
Khoản đang chờ nhận
Hoàn được duyệt nhưng chưa thực hiện
Tiền đã hoàn thành công
```

Không dùng trạng thái “đã xác nhận quyền lợi” thay cho “đã nhận tiền”. Nếu trách nhiệm bên chi trả chưa xác định, lưu trạng thái chờ; không tự chuyển nghĩa vụ sang người bệnh chỉ để đóng giao dịch.

## 8. Luồng nghiệp vụ từ chốt gói đến điều chỉnh

```mermaid
flowchart TD
    A[Chọn cấu hình gói có hiệu lực] --> B[Kiểm tra tổng giá và thành phần]
    B --> C[Tính phân bổ và kiểm tra tổng]
    C --> D[Chụp phiên bản và chốt giao dịch]
    D --> E[Theo dõi từng đơn vị và từng bên chi trả]
    E --> F{Có yêu cầu hủy hoặc thay đổi?}
    F -->|Không| G[Đối soát theo bản chụp]
    F -->|Có| H[Khóa ngắn hạn đơn vị và kiểm tra trạng thái]
    H --> I{Đủ điều kiện theo chính sách đã chốt?}
    I -->|Không hoặc chưa rõ| J[Chờ duyệt hoặc từ chối có lý do]
    I -->|Có| K[Tạo đề xuất điều chỉnh gắn bản phân bổ gốc]
    K --> L[Duyệt và xử lý khoản hoàn nếu có]
    L --> M[Đối soát số hiệu lực và dòng tiền]
```

Việc khóa ở sơ đồ là yêu cầu tránh hai thao tác xung đột trên cùng đơn vị, không có nghĩa khóa toàn bộ hồ sơ người bệnh. Nếu hệ thống thực hiện và hệ thống thu nhận tiền tách rời, phải có cách phát hiện phiên bản trạng thái đã thay đổi trước khi duyệt hủy.

### Các cổng kiểm tra

- **Trước chốt:** cấu hình và giá cùng hợp lệ; đủ trọng số; tổng phân bổ khớp; không có đơn vị trùng.
- **Trước gắn thực hiện:** đơn vị còn hiệu lực; chưa được gắn với một yêu cầu thực hiện khác; đúng chủ thể và liên kết được phép.
- **Trước hủy:** xác minh đúng đơn vị, trạng thái mới nhất, điều kiện chính sách, khoản đã nhận và trách nhiệm từng bên.
- **Trước hoàn:** số đã hoàn cộng số đang được giữ chỗ để hoàn không vượt phần được duyệt; xác định nguồn tiền và bên nhận phù hợp theo quy trình giả lập.
- **Sau điều chỉnh:** bản gốc còn nguyên; sự kiện điều chỉnh truy ngược được; tổng giá trị còn hiệu lực và dòng tiền đều giải thích được.

## 9. Sản phẩm mẫu: phân bổ gói và hủy một đơn vị đã thu tiền

### 9.1. Dữ kiện trước yêu cầu hủy

Tiếp tục **duy nhất ca `TX-SIM-001`** ở trên:

- Tổng giá gốc: 850.000 ĐVMP.
- Đã nhận thành công từ người bệnh: 510.000 ĐVMP.
- Đã nhận thành công từ bên chi trả mô phỏng: 340.000 ĐVMP.
- Chưa có lần hoàn nào, không có yêu cầu hoàn khác đang xử lý.
- `A-01` đã thực hiện; `B-01`, `B-02`, `C-01` chưa thực hiện.
- Yêu cầu `REQ-CANCEL-001` chỉ hủy `B-02`.
- Chính sách giả lập `CANCEL-KEEP/V1` cho phép hủy đơn vị chưa thực hiện, không thu phí hủy, không tính lại giá các đơn vị giữ lại.
- Quy trình giả lập yêu cầu duyệt trước khi xử lý hoàn. Khoản điều chỉnh được tách theo đúng trách nhiệm 60%/40% của đơn vị bị hủy; mỗi bên đã thanh toán phần của mình và nhận lại phần tương ứng.

Không áp dụng các quy tắc này cho giao dịch thực tế nếu chưa có chính sách được duyệt. Đặc biệt, giá phân bổ tự nó không chứng minh một yêu cầu hủy đủ điều kiện hoàn.

### 9.2. Tính đề xuất điều chỉnh

Giá gốc của `B-02` là 127.500 ĐVMP:

```text
Giá trị đề nghị giảm hiệu lực = 127.500
Phần người bệnh = 76.500
Phần bên chi trả mô phỏng = 51.000
Giá trị gói còn hiệu lực = 850.000 - 127.500 = 722.500
```

Giữ nguyên giá từng đơn vị còn lại:

| Đơn vị | Trạng thái sau hủy được duyệt | Giá còn hiệu lực |
|---|---|---:|
| `A-01` | Đã thực hiện | 340.000 |
| `B-01` | Chưa thực hiện, còn hiệu lực | 127.500 |
| `B-02` | Đã hủy | 0 |
| `C-01` | Chưa thực hiện, còn hiệu lực | 255.000 |
| **Tổng** | | **722.500** |

Bản phân bổ gốc vẫn giữ `B-02 = 127.500`. Số 0 ở bảng trên là **giá còn hiệu lực sau điều chỉnh**, không phải lệnh sửa giá gốc về 0.

### 9.3. Tách duyệt hoàn khỏi hoàn thành công

| Bên | Đã nhận gốc | Hoàn được duyệt | Nghĩa vụ còn hiệu lực | Thu ròng sau khi hoàn thành công |
|---|---:|---:|---:|---:|
| Người bệnh | 510.000 | 76.500 | 433.500 | 433.500 |
| Bên chi trả mô phỏng | 340.000 | 51.000 | 289.000 | 289.000 |
| **Tổng** | **850.000** | **127.500** | **722.500** | **722.500** |

Cột cuối chỉ đúng **sau khi cả hai khoản hoàn đều thành công**. Ngay sau khi duyệt hủy nhưng trước khi hoàn, số đã nhận ròng vẫn là 850.000 và có 127.500 được duyệt chờ hoàn. Không gắn trạng thái “đã hoàn” cho quyết định duyệt.

Nếu khoản hoàn của người bệnh đã thành công nhưng khoản của bên chi trả còn chờ, số thu ròng là 773.500 và khoản chờ hoàn là 51.000. Hai trạng thái phải được giữ riêng để đối soát tiếp, không đánh dấu toàn bộ yêu cầu đã hoàn tất.

Sau khi hoàn đủ, hai phép kiểm tra độc lập cùng đúng trong ca này:

```text
Giá gốc - Giá trị giảm được duyệt = Giá trị còn hiệu lực
850.000 - 127.500 = 722.500

Tiền nhận thành công - Tiền hoàn thành công = Thu ròng
850.000 - 127.500 = 722.500
```

Hai vế 722.500 trùng nhau vì ca giả định đã thu đủ và hoàn đủ. Trong giao dịch khác còn nợ hoặc còn chờ hoàn, không được cưỡng ép chúng bằng nhau.

### 9.4. Nhánh ngoại lệ phải thiết kế trước

| Tình huống | Xử lý cần mô hình hóa |
|---|---|
| `B-02` vừa được ghi nhận thực hiện trước khi duyệt hủy | Phát hiện xung đột phiên bản; dừng đề xuất cũ và chuyển xem xét, không hủy tự động |
| Gửi lặp `REQ-CANCEL-001` | Trả về cùng kết quả đã tạo, không sinh thêm điều chỉnh hoặc hoàn lần hai |
| Hai mã yêu cầu khác nhau cùng hủy `B-02` | Kiểm tra trạng thái và phần giá trị đã dành cho xử lý trước đó; không coi hai mã khác nhau là đủ để cho phép hai lần hủy |
| Chưa nhận phần tiền của bên chi trả | Tách giảm nghĩa vụ khỏi hoàn tiền; không tạo hoàn cho khoản chưa nhận |
| Giao dịch hoàn báo lỗi hoặc chưa rõ kết quả | Giữ trạng thái chờ xác minh và tra soát bằng mã giao dịch; không gửi lại mù quáng |
| Chính sách yêu cầu tính lại phần giữ lại | Không dùng kết quả 127.500 của ca này; cần phương án điều chỉnh khác, cho xem chênh lệch và duyệt trước |
| Muốn thay `B-02` bằng một mã khác | Không đổi nhãn dòng cũ; dùng nghiệp vụ thay thế với điều kiện và bản chụp giá được phê duyệt |

### 9.5. Bộ quy tắc bàn giao và căn cứ thiết kế

Đầu ra của ca là bản phân bổ ở mục 5.2, bảng trách nhiệm ở mục 7, sổ điều chỉnh ở mục 9.2–9.3 và bộ tiêu chí sau. Chúng mô tả một sản phẩm nghiệp vụ nội bộ, không phải thông điệp chuẩn FHIR, hóa đơn hoặc chỉ dẫn gửi giao dịch thật.

| Mã | Given – điều kiện | When – sự kiện | Then – kết quả phải kiểm chứng |
|---|---|---|---|
| `AC-01` | Cấu hình `PKG-SIM-01/V1`, giá 850.000 và trọng số 400.000 : 300.000 : 300.000 đã duyệt | Chốt `TX-SIM-001` | Lưu giá dòng 340.000, 255.000, 255.000; bốn đơn vị có giá 340.000, 127.500, 127.500, 255.000; chụp đủ phiên bản giá, phân bổ, hủy và trách nhiệm 60%/40% |
| `AC-02` | Hai bên đã trả đủ, `B-02` chưa thực hiện, không có yêu cầu khác giữ đơn vị | Người có quyền duyệt `REQ-CANCEL-001` theo `CANCEL-KEEP/V1` | Tạo một điều chỉnh giảm 127.500 gắn `B-02`; nghĩa vụ còn 433.500 và 289.000; chờ hoàn 76.500 và 51.000; chưa ghi nhận khoản hoàn thành công |
| `AC-03` | Chỉ khoản hoàn 76.500 đã có xác nhận thành công | Lập báo cáo tại thời điểm này | Thu ròng 773.500, chờ hoàn 51.000; giá còn hiệu lực vẫn là 722.500, yêu cầu chưa hoàn tất toàn bộ |
| `AC-04` | Hai khoản hoàn đều được xác nhận thành công | Đối soát cuối ca | Thu ròng 433.500 của người bệnh và 289.000 của bên chi trả; tổng 722.500; truy ngược được từng khoản về đơn vị và quyết định duyệt |
| `AC-05` | `REQ-CANCEL-001` đã được xử lý | Gửi lại cùng yêu cầu với cùng nội dung | Trả về kết quả đã lưu, không thêm điều chỉnh hoặc khoản hoàn; cùng mã nhưng nội dung khác phải báo xung đột |
| `AC-06` | `B-02` đã được yêu cầu khác giữ để hủy hoặc đã được ghi nhận thực hiện | Một yêu cầu hủy mới đi vào cổng duyệt | Chặn xử lý tự động theo trạng thái mới nhất; không vượt giá trị đơn vị còn được phép hủy |

Các điểm thiết kế cần giải thích khi bàn giao:

1. **Chốt bản chụp thay vì đọc giá hiện hành:** giúp hai người đối soát tái lập cùng kết quả dù bảng giá được sửa sau đó. Phiên bản quy tắc trách nhiệm 60%/40% cũng thuộc bản chụp, không chỉ phiên bản tổng giá.
2. **Theo dõi đơn vị riêng thay vì chỉ mã thành phần:** `B-01` và `B-02` cùng `CMP-B` nhưng có thể có trạng thái khác nhau; khóa ổn định và giá đã làm tròn cho phép hủy đúng một đơn vị mà không ảnh hưởng đơn vị kia.
3. **Tách quyết định khỏi dòng tiền:** điều chỉnh giảm nghĩa vụ có thể có hiệu lực trước khi hoàn thành công. Hai sự kiện riêng giúp phát hiện chờ hoàn và không hoàn cho tiền chưa nhận.
4. **Kiểm soát gửi lặp và xung đột trạng thái đồng thời:** mã yêu cầu ngăn xử lý lại cùng thông điệp; kiểm tra quyền hủy còn lại của đơn vị ngăn hai yêu cầu khác mã cùng tiêu thụ một giá trị. Chỉ có một trong hai kiểm tra là chưa đủ.

## 10. Quyền thao tác, lưu vết và liên kết vận hành

Một ma trận quyền giả lập có thể được thống nhất như sau:

| Vai trò | Được thực hiện | Giới hạn |
|---|---|---|
| Quản trị danh mục | Soạn cấu hình thành phần và bản nháp giá | Không sửa ngầm giao dịch đã chốt |
| Người duyệt giá | Duyệt phiên bản và điều kiện hiệu lực | Quyền duyệt tách khỏi quyền đề xuất theo mô hình kiểm soát đã chọn |
| Nhân viên tiếp nhận | Xem cấu hình được phép áp dụng và tạo giao dịch | Không tự sửa trọng số hay tỷ lệ chi trả |
| Nhân viên vận hành | Cập nhật trạng thái đơn vị trong phạm vi công việc | Không tự quyết định hoàn tiền hoặc xem mọi thông tin tài chính |
| Nhân viên xử lý thu, hoàn | Xử lý khoản đã được duyệt và theo dõi kết quả | Không đồng thời sửa căn cứ giá gốc để làm khớp số |
| Người đối soát | Xem số liệu và sự kiện cần thiết để kiểm tra | Không cần quyền xem nội dung kết quả chuyên môn chỉ để kiểm tra tổng |

Các vai trò trên là ví dụ thiết kế, không phải mô hình bắt buộc áp dụng cho mọi cơ sở. Phải kiểm tra quyền theo phạm vi cơ sở, giao dịch và hành động, không chỉ theo tên vai trò.

Mỗi thay đổi cần giữ mã giao dịch, dòng và đơn vị liên quan, phiên bản giá/quy tắc, trạng thái trước/sau, người đề xuất, người duyệt, lý do và mã sự kiện gốc. Chỉ lưu dữ liệu nhận dạng cần thiết trong màn hình đối soát; không đưa nội dung kết quả chuyên môn vào nhật ký giá.

Các liên kết cần kiểm chứng với quy trình bên ngoài gói:

- **Đặt trùng lịch:** hai lịch trùng không được tự tạo hai quyền sử dụng cùng `B-01`. Việc phát hiện trùng lịch và việc bảo đảm một đơn vị không bị sử dụng hai lần là hai kiểm tra khác nhau.
- **Gộp hồ sơ trùng:** chỉ sau duyệt thủ công theo quy trình mới liên kết về hồ sơ chuẩn; giữ mã giao dịch và nguồn gốc cũ. Không cộng thành hai gói, không xóa lịch sử thanh toán và không tự gộp các đơn vị chỉ vì cùng mã thành phần.
- **Điều chỉnh kết quả:** lưu phiên bản kết quả và liên kết chỉ định riêng. Không tự giảm giá, tăng giá hay khôi phục số lượng gói khi kết quả được hiệu chỉnh. Nếu có tác động tài chính đã được phê duyệt, tạo sự kiện điều chỉnh riêng có tham chiếu, không ghi đè lịch sử.

## 11. Tiêu chí nghiệm thu

### Tiêu chí kiểm tra được

1. Với cùng bản chụp đầu vào và cùng phiên bản quy tắc, tính lại luôn cho cùng kết quả, kể cả dòng nhận phần dư.
2. Tổng phân bổ dòng bằng tổng giá gói; tổng đơn vị bằng dòng gốc; tổng trách nhiệm các bên bằng giá trị tương ứng.
3. Thay giá tham chiếu hiện hành không làm thay đổi `TX-SIM-001` đã chốt.
4. Hủy `B-02` trong ca chính để lại 722.500 ĐVMP hiệu lực, với phần người bệnh 433.500 và bên chi trả 289.000.
5. Trước khi khoản hoàn thành công, báo cáo vẫn cho thấy số đã nhận và số chờ hoàn đúng trạng thái.
6. Gửi lặp yêu cầu hủy không tăng số hoàn, và hai yêu cầu khác mã không được cùng hủy một đơn vị hai lần.
7. Người không có quyền duyệt không thể chốt phiên bản giá hoặc duyệt điều chỉnh bằng cách gọi trực tiếp thao tác phía hệ thống.
8. Từ một khoản hoàn, truy ngược được yêu cầu, đơn vị bị hủy, bản phân bổ gốc, trách nhiệm bên nhận và quyết định duyệt.

## Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả | Cách sửa yêu cầu |
|---|---|---|
| Lấy giá tham chiếu làm giá hoàn | Hoàn có thể vượt phần giá đã phân bổ | Lưu giá từng đơn vị và kiểm tra chính sách hoàn riêng |
| Bỏ quên số lượng khi tạo trọng số | Dòng nhiều đơn vị bị phân bổ thiếu | Dùng `q_i × r_i`, kiểm tra số đơn vị thực tế |
| Làm tròn độc lập mọi ô | Lệch tổng gói hoặc tổng từng bên | Chọn cấp làm tròn và cách phân phối phần dư có phiên bản |
| Tính lại theo bảng giá mới khi mở giao dịch cũ | Không giải thích được số đã thu | Đọc bản chụp của giao dịch, không đọc mặc định bản mới nhất |
| Gộp “duyệt hoàn” với “hoàn xong” | Báo cáo thu ròng sai | Tách sự kiện và trạng thái kết quả hoàn |
| Hủy theo mã thành phần mà không theo đơn vị | Hủy nhầm cả hai đơn vị `CMP-B` | Yêu cầu chỉ rõ `component_instance_id` |
| Tự chuyển phần chưa thu của bên chi trả cho người bệnh | Thay đổi trách nhiệm không có căn cứ được duyệt | Giữ chờ xác nhận hoặc mở một điều chỉnh trách nhiệm riêng |
| Sửa trực tiếp số gốc sau hủy | Mất căn cứ truy vết | Giữ bản gốc và bổ sung sự kiện điều chỉnh |

## Bài thực hành

Các bài dưới đây độc lập, không cộng dồn giao dịch, khoản thu hoặc khoản hoàn giữa các bài. Mọi số tiền đều tính bằng ĐVMP; không dùng dữ liệu người bệnh thật.

### Bài 1. Phân bổ và hủy một đơn vị

Giao dịch mô phỏng `TX-EX-01` có tổng giá 720.000 ĐVMP. Thành phần gồm:

| Mã | Số lượng | Tham chiếu một đơn vị |
|---|---:|---:|
| `EX-A` | 1 | 300.000 |
| `EX-B` | 2 | 150.000 |
| `EX-C` | 1 | 200.000 |

Dùng phương pháp phân bổ theo trọng số ở cấp dòng rồi cấp đơn vị như bài học. Người bệnh chịu 75%, bên chi trả mô phỏng chịu 25% trên từng đơn vị. Cả hai bên đã trả đủ. Chính sách giả lập cho phép hủy một đơn vị `EX-B` chưa thực hiện, giữ nguyên giá phần còn lại, không thu phí hủy. Chưa có khoản hoàn nào khác.

Yêu cầu:

1. Tính trọng số, giá phân bổ từng dòng và mỗi đơn vị `EX-B`.
2. Tính phần điều chỉnh của từng bên nếu hủy đúng một đơn vị `EX-B`.
3. Nêu giá trị còn hiệu lực và thu ròng khi đã duyệt nhưng chưa thực hiện khoản hoàn nào.
4. Nêu hai kiểm tra để tránh hủy hoặc hoàn lặp.

### Bài 2. Phần dư bằng nhau ở cấp dòng

Giao dịch `TX-EX-02` có tổng giá 101. Dữ liệu dòng: `E-A` có một đơn vị, tham chiếu 2; `E-B` có hai đơn vị, tham chiếu mỗi đơn vị 1; `E-C` có một đơn vị, tham chiếu 2. Dùng phần dư lớn nhất tại cấp dòng, khóa dòng tăng dần `E-A`, `E-B`, `E-C` để phá hòa; sau đó chia đều dòng xuống đơn vị và xử lý phần dư theo khóa đơn vị tăng dần. Chưa xét trách nhiệm chi trả hay dòng tiền.

**Đầu ra:** Lập bảng trọng số, phân bổ trước và sau làm tròn, xác định dòng nhận phần dư và giá từng đơn vị `E-B`. Nêu kết quả có đổi khi màn hình sắp xếp `E-C` lên trước hay không, kèm lý do.

### Bài 3. Kiểm tra cấu hình không có trọng số

Giao dịch nháp `TX-EX-03` có tổng giá 50.000, gồm `Z-A` số lượng 1 và `Z-B` số lượng 2; tham chiếu mỗi đơn vị của cả hai mã đều bằng 0. Người tiếp nhận muốn chia đều vì tổng giá đã được nhập. Sau đó chủ cấu hình gửi **một bản nháp khác**, chỉ đổi tham chiếu mỗi đơn vị `Z-B` thành 25.000, còn `Z-A` vẫn bằng 0; chưa có phê duyệt bản mới.

**Đầu ra:** Viết hai quyết định cho hai bản nháp. Nêu phép kiểm tra thất bại của bản đầu; tính thử phân bổ bản sau; xác định thông tin về dòng giá 0 và điều kiện phê duyệt còn phải làm rõ trước khi chốt. Không mặc nhiên coi bản sau đã được phép dùng.

### Bài 4. Hủy khi bên chi trả chưa chuyển tiền

Giao dịch `TX-EX-04` có tổng giá 200.000, hai đơn vị đã chốt giá 60.000 và 140.000. Trách nhiệm giả lập ở mỗi đơn vị là người bệnh 70%, bên chi trả 30%. Người bệnh đã trả đủ 140.000, bên chi trả chưa trả khoản nào. Đơn vị giá 60.000 chưa thực hiện được duyệt hủy theo chính sách giữ giá phần còn lại, không phí hủy; cả hai bên được giảm đúng trách nhiệm của đơn vị đó. Chưa có hoàn tiền hoặc yêu cầu khác. Đề xuất hoàn phần người bệnh sau đó được gửi đi nhưng chưa rõ kết quả.

**Đầu ra:** Lập bảng cho từng bên gồm nghĩa vụ gốc, đã nhận, giảm nghĩa vụ, nghĩa vụ còn lại, khoản có căn cứ để hoàn và khoản còn phải thu. Nêu thu ròng trước hoàn và khi phần hoàn người bệnh đã được xác nhận thành công. Giải thích cách giữ chỗ số tiền và xử lý khi kết quả hoàn chưa rõ để tránh hoàn trùng.

### Bài 5. Kiểm thử tổng hợp trên giao dịch cũ

Giao dịch `TX-EX-05` đã chốt giá 300.000 theo `PRICE-EX/V1`, hai đơn vị `U-A` giá 180.000 và `U-B` giá 120.000. Người bệnh chịu và đã trả toàn bộ 300.000, không có bên chi trả khác. `U-A` đã thực hiện, `U-B` chưa thực hiện; chưa có điều chỉnh. Bảng giá hiện hành `PRICE-EX/V2` là 360.000. Các sự kiện độc lập cần kiểm thử trên cùng trạng thái ban đầu:

- Hai lịch hẹn cùng tham chiếu `U-B`.
- Một liên kết hồ sơ trùng được người có quyền duyệt thủ công về hồ sơ chuẩn.
- Kết quả của chỉ định gắn `U-A` được bổ sung phiên bản mới có lưu vết.
- Nhân viên tiếp nhận không có quyền duyệt gửi thao tác duyệt hủy `U-B` trực tiếp vào hệ thống.
- Người duyệt hợp lệ duyệt hủy `U-B` theo chính sách giữ giá còn lại, không phí hủy; khoản hoàn chưa thực hiện.

**Đầu ra:** Viết năm dòng Given–When–Then, mỗi dòng nêu sự kiện, kết quả, giá trị còn hiệu lực và thu ròng nếu liên quan. Bổ sung ít nhất sáu trường lưu vết cần thiết. Không cộng dồn tác động giữa các dòng kiểm thử và không tính lại giá cũ theo `V2`.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

**Bài 1.**

- Tổng trọng số là 800.000. Tỷ trọng `EX-A`, `EX-B`, `EX-C` lần lượt là 37,5%, 37,5%, 25%.
- Phân bổ dòng lần lượt là 270.000, 270.000, 180.000; mỗi đơn vị `EX-B` là 135.000.
- Hủy một đơn vị làm giảm hiệu lực 135.000; phần người bệnh 101.250 và bên chi trả 33.750.
- Giá trị còn hiệu lực là 585.000. Khi chưa hoàn khoản nào, thu ròng vẫn là 720.000 và có 135.000 được duyệt chờ hoàn. Sau khi hoàn đủ, thu ròng mới là 585.000.
- Cần chống gửi lặp theo mã yêu cầu và kiểm tra quyền hủy còn lại của chính đơn vị. Đối với hoàn, phải kiểm tra tổng đã hoàn cùng khoản đang giữ chỗ xử lý, không chỉ số đã hoàn thành công.

**Bài 2.** Cả ba dòng đều có trọng số 2, tổng trọng số 6. Giá chưa làm tròn của mỗi dòng là `101/3 = 33 + 2/3`; lấy phần nguyên được tổng 99, còn dư 2. Ba phần lẻ bằng nhau nên `E-A` và `E-B` nhận thêm 1 theo khóa đã chốt: kết quả dòng là **34, 34, 33**, tổng 101. Hai đơn vị `E-B` nhận 17 và 17, tổng 34. Thứ tự hiển thị không làm đổi kết quả vì khóa phá hòa thuộc quy tắc đã chốt, không thuộc cách sắp màn hình.

**Bài 3.** Bản đầu có `W = 0`, nên công thức không xác định; chặn chốt và trả lại cấu hình, không chia đều ngầm định. Ở bản sau, trọng số `Z-A = 0`, `Z-B = 2 × 25.000 = 50.000`; phân bổ thử là 0 và 50.000, mỗi đơn vị `Z-B` là 25.000. Cần xác nhận dòng `Z-A` có phân bổ 0 là chủ ý, hậu quả khi hủy dòng này được hiểu rõ và phiên bản cấu hình/quy tắc đã được người có quyền duyệt. Chỉ đạt kiểm tra số học không thay thế phê duyệt; không suy giá trị hoàn dương cho dòng giá phân bổ 0.

**Bài 4.** Kết quả sau quyết định giảm nghĩa vụ, trước khoản hoàn:

| Bên | Nghĩa vụ gốc | Đã nhận | Giảm nghĩa vụ | Nghĩa vụ còn lại | Có căn cứ để hoàn | Còn phải thu |
|---|---:|---:|---:|---:|---:|---:|
| Người bệnh | 140.000 | 140.000 | 42.000 | 98.000 | 42.000 | 0 |
| Bên chi trả mô phỏng | 60.000 | 0 | 18.000 | 42.000 | 0 | 42.000 |
| **Tổng** | **200.000** | **140.000** | **60.000** | **140.000** | **42.000** | **42.000** |

Thu ròng trước hoàn là 140.000; sau khi khoản 42.000 được xác nhận thành công là 98.000, vẫn còn 42.000 phải thu bên chi trả. Bên chi trả được giảm nghĩa vụ 18.000 nhưng không nhận hoàn vì chưa chuyển tiền. Khi khoản hoàn người bệnh chưa rõ kết quả, giữ 42.000 ở trạng thái đang xử lý, tra soát bằng mã giao dịch và không tạo khoản hoàn mới cho cùng giá trị. Chỉ ghi giảm tiền đã nhận sau xác nhận thành công; không coi lỗi phản hồi là bằng chứng tiền chưa chuyển.

**Bài 5.** Một bộ tiêu chí chấp nhận được, với mỗi dòng bắt đầu từ dữ kiện gốc:

| Given | When | Then |
|---|---|---|
| `U-B` chỉ có một quyền sử dụng trong bản chụp | Hai lịch hẹn cùng tham chiếu đơn vị | Phát hiện trùng lịch theo quy trình riêng và chặn gắn thực hiện hai lần; không sinh thêm đơn vị, giá hiệu lực và thu ròng vẫn 300.000 |
| Liên kết hồ sơ chuẩn đã được duyệt thủ công | Ghi nhận liên kết hồ sơ | Giữ mã giao dịch, bản chụp và nguồn gốc hồ sơ cũ; không cộng thành hai gói; hai tổng vẫn 300.000 |
| `U-A` đã thực hiện và có kết quả phiên bản cũ | Bổ sung kết quả phiên bản mới | Giữ liên kết chỉ định và chuỗi phiên bản; không tự khôi phục đơn vị hoặc đổi giá; hai tổng vẫn 300.000 |
| Người gửi không có quyền duyệt | Gửi thao tác duyệt hủy `U-B` | Từ chối theo quyền ở phía hệ thống, lưu sự kiện từ chối; không giảm nghĩa vụ hay tạo hoàn; hai tổng vẫn 300.000 |
| Người duyệt hợp lệ, `U-B` chưa thực hiện, chưa bị giữ xử lý | Duyệt hủy theo chính sách đã chốt | Giảm hiệu lực 120.000, còn 180.000; chờ hoàn 120.000; thu ròng vẫn 300.000 đến khi hoàn thành công |

Lưu ít nhất mã yêu cầu/sự kiện, mã giao dịch, mã đơn vị, phiên bản giá/quy tắc, trạng thái trước/sau, người thao tác, người duyệt nếu có, thời điểm và lý do; thêm tham chiếu nguồn gốc hồ sơ hoặc phiên bản kết quả khi liên quan. Các trường này giúp giải thích quyết định và kiểm tra quyền mà không phải đưa nội dung kết quả chuyên môn vào nhật ký giá. `V2` chỉ hiện hành cho giao dịch đáp ứng điều kiện mới, không phải lệnh sửa `V1` của ca.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao giá tham chiếu 150.000 của `CMP-B` không phải số hoàn mặc định cho `B-02`?
2. Vì sao cần chỉ rõ làm tròn ở cấp dòng rồi cấp đơn vị, ngay cả khi tổng giá gói không thay đổi?
3. Cùng một bản chụp mà đổi thứ tự hiển thị lại đổi dòng nhận 1 ĐVMP phần dư thì vi phạm yêu cầu nào?
4. Mã yêu cầu duy nhất có đủ ngăn hai yêu cầu khác nhau cùng hủy một đơn vị không? Cần thêm kiểm tra gì?
5. Giá còn hiệu lực đã giảm nhưng thu ròng vẫn giữ nguyên có luôn là lỗi không? Nêu một tình huống đúng.
6. Giao dịch nhận phiên bản giá mới hay kết quả được hiệu chỉnh có tự làm thay đổi trách nhiệm chi trả đã chốt không? Vì sao?
7. Vì sao người đối soát giá không cần quyền xem mọi nội dung kết quả chuyên môn, và nhật ký giá cần ưu tiên thông tin gì?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Giá tham chiếu chỉ làm căn cứ trọng số; `B-02` được phân bổ 127.500 trong gói. Điều kiện hủy, cách giảm nghĩa vụ và khoản đã nhận còn phải được kiểm tra theo chính sách trước khi đề xuất hoàn, nên không lấy 150.000 làm mặc định.
2. Phần dư có thể được phân phối khác nhau theo cấp tính, làm thay đổi giá từng đơn vị dù tổng vẫn đúng. Khi hủy một đơn vị, phải dùng đúng giá đã chốt ở cấp đó để tái lập được kết quả.
3. Vi phạm tính xác định của quy tắc phân bổ: cùng dữ kiện phải cho cùng kết quả. Khắc phục bằng khóa phá hòa ổn định được lưu cùng phiên bản quy tắc, không dùng vị trí hiển thị.
4. Không đủ. Mã yêu cầu chỉ ngăn phát lại cùng thông điệp; cần kiểm tra trạng thái, phiên bản và quyền hủy/giá trị còn lại của chính đơn vị trong cùng cơ chế kiểm soát xung đột để hai mã khác nhau không tạo hai điều chỉnh.
5. Không luôn là lỗi. Sau duyệt hủy ở ca chính, giá còn hiệu lực là 722.500 nhưng chưa hoàn nên thu ròng vẫn 850.000; chênh 127.500 phải được thể hiện là đã duyệt chờ hoàn, không xóa để ép hai số bằng nhau.
6. Không tự động. Bản giá mới không ghi đè bản chụp cũ; kết quả hiệu chỉnh cũng có chuỗi phiên bản và mục đích riêng. Muốn đổi trách nhiệm của giao dịch đã chốt cần một nghiệp vụ điều chỉnh có căn cứ, được duyệt và lưu vết độc lập.
7. Kiểm tra tổng và dòng tiền không đòi hỏi đọc toàn bộ nội dung chuyên môn. Nhật ký giá ưu tiên mã giao dịch, dòng/đơn vị, sự kiện gốc, phiên bản, người thao tác/người duyệt, trạng thái và lý do; quyền xem phải giới hạn theo công việc và phạm vi được giao.

</details>

## Checklist trước khi xuất bản

- [ ] Đối chiếu bản chụp để tái lập được tổng giá, số lượng, trọng số và phiên bản của cả quy tắc phân bổ lẫn trách nhiệm chi trả.
- [ ] Chạy lại ca chính và xác nhận tổng dòng 850.000, tổng bốn đơn vị 850.000, phần từng bên 510.000 và 340.000.
- [ ] Kiểm thử tổng trọng số bằng 0 phải chặn chốt; dòng có trọng số 0 phải có chủ ý được duyệt, không bị chia đều ngầm.
- [ ] Kiểm thử phần dư bằng nhau và đảo thứ tự màn hình; cùng khóa ổn định phải nhận cùng kết quả ở cả cấp dòng và đơn vị.
- [ ] Kiểm thử hủy `B-02` để còn hiệu lực 722.500; không sửa giá phân bổ gốc hoặc giá của ba đơn vị giữ lại.
- [ ] Đối chiếu báo cáo tại ba mốc chưa hoàn, hoàn một bên và hoàn đủ; thu ròng tương ứng phải là 850.000, 773.500 và 722.500 ở ca chính.
- [ ] Chặn hoàn cho khoản chưa nhận; kiểm tra tổng đã hoàn và đang giữ chỗ không vượt giá trị được duyệt của đúng bên, đúng đơn vị.
- [ ] Thử gửi lặp cùng yêu cầu, đổi nội dung dưới cùng mã, gửi hai mã khác nhau và xung đột trạng thái thực hiện; không trường hợp nào tạo hủy/hoàn vượt quyền còn lại.
- [ ] Thử tài khoản không có quyền duyệt ở phía hệ thống; quyết định phải bị từ chối và nhật ký không lộ nội dung kết quả chuyên môn.
- [ ] Kiểm chứng đổi bảng giá, liên kết hồ sơ trùng sau duyệt và hiệu chỉnh kết quả không tự nhân đơn vị, ghi đè bản chụp hoặc đổi nghĩa vụ tài chính.

## Tóm tắt

Một mô hình giá gói có thể giải thích được phải giữ riêng tổng giá đã chốt, căn cứ phân bổ, giá của từng đơn vị, trách nhiệm từng bên và dòng tiền thực tế. Quy tắc làm tròn, thay đổi cấu hình và hủy một phần đều phải có phiên bản và kiểm tra bảo toàn tổng. Phân bổ giúp truy vết giá trị; nó không tự quyết định điều kiện sử dụng, quyền lợi chi trả hay quyền được hoàn.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu khái niệm dữ liệu và ranh giới xử lý. Trọng số, phương pháp phần dư lớn nhất, tỷ lệ trách nhiệm và chính sách hủy trong bài là **lựa chọn mô hình giả lập**, không phải quy tắc do HL7 bắt buộc. Các bảng ĐVMP không phải tài nguyên FHIR hợp lệ để gửi đi và không phải chứng từ giao dịch thực.

1. [HL7 FHIR R5 – ChargeItemDefinition](https://hl7.org/fhir/R5/chargeitemdefinition.html): Tra cứu mô hình định nghĩa quy tắc giá, điều kiện áp dụng và thành phần giá; dùng để phân biệt cấu hình quy tắc với giao dịch phát sinh.
2. [HL7 FHIR R5 – Account](https://hl7.org/fhir/R5/account.html): Tra cứu ranh giới tài khoản và các bên chịu trách nhiệm; đặc tả để việc tính số dư và phân bổ trách nhiệm cho hệ thống xử lý nội bộ, không cung cấp sẵn công thức phân bổ gói của bài.
3. [HL7 FHIR R5 – Money](https://hl7.org/fhir/R5/datatypes.html#Money): Tra cứu cách tách giá trị tiền và mã tiền tệ trong trao đổi dữ liệu. ĐVMP ở bài chỉ là nhãn học tập, không được coi là mã tiền tệ chuẩn để trao đổi thật.
4. [HL7 FHIR R5 – AuditEvent](https://hl7.org/fhir/R5/auditevent.html): Tra cứu sự kiện kiểm toán, chủ thể và đối tượng liên quan; tham khảo cách ghi nhận thao tác, quyết định quyền và bảo vệ nhật ký, không dùng nhật ký này thay sổ điều chỉnh giá.
