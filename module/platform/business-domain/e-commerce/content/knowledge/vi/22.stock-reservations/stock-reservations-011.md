# Thực hành theo dõi số lượng giữ, giải phóng và xuất cho một dòng đơn

> **Trọng tâm bài học:** Dựng sổ quyền giữ theo từng tác động để giải thích lượng còn giữ, đã nhả và đã xuất của một dòng đơn tại mọi mốc. **Nguyên tắc cốt lõi:** Bảo toàn lượng trên đúng quyền và nguồn, không cộng phân bổ lần hai, không dùng nhập trả hoặc tiền hoàn để sửa ngược lịch sử xuất.

## Mục tiêu học tập

- Lập sổ G/H/L/X từ chuỗi cấp, chuyển trạng thái, phân bổ, xuất và hủy của một dòng.
- Tính tồn vật lý và khả dụng tại từng mốc, giải thích vì sao xuất phần đã giữ không mở thêm hàng tự do.
- Kiểm chứng phạm vi, danh tính tác động và phiên quyền để chặn xuất, nhả hoặc nhập trả lặp.
- Đối chiếu lượng đặt, hủy, giao, trả và tiền hoàn theo đúng bằng chứng và phân bổ giá đã chốt.
- Bàn giao bảng diễn tiến cùng tiêu chí nghiệm thu cho cạnh tranh hủy–xuất, hết hạn cũ và hàng trả không đạt.

## 1. Đích thực hành: một dòng hàng, ba loại tác động không được cộng lẫn

Một dòng đặt sáu chiếc áo có thể đã xuất hai chiếc, được chấp thuận hủy một chiếc và còn ba chiếc phải xử lý. Nếu màn hình chỉ còn trường “số lượng giữ = 3”, người vận hành chưa biết ba chiếc còn lại có được bảo vệ thật không, chiếc hủy đã được trả quyền về nguồn chưa, hoặc hai chiếc xuất có bị trừ tồn thêm lần nữa khi nhận thông báo lặp không.

Bài thực hành này yêu cầu dựng một hồ sơ có thể đi theo cả hai chiều:

- Từ **dòng đơn** đi đến quyền giữ, phần được giải phóng và từng chứng từ xuất.
- Từ **một thay đổi khả dụng** đi ngược về đúng quyết định hủy, hết hạn, xuất hoặc nhập trả đã tạo ra thay đổi đó.

Đối tượng chính là **quyền sử dụng một lượng hàng cho một phần nhu cầu của dòng đơn**. “Đã giữ”, “đã giải phóng” và “đã xuất” không phải ba con số có thể ghi độc lập rồi hy vọng tổng cuối đúng. Chúng phải nối với nhau bằng sự kiện có bằng chứng, phạm vi và điều kiện hợp lệ.

Sau khi hoàn thành, sản phẩm bàn giao gồm bảng sự kiện, bảng số dư theo mốc, các phương trình đối chiếu, liên kết chứng từ và bộ tiêu chí nghiệm thu. Không cần chọn công nghệ lưu trữ hoặc viết cơ chế khóa cụ thể. Cần đủ rõ để người thiết kế hệ thống và người kiểm thử thống nhất **một tác động nào được phép xảy ra, xảy ra trên lượng nào và chỉ được tính bao nhiêu lần**.

Tất cả mã, số lượng, mức giá và chính sách dưới đây là dữ kiện giả định của bài. Các bài luyện cuối tài liệu là những ca độc lập, không cộng vào ca chính.

## 2. Dữ kiện và chính sách của ca chính

### 2.1. Dòng đơn và nguồn hàng

Khách xác nhận mua đơn `O-2211`, chỉ có một dòng hàng `L1`:

| Thuộc tính | Giá trị đã chốt |
| :--- | :--- |
| Mã hàng bán | `AO-XANH-M` |
| Đơn vị tính | Chiếc, chỉ chấp nhận số nguyên |
| Số lượng dòng được chấp nhận ban đầu | 6 |
| Kho thực hiện | Kho A |
| Chất lượng được dùng để giữ | Đạt điều kiện bán |
| Danh tính lần xác nhận mua | `PI-2211` |
| Quyền giữ logic của dòng | `H-2211-L1` |
| Khả năng giao tách | Được phép, không thu thêm phí vì kho tự chia lần xuất |

Tại mốc đầu, trước khi cấp quyền cho dòng L1, Kho A có:

| Đại lượng | Số chiếc | Cách hiểu |
| :--- | ---: | :--- |
| Hàng vật lý trong kho `P` | 20 | Gồm cả đạt và không được bán |
| Hàng không được bán `B` | 2 | Nằm trong P, không nằm trong các quyền giữ |
| Quyền giữ đang hiệu lực cho nhu cầu khác `R_khac` | 4 | Đã chiếm nguồn đạt, không phải phần dự phòng |
| Mức dự phòng chính sách `S` | 1 | Giữ lại khỏi khả năng nhận nhu cầu mới; không phải một quyền giữ khác |
| Quyền giữ của L1 `H` | 0 | Chưa cấp |

Trong ca này, các tập trừ không chồng lấn. Số liệu vật lý là số gộp, chưa trừ giữ chỗ. Không có hàng đang về, bán nợ hàng, kho ảo, hạn mức kênh hoặc biến động khác ngoài các sự kiện đã cho. Bốn chiếc giữ cho nhu cầu khác và một chiếc dự phòng không thay đổi trong suốt ca.

Công thức dùng cho khả năng nhận **nhu cầu mới** tại nguồn là:

```text
Khả dụng A = max(0, P - B - S - R_khac - H)

Tại mốc đầu:
A = 20 - 2 - 1 - 4 - 0 = 13 chiếc
```

Nếu một hệ thống đã cung cấp tồn ròng sau giữ chỗ, không áp dụng lại công thức này để trừ H lần hai. Việc chọn số gộp hay số ròng là một phần của hợp đồng dữ liệu, không phải chi tiết đặt tên trường.

### 2.2. Giá và quyền hoàn của dòng

| Thành phần | Giá trị |
| :--- | ---: |
| Đơn giá trước giảm | 300.000 đồng/chiếc |
| Tiền hàng trước giảm | 6 × 300.000 = 1.800.000 đồng |
| Giảm đã chốt, phân bổ đều xuống sáu chiếc | 180.000 đồng |
| Phần giảm trên một chiếc | 30.000 đồng |
| Tiền hàng thực trả trên một chiếc | 270.000 đồng |
| Tiền hàng sau giảm | 1.620.000 đồng |
| Một phí giao cho toàn đơn | 30.000 đồng |
| Khoản thu thành công `PAY-2211` | 1.650.000 đồng |

Chính sách ca chính cho phép hủy phần chưa xuất và trả phần đã nhận đủ điều kiện. Khi hủy hoặc trả một chiếc, giá trị hàng được hoàn là **270.000 đồng theo phân bổ đã chốt**. Không tính lại giá danh mục, không thu hồi ưu đãi của phần khách giữ và không hoàn phí giao 30.000 đồng.

Giải phóng quyền giữ không tự tạo một giao dịch hoàn thành công. Hoàn tiền cũng không tự làm tăng tồn vật lý. Cả hai phải có hồ sơ riêng và liên kết về đúng phạm vi dòng.

### 2.3. Quy tắc vòng đời được chọn

1. Checkout cấp một quyền tạm sáu chiếc nếu còn đủ nguồn hợp lệ.
2. Khi đơn được chấp nhận, quyền tạm chuyển sang quyền phục vụ đơn trên **cùng danh tính logic** `H-2211-L1`. Không tạo thêm sáu chiếc giữ mới.
3. Hạn của quyền tạm không còn được dùng để giải phóng phần đã chuyển sang phục vụ đơn. Công việc hết hạn cũ phải kiểm tra trạng thái và phiên bản hiện hành.
4. Phân bổ chuẩn bị hàng là chi tiết nằm trong quyền giữ. Phân bổ ba chiếc không làm H tăng thêm ba.
5. Khi chứng từ xuất hợp lệ xác nhận hàng rời phạm vi tồn của kho, lượng vật lý và lượng giữ tương ứng cùng giảm. “Đã nhặt hàng” hoặc “đã in phiếu” chưa phải sự kiện này.
6. Hủy được chấp thuận trên phần chưa xuất thì giải phóng đúng phần giữ tương ứng. Không cho phép hủy trước giao đối với chính đơn vị đã xuất trong ca này.
7. Hàng trả về phải được nhận và kiểm tra riêng. Quyền giữ đã tiêu thụ khi xuất không được mở lại chỉ vì khách trả hàng.

Các quy tắc trên là lựa chọn nghiệp vụ của ca. Một mô hình khác có thể dùng chứng từ hoặc tên trạng thái khác, nhưng phải công bố rõ thời điểm thay đổi quyền và không được trừ chồng lượng.

## 3. Đề thực hành và bảng cần tự hoàn thành

Trước khi xem phần đối chiếu, hãy dựng kết quả cho chuỗi sau. Mỗi hàng là một sự kiện nghiệp vụ, không phải một lần tải lại màn hình:

| Mốc | Dữ kiện được cung cấp |
| :--- | :--- |
| E00 | Số đầu nguồn như mục 2.1, chưa giữ cho L1 |
| E01 | `PI-2211` được cấp quyền tạm sáu chiếc tại Kho A |
| E02 | Đơn O-2211 chấp nhận sáu chiếc; quyền chuyển sang phục vụ đơn |
| E03 | Kho phân bổ chuẩn bị ba chiếc trong H-2211-L1, mã `AL-01` |
| E04 | `OUT-01` xuất hai chiếc thuộc AL-01 |
| E04r | Nhận lại thông báo của chính OUT-01, vẫn cùng giao dịch xuất |
| E05 | `CAN-01` được chấp thuận hủy một chiếc thuộc phần chưa phân bổ; giải phóng được xác nhận |
| E06 | OUT-02 xuất một chiếc còn lại của AL-01 |
| E07 | Kho phân bổ hai chiếc còn giữ vào `AL-02` |
| E08 | OUT-03 xuất đủ hai chiếc của AL-02 |
| E09 | Sau khi cả năm chiếc xuất đã được xác nhận giao thành công, khách trả một chiếc từ OUT-03; kho nhận vào khu chờ kiểm tra |
| E10 | Chiếc trả đạt điều kiện bán lại; kho xác nhận chuyển chất lượng, chưa cấp cho nhu cầu mới |

Yêu cầu bàn giao:

1. Với từng mốc, ghi lượng cấp vào quyền, lượng giữ còn hiệu lực, giải phóng lũy kế và xuất đã tiêu thụ quyền lũy kế.
2. Giữ riêng lượng chuẩn bị hàng trong các phân bổ AL-01/AL-02. Chứng minh không cộng lượng này vào H lần nữa.
3. Lập bảng P, B, H và khả dụng tại từng mốc có tác động; giải thích vì sao xuất hàng không làm khả dụng tăng trong ca.
4. Chỉ ra bằng chứng và điều kiện cần kiểm tra trước khi áp dụng mỗi tác động, đặc biệt là OUT-01 lặp và CAN-01.
5. Dựng hồ sơ cuối dòng, phân biệt lượng đặt gốc, hủy, xuất, giao thành công, nhận trả và khách còn giữ.
6. Tính quyền hoàn do hủy, quyền hoàn do trả và thu ròng cuối ca. Không dùng các khoản này để sửa ngược lịch sử lượng.
7. Viết ca kiểm chứng cho gửi lại, hết hạn cũ, hủy cạnh tranh với xuất và trả hàng không đạt chất lượng.

Có thể bắt đầu bằng mẫu sau, nhưng phải điền giá trị và căn cứ cụ thể:

| Sự kiện | Phạm vi quyền/nguồn | Tác động G | Tác động H | Tác động L | Tác động X | Bằng chứng quyết định |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| E01 | H-2211-L1/Kho A | Tự tính | Tự tính | Tự tính | Tự tính | Tự xác định |
| E04 | Tự xác định | Tự tính | Tự tính | Tự tính | Tự tính | Tự xác định |
| E05 | Tự xác định | Tự tính | Tự tính | Tự tính | Tự tính | Tự xác định |

Dừng ở đây để tự giải. Các mục tiếp theo là lời giải tham chiếu và cách diễn giải kết quả, không thay cho việc tự dựng bảng trước.

## 4. Lời giải: định nghĩa các số trước khi điền giá trị

### 4.1. Bốn số của một quyền giữ logic

| Ký hiệu | Ý nghĩa | Không được nhầm với |
| :--- | :--- | :--- |
| `G` | Tổng lượng đã cấp từ nguồn khả dụng vào quyền logic | Số lần nhận thông báo cấp quyền |
| `H` | Lượng của quyền còn hiệu lực, chưa xuất và chưa giải phóng | Toàn bộ số lượng đặt ban đầu |
| `L` | Lượng lũy kế đã giải phóng từ quyền về nguồn | Lượng hàng khách trả sau giao |
| `X` | Lượng lũy kế đã dùng quyền để xuất hợp lệ | Số lượng in trên mọi bản phiếu, kể cả bản trùng |

Trong ca không có cấp bổ sung, đảo sai chứng từ hoặc đổi nguồn, bất biến là:

```text
G = H + L + X
H >= 0; L >= 0; X >= 0

Với G = 6:
6 = lượng còn giữ + lượng đã giải phóng + lượng đã xuất
```

Chuyển từ giữ tạm sang phục vụ đơn không phải một lần cấp mới từ nguồn. Nếu hệ thống thay mã bản ghi khi chuyển trạng thái, phải có quan hệ kế thừa để báo cáo ở **quyền logic** không tính cả quyền tiền nhiệm và kế nhiệm như hai lần cấp sáu chiếc.

Lũy kế trong bài tính từ các tác động hợp lệ chưa bị đảo bằng quy trình đính chính có căn cứ. Không lấy cách cộng mọi dòng nhật ký, kể cả dòng trùng hoặc dòng đã bị đảo, làm định nghĩa số nghiệp vụ.

### 4.2. Bất biến nghĩa vụ của dòng

Giữ riêng `Q_goc = 6`, `Q_huy` và `Q_xuat`. Khi không có thay đổi tăng số lượng hoặc nhánh thay thế khác:

```text
Q_con_phai_xuat = Q_goc - Q_huy - Q_xuat

Trong ca mọi phần còn phải xuất đều đã được bảo vệ:
Q_con_phai_xuat = H
```

Đẳng thức thứ hai là điều kiện của **ca đủ nguồn này**, không phải một chân lý cho mọi mô hình. Nếu kho thiếu nguồn sau khi nhận đơn, H có thể thấp hơn lượng còn phải thực hiện và phần thiếu phải hiện thành ngoại lệ, không được xóa nhu cầu để ép hai số bằng nhau.

`Q_xuat` không đồng nghĩa `Q_giao_thanh_cong`. Sau OUT-01, kho đã xuất hai chiếc nhưng chỉ được ghi giao thành công khi có bằng chứng giao tương ứng. Đề cho đến E09 cả năm chiếc đã giao thành công, vì vậy mới được dùng năm làm nền xét quyền trả.

### 4.3. Phân bổ là tập con, không là lượng giữ thứ hai

Gọi `A_cho_xuat` là lượng đã phân bổ chuẩn bị nhưng chưa xuất, nằm trong H. Khi có thể phân chia rõ:

```text
H = A_cho_xuat + H_chua_phan_bo
```

Tại E03, `H = 6`, `A_cho_xuat = 3`, `H_chua_phan_bo = 3`. Không có tổng giữ chín chiếc. Khi xuất hai chiếc từ AL-01, A_cho_xuat giảm còn một và H giảm còn bốn; không trừ thêm một lần ở sổ “giữ tạm” nữa.

Nếu phần đang nhặt hàng bị hủy, phải bảo đảm phần đó không đồng thời được xuất. Ca chính chọn hủy một chiếc chưa phân bổ để dễ nhìn số; điều này không loại bỏ yêu cầu kiểm tra cạnh tranh tại điểm quyết định.

## 5. Ví dụ hoàn chỉnh: sổ quyền, nguồn và hồ sơ cuối của O-2211/L1

Dùng nguyên dữ kiện mục 2 và chuỗi mục 3. Sản phẩm mẫu gồm các bảng quyền dưới đây, bảng nguồn ở mục 6, chứng từ ở mục 7 và kết quả hàng–tiền ở mục 9; các phần cùng mô tả một ca, không phải những ví dụ có thể cộng thêm vào nhau.

### 5.1. Bảng lũy kế chính

| Mốc | Sự thật được ghi nhận | G | H còn hiệu lực | L giải phóng lũy kế | X xuất lũy kế | Kiểm tra G = H + L + X |
| :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| E00 | Chưa cấp quyền | 0 | 0 | 0 | 0 | 0 = 0 + 0 + 0 |
| E01 | Cấp quyền sáu chiếc | 6 | 6 | 0 | 0 | 6 = 6 + 0 + 0 |
| E02 | Quyền chuyển sang phục vụ đơn | 6 | 6 | 0 | 0 | Không cấp lần hai |
| E03 | AL-01 chuẩn bị ba chiếc | 6 | 6 | 0 | 0 | Phân bổ nằm trong H |
| E04 | OUT-01 xuất hai chiếc | 6 | 4 | 0 | 2 | 6 = 4 + 0 + 2 |
| E04r | Nhận lặp chính OUT-01 | 6 | 4 | 0 | 2 | Không có tác động mới |
| E05 | Hủy một chiếc chưa xuất, nhả quyền | 6 | 3 | 1 | 2 | 6 = 3 + 1 + 2 |
| E06 | OUT-02 xuất một chiếc | 6 | 2 | 1 | 3 | 6 = 2 + 1 + 3 |
| E07 | AL-02 chuẩn bị hai chiếc | 6 | 2 | 1 | 3 | Không có tác động số giữ mới |
| E08 | OUT-03 xuất hai chiếc | 6 | 0 | 1 | 5 | 6 = 0 + 1 + 5 |
| E09 | Nhận trả một chiếc sau giao | 6 | 0 | 1 | 5 | Không mở lại quyền gốc |
| E10 | Kiểm tra chiếc trả đạt bán | 6 | 0 | 1 | 5 | Không sửa lịch sử cấp/xuất |

Tại E08, H bằng không nhưng không có nghĩa sáu chiếc đều đã xuất. Phải đọc cùng L và X để kết luận: **năm chiếc đã xuất, một chiếc đã giải phóng do hủy**. Nếu chỉ dùng H = 0 để tự đặt dòng “giao đủ sáu”, hệ thống đã suy sai từ một số dư quyền sang lịch sử giao.

### 5.2. Bảng tác động, không chỉ bảng số dư

| Sự kiện | ΔG | ΔH | ΔL | ΔX | Bằng chứng và điều kiện |
| :--- | ---: | ---: | ---: | ---: | :--- |
| Cấp E01 | +6 | +6 | 0 | 0 | Đúng PI-2211; đủ sáu nguồn đạt; chưa cấp cho cùng ý định |
| Chấp nhận E02 | 0 | 0 | 0 | 0 | Quyền hiện hành đủ lượng và được chuyển trạng thái, không cấp mới |
| Phân bổ E03 | 0 | 0 | 0 | 0 | Ba chiếc nằm trong phần chưa phân bổ; tạo liên kết AL-01 |
| Xuất E04 | 0 | −2 | 0 | +2 | OUT-01 đã xác minh; đúng quyền, đúng nguồn, đủ lượng xuất |
| OUT-01 lặp E04r | 0 | 0 | 0 | 0 | Nhận diện cùng tác động xuất dù thông báo đến lần nữa |
| Hủy E05 | 0 | −1 | +1 | 0 | CAN-01 đã chấp thuận, một chiếc chưa xuất và chưa nhả |
| Xuất E06 | 0 | −1 | 0 | +1 | OUT-02 tiêu thụ phần còn lại của AL-01 |
| Phân bổ E07 | 0 | 0 | 0 | 0 | Hai chiếc chưa phân bổ được gán AL-02 |
| Xuất E08 | 0 | −2 | 0 | +2 | OUT-03 dùng hai chiếc của AL-02, không dùng phần đã hủy |
| Nhận trả hoặc kiểm tra E09/E10 | 0 | 0 | 0 | 0 | Tác động nằm ở sổ nhập trả/chất lượng, không ở quyền gốc |

Hai bảng phải cùng đúng. Một sổ từng nhả dư rồi giữ bù lại có thể có số dư cuối đúng nhưng đã làm lộ hàng cho nhu cầu khác trong khoảng giữa. Vì thế, nghiệm thu cần đối chiếu **đường đi** chứ không chỉ kiểm tra hàng cuối.

### 5.3. Theo dõi chi tiết phân bổ

| Mốc sau xử lý | AL-01 chờ xuất | AL-02 chờ xuất | Chưa phân bổ | Tổng H |
| :--- | ---: | ---: | ---: | ---: |
| E02 | 0 | 0 | 6 | 6 |
| E03 | 3 | 0 | 3 | 6 |
| E04 | 1 | 0 | 3 | 4 |
| E05 | 1 | 0 | 2 | 3 |
| E06 | 0 | 0 | 2 | 2 |
| E07 | 0 | 2 | 0 | 2 |
| E08 | 0 | 0 | 0 | 0 |

Hủy một chiếc ở E05 dùng phần chưa phân bổ. CAN-01 phải trỏ về một phần nhu cầu còn hợp lệ, không chỉ ghi “hủy một áo” rồi để kho tự chọn phần đã xuất hoặc phần người khác đang xử lý.

Không bắt buộc gắn số sê-ri lên từng áo đồng nhất. Có thể quản lý theo đoạn lượng hoặc dòng phân bổ, miễn là chứng minh được các phần không giao nhau và tổng không vượt quyền. Mã đơn vị logic phục vụ đối chiếu quyền không chứng minh món vật lý đã được đánh dấu riêng.

### 5.4. Vì sao chọn cách dựng sổ này và xử lý nhánh biên ra sao?

1. **Giữ một quyền logic qua E01/E02:** việc chấp nhận thay đổi căn cứ sử dụng quyền, không làm sáu áo được chiếm thêm lần nữa; báo cáo phải nối được tiền nhiệm và kế nhiệm nếu đổi mã bản ghi.
2. **Đặt AL-01/AL-02 trong H:** phân bổ trả lời phần nào được chuẩn bị, còn H trả lời phần nguồn đang bảo vệ. Tách hai câu hỏi ngăn công thức trừ cả H và lượng phân bổ cho cùng áo.
3. **Ghi riêng tác động và số dư từng mốc:** E04r phải có vết tiếp nhận nhưng delta bằng không. Chỉ số cuối đúng không phát hiện được nhả dư rồi giữ bù trong lúc người khác có thể mua phần bị lộ.
4. **Giữ X lịch sử khi nhận trả:** REC-RET-01 và QC-RET-01 làm thay đổi P/B theo bằng chứng riêng, không làm X giảm hoặc L tăng. Nhờ vậy vẫn truy được chiếc trả từ OUT-03 và không tạo hai lần tăng tồn.

**Nhánh ngoại lệ của cùng ca:** nếu QC-RET-01 xác định chiếc trả không đạt, giữ P = 16, B = 3, H = 0 và khả dụng = 8 thay vì 9. G/H/L/X vẫn là 6/0/1/5. Giả sử quyền hoàn 270.000 đồng đã được duyệt theo chính sách không phụ thuộc khả năng bán lại, nhánh chất lượng này không tự hủy nghĩa vụ hoàn. Nếu khoản hoàn còn chờ, giữ riêng nghĩa vụ và tiền thực tế như mục 9.3, không báo đã trả tiền cho khách.

Ba tiêu chí bàn giao cho sản phẩm mẫu:

- Cho trước E03 chỉ phân bổ trong sáu chiếc đã giữ, khi tính nguồn, thì H vẫn sáu và khả dụng bảy, không trừ AL-01 thêm lần nữa.
- Cho trước OUT-01 đã xuất hai, khi bản tin cùng tác động đến lại, thì G/H/L/X và P giữ nguyên kết quả E04; vết tiếp nhận mới không là chứng từ xuất mới.
- Cho trước quyền gốc đã dùng hết và một chiếc từ OUT-03 được nhận trả, khi kiểm tra không đạt, thì nguồn chỉ có tám khả dụng, X vẫn năm và không phát sinh quyền giữ mới cho L1.

## 6. Lời giải: vì sao xuất không làm khả dụng tăng?

### 6.1. Bảng nguồn tại từng mốc

| Mốc | P vật lý | B không được bán | S dự phòng | R_khac | H của L1 | Khả dụng mới |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| E00 | 20 | 2 | 1 | 4 | 0 | 13 |
| E01 | 20 | 2 | 1 | 4 | 6 | 7 |
| E02/E03 | 20 | 2 | 1 | 4 | 6 | 7 |
| E04/E04r | 18 | 2 | 1 | 4 | 4 | 7 |
| E05 | 18 | 2 | 1 | 4 | 3 | 8 |
| E06 | 17 | 2 | 1 | 4 | 2 | 8 |
| E07 | 17 | 2 | 1 | 4 | 2 | 8 |
| E08 | 15 | 2 | 1 | 4 | 0 | 8 |
| E09, nhận vào khu chờ kiểm tra | 16 | 3 | 1 | 4 | 0 | 8 |
| E10, kiểm tra đạt | 16 | 2 | 1 | 4 | 0 | 9 |

Ở E04, P giảm hai và H cũng giảm hai:

```text
Trước xuất: 20 - 2 - 1 - 4 - 6 = 7
Sau xuất:   18 - 2 - 1 - 4 - 4 = 7
```

Hàng được lấy khỏi kho theo đúng phần vốn đã bị giữ nên không xuất hiện thêm hàng tự do để bán. Nếu vừa giảm P hai, vừa giảm H hai rồi lại ghi một sự kiện “giải phóng hai” nữa, khả dụng sẽ tăng sai hoặc H âm.

Ở E05, P không đổi, chỉ H giảm một do hủy hợp lệ. Vì chiếc chưa xuất vẫn ở nguồn đạt bán, khả dụng tăng từ bảy lên tám. Tác động đúng là **nhả quyền trên hàng còn đó**, không phải tạo thêm một chiếc vật lý.

### 6.2. Đối chiếu độc lập bằng hàng tự do

Sau khi thực hiện xong trước nhận trả, vật lý còn 15 chiếc, gồm hai không được bán và 13 đạt. Trong 13 chiếc đạt có bốn đang giữ cho nhu cầu khác, một dự phòng và tám có thể nhận nhu cầu mới:

```text
15 vật lý = 2 không được bán + 4 giữ khác + 1 dự phòng + 8 tự do
```

Đây là phân rã phù hợp với giả định của ca. Không mặc định mọi báo cáo kho đều tách chính sách dự phòng thành một ô vật lý giống vậy; khi dự phòng là quy tắc phủ lên tập nguồn, phải giải thích rõ cách tính không trùng.

Nhận trả đạt cuối ca thêm một chiếc bán được nên khả dụng cuối là chín. Nếu chiếc trả không đạt, P vẫn tăng lên 16 nhưng B giữ ở ba, khả dụng vẫn tám. **Có hàng vật lý trở lại không đồng nghĩa có thêm khả năng nhận đơn.**

## 7. Danh tính tác động và cách ghi hồ sơ để không đếm lặp

### 7.1. Hạt liên kết tối thiểu

Một dòng sự kiện cần cho phép xác định:

| Nhóm thông tin | Nội dung cần giữ | Lý do |
| :--- | :--- | :--- |
| Nhu cầu | O-2211, L1, PI-2211, mã hàng, đơn vị | Không nhả hàng của dòng khác cùng mã |
| Quyền | H-2211-L1, trạng thái/phiên bản nền, phần lượng | Không dùng quyền cũ sau chuyển trạng thái |
| Nguồn | Kho A, tập chất lượng được phép, nguồn con nếu có | Nhả và xuất đúng bể nguồn |
| Quyết định | CAN-01 hoặc quyết định cấp/chuyển phù hợp | Phân biệt lời yêu cầu với quyết định có hiệu lực |
| Thực hiện | OUT-01/02/03 và dòng chứng từ | Chỉ đếm từng lần xuất thật một lần |
| Tiếp nhận | Mã thông báo, thời điểm nhận, nguồn gửi | Truy vết vận chuyển thông tin, không dùng thay danh tính nghiệp vụ |
| Kết quả | Đã áp dụng, trùng đã có kết quả, từ chối hoặc chờ xác minh | Không lẫn “đã nhận” với “đã thay đổi lượng” |
| Số dư/phiên bản | Giá trị trước–sau hoặc tham chiếu đủ dựng lại | Phát hiện tác động chồng và xung đột |

Phạm vi định danh phải theo hợp đồng của nguồn. Nếu OUT-01 chỉ duy nhất trong một tài khoản kho, phải giữ cả tài khoản và loại chứng từ liên quan. Không gộp hai chứng từ thật của hai nguồn khác nhau chỉ vì cùng chuỗi mã.

### 7.2. Một bản ghi xuất minh họa

Đoạn dưới là bản bàn giao nghiệp vụ giả định cho E04, không phải đặc tả API phải triển khai nguyên xi:

```json
{
  "business_effect": "SHIPMENT_CONSUMES_RESERVATION",
  "order_id": "O-2211",
  "order_line_id": "L1",
  "sku": "AO-XANH-M",
  "unit": "chiec",
  "logical_reservation_id": "H-2211-L1",
  "allocation_id": "AL-01",
  "source": "Kho-A",
  "source_document": "OUT-01",
  "source_document_line": "1",
  "quantity": 2,
  "applied_delta": {
    "physical_on_hand": -2,
    "active_reserved": -2,
    "released_cumulative": 0,
    "shipped_cumulative": 2
  },
  "result": "APPLIED"
}
```

Bản tin lần hai có thể mang mã tiếp nhận khác nhưng vẫn trỏ cùng tác động OUT-01/dòng 1. Kết quả nghiệp vụ vẫn là hai chiếc đã xuất. Hệ thống có thể lưu cả hai lần tiếp nhận để truy vết, nhưng chỉ một tác động được tham gia số dư.

Nếu gửi lại với cùng danh tính nghiệp vụ nhưng quantity đổi từ hai thành ba, không coi đó là bản trùng vô hại và cũng không tự cộng thêm một. Cần kết quả xung đột hoặc quy trình đính chính chính thức, có căn cứ về chứng từ nào đúng.

### 7.3. Đích giảm là tổng mong muốn hay phần giảm thêm?

“Giảm dòng từ sáu xuống năm” là **đích của một phiên cam kết**. Gửi lại cùng quyết định không làm dòng giảm tiếp xuống bốn. “Nhả thêm một” là một lệnh tác động khác và phải có danh tính, điều kiện cùng hạn mức riêng.

Trong ca chính, CAN-01 xác lập Q_huy = 1 cho đúng phạm vi một chiếc. Dù khách, chăm sóc khách hàng và tác vụ nền cùng hỏi lại, tổng hủy vẫn một và L vẫn một. Nếu có yêu cầu hủy chiếc thứ hai hợp lệ, đó phải là một quyết định khác trên phần còn lại, không phải thay nghĩa CAN-01.

### 7.4. Sơ đồ kiểm tra trước khi đưa tác động vào sổ

```mermaid
flowchart TD
    A["Nhận thông tin và giữ vết tiếp nhận"] --> B["Xác minh dòng, quyền, nguồn và người thao tác"]
    B --> C{"Nhận diện được tác động nghiệp vụ?"}
    C -- "Chưa đủ" --> W["Chờ đối chiếu, không đoán delta"]
    C -- "Đủ" --> D{"Đã có kết quả cho tác động này?"}
    D -- "Có" --> E{"Nội dung khớp kết quả gốc?"}
    E -- "Có" --> R["Trả kết quả cũ, delta bằng không"]
    E -- "Không" --> F["Báo xung đột hoặc mở đính chính"]
    D -- "Chưa" --> G{"Phiên quyền và phần lượng còn hợp lệ?"}
    G -- "Không" --> T["Từ chối hoặc mở ngoại lệ có căn cứ"]
    G -- "Có" --> H["Chốt tác động cấp, nhả hoặc xuất đúng phạm vi"]
    H --> I["Cập nhật G, H, L, X và P nếu hàng thật rời kho"]
    I --> J["Đối chiếu bất biến và khả dụng sau tác động"]
    J --> K["Lưu chứng từ cùng kết quả để phát lại"]
```

Sơ đồ áp dụng cho tác động lên quyền gốc. Nhận trả và kiểm tra chất lượng theo sổ riêng nhưng vẫn cần xác minh nguồn, phạm vi và chống lặp tương ứng. Nếu có bằng chứng xuất thật làm lộ vi phạm, phải ghi nhận sự thật và mở ngoại lệ; sơ đồ không cho phép bỏ chứng từ thật chỉ để bất biến trông đẹp.

## 8. Những điểm cạnh tranh phải làm rõ trong đặc tả

### 8.1. Hủy cạnh tranh với xuất

Giả sử sau E04 còn bốn chiếc giữ, trong đó một chiếc đang nằm trong AL-01. Ca chính hủy một chiếc chưa phân bổ. Xét một nhánh độc lập khác: CAN-X muốn hủy đúng một chiếc mà OUT-X cũng đang muốn xuất.

Có hai kết quả nghiệp vụ có thể hợp lệ, tùy quyết định nào đã chốt trên quyền hiện hành:

| Nhánh | Điều kiện tại điểm chốt | Kết quả lượng |
| :--- | :--- | :--- |
| Hủy thắng | Chiếc chưa xuất và quyền bị giải phóng hợp lệ | L tăng một; OUT-X không được dùng phần đã nhả |
| Xuất thắng | Có chứng từ xuất hiệu lực trước khi chấp thuận hủy | X tăng một; yêu cầu hủy trước giao bị từ chối hoặc chuyển phương án hậu mãi theo chính sách |

Không có nhánh hợp lệ mà cùng một phần quyền vừa làm L tăng một vừa làm X tăng một. Nếu thật sự có nhu cầu và cấp bổ sung hợp lệ, phải ghi thành phần quyền mới, với nguồn và bằng chứng riêng; nó không hợp thức hóa việc dùng kép phần quyền cũ. Cấp bù âm thầm để tránh lỗi bất biến không phải lời giải.

Nếu nội bộ đã chấp thuận hủy nhưng sau đó phát hiện bằng chứng hàng thực tế đã rời kho, cần ghi ngoại lệ có người chịu trách nhiệm, bảo toàn cam kết đã thông báo và đối chiếu nguồn sự thật. Không tự xóa hủy, xóa xuất hoặc bắt khách chịu tiền chỉ để báo cáo trông cân.

### 8.2. Công việc hết hạn cũ đến sau chấp nhận

E01 từng có hạn giữ tạm. E02 đã chuyển quyền sang phục vụ đơn. Khi công việc hết hạn theo bản cũ chạy muộn, nó phải nhận ra phần quyền không còn thuộc phiên tạm có thể hết hạn.

Kết quả là H, L và X không đổi. Chỉ giữ một mốc thời gian rồi giải phóng mọi bản ghi cùng mã hàng là không đủ; phải kiểm tra đúng quyền, phiên bản và trạng thái có thể nhả tại thời điểm quyết định.

Nếu ca dùng mô hình quyền tạm và quyền theo đơn là hai mã khác nhau, việc chuyển phải có liên kết thay thế và bảo đảm không có khoảng cả hai cùng bị tính giữ hoặc cả hai cùng vắng mặt trong nguồn bán. Không suy ra việc chuyển hoàn tất chỉ từ sự tồn tại của bản ghi đích.

### 8.3. Phản hồi nhả quyền bị mất

CAN-01 có thể đã làm L tăng một, H giảm một nhưng phản hồi về màn hình bị mất. Tra cứu hoặc gửi lại cùng quyết định phải tìm được kết quả đã áp dụng, không nhả thêm một.

“Không thấy phản hồi” chỉ mô tả tình trạng kết nối. Trước khi xác định thành công hoặc thất bại, cần đối chiếu bằng chứng của đúng tác động. Nếu chưa xác định được, giữ trạng thái chờ xác minh và bảo vệ phần quyền liên quan theo chính sách, không tự cho một lệnh mới cùng dùng phần lượng đó.

### 8.4. Hai người tranh chiếc cuối được nhả

E05 làm khả dụng tăng một trong ca. Ở một nguồn chỉ còn đúng chiếc vừa nhả, hai người mua mới có thể cùng nhìn thấy số một. Cả hai ảnh chụp không tạo hai quyền.

Tiêu chí phải kiểm tra tổng quyền được cấp trên cùng nguồn không vượt năng lực có thật theo chính sách. Bên không lấy được quyền phải có kết quả rõ; một khoản tiền đến muộn không tự khôi phục quyền đã thuộc bên khác.

Đối với PI-2211 gửi lại, không cấp lại sáu chiếc chỉ vì nguồn hiện có hàng. Ý định mua gốc đã có kết quả và hậu mãi của nó không phải một lần mua mới.

## 9. Hàng trả và tiền: đối chiếu liên quan nhưng không trộn sổ

### 9.1. Ba chứng từ cần phân biệt

| Hồ sơ | Điều được chứng minh | Điều chưa được chứng minh |
| :--- | :--- | :--- |
| Chấp thuận nhận trả `RET-01` | Một chiếc đã giao được phép đưa vào luồng trả theo chính sách | Kho đã nhận, chất lượng đạt, tiền đã hoàn |
| Nhận trả `REC-RET-01` tại E09 | Kho thực nhận một chiếc từ phần xuất của OUT-03 | Chiếc được bán lại |
| Kiểm tra `QC-RET-01` tại E10 | Chiếc trả đạt chất lượng bán theo giả định | Có một đơn mới hoặc một quyền giữ mới |

Kho nhận trả không sửa OUT-03 từ hai xuống một. Hai chiếc đã từng xuất vẫn là sự thật lịch sử. Khi một chiếc quay về, nó tạo tác động nhập trả riêng có liên kết về nguồn quyền trả, tránh việc vừa sửa giảm xuất vừa nhập trả làm tăng hàng hai lần.

Nếu nhận lại cùng thông báo REC-RET-01, không nhập thêm chiếc thứ hai. Nếu có hai lần nhận thật khác nhau, phải kiểm tra tổng lượng nhận có vượt quyền trả còn lại hoặc vượt bằng chứng khách đã giao không.

### 9.2. Hồ sơ cuối dòng

| Chỉ tiêu cuối ca | Giá trị | Căn cứ |
| :--- | ---: | :--- |
| Lượng chấp nhận gốc | 6 | Phiên cam kết ban đầu |
| Lượng hủy hợp lệ | 1 | CAN-01 |
| Lượng còn nghĩa vụ xuất | 0 | 6 − 1 − 5 |
| Lượng giữ còn hiệu lực | 0 | H-2211-L1 không còn phần mở |
| Lượng giải phóng quyền gốc | 1 | Tác động CAN-01 |
| Xuất lũy kế | 5 | OUT-01: 2; OUT-02: 1; OUT-03: 2 |
| Giao thành công lũy kế | 5 | Bằng chứng giao được đề xác nhận trước E09 |
| Nhận trả lũy kế | 1 | REC-RET-01, nguồn OUT-03 |
| Khách còn giữ | 4 | 5 giao thành công − 1 nhận trả |
| Hàng trả được bán lại | 1 | QC-RET-01 |
| Khả dụng nguồn cuối | 9 | 16 − 2 − 1 − 4 − 0 |

Hồ sơ cuối có thể nói “phần phải giao đã xử lý hết”, nhưng không được dùng nhãn đó để che một nghĩa vụ tiền chưa xong. Mỗi trạng thái tổng hợp cần nêu rõ nó trả lời câu hỏi về cam kết, hàng hay thanh toán.

### 9.3. Bảng tiền cuối ca

Giả sử hai nghĩa vụ hoàn đã được thực hiện thành công, không còn khoản đang chờ:

| Khoản | Số tiền |
| :--- | ---: |
| Thu thành công PAY-2211 | 1.650.000 đồng |
| Hoàn do hủy một chiếc, `RF-CAN-01` | 270.000 đồng |
| Hoàn do trả một chiếc, `RF-RET-01` | 270.000 đồng |
| Tổng hoàn thành công | 540.000 đồng |
| Thu ròng cuối | 1.110.000 đồng |
| Kiểm tra theo phần khách giữ | 4 × 270.000 + 30.000 = 1.110.000 đồng |

Nếu RF-RET-01 mới đang chờ, số **đã hoàn thực tế** mới là 270.000 đồng; nghĩa vụ còn chờ là 270.000 đồng. Không được trình bày thu ròng thực tế như thể cả hai đã thành công. Cũng không tạo thêm một khoản hoàn độc lập chỉ vì kết quả chờ chưa rõ.

Nhận lại thông báo thành công của RF-CAN-01 không làm tiền hoàn tăng; nhận lại yêu cầu hủy cũng không tạo một quyền hoàn khác cho cùng chiếc. Chống lặp phải kiểm tra riêng các sổ lượng, quyền lợi và giao dịch tiền, không chỉ kiểm tra số đơn.

## 10. Bản bàn giao để người khác dựng lại được kết quả

### 10.1. Tóm tắt có thể truy vết

Một bản bàn giao đủ dùng cho ca chính có thể viết:

> O-2211/L1 chấp nhận sáu chiếc AO-XANH-M, cấp một quyền logic sáu chiếc tại Kho A. Quyền chuyển từ tạm sang phục vụ đơn, không cấp lại. Ba chứng từ OUT-01/02/03 lần lượt xuất 2/1/2, tổng năm chiếc; OUT-01 lặp không phát sinh tác động. CAN-01 hủy và nhả một chiếc chưa xuất. Quyền cuối H = 0, L = 1, X = 5, giữ bất biến G = 6. Sau giao đủ năm, nhận trả một chiếc từ OUT-03 vào khu kiểm tra và xác nhận đạt; không mở lại quyền gốc. Vật lý nguồn cuối 16, không được bán hai, giữ khác bốn, dự phòng một, khả dụng chín. Thu 1.650.000, hai khoản hoàn thành công tổng 540.000, thu ròng 1.110.000 đồng.

Đoạn tóm tắt phải có các bảng và chứng từ ở sau để kiểm tra, không thay thế chúng. Người nhận cần chọn một con số, chẳng hạn L = 1, và truy được CAN-01 cùng phần lượng chưa xuất; không chỉ thấy một dòng chữ “đã hủy”.

### 10.2. Những câu hỏi màn hình phải trả lời

- Còn giữ bao nhiêu cho dòng và phần nào đang chuẩn bị hàng?
- Đã xuất bao nhiêu theo từng chứng từ, khác gì với số đã giao thành công?
- Lượng nhả đến từ hủy, hết hạn hay giảm nhu cầu; có quyết định nào chưa rõ kết quả?
- Quyền tạm đã được kế thừa bởi quyền theo đơn chưa; công việc hết hạn nào không còn hiệu lực?
- Hàng trả đã nhận, đã kiểm tra và đã vào khả năng bán hay chưa?
- Tiền hoàn là nghĩa vụ được duyệt, lệnh đang chạy hay giao dịch đã thành công?

Một màn hình khách mua không cần lộ mọi mã nội bộ. Màn hình vận hành phải có lối mở các bằng chứng cần cho nhiệm vụ. Không xuất kèm dữ liệu cá nhân hoặc thanh toán không cần thiết chỉ vì báo cáo có liên kết tới đơn.

### 10.3. Khi có sai lệch

Nếu tổng OUT là sáu trong khi đã nhả một trên G = 6, phải mở ngoại lệ. Các hướng xác minh gồm chứng từ trùng, nhầm dòng, nhầm nguồn, hủy được chấp thuận sau xuất, hoặc xuất vượt quyền thực tế. Không tự giảm X, tăng G hoặc sửa L mà không có bằng chứng.

Một kết quả điều chỉnh phải nêu số trước, căn cứ, người/quyền quyết định, phần bị ảnh hưởng và tác động được phép. Nếu cần bút toán đảo, phải giữ liên kết đảo với tác động gốc; sửa trực tiếp bảng số dư không đủ để người khác dựng lại lịch sử.

## 11. Bộ tiêu chí nghiệm thu cho ca thực hành

| Mã | Cho trước | Khi | Thì |
| :--- | :--- | :--- | :--- |
| AC01 | Nguồn đầu P = 20, B = 2, S = 1, giữ khác = 4 | Tính khả dụng trước cấp | Kết quả 13, không trừ H chưa tồn tại |
| AC02 | PI-2211 chưa có kết quả và nguồn đủ | Cấp sáu chiếc | G = 6, H = 6, L = 0, X = 0; khả dụng = 7 |
| AC03 | Cùng PI-2211, cùng bản xác nhận đã được cấp | Nhận lại yêu cầu đặt | Trả kết quả liên quan, không tạo quyền sáu chiếc thứ hai |
| AC04 | H = 6 đang tạm | Chấp nhận đơn trên đúng quyền | G và H vẫn bằng 6; công việc hết hạn tạm cũ không được nhả |
| AC05 | H = 6, chưa phân bổ | AL-01 phân bổ ba | H = 6; chờ xuất 3 và chưa phân bổ 3; khả dụng = 7 |
| AC06 | AL-01 còn ba | OUT-01 xuất hai hợp lệ | P = 18, H = 4, X = 2; khả dụng vẫn bằng 7 |
| AC07 | OUT-01 đã áp dụng | Nhận lại chính tác động xuất | P, H, L, X không đổi |
| AC08 | Cùng danh tính OUT-01 nhưng lượng đổi | Nhận bản khác nội dung | Không tự cộng chênh; có kết quả xung đột hoặc đính chính có căn cứ |
| AC09 | Sau E04 còn phần chưa phân bổ ba | CAN-01 hủy một và nhả thành công | H = 3, L = 1, X = 2, P = 18, khả dụng = 8 |
| AC10 | CAN-01 đã nhả nhưng phản hồi bị mất | Gửi lại cùng quyết định | L vẫn bằng 1, không nhả thêm và không tạo hoàn lần hai |
| AC11 | Một phần lượng cùng bị hủy và xuất cạnh tranh | Chốt quyết định hiệu lực | Chỉ một nhánh tiêu thụ phần quyền; không cộng cả L và X cho cùng phần |
| AC12 | Các chứng từ OUT-02/03 đủ điều kiện | Xuất một rồi hai | Cuối H = 0, L = 1, X = 5; P = 15, khả dụng = 8 |
| AC13 | Đã giao năm và còn quyền trả một | Nhận trả một vào khu kiểm tra | P = 16, B = 3, khả dụng = 8; X vẫn bằng 5, L vẫn bằng 1 |
| AC14 | Chiếc trả đang bị chặn bán | Kiểm tra đạt hoặc không đạt | Đạt thì B = 2, khả dụng = 9; không đạt giữ B = 3, khả dụng = 8 |
| AC15 | Hai nghĩa vụ hoàn tương ứng hủy/trả | Cả hai giao dịch hoàn thành công | Tổng hoàn 540.000, thu ròng 1.110.000 đồng; không thay các số lượng lịch sử |
| AC16 | Hồ sơ cuối được bàn giao | Truy ngược một số bất kỳ | Tìm được đúng dòng, quyền, nguồn, quyết định và chứng từ tạo tác động |

Ngoài các kết quả trên, cần thử truy cập đúng phạm vi: nhân viên được xử lý kho A không mặc nhiên có quyền nhả quyền của kho khác hoặc xem mọi dữ liệu thanh toán. Quyền thao tác phải được kiểm tra tại lúc quyết định, không chỉ bằng việc ẩn nút trên màn hình.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả thực tế | Cách sửa cụ thể |
| :--- | :--- | :--- |
| Ghi H bằng số đặt gốc ở mọi mốc | Sau xuất vẫn giữ đủ sáu, hàng còn lại bị khóa quá mức | Tính H từ tác động quyền còn hiệu lực, giữ Q_goc ở trường riêng |
| Cộng phân bổ AL-01 vào H | Một nhu cầu bị chiếm nguồn hai lần | Chọn mô hình tập con; H = chờ xuất + chưa phân bổ |
| Khi xuất vừa giảm P vừa ghi L tăng | Hàng đã ra kho lại bị coi là nhả về tự do | Xuất làm H giảm, X tăng; L chỉ tăng khi quyền được nhả |
| Giao đủ được suy từ H = 0 | Dòng có hủy bị báo giao toàn bộ | Đọc cùng Q_huy, Q_xuat và bằng chứng giao |
| Chấp nhận đơn cấp quyền mới nhưng không kế thừa quyền tạm | Tổng giữ tăng từ sáu lên mười hai | Chuyển trạng thái hoặc liên kết thay thế mà không cấp trùng logic |
| Xem mỗi mã thông báo là một lần xuất | Đối tác gửi lại làm tồn giảm nhiều lần | Nhận diện tác động nguồn và lưu tiếp nhận riêng |
| Cùng mã xuất nhưng lượng khác vẫn coi là trùng hợp lệ | Sai chứng từ bị giấu hoặc cộng thêm không có quyền | Trả xung đột, mở quy trình đính chính có căn cứ |
| Hủy một chiếc mà không chọn phần chưa xuất | Có thể nhả phần đang rời kho | Kiểm tra phạm vi, phiên bản và quyền còn lại tại lúc chốt |
| Tác vụ hết hạn dùng bản quyền tạm cũ | Nhả cả lượng đã cam kết theo đơn | Kiểm tra trạng thái hiện hành và quan hệ kế thừa |
| Nhận trả làm giảm X rồi lại tăng P | Một chiếc trở về làm tồn tăng hai lần | Giữ X lịch sử; nhập trả và chất lượng là tác động độc lập |
| Hoàn tiền thành công bị dùng làm bằng chứng hàng đạt bán | Hàng hỏng được mở bán trước kiểm tra | Quyền tiền và chất lượng kho có hồ sơ quyết định riêng |
| Chỉ kiểm số cuối không kiểm sự kiện trung gian | Nhả dư rồi giữ bù vẫn lọt nghiệm thu | Đối chiếu từng mốc, bất biến và lịch sử tranh chấp nguồn |

## Bài thực hành

### Bài 1. Từ số dư quyền đến số khả dụng

**Dữ kiện:** Nguồn có P = 12 chiếc, B = 1, S = 1, giữ khác = 2. Một dòng mới được cấp G = 5. Sau đó phân bổ ba chiếc trong quyền, xuất hai chiếc, rồi hủy và nhả một chiếc thuộc phần chưa phân bổ. Không có tác động khác và số liệu vật lý là số gộp.

**Yêu cầu:** Lập ba mốc sau cấp, sau xuất và sau hủy. Ghi H/L/X, P và khả dụng; giải thích tác động của phân bổ.

<details>
<summary>Tự đối chiếu bài 1</summary>

| Mốc | G | H | L | X | P | Khả dụng |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sau cấp | 5 | 5 | 0 | 0 | 12 | 12 − 1 − 1 − 2 − 5 = 3 |
| Sau xuất hai | 5 | 3 | 0 | 2 | 10 | 10 − 1 − 1 − 2 − 3 = 3 |
| Sau hủy một | 5 | 2 | 1 | 2 | 10 | 10 − 1 − 1 − 2 − 2 = 4 |

Phân bổ ba chỉ chỉ ra một tập con của H = 5; không làm khả dụng giảm từ ba xuống không. Sau xuất hai, phần đã phân bổ còn một và phần chưa phân bổ còn hai; hủy một chiếc chưa phân bổ làm phần đó còn một. H cuối gồm một chờ xuất và một chưa phân bổ.

Bất biến cuối: 5 = 2 + 1 + 2. Còn phải xuất hai nếu nhu cầu gốc năm và hủy một. Không được suy hai chiếc đã xuất là đã giao khi chưa có bằng chứng giao.

</details>

### Bài 2. Hủy cạnh tranh với chứng từ xuất

**Dữ kiện:** Một quyền G = 4 đang có H = 2, L = 0, X = 2. Trên chính một chiếc còn giữ, CAN-B đề nghị hủy và OUT-B đề nghị xuất. Chiếc còn giữ thứ hai không bị tác động. Hệ thống báo sau xử lý H = 0, L = 1, X = 3 nhưng không có bằng chứng chiếc thứ hai đã xuất hoặc bị nhả.

**Yêu cầu:** Xác định điểm sai, dựng hai kết quả hợp lệ nếu hủy thắng hoặc xuất thắng cho chiếc tranh chấp. Nêu cần làm gì trước số dư đang báo.

<details>
<summary>Tự đối chiếu bài 2</summary>

Báo cáo 4 = 0 + 1 + 3 cân tổng nhưng đã dùng hết hai chiếc còn giữ, trong khi chỉ một chiếc là phạm vi tranh chấp và chiếc kia không có tác động. Đây là ví dụ **bất biến tổng đúng chưa đủ**.

- Nếu hủy thắng chiếc tranh chấp: H = 1, L = 1, X = 2. OUT-B không được tiêu thụ chiếc đã nhả.
- Nếu xuất thắng: H = 1, L = 0, X = 3. CAN-B không được nhả chính chiếc đã xuất theo chính sách hủy trước giao.

Trong cả hai nhánh, chiếc không thuộc phạm vi tranh chấp vẫn giữ H = 1. Phải đối chiếu phạm vi và chứng từ tạo L/X, không chỉ kiểm G bằng tổng ba số. Với dữ liệu đang báo, mở ngoại lệ và bảo vệ phần chưa rõ theo quy trình; không tự sửa H lên một mà không xác định tác động nào sai hoặc thiếu.

Một ca nghiệm thu cần khẳng định cả **không dùng kép chiếc tranh chấp** lẫn **không đụng chiếc ngoài phạm vi**.

</details>

### Bài 3. Trả hàng không mở lại quyền đã xuất

**Dữ kiện:** Một dòng G = 3 đã xuất đủ, H = 0, L = 0, X = 3. Trước nhận trả, nguồn có P = 9, B = 1, S = 1, giữ khác = 2. Khách đã nhận đủ và được trả một chiếc; kho nhận vào khu chờ kiểm tra. Chiếc trả sau đó bị xác định hỏng, không bán lại. Giá hàng thực trả một chiếc là 180.000 đồng; quyền hoàn đã được duyệt theo chính sách dù hàng hỏng. Lệnh hoàn còn đang chờ, chưa có kết quả cuối.

**Yêu cầu:** Ghi các số quyền và khả dụng trước/sau nhận/sau kiểm tra; phân biệt nghĩa vụ hoàn với tiền đã hoàn. Nêu kết quả khi thông báo nhận trả lặp.

<details>
<summary>Tự đối chiếu bài 3</summary>

Trước nhận, khả dụng là 9 − 1 − 1 − 2 = 5. Khi nhận một vào khu chờ kiểm tra, P tăng lên 10 và B tăng lên hai; khả dụng vẫn 10 − 2 − 1 − 2 = 5. Kiểm tra hỏng không mở bán nên B vẫn hai, khả dụng vẫn năm.

Quyền gốc ở cả ba mốc vẫn G = 3, H = 0, L = 0, X = 3. Không chuyển X thành hai, không ghi L thành một và không tạo một H mới cho dòng đã kết thúc nghĩa vụ giao.

Nghĩa vụ hoàn là 180.000 đồng, số đang xử lý 180.000; chưa được báo khoản này đã hoàn thành công. Trạng thái chất lượng hỏng không tự phủ nhận quyền tiền đã được duyệt trong giả định. Nhận lại thông báo của cùng chứng từ nhận trả không làm P/B tăng lần nữa và không tạo nghĩa vụ hoàn mới.

</details>

### Bài 4. Bàn giao hồ sơ có gửi lại, hết hạn cũ và nhận trả đạt

**Dữ kiện:** Một dòng bốn chiếc tại một kho được cấp quyền tạm G = 4 rồi chấp nhận theo cùng quyền logic. Kho ban đầu có P = 15, B = 2, S = 1, giữ khác = 3. OUT-D1 xuất một, CAN-D1 hủy và nhả một chưa xuất, OUT-D2 xuất hai còn lại. Thông báo OUT-D1 đến lặp; tác vụ hết hạn của quyền tạm đến sau khi đơn đã được chấp nhận. Các chứng từ xuất đều đã giao thành công. Khách trả một chiếc từ OUT-D2; kho nhận vào khu kiểm tra rồi xác nhận đạt bán.

Đơn giá trước giảm 200.000 đồng, tổng giảm 80.000 phân bổ đều xuống bốn chiếc. Một phí giao 20.000 đồng không hoàn; khoản thu thành công ban đầu trả đủ đơn. Không xét lại ưu đãi khi hủy/trả. Hai khoản hoàn tương ứng hủy một và trả một đã thành công.

**Yêu cầu:** Lập bảng cuối G/H/L/X, P/B/khả dụng; tính tiền và viết bốn tiêu chí nghiệm thu bao phủ bản tin lặp, hết hạn cũ, nhận trả và tiền hoàn.

<details>
<summary>Tự đối chiếu bài 4</summary>

Tiền thực trả một chiếc là 200.000 − 80.000/4 = 180.000 đồng. Tiền hàng sau giảm 720.000, cộng phí 20.000 thành thu 740.000. Hủy một hoàn 180.000, trả một hoàn 180.000, tổng hoàn 360.000 và thu ròng 380.000 đồng. Khách giữ hai chiếc nên đối chiếu 2 × 180.000 + 20.000 = 380.000 đồng.

| Chỉ tiêu cuối | Kết quả |
| :--- | ---: |
| G | 4 |
| H | 0 |
| L | 1 |
| X | 3 |
| Giao thành công | 3 |
| Nhận trả | 1 |
| Khách còn giữ | 2 |
| P | 15 − 3 + 1 = 13 |
| B | 2 sau khi chiếc trả đạt |
| Khả dụng | 13 − 2 − 1 − 3 − 0 = 7 |

Trước cấp, khả dụng là chín; sau cấp còn năm. Xuất một không đổi năm; hủy một tăng sáu; xuất hai không đổi sáu; nhận trả chờ kiểm tra không đổi sáu; kiểm tra đạt tăng bảy. Đường đi này giải thích được số cuối, không cần tạo “điều chỉnh khác” để cân.

Bốn tiêu chí mẫu:

1. Cho trước OUT-D1 đã áp dụng một chiếc, khi nhận lại cùng tác động nguồn, thì X và P không đổi vì đó không phải lần xuất thật thứ hai.
2. Cho trước quyền tạm đã chuyển thành quyền theo đơn, khi công việc hết hạn cũ chạy, thì không tăng L hay giải phóng phần phục vụ đơn chỉ vì hạn cũ đã qua.
3. Cho trước một chiếc từ OUT-D2 được nhận trả vào khu kiểm tra, khi chưa có quyết định đạt, thì P và B cùng tăng một, khả dụng chưa tăng; chỉ khi kiểm tra đạt mới mở một vào bán.
4. Cho trước hai giao dịch hoàn đã thành công tổng 360.000, khi nhận lại yêu cầu hủy hoặc thông báo hoàn cũ, thì số tiền hoàn vẫn 360.000, G/H/L/X vẫn 4/0/1/3 và thu ròng vẫn 380.000 đồng.

Bản bàn giao nên liên kết cả bốn kết quả với dòng nguồn, quyền logic, các chứng từ OUT/CAN/nhận trả/kiểm tra và giao dịch hoàn. Chỉ ghi “đơn xong, tồn bảy” không đủ để nghiệm thu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao G không tăng khi quyền tạm chuyển sang phục vụ đơn, kể cả khi hệ thống đổi mã bản ghi?
2. Nếu G = H + L + X vẫn đúng, có thể kết luận từng phần lượng đã được dùng đúng chưa?
3. Vì sao xuất hai chiếc đã được giữ làm P và H cùng giảm nhưng không làm khả dụng tăng?
4. Cùng một OUT-01 được phát qua hai mã thông báo khác nhau có được tính hai lần xuất không? Cần giữ danh tính nào?
5. H bằng không cho biết điều gì và chưa cho biết điều gì về việc giao đủ cho khách?
6. Nếu một chiếc trả được hoàn tiền nhưng không đạt chất lượng bán, cần cập nhật quyền gốc và khả dụng thế nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. Đó là kế thừa quyền đã chiếm nguồn cho cùng nhu cầu, không phải cấp thêm. Giữ quan hệ tiền nhiệm–kế nhiệm giúp tổng hợp một quyền logic và ngăn hạn tạm cũ nhả nhầm phần phục vụ đơn.
2. Chưa. Tổng có thể cân dù một chiếc tranh chấp bị dùng kép và một chiếc ngoài phạm vi bị bỏ mất. Cần đối chiếu phần lượng, quyết định và chứng từ ở từng mốc, như bài 2 minh họa.
3. Hai chiếc không còn trong kho và cũng không còn là nghĩa vụ đang chiếm nguồn ở đó. Hai phần giảm triệt tiêu nhau trong P − B − S − R_khac − H; không có hàng tự do mới được tạo ra.
4. Không. Phải nhận diện chứng từ xuất và dòng chứng từ trong đúng phạm vi nguồn/tài khoản. Mã thông báo chỉ cho biết hai lần vận chuyển thông tin, không chứng minh có hai lần xuất thật.
5. Chỉ biết không còn phần mở trong quyền theo cách định nghĩa đã chọn. Có thể một phần đã nhả do hủy, phần khác đã xuất nhưng chưa giao; cần L, X, lượng hủy và bằng chứng giao để kết luận nghĩa vụ nào đã hết.
6. G/H/L/X của quyền đã xuất không đổi. Nhập trả tăng P và phần bị chặn B; kiểm tra không đạt không mở thêm khả dụng. Tiền hoàn đi theo nghĩa vụ và kết quả giao dịch riêng, không thay chứng từ chất lượng.

</details>

## Checklist nghiệm thu

- [ ] Gắn từng tác động với đúng dòng, quyền logic, phần lượng, nguồn và đơn vị tính.
- [ ] Công bố P là tồn gộp, các tập B/S/R_khac/H không chồng lấn trước khi áp công thức.
- [ ] Chứng minh chấp nhận quyền tạm không cấp sáu chiếc lần thứ hai và tác vụ hết hạn cũ không nhả quyền kế nhiệm.
- [ ] Đối chiếu G = H + L + X ở từng mốc, đồng thời kiểm phần lượng ngoài phạm vi không bị thay đổi.
- [ ] Giữ phân bổ AL-01/AL-02 là tập con của H, không trừ thêm vào khả dụng.
- [ ] Mỗi lần xuất hợp lệ làm P và H giảm cùng lượng, X tăng tương ứng, không tăng L.
- [ ] Hủy chỉ nhả phần chưa xuất còn hiệu lực và không cạnh tranh thắng cùng một đơn vị với xuất.
- [ ] Cùng chứng từ nguồn đến lại có delta bằng không; cùng danh tính đổi nội dung có kết quả xung đột rõ.
- [ ] Truy được kết quả cuối G/H/L/X = 6/0/1/5 và từng chứng từ OUT/CAN tạo ra kết quả.
- [ ] Nhập trả không giảm X hoặc mở lại quyền cũ; khả dụng chỉ tăng khi có bằng chứng chất lượng đạt.
- [ ] Đối chiếu thu 1.650.000, hoàn thành công 540.000 và thu ròng 1.110.000 đồng; khoản đang chờ không bị tính là đã hoàn.
- [ ] Bản bàn giao đủ dựng lại đường đi nguồn 13 → 7 → 8 → 9 và giới hạn truy cập đúng phạm vi kho/dòng.

## Kết luận sử dụng khi phân tích một yêu cầu giữ hàng

Theo dõi một dòng không chỉ là giảm một cột từ sáu về không. Cần trả lời được **sáu chiếc được giữ ban đầu đã đi đâu**: còn mở bao nhiêu, nhả bao nhiêu, đã dùng để xuất bao nhiêu; đồng thời chứng minh mọi tác động đúng nguồn, đúng phạm vi và không bị áp dụng hai lần.

Trong ca chính, câu trả lời cuối là G = 6, H = 0, L = 1, X = 5, thỏa mãn 6 = 0 + 1 + 5. Hàng vật lý và khả dụng lại có đường đi riêng: xuất tiêu thụ phần đã giữ; hủy nhả quyền trên hàng chưa xuất; nhận trả tăng vật lý nhưng chỉ mở bán sau chất lượng đạt. Tiền hoàn theo giá đã chốt đi qua nghĩa vụ và giao dịch riêng, không sửa ngược lịch sử hàng.

Một hồ sơ tốt giữ được cả ba lớp: **cam kết của dòng, quyền trên nguồn và bằng chứng thực hiện**. Khi ba lớp nối được với nhau, người vận hành mới giải thích được kết quả, người kiểm thử mới tìm được ca làm sai và khách mới không bị mất quyền lợi vì một lần gửi lại hoặc một thông báo đến muộn.

## Tài liệu tham khảo

1. [Shopify Help Center — How inventory states work](https://help.shopify.com/en/manual/inventory-and-locations/fundamentals/inventory-states): Tra phân biệt on hand, available, committed và unavailable để kiểm tra ý nghĩa số liệu nguồn; không đồng nhất máy móc tên trạng thái nền tảng với G/H/L/X của ca.
2. [Adobe Commerce — Source algorithms and reservations](https://experienceleague.adobe.com/en/docs/commerce-admin/inventory/basics/selection-reservations): Tra quan hệ giữ hàng, lượng có thể bán và khấu trừ khi thực hiện giao, gồm xử lý từng phần; đối chiếu mô hình của nhà cung cấp thay vì giả định mọi hệ thống dùng cùng dấu hoặc cùng sổ.
3. [Stripe API — Idempotent requests](https://docs.stripe.com/api/idempotent_requests): Tra nhận diện yêu cầu gửi lại và kiểm tra nội dung để phân biệt phát lại với tác động mới; không dùng thời hạn lưu khóa hay kết quả của API thanh toán thay cho chính sách lưu chứng từ kho.
