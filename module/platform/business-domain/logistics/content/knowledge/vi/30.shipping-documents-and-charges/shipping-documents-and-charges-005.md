# Phân bổ cước khi đơn bị chia thành nhiều kiện hoặc nhiều đợt giao

> **Trọng tâm bài học:** Phân bổ cước phải tách khoản phí được phép phát sinh khỏi cách chia tiền cho kiện, đợt dịch vụ và bên chịu cước. **Nguyên tắc cốt lõi:** Giữ bảo toàn tổng tiền và truy vết phiên bản, không biến số lần quét hay số ngày giao thành số lần thu cước; POD và bảng kê COD phải được đối chiếu riêng.

## Mục tiêu học tập

- Phân biệt đơn hàng, kiện hàng, vận đơn, lần giao và xác định đúng đơn vị phát sinh từng khoản phí.
- Tính phân bổ cước theo thành phần cố định, khối lượng và quy tắc làm tròn có thể tái hiện.
- Lập bảng nghĩa vụ của người gửi, người nhận và số COD được thu khi giao một phần hoặc hoàn một kiện.
- Thiết kế quy tắc giữ phiên bản, điều chỉnh và chuyển phân bổ khi kiện bị tách hoặc gộp.
- Viết tiêu chí nghiệm thu ngăn thu trùng khi quét lặp, nhận bản tin sai thứ tự hoặc đồng bộ sau mất kết nối.
- Đối chiếu POD, số phải thu và tiền xác nhận để chỉ ra chênh lệch mà không sửa mất nghĩa vụ gốc.

Một đơn có thể được đóng thành ba kiện, đi qua hai chuyến trung chuyển và được giao trong ba ngày. Điều đó không mặc nhiên tạo ra ba lần cước đơn hàng, cũng không có nghĩa mỗi lần nhân viên quét mã đều phát sinh một khoản phải thu. Ngược lại, chỉ giữ một con số cước trên đơn sẽ không đủ để biết kiện đã giao mang bao nhiêu cước, người nào phải trả phần phát sinh và số tiền nào cần đối soát.

Bài học này tập trung vào cách BA mô tả quy tắc phân bổ cước trong vận hành kho và giao nhận: xác định đúng đối tượng tính phí, chia đúng khoản tiền, xử lý thay đổi sau khi chia kiện và giữ được dấu vết đến chứng từ, lần giao, bằng chứng giao hàng và bảng kê COD.

Tất cả biểu phí, mã nghiệp vụ và số tiền bên dưới là giả định học tập, dùng cho hàng thông thường, không nguy hiểm. Các ví dụ bỏ qua thuế, chiết khấu và phí dịch vụ khác nếu không nói rõ; không phải bảng giá hoặc quy định áp dụng cho một doanh nghiệp thực tế.

## 1. Bốn đối tượng phải tách riêng trước khi chia cước

| Đối tượng | Ý nghĩa trong bài toán | Quan hệ với cước |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán hoặc yêu cầu giao nhận của khách; có thể gồm nhiều dòng hàng | Có thể có giá cước được báo và được chấp thuận một lần cho cả đơn |
| Kiện hàng | Đơn vị đóng gói vật lý có mã nhận diện, khối lượng, kích thước và lịch sử bàn giao | Có thể là đơn vị tính cước hoặc chỉ là đối tượng nhận phần cước phân bổ |
| Vận đơn | Hồ sơ vận chuyển liên kết người gửi, người nhận, tuyến và phạm vi hàng được nhận chuyên chở | Có thể bao phủ một hoặc nhiều kiện; tùy mô hình cũng có thể tách thành nhiều vận đơn liên quan |
| Lần giao | Một lần thực hiện giao đối với phạm vi kiện hoặc hàng xác định, có kết quả riêng | Có thể tạo căn cứ xét phụ phí giao lại, nhưng không tự tạo lại toàn bộ cước gốc |

Không giả định rằng một đơn luôn bằng một kiện, một vận đơn hoặc một lần giao. BA cần ghi rõ mô hình đang dùng. Chẳng hạn, một đơn `DH-2604` có ba kiện `K01`, `K02`, `K03`; cả ba cùng thuộc một vận đơn. Lần ra tuyến thứ nhất giao được `K01`, chưa giao được `K02`, còn `K03` vẫn ở kho đích. Lần ra tuyến tiếp theo mới mang `K03` đi giao. Đây không phải một lần giao thất bại của `K03` trong ngày đầu, vì kiện đó chưa nằm trong phạm vi lần giao.

“Đợt giao” cũng cần có định nghĩa: đợt theo yêu cầu khách, chuyến xuất kho hay nhóm kết quả giao trong một ngày? Nếu không định nghĩa, cùng một thao tác đổi ngày hoặc đổi nhân viên có thể bị hệ thống hiểu nhầm là mở thêm một đợt tính phí.

Một quan hệ cần lưu rõ là:

```mermaid
flowchart TD
  D["Đơn hàng"] --> H["Dòng hàng và số lượng"]
  D --> K["Kiện hàng có mã riêng"]
  H --> K
  D --> V["Vận đơn liên kết"]
  V --> K
  K --> L["Lần giao và phạm vi kiện"]
  L --> P["Kết quả giao và POD"]
  F["Khoản cước đã được duyệt"] --> A["Dòng phân bổ có phiên bản"]
  A --> K
  A --> T["Bên chịu cước"]
  P --> C["Đối chiếu COD đủ điều kiện"]
  A --> C
```

Một kiện có thể xuất hiện trong nhiều lần giao; mỗi lần phải ghi đúng phạm vi hàng thực sự được mang đi. Dòng phân bổ liên kết khoản cước với kiện và bên chịu tiền, còn kết quả giao chỉ kích hoạt quyền thu khi chính sách cho phép.

Khi có giao một phần, trạng thái tổng hợp của đơn phải được suy ra từ phạm vi hàng đã hoàn thành, đang chờ hoặc đã kết thúc không giao. Không dùng riêng trạng thái một kiện để đánh dấu toàn bộ đơn đã giao đủ và thu đủ tiền.

## 2. Tách quyết định tính cước khỏi quyết định phân bổ

### 2.1. Tính cước trả lời “tổng bao nhiêu?”

Tính cước xác định các khoản được phép phát sinh theo thỏa thuận: cước gốc, phí xử lý từng kiện, phụ phí giao lại, phí hoàn, giảm trừ hoặc bồi hoàn có liên quan. Mỗi khoản phải có đối tượng áp dụng, điều kiện phát sinh và bên chịu tiền.

Ví dụ: cước đơn là 102.000 đồng dù kho chủ động đóng thành ba kiện. Muốn thu thêm 8.000 đồng vì thêm kiện phải có điều khoản phù hợp, không thể dùng kết quả chia kiện làm lý do duy nhất để thu thêm.

### 2.2. Phân bổ trả lời “phần nào thuộc đối tượng nào?”

Phân bổ chia một khoản đã xác định về các đối tượng cần theo dõi. Cùng 102.000 đồng có thể được chia cho ba kiện để xử lý giao một phần và đối soát. Tổng phân bổ vẫn phải bằng 102.000 đồng.

Cần phân biệt ba mục đích:

- **Phân bổ để phân tích vận hành:** đo cước gắn với từng kiện, kho, tuyến hoặc đợt. Kết quả này chưa phải chỉ thị thu tiền.
- **Phân bổ khoản phải thu:** xác định ai thực sự phải trả bao nhiêu theo thỏa thuận. Có thể khác cách phân bổ phân tích.
- **Phân bổ khoản đã thu:** gắn tiền thực tế trong bảng kê COD hoặc thanh toán với nghĩa vụ tương ứng; không làm thay đổi nghĩa vụ chỉ để khớp số tiền nhận được.

Chi phí thực tế của nhà vận chuyển cũng là một tập số liệu khác. Một chuyến giao lại tốn thêm nguồn lực không đồng nghĩa được thu khách thêm đúng chi phí đó. Không đặt chung cước bán cho khách, chi phí vận hành nội bộ và tiền hàng COD vào một cột “cước”.

### 2.3. Bất biến phải giữ

Với một tập khoản cước hợp lệ tại phiên bản đang hiệu lực:

```text
Tổng khoản cước = Tổng phân bổ cuối cùng cho các đối tượng nhận phân bổ
Tổng khoản cước = Tổng nghĩa vụ của các bên chịu cước
Số còn phải thu = Nghĩa vụ ròng - Khoản thanh toán đã được xác nhận
```

Nghĩa vụ ròng đã bao gồm điều chỉnh tăng, giảm được duyệt. Nếu đang hiển thị phần “chưa phân bổ”, phải thể hiện riêng và vẫn đối chiếu được: tổng khoản cước bằng đã phân bổ cộng chưa phân bổ. Không âm thầm bỏ một phần tiền vì chưa biết giao vào kiện nào.

## 3. Xây quy tắc cho từng thành phần cước

Không nên chọn một tiêu thức rồi áp dụng cho mọi loại phí. Một bảng quy tắc cần tối thiểu có các nội dung sau:

| Nội dung | Câu hỏi BA phải chốt |
|---|---|
| Mã khoản cước | Đây là cước gốc, xử lý kiện, giao lại hay hoàn hàng? |
| Đơn vị phát sinh | Một lần cho đơn, cho vận đơn, cho kiện, cho đợt dịch vụ hay cho lần giao đủ điều kiện? |
| Căn cứ giá | Biểu phí và thỏa thuận nào, có hiệu lực cho thời điểm nghiệp vụ nào? |
| Điều kiện phát sinh | Bàn giao xuất kho, kết quả giao được xác thực hay một dịch vụ được yêu cầu riêng? |
| Bên chịu cước | Người gửi, người nhận, sàn hoặc bên khác đã được xác định? |
| Phạm vi phân bổ | Những kiện hoặc đợt nào được nhận phần cước này? |
| Tiêu thức chia | Chia đều, khối lượng tính cước, giá trị hàng hay gán trực tiếp? |
| Điều kiện thay đổi | Khi nào chỉ cập nhật dự kiến, khi nào phải tạo điều chỉnh? |
| Làm tròn | Đơn vị tiền, cách xử lý phần lẻ và quy tắc chọn đối tượng nhận phần dư? |
| Chứng cứ | Nhật ký bàn giao, phiếu cân, kết quả giao, POD hoặc phê duyệt nào cần có? |

Ví dụ về các quy tắc khác nhau, không phải một bộ biểu phí bắt buộc:

| Thành phần | Quy tắc giả định | Cách phân bổ có thể dùng |
|---|---|---|
| Phần cố định của đơn | Phát sinh một lần cho một đơn đủ điều kiện | Chia đều cho các kiện thuộc tập được chốt |
| Phần theo khối lượng | Tính trên tổng khối lượng tính cước đủ điều kiện | Chia theo khối lượng tính cước từng kiện |
| Dịch vụ riêng cho một kiện | Chỉ kiện được yêu cầu dịch vụ mới chịu khoản này | Gán trực tiếp vào kiện đó |
| Giao lại | Chỉ phát sinh khi lần giao lại thỏa điều kiện hợp đồng | Gán vào lần giao/kiện gây ra khoản phí, đúng bên chịu tiền |
| Hoàn về | Chỉ tính cho phần hàng thực sự đi hoàn theo dịch vụ đã thỏa thuận | Gán vào kiện hoặc phạm vi hàng hoàn |

Một khoản “cố định” có thể là cố định theo đơn, theo vận đơn hoặc theo mỗi yêu cầu lấy hàng độc lập. Từ “cố định” không quyết định số lần phát sinh. Nếu kho tự tách vận đơn để tiện xử lý, BA phải xác định việc tách kỹ thuật đó có được làm tăng nghĩa vụ của khách hay không.

Cũng cần xác định ai gây ra việc chia đợt: người nhận yêu cầu, người gửi xuất từ nhiều kho, hay nhà vận chuyển chưa điều phối đủ xe? Đây là dữ kiện để áp dụng chính sách chịu cước, không phải cơ chế tự động quy trách nhiệm chỉ từ số đợt quan sát được.

## 4. Chọn tiêu thức phân bổ và xử lý làm tròn

### 4.1. Công thức cơ bản

Với khoản cước `F` và tập kiện đủ điều kiện nhận phân bổ:

```text
Tỷ trọng của kiện i = Cơ sở phân bổ của kiện i / Tổng cơ sở phân bổ
Phần cước thô của kiện i = F × Tỷ trọng của kiện i
```

| Tiêu thức | Khi hữu ích | Rủi ro cần kiểm soát |
|---|---|---|
| Chia đều theo kiện | Phần xử lý tương tự nhau trên từng kiện | Có thể làm kiện rất nhỏ chịu phần lớn so với quy mô hàng |
| Khối lượng tính cước | Khoản cước có quan hệ với tải trọng hoặc không gian vận chuyển | Phải dùng đúng khối lượng đã được xác nhận, không lẫn cân thực tế với cân quy đổi |
| Giá trị hàng | Khoản dịch vụ được thỏa thuận theo giá trị | Không tự dùng cho cước vận chuyển chỉ vì dữ liệu giá trị dễ lấy |
| Gán trực tiếp | Khoản phát sinh biết rõ thuộc kiện hoặc đợt nào | Phải có chứng cứ tránh chuyển phí sang kiện thuận tiện thu tiền hơn |
| Kết hợp theo thành phần | Cước có nhiều cơ chế phát sinh | Cần lưu riêng từng thành phần trước khi cộng phần cước của kiện |

Không trộn kg với số kiện thành một mẫu số. Không lấy tổng giá trị đơn làm mẫu số nếu chỉ một phần kiện đủ điều kiện nhận phân bổ mà không có lý do nghiệp vụ.

Nếu tổng cơ sở bằng không, hoặc một kiện thiếu cân/kích thước cần thiết, không chia mặc định bằng 0 hay tự chuyển toàn bộ phí cho kiện còn dữ liệu. Hệ thống phải giữ trạng thái chờ dữ liệu, hoặc dùng một tiêu thức dự phòng đã được phê duyệt và ghi rõ đó là kết quả tạm tính.

### 4.2. Cơ sở được chốt tại thời điểm nào?

Một số quy trình cho phép phân bổ dự kiến khi tạo đơn, sau đó chốt khi kho cân và bàn giao. Bản chốt cần giữ lại danh sách kiện, số liệu cân, thành phần phí và chính sách đã áp dụng. Nếu kho cân lại sau khi kiện đã đi giao, dữ liệu mới là đầu vào xét điều chỉnh, không phải lý do xóa dấu vết phần cước đã được thông báo hoặc thu.

Không làm tròn khối lượng hai lần theo hai quy tắc khác nhau ngoài ý muốn. Nếu bảng giá làm tròn khối lượng theo từng kiện, tổng khối lượng tính giá có thể khác việc cộng khối lượng thực rồi làm tròn một lần cho đơn. BA phải chỉ rõ cách nào tạo ra tổng cước; việc phân bổ không được ngầm thay đổi cách tính đó.

### 4.3. Làm tròn có thể tái hiện

Giả sử chia 10.000 đồng đều cho ba kiện, đơn vị phân bổ là một đồng:

1. Phần thô mỗi kiện là 3.333,333… đồng.
2. Lấy phần nguyên, mỗi kiện nhận 3.333 đồng; tổng là 9.999 đồng.
3. Còn một đồng được giao cho kiện có phần lẻ lớn nhất. Nếu bằng nhau, dùng thứ tự mã kiện cố định đã quy định, chẳng hạn `K01` trước `K02` trước `K03`.
4. Kết quả là 3.334, 3.333 và 3.333 đồng; tổng đúng 10.000 đồng.

Không dùng thứ tự quét hoặc thứ tự dữ liệu trả về để chọn kiện nhận phần dư, vì kết quả có thể đổi giữa các lần đối soát. Nếu khoản giảm trừ cần phân bổ mới, có thể phân bổ trị tuyệt đối rồi gắn dấu giảm theo cùng quy tắc. Nếu đang hủy một khoản cũ xác định được, ưu tiên đảo đúng các dòng phân bổ gốc, kể cả phần làm tròn của chúng, thay vì chia lại từ đầu.

## 5. Sản phẩm mẫu: ba kiện, ba thời điểm hoàn tất

### 5.1. Dữ kiện và chính sách của tình huống

Đơn `DH-2604`, vận đơn `VD-2604`, có ba kiện. Một kiện được giao nguyên vẹn hoặc chưa giao; ví dụ này không cho phép mở kiện giao bớt hàng. Tổng giá trị hàng là 1.500.000 đồng. Khối lượng trong bảng là **khối lượng tính cước đã chốt**, không cần tính quy đổi thêm.

| Kiện | Tiền hàng | Khối lượng tính cước |
|---|---:|---:|
| K01 | 300.000 | 2 kg |
| K02 | 450.000 | 3 kg |
| K03 | 750.000 | 5 kg |
| **Tổng** | **1.500.000** | **10 kg** |

Chính sách học tập:

- Cước gốc người nhận chịu: 30.000 đồng cố định cho đơn, cộng 7.200 đồng/kg tính trên 10 kg, bằng 102.000 đồng.
- Phần cố định chia đều cho ba kiện. Phần theo khối lượng chia theo khối lượng tính cước từng kiện.
- Người gửi đã chấp thuận cho thu tiền hàng và phần cước gốc tương ứng mỗi kiện khi kiện đó giao thành công. Không thu tiền của kiện chưa giao.
- Một lần giao lại đủ điều kiện của `K02` có phụ phí 12.000 đồng do người gửi chịu. Không được cộng khoản này vào COD phải thu người nhận.
- Không có phí khác. Cước gốc không thay đổi chỉ vì ba kiện hoàn tất khác ngày. Khoản giao lại có chứng cứ và được duyệt riêng.

### 5.2. Phân bổ cước gốc

| Kiện | Phần cố định | Phần theo khối lượng | Cước gốc phân bổ | COD dự kiến khi giao thành công |
|---|---:|---:|---:|---:|
| K01 | 10.000 | 14.400 | 24.400 | 324.400 |
| K02 | 10.000 | 21.600 | 31.600 | 481.600 |
| K03 | 10.000 | 36.000 | 46.000 | 796.000 |
| **Tổng** | **30.000** | **72.000** | **102.000** | **1.602.000** |

Ví dụ, `K02` nhận `30.000 / 3 + 72.000 × 3/10 = 31.600` đồng cước gốc. COD dự kiến là `450.000 + 31.600 = 481.600` đồng theo chính sách thu đã nêu. Cột COD này không phải một khoản cước mới.

### 5.3. Theo dõi qua các lần giao

| Mốc | Phạm vi và kết quả | COD kỳ vọng phát sinh từ phần giao thành công | Điều không được làm |
|---|---|---:|---|
| Ngày A | K01 giao thành công; K02 chưa giao thành công; K03 chưa xuất giao | 324.400 | Không đánh dấu cả đơn đã giao; không thu cước của K02, K03 cùng K01 |
| Ngày B | K03 giao thành công | 796.000 | Không coi việc K03 giao sau là giao lại nếu trước đó chưa có lần giao của kiện này |
| Ngày C | K02 giao lại thành công; phụ phí người gửi 12.000 được xác nhận | 481.600 | Không nâng COD của K02 lên 493.600 |
| **Cộng** | **Ba kiện giao đủ** | **1.602.000** | **Không nhân cước gốc theo số ngày hoặc số lần giao** |

Tại cuối ngày A, đơn là giao một phần. Phần cước gốc gắn với kiện đã hoàn tất là 24.400 đồng; 77.600 đồng còn lại gắn với các kiện chưa hoàn tất. Không chia lại 102.000 đồng chỉ cho `K01` vì đó là kiện duy nhất đã giao tại thời điểm lập báo cáo.

Sau ngày C, tổng cước nhà vận chuyển được hưởng trong tình huống này là 114.000 đồng: 102.000 đồng người nhận chịu và 12.000 đồng người gửi chịu. Phụ phí chỉ được ghi một lần dù sự kiện giao lại có nhiều bản tin hoặc nhiều lượt đồng bộ.

### 5.4. Liên hệ với đối soát COD

Giả sử cả ba khoản COD đã thu đúng, được xác nhận và cùng được quyết toán trong một kỳ; nhà vận chuyển được phép giữ toàn bộ cước từ tiền thu hộ trước khi chuyển người gửi, không có khoản khấu trừ nào khác:

```text
COD thực thu được xác nhận                  1.602.000
Trừ cước gốc người nhận đã trả                102.000
Trừ phụ phí người gửi phải chịu                12.000
Tiền chuyển người gửi                      1.488.000
```

Cách kiểm tra chéo: tiền hàng 1.500.000 đồng trừ phụ phí người gửi 12.000 đồng cũng bằng 1.488.000 đồng. Đây là cơ chế thanh toán giả định đã được nêu, không phải quy tắc COD mặc định cho mọi dịch vụ.

Nếu người gửi đã trả trước một phần cước, không được khấu trừ khoản đã thanh toán thêm lần nữa. Nếu người nhận chuyển khoản trực tiếp cho người gửi, dòng tiền đó không được ghi thành tiền mặt nhân viên giao hàng đang giữ. Cần xác định kênh và bên thực nhận trước khi đóng bảng kê.

### 5.5. Bộ quy tắc đầu ra và nhánh ngoại lệ

Bộ quy tắc bàn giao cho kho, giao nhận và đối soát của tình huống này gồm bản phân bổ tại mục 5.2, diễn biến tại mục 5.3, bảng quyết toán tại mục 5.4 và các tiêu chí sau. Mỗi kết quả thu tiền phải tham chiếu kiện, lần giao, phiên bản phân bổ và chứng cứ đã được xác nhận; không lấy bảng tổng hợp của đơn thay cho phạm vi một lần giao.

| Điều kiện trước và sự kiện | Kết quả hàng | Kết quả tiền và chứng từ |
|---|---|---|
| Bản phân bổ chốt còn hiệu lực; K01 giao thành công trong lần giao đầu, có POD hợp lệ | K01 hoàn tất, đơn giao một phần | Mở nghĩa vụ COD 324.400 đồng theo đúng phạm vi K01; chỉ ghi thanh toán sau xác nhận tiền, không thu 1.602.000 đồng của cả đơn |
| K03 mới xuất giao lần đầu ở ngày B và giao thành công | K03 hoàn tất, K02 vẫn chưa hoàn tất | COD kỳ vọng 796.000 đồng; không phát sinh phí giao lại cho K03 |
| K02 giao lại đủ điều kiện, có bằng chứng và phê duyệt phụ phí | K02 hoàn tất, cả đơn giao đủ | COD kỳ vọng người nhận 481.600 đồng; tạo một khoản người gửi chịu 12.000 đồng, không trộn vào COD người nhận |
| Cùng bằng chứng của lần giao lại K02 được gửi thêm một lần | Không đổi kết quả hàng | Không tăng khoản 12.000 đồng và không tạo thêm khoản thu; lưu dấu vết trùng để kiểm tra |

**Ba quyết định thiết kế cần giữ:**

1. **Chốt tập ba kiện và hai thành phần cước trước khi giao.** Nhờ đó K01 chỉ mang 24.400 đồng cước dù là kiện đầu tiên hoàn tất; giao khác ngày không đổi mẫu số phân bổ.
2. **Tách bên chịu phí khỏi nơi phát sinh phí.** Phụ phí thuộc lần giao lại K02 nhưng người gửi chịu, nên nó xuất hiện ở nghĩa vụ người gửi và khấu trừ được duyệt, không trên yêu cầu thu của người nhận.
3. **Tách bằng chứng hàng khỏi bằng chứng tiền.** POD đủ điều kiện chốt kết quả giao, còn bảng kê và xác nhận tiền quyết định phần đã thanh toán; hệ thống không đóng chênh lệch tiền chỉ vì đã có POD.

**Nhánh ngoại lệ độc lập về tiền:** Nếu K02 có POD hợp lệ nhưng chỉ khai thu 480.000 đồng, trong khi K01 và K03 thu đúng, tổng khai thu là 1.600.400 đồng và thiếu 1.600 đồng so với COD kỳ vọng. K02 vẫn giao thành công; nghĩa vụ của người nhận vẫn 481.600 đồng. Bảng kê giữ riêng số khai thu, số đã xác nhận và khoản thiếu chờ xử lý, không dùng kết quả quyết toán bình thường 1.488.000 đồng tại mục 5.4 như một số đã xác nhận. Chỉ tính tiền chuyển thực tế sau khi xác định trách nhiệm khoản thiếu và cách xử lý được duyệt; đây không phải khoản phí giao lại 12.000 đồng của người gửi.

## 6. Khi chia kiện hoặc chia đợt thay đổi sau khi đã chốt

### 6.1. Trước khi phát sinh nghĩa vụ hoặc thu tiền

Khi vẫn ở bước dự kiến, có thể lập phiên bản phân bổ mới nếu chính sách cho phép. Bản cũ phải được nhận biết là đã thay thế, không được cùng cộng vào báo cáo số phải thu. Cần thể hiện rõ thay đổi do khối lượng, tập kiện, dịch vụ hay điều khoản giá.

Ví dụ độc lập với diễn biến giao của phần 5: trước khi bàn giao bất kỳ kiện nào, `K03` được hủy hợp lệ. Giả sử chính sách cho phép tính lại trên `K01`, `K02`, vẫn giữ phần cố định của đơn 30.000 đồng và đơn giá 7.200 đồng/kg:

| Kiện | Phân bổ cũ | Phân bổ mới | Chênh lệch |
|---|---:|---:|---:|
| K01 | 24.400 | 15.000 + 14.400 = 29.400 | +5.000 |
| K02 | 31.600 | 15.000 + 21.600 = 36.600 | +5.000 |
| K03 | 46.000 | 0 | -46.000 |
| **Tổng** | **102.000** | **66.000** | **-36.000** |

Tổng cước giảm 36.000 đồng, nhưng phần phân bổ của hai kiện còn lại tăng 5.000 đồng mỗi kiện vì phần cố định được chia lại. Nếu chỉ nhìn mức tăng của một kiện mà không xem tổng và phiên bản, người vận hành có thể hiểu sai là có phụ phí.

Bảng này không cho phép tự ý tăng số phải thu trên một kiện đã được báo hoặc đã thu. Khi điều kiện chấp thuận thay đổi, phải áp dụng quy trình thông báo, phê duyệt và thanh toán của dịch vụ.

### 6.2. Sau khi đã giao, thu hoặc chốt bảng kê

Không sửa lặng lẽ số cước trong chứng cứ lịch sử. Hãy giữ số đã chốt và lập khoản điều chỉnh có:

- Khoản cước và dòng phân bổ gốc được điều chỉnh.
- Lý do, phạm vi kiện hoặc hàng bị ảnh hưởng.
- Số tăng hoặc giảm, bên chịu tiền và cách xử lý khoản đã thu.
- Chứng cứ, người phê duyệt, ngày nghiệp vụ và ngày ghi nhận.
- Kỳ đối soát nhận điều chỉnh, nếu kỳ gốc đã khóa.

Một khoản giảm cước đã được thu tạo nhu cầu hoàn hoặc bù trừ, không chỉ sửa cột “còn phải thu” thành số thấp hơn rồi coi đã xong. Việc đổi người chịu cước cũng phải được thể hiện thành điều chỉnh trách nhiệm, không biến mất khỏi sổ nghĩa vụ.

### 6.3. Tách hoặc gộp kiện không làm mất nghĩa vụ

Nếu `K02` được tách thành `K02A`, `K02B` tại kho, cần quan hệ nguồn gốc để truy được phần hàng và phần cước. Có thể chuyển phần phân bổ của kiện cha sang hai kiện con theo quy tắc được duyệt. Nếu tổng cước không đổi:

```text
Phần chuyển khỏi K02 = Tổng phần chuyển vào K02A và K02B
```

Kiện cha không còn được thu song song với kiện con. Nếu một khoản cước mới phát sinh do dịch vụ mới, ghi thành khoản mới có căn cứ, không che trong việc chuyển phân bổ. Khi gộp kiện, cũng phải giữ truy vết để một mã mới không khiến khoản đã thu dưới mã cũ bị thu lại.

## 7. Giao một phần, hoàn hàng và phân định trách nhiệm

Có hai trường hợp khác nhau:

1. **Giao một phần đơn:** một số kiện hoàn thành, số kiện khác chưa hoàn thành hoặc đi hoàn.
2. **Giao một phần bên trong kiện:** một kiện chứa nhiều dòng hàng nhưng người nhận chỉ nhận một phần. Chỉ xử lý theo cách này khi dịch vụ cho phép và có kiểm đếm, xác nhận nội dung nhận, từ chối và đóng gói lại phần còn lại.

Phân bổ theo kiện là chưa đủ cho trường hợp thứ hai. Cần quy tắc đến dòng hàng hoặc phạm vi số lượng. Không suy phần cước được thu bằng tỷ lệ tiền hàng nếu chính sách chỉ cho phép chia theo khối lượng; không thể suy khối lượng phần nhận từ số tiền thu thực tế.

Khi có hoàn hàng, cần trả lời riêng:

- Phần cước đi của kiện không giao được vẫn thuộc bên nào, được miễn hay được chuyển trách nhiệm?
- Phí hoàn phát sinh ở sự kiện nào và ai chịu?
- Khoản cước người nhận chưa trả có được chuyển sang người gửi không, hay phải giảm nghĩa vụ? Dựa trên điều khoản nào?
- Tiền hàng của phần chưa giao đã được thu nhầm hay chưa? Nếu có, ai hoàn và theo chứng cứ nào?

Ví dụ độc lập: từ đầu đã thống nhất người nhận chỉ trả cước của kiện nhận thành công; phần cước đi của kiện hoàn do người gửi chịu, cộng thêm phí hoàn được duyệt. Khi `K02` hoàn, không chuyển 31.600 đồng cước đi của nó sang `K01` và `K03` chỉ vì hai kiện này đã giao. Ghi lại bên chịu 31.600 đồng theo thỏa thuận và ghi phí hoàn riêng. Việc đổi bên chịu không tự làm tăng tổng cước đi.

Đơn “kết thúc” cũng không luôn đồng nghĩa “giao đủ”. Một đơn có thể kết thúc với hai kiện giao, một kiện hoàn và còn khoản đối soát chờ xử lý. Trạng thái hàng, trạng thái nghĩa vụ cước và trạng thái thanh toán cần được theo dõi riêng để không khóa mất việc xử lý tiền còn tồn.

## 8. Dùng sự kiện và chứng từ để chống thu trùng, ghi sai thứ tự

### 8.1. Nhật ký quét không phải máy đếm phí

Một lần bàn giao có thể có quét của bên giao, quét của bên nhận, quét lại do đọc chậm và bản tin gửi lại khi mất mạng. Các dấu vết này hỗ trợ xác định một sự kiện nghiệp vụ, không nhất thiết là nhiều dịch vụ khác nhau.

Với khoản cước chỉ phát sinh một lần, quy tắc nhận diện phải gắn với lần cung cấp dịch vụ thực sự và phạm vi hàng. Không dùng số dòng scan, số lần mở màn hình hoặc số lần tạo lại bảng kê làm số lượng tính phí. Mã bản tin trùng giúp phát hiện việc gửi lại cùng bản tin; vẫn cần quy tắc nghiệp vụ để phát hiện hai bản tin khác mã nhưng mô tả cùng một lần giao.

### 8.2. Bản tin đến sai thứ tự

Giả sử chứng cứ giao thành công của `K01` đã được xác thực, sau đó mới nhận bản tin “đang đi giao” được tạo trước đó khi thiết bị mất kết nối. Bản tin cũ được lưu để truy vết, nhưng không được hạ trạng thái kiện và mở lại quyền thu 324.400 đồng.

Thời gian tạo tại thiết bị, thời gian tiếp nhận và thời điểm nghiệp vụ có thể khác nhau. BA cần quy tắc xét chuỗi sự kiện và điều kiện chuyển trạng thái, không chọn đơn giản “bản tin đến cuối cùng luôn đúng”. Nếu chứng cứ mâu thuẫn, đưa vào xử lý ngoại lệ thay vì tự tạo thêm lần giao hoặc tự xóa kết quả giao đã xác nhận.

### 8.3. Làm việc khi mất kết nối

Nhân viên có thể ghi nhận tạm thời kết quả giao và tiền thu trên thiết bị. Khi chưa đồng bộ hoặc chưa qua xác nhận cần thiết, giao diện phải phân biệt tiền khai báo với tiền đã xác nhận. Không phát lệnh thu lần nữa chỉ vì hệ thống trung tâm chưa nhận được kết quả, và cũng không quyết toán như đã có tiền được xác nhận nếu thiếu chứng cứ.

Khi đồng bộ lại, cần đối chiếu kiện, lần giao, phiên bản số phải thu và phương thức thanh toán. Nếu thiết bị dùng số COD cũ vì có điều chỉnh sau khi xuất tuyến, ghi khoản lệch để xử lý theo trách nhiệm đã quy định. Không đổi cước được duyệt cho bằng khoản thực thu nhằm làm biến mất chênh lệch.

### 8.4. Đủ chứng cứ nhưng tiền vẫn có thể lệch

Nếu `K02` có POD hợp lệ, COD được duyệt là 481.600 đồng nhưng nhân viên chỉ khai thu 480.000 đồng, chênh lệch thiếu là 1.600 đồng. Giữ nguyên:

- Kết quả giao hàng đã được xác thực.
- Nghĩa vụ tiền theo chính sách và phiên bản hợp lệ.
- Tiền thực thu/khai thu theo đúng mức độ xác nhận.
- Chênh lệch cần giải trình, người đang xử lý và cách thu bổ sung, bù trừ hoặc miễn giảm nếu được duyệt.

POD chứng minh phạm vi giao nhận theo nội dung chứng cứ, không mặc nhiên chứng minh đã thu đúng đủ COD. Bảng kê COD phải có đối chiếu riêng và không được cộng 12.000 đồng phụ phí người gửi vào khoản thiếu của người nhận.

## 9. Dữ liệu BA cần yêu cầu để truy vết được một đồng cước

Không nhất thiết phải thiết kế cơ sở dữ liệu trong bài toán nghiệp vụ, nhưng cần quy định thông tin tối thiểu đủ cho kho, giao nhận và đối soát sử dụng.

| Nhóm thông tin | Dữ liệu tiêu biểu | Mục đích |
|---|---|---|
| Liên kết hàng hóa | Mã đơn, vận đơn, kiện, kiện cha/con, dòng hàng và số lượng | Biết khoản tiền thuộc phần hàng nào sau khi chia/gộp |
| Khoản cước gốc | Mã khoản, loại phí, phạm vi dịch vụ, số tiền, tiền tệ, bên chịu | Phân biệt một nghĩa vụ với các cách chia nghĩa vụ đó |
| Căn cứ tính | Chính sách, hiệu lực, cân/kích thước được chốt, dịch vụ được yêu cầu | Giải thích vì sao tổng cước phát sinh |
| Dòng phân bổ | Mã khoản nguồn, kiện/đợt đích, cơ sở, tỷ trọng, số tiền, phần làm tròn | Tái hiện cách chia và kiểm tra bảo toàn tổng |
| Phiên bản | Số phiên bản, dự kiến/chốt/thay thế, thời điểm hiệu lực, người duyệt | Tránh cộng cả bản cũ và bản mới |
| Lần giao và bằng chứng | Mã lần giao, phạm vi kiện, kết quả, thời điểm, POD, nhật ký quét liên quan | Xác định điều kiện thu và phát sinh phụ phí |
| Thanh toán | Số phải thu được duyệt, tiền khai thu, tiền xác nhận, kênh, người giữ, bảng kê | Tách nghĩa vụ khỏi dòng tiền |
| Điều chỉnh | Tham chiếu khoản gốc, lý do, tăng/giảm, đổi trách nhiệm, phê duyệt | Không mất dấu vết khi phát hiện sai |

Trên màn hình xuất giao, nhân viên cần thấy số phải thu đúng cho phạm vi kiện đang mang đi, không chỉ tổng tiền của cả đơn. Khi quét một kiện đã giao, thông báo cần thể hiện rằng khoản thu đã xử lý hoặc đang chờ xác minh, thay vì cho mở một khoản thu mới.

Trên bảng kê cho người gửi, cần phân biệt cước người nhận đã thanh toán với cước người gửi phải chịu. Nếu chỉ hiện một tổng “khấu trừ cước”, người gửi sẽ khó biết có bị giữ hai lần phần cước đã trả trước hay không.

Quyền sửa số tiền và duyệt điều chỉnh cần khác quyền quét, cân hoặc khai thu. Dữ liệu cân mới có thể đề xuất tính lại, nhưng người cân không vì thế mặc nhiên có quyền thay thỏa thuận thanh toán đã chốt.

## 10. Chuyển thành tiêu chí nghiệm thu có thể quan sát

Tiêu chí nên nêu đủ chính sách, trạng thái trước, hành động và kết quả tiền/hàng. Các hàng sau dùng dữ kiện phần 5, trừ khi ghi rõ khác đi.

| Tình huống kiểm tra | Kết quả cần quan sát |
|---|---|
| Chốt ba kiện 2, 3, 5 kg | Phân bổ cước gốc lần lượt 24.400, 31.600, 46.000; tổng 102.000; giữ căn cứ và phiên bản |
| K01 giao thành công, K02 chưa giao, K03 chưa xuất giao | Đơn giao một phần; số COD kỳ vọng cho phần thành công là 324.400; không chuyển phần cước hai kiện còn lại vào K01 |
| Tạo bản tin giao K01 lặp cùng lần giao | Không tăng cước, không tăng COD phải thu và không ghi thêm một khoản thực thu chỉ từ bản tin lặp |
| Có hai bản tin khác mã nhưng cùng một lần giao có cùng bằng chứng | Được nhận diện/xử lý như khả năng trùng nghiệp vụ; không mặc định thu hai lần |
| Nhận “đang đi giao” cũ sau khi K01 đã giao xác thực | Không hạ trạng thái và không mở quyền thu lại; giữ dấu vết sự kiện đến muộn |
| K02 giao lại đúng điều kiện, người gửi chịu 12.000 | Ghi phụ phí một lần cho người gửi; COD người nhận vẫn là 481.600 |
| K03 lần đầu xuất giao ở đợt sau | Không sinh phí giao lại chỉ do khác ngày với K01 |
| Thiết bị gửi lại kết quả và tiền sau khi nối mạng | Một lần giao, một khoản thanh toán hợp lệ; tiền tạm khai được phân biệt với tiền đã xác nhận |
| K02 khai thu 480.000 khi phải thu 481.600 | Hiện thiếu 1.600 để xử lý; không tự giảm cước hoặc đổi người chịu |
| Một kiện thiếu khối lượng tính cước khi chốt | Không chốt kết quả phân bổ sai; nêu dữ liệu thiếu hoặc áp dụng rõ chính sách dự phòng đã được phép |
| Kho tách một kiện sau khi đã phân bổ | Truy được quan hệ cha/con; tổng phần chuyển không đổi nếu không có khoản mới; không thu đồng thời cả cha và con |
| Điều chỉnh sau khóa bảng kê | Có tham chiếu, phê duyệt và kỳ xử lý điều chỉnh; số lịch sử của bảng kê đã khóa không bị sửa lặng lẽ |
| Chạy lại cùng dữ kiện và cùng phiên bản | Kết quả số tiền và phần làm tròn giống nhau, không sinh thêm nghĩa vụ |

Một tiêu chí dạng “cước chia đúng” là chưa đủ. Chẳng hạn, cần nói rõ tổng vẫn là 102.000 đồng, mỗi kiện bao nhiêu, bên nào chịu 12.000 đồng và tổng nào xuất hiện trên bảng kê. Tiêu chí cũng cần chứng minh không có phát sinh ngoài ý muốn, không chỉ chứng minh một số đúng đã xuất hiện.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mỗi kiện mới hoặc mỗi ngày giao đều cộng thêm toàn bộ cước đơn | Nhầm đơn vị phát sinh với đối tượng phân bổ; khách bị tăng nghĩa vụ dù không có dịch vụ mới | Chốt mã khoản cước gốc một lần theo chính sách; tạo các dòng phân bổ có tổng bằng khoản gốc. Đơn 102.000 đồng chia ba kiện vẫn có tổng cước gốc 102.000 đồng |
| Dồn toàn bộ cước vào kiện đầu tiên giao được | Nhầm tập đã giao với tập nhận phân bổ; người nhận bị thu cả cước kiện chưa giao | Giữ tập phân bổ và chỉ mở quyền thu của kiện đã giao theo thỏa thuận. K01 trong ví dụ chỉ thu 324.400 đồng, không phải tiền hàng K01 cộng toàn bộ 102.000 đồng |
| Cộng phụ phí người gửi chịu vào COD của người nhận | Dùng một cột tiền cho cả bên chịu và kiện gây phí; giao nhận yêu cầu sai số tiền | Lưu bên chịu trên từng khoản. Phụ phí K02 là 12.000 đồng người gửi chịu, COD người nhận vẫn 481.600 đồng |
| Lấy thứ tự scan để giao phần dư làm tròn | Thứ tự sự kiện thay đổi khi đồng bộ; cùng dữ kiện cho kết quả đối soát khác nhau | Chia phần nguyên, xếp phần lẻ giảm dần rồi dùng mã kiện cố định để phá hòa. Chia đều 10.000 đồng cho K01–K03 luôn ra 3.334 / 3.333 / 3.333 đồng |
| Bản tin đến cuối cùng hạ trạng thái kiện hoặc tạo lại phí | Lẫn thứ tự tiếp nhận với thứ tự nghiệp vụ; thu lại sau khi đã có POD | Lưu thời điểm nghiệp vụ, lần giao và dấu vết bản tin; bản tin cũ chỉ bổ sung lịch sử. Sự kiện mâu thuẫn chuyển xử lý ngoại lệ, không tự mở quyền thu lại |
| Sửa cước cho bằng tiền nhân viên khai thu | Nhầm nghĩa vụ với thanh toán; mất chênh lệch và không truy được trách nhiệm | Giữ số phải thu theo phiên bản, số khai thu và số xác nhận riêng. Phải thu 481.600 đồng nhưng khai 480.000 đồng thì ghi thiếu 1.600 đồng, chỉ điều chỉnh khi được duyệt |
| Cộng đồng thời kiện cha và kiện con sau tách | Mã mới không liên kết nguồn gốc hoặc phiên bản cũ vẫn hoạt động; cùng tiền bị thu hai lần | Ghi quan hệ cha/con và chuyển nguyên tổng phân bổ sang con. Khóa quyền thu của cha đối với phần đã chuyển, giữ lịch sử các khoản đã thu |

## Bài thực hành

Bốn bài dưới đây là các tình huống độc lập, không cộng dồn tiền hay diễn biến giữa các bài. Các khoản tiền đều là đồng; chỉ dùng dữ kiện và chính sách được nêu trong từng bài.

### Bài 1 — Phân bổ theo hai thành phần

Đơn DH-C có hai kiện C01, C02 với khối lượng tính cước lần lượt 2 kg và 4 kg. Cước gốc là 12.000 đồng cố định cho đơn cộng 5.000 đồng/kg; phần cố định chia đều, phần theo khối lượng chia theo số kg đã chốt. Tiền hàng C01 là 100.000 đồng, C02 là 200.000 đồng. Người nhận trả tiền hàng và cước của từng kiện khi giao thành công; chưa có khoản trả trước hay phí khác.

Yêu cầu: lập bảng cước gốc từng kiện, kiểm tra tổng, tính COD phải thu khi chỉ C01 giao thành công và nêu số cước chưa đến điều kiện thu từ người nhận. Không chia lại cước khi C02 còn ở kho.

### Bài 2 — Phần dư làm tròn và chạy lại

Đơn DH-R có ba kiện R01, R02, R03 được chia đều một khoản 10.001 đồng. Đơn vị làm tròn là một đồng: lấy phần nguyên từng dòng, phần dư chia lần lượt cho phần lẻ lớn nhất; nếu bằng nhau, ưu tiên mã kiện tăng dần. Một lần xử lý nhận danh sách R03, R01, R02; lần khác nhận R02, R03, R01. Không có khoản phí mới.

Yêu cầu: tính ba dòng phân bổ sau làm tròn, chứng minh tổng bảo toàn, viết một tiêu chí nghiệm thu cho hai thứ tự đầu vào và nêu cách đảo toàn bộ khoản cũ khi có quyết định hủy hợp lệ.

### Bài 3 — POD, mất mạng và lệch tiền

Kiện M01 thuộc đơn DH-M có một lần giao L-M1; COD đã chốt là 250.000 đồng, trong đó tiền hàng 230.000 đồng và cước người nhận chịu 20.000 đồng. Không có dịch vụ giao lại hay khoản điều chỉnh. Thiết bị mất mạng trong lúc giao. Khi nối lại, trung tâm nhận theo thứ tự: bản tin POD giao thành công và khai thu tiền mặt 248.000 đồng; bản tin “đang đi giao” có thời điểm nghiệp vụ trước POD; rồi bản gửi lại cùng POD và cùng lần khai thu. Tiền mới là nhân viên khai, chưa có xác nhận nộp tiền.

Yêu cầu: lập kết quả xử lý từng bản tin, chỉ rõ trạng thái kiện, nghĩa vụ, số tiền khai thu, số đã xác nhận và chênh lệch. Viết hai tiêu chí nghiệm thu, một về chống thu trùng, một về xử lý số tiền thiếu; không tự giảm cước hoặc đánh dấu thất bại giao hàng chỉ vì thiếu tiền.

### Bài 4 — Tách tập tính cước, tập được thu và khoản phát sinh

Một tình huống độc lập có đơn `DH-B`, gồm ba kiện `B01`, `B02`, `B03`. Mỗi kiện giao nguyên vẹn. Dữ kiện đã chốt:

| Kiện | Tiền hàng | Khối lượng tính cước |
|---|---:|---:|
| B01 | 200.000 | 1 kg |
| B02 | 400.000 | 2 kg |
| B03 | 600.000 | 3 kg |

Chính sách áp dụng:

- Cước đi là 18.000 đồng cố định cho đơn, cộng 6.000 đồng/kg tính trên tổng 6 kg.
- Phần cố định chia đều; phần theo khối lượng chia theo khối lượng tính cước.
- Người nhận chỉ chịu cước đi phân bổ của kiện nhận thành công, thu cùng tiền hàng của kiện đó.
- Nếu một kiện kết thúc bằng hoàn về, người gửi chịu phần cước đi đã phân bổ của kiện đó và phí hoàn 15.000 đồng/kiện. Phần cước đi không được chia lại cho kiện đã giao.
- B01 và B03 giao thành công. B02 giao không thành công rồi được hoàn về, có đủ bằng chứng; không có phí giao lại.
- Bản tin hoàn B02 được gửi lại hai lần; không có dịch vụ hoàn mới. Tiền thực thu của B01, B03 đã được xác nhận là đúng số phải thu.
- Khi quyết toán, nhà vận chuyển được phép giữ tất cả cước từ COD trước khi chuyển người gửi; không có trả trước, thuế hoặc khoản khác.

Yêu cầu:

1. Tính cước đi tổng và cước đi phân bổ từng kiện.
2. Tính số COD thu từ người nhận; chỉ rõ phần tiền hàng và phần cước.
3. Tính nghĩa vụ cước của người gửi, tổng cước nhà vận chuyển và tiền chuyển người gửi.
4. Viết tiêu chí ngăn bản tin hoàn trùng làm tăng phí.
5. Nêu các chứng từ hoặc thông tin cần đối chiếu trước khi chốt bảng kê.

### Đáp án gợi ý bài thực hành

<details>
<summary>Xem đáp án bài 1–4</summary>

**Bài 1.** Tổng cước là 12.000 + 5.000 × 6 = 42.000 đồng. C01 nhận 6.000 + 10.000 = 16.000 đồng; C02 nhận 6.000 + 20.000 = 26.000 đồng. Hai dòng cộng đúng 42.000 đồng vì tách riêng phần cố định và phần theo kg. Khi chỉ C01 giao thành công, COD phải thu là 116.000 đồng; 26.000 đồng cước của C02 chưa đến điều kiện thu từ người nhận. Không dồn 26.000 đồng đó sang C01, vì tập phân bổ chưa thay đổi.

**Bài 2.** Mỗi phần thô bằng 10.001 / 3 đồng, phần nguyên là 3.333 đồng; tổng nguyên 9.999 đồng nên dư 2 đồng. Các phần lẻ bằng nhau, vì vậy R01 và R02 mỗi kiện nhận thêm một đồng: R01 = 3.334, R02 = 3.334, R03 = 3.333 đồng. Tổng là 10.001 đồng. Given cùng khoản nguồn và quy tắc hiệu lực, When xử lý hai thứ tự danh sách đã nêu, Then ba dòng tiền theo mã kiện phải giống nhau và không phát sinh nghĩa vụ mới. Khi hủy toàn bộ khoản cũ, đảo đúng -3.334 / -3.334 / -3.333 đồng theo các dòng gốc; không làm tròn lại vì sẽ có nguy cơ đảo khác dòng đã thu.

**Bài 3.** Sau bản POD hợp lệ, M01 giao thành công; nghĩa vụ COD là 250.000 đồng, khai thu 248.000 đồng và thiếu 2.000 đồng so với số phải thu. Chưa có khoản tiền được xác nhận nộp nên không gọi 248.000 đồng là tiền quyết toán đã xác nhận; cần hiển thị “chờ xác nhận”, không suy rằng nhân viên đã không thu gì. Bản “đang đi giao” cũ được lưu lịch sử, không hạ trạng thái. Bản POD/khai thu gửi lại được liên kết cùng L-M1, không cộng thêm 248.000 đồng và không mở yêu cầu thu lại.

- Given L-M1 đã có kết quả và dòng khai thu, When đồng bộ lại cùng nghiệp vụ, Then chỉ có một kết quả giao và một khoản khai thu 248.000 đồng; tổng nghĩa vụ vẫn 250.000 đồng. Chứng cứ lặp không chứng minh có thêm một dịch vụ hay một dòng tiền.
- Given phải thu 250.000 đồng nhưng khai thu 248.000 đồng, When đối chiếu, Then hiện khoản thiếu 2.000 đồng chờ xác minh, giữ cước 20.000 đồng và kết quả giao; không tự đưa chênh lệch về 0. Chỉ giải quyết trách nhiệm sau xác minh hoặc điều chỉnh được duyệt.

**Bài 4.** Cước đi tổng là `18.000 + 6.000 × 6 = 54.000` đồng. Mỗi kiện nhận 6.000 đồng phần cố định:

| Kiện | Cước đi phân bổ | Bên chịu cuối cùng | COD thu người nhận |
|---|---:|---|---:|
| B01 | 6.000 + 6.000 = 12.000 | Người nhận | 212.000 |
| B02 | 6.000 + 12.000 = 18.000 | Người gửi do kiện hoàn | 0 |
| B03 | 6.000 + 18.000 = 24.000 | Người nhận | 624.000 |
| **Tổng** | **54.000** | | **836.000** |

- COD 836.000 đồng gồm 800.000 đồng tiền hàng đã giao và 36.000 đồng cước người nhận chịu.
- Người gửi chịu 18.000 đồng cước đi của B02 và 15.000 đồng phí hoàn, tổng 33.000 đồng.
- Tổng cước nhà vận chuyển là `54.000 + 15.000 = 69.000` đồng; cũng bằng `36.000 + 33.000` đồng theo bên chịu.
- Tiền chuyển người gửi là `836.000 - 69.000 = 767.000` đồng, khớp với `800.000 - 33.000 = 767.000` đồng.
- Tiền hàng 400.000 đồng của B02 chưa giao không phải COD đã thu, không được đưa vào số chuyển người gửi. Cũng không coi phần tiền này là khoản thiếu của nhân viên giao hàng.

Tiêu chí cho bản tin lặp: khi kết quả hoàn hợp lệ của B02 đã tạo một khoản phí hoàn 15.000 đồng, nhận lại bản tin của cùng dịch vụ hoàn chỉ bổ sung/đối chiếu dấu vết; không sinh thêm nghĩa vụ, không đổi tổng cước 69.000 đồng và không đổi số chuyển 767.000 đồng. Nếu có thông tin mâu thuẫn, mở ngoại lệ cần xử lý chứ không tự coi là một lần hoàn mới.

Trước khi chốt, đối chiếu danh sách hàng trong từng kiện, bản phân bổ hiệu lực, POD của B01/B03, bằng chứng hoàn và bàn giao B02, khoản phí hoàn được phép phát sinh, bảng kê thu tiền được xác nhận và thỏa thuận khấu trừ. Một trạng thái “đã hoàn” đơn lẻ chưa đủ giải thích cả trách nhiệm hàng lẫn trách nhiệm tiền.

</details>

## Câu hỏi tự kiểm tra

1. Một đơn có thêm mã vận đơn do kho tách để quản lý có mặc nhiên phát sinh thêm cước cố định không? Vì sao?
2. Tập nhận phân bổ, tập đã giao và tập được phép thu khác nhau thế nào?
3. Vì sao việc POD hợp lệ không đủ để kết luận bảng kê COD đã khớp?
4. Nếu một kiện thiếu khối lượng tính cước lúc chốt thì được chia toàn bộ cước cho các kiện còn lại không?
5. Vì sao cần lưu thời điểm nghiệp vụ khác với thời điểm trung tâm nhận bản tin?
6. Khi đã khóa bảng kê, giảm cước của một kiện đã thu tiền phải để lại những dấu vết gì?

<details>
<summary>Xem đáp án câu hỏi tự kiểm tra 1–6</summary>

1. **Không mặc nhiên.** Phải xem cước cố định phát sinh theo đơn, vận đơn hay dịch vụ độc lập nào trong thỏa thuận. Tách mã phục vụ nội bộ không tự tạo một nghĩa vụ mà khách chưa chấp thuận.
2. **Tập nhận phân bổ** là phạm vi chia khoản cước theo chính sách và phiên bản; **tập đã giao** là hàng có kết quả hoàn tất; **tập được phép thu** còn phụ thuộc điều kiện thu và khoản đã thanh toán. Một kiện đã phân bổ nhưng còn ở kho chưa làm phát sinh quyền thu như kiện đã giao trong chính sách của ví dụ.
3. **POD chứng minh kết quả và phạm vi giao theo nội dung chứng cứ, không thay xác nhận tiền.** Vẫn cần đối chiếu số phải thu, phương thức, tiền khai thu, tiền xác nhận và bảng kê; kiện có thể giao đúng nhưng thu thiếu.
4. **Không, trừ khi có chính sách dự phòng được phê duyệt áp dụng rõ ràng.** Thiếu cơ sở làm sai tỷ trọng; giữ chờ dữ liệu hoặc kết quả tạm tính có nhãn, không âm thầm chuyển nghĩa vụ sang các kiện đủ dữ liệu.
5. **Để không đánh đồng đến muộn với xảy ra sau.** Khi thiết bị mất mạng, sự kiện “đang đi giao” có thể đến sau POD; phải xét phạm vi lần giao, chứng cứ và điều kiện chuyển trạng thái để không hạ trạng thái hoặc thu lại.
6. **Giữ bản gốc và lập điều chỉnh tham chiếu dòng tiền/cước gốc**, có lý do, số giảm, bên chịu, chứng cứ, người duyệt và kỳ đối soát xử lý. Vì tiền đã thu, còn phải ghi cách hoàn hoặc bù trừ; chỉ sửa số hiển thị không giải quyết được dòng tiền.

</details>

## Checklist nghiệm thu

- [ ] Xác định riêng mã đơn, kiện, vận đơn và phạm vi từng lần giao; không suy số lần tính cước từ số mã hoặc số ngày.
- [ ] Mỗi khoản cước chỉ rõ đơn vị phát sinh, chính sách hiệu lực, điều kiện, bên chịu và chứng cứ được phép dùng.
- [ ] Bản phân bổ chốt lưu đủ tập kiện, cơ sở cân, quy tắc từng thành phần và phiên bản; không cộng bản đã thay thế.
- [ ] Tổng các dòng phân bổ bằng tổng khoản cước hiệu lực; trường hợp chờ phân bổ có số tiền và lý do riêng.
- [ ] Chạy lại với thứ tự kiện khác vẫn ra cùng phần dư theo mã; đảo khoản đã thu khớp đúng dòng gốc.
- [ ] Giao một phần chỉ mở quyền thu đúng phạm vi và thỏa thuận; không dồn cước kiện chưa giao sang kiện giao trước.
- [ ] Phụ phí người gửi chịu không xuất hiện trong COD yêu cầu người nhận; phí hoàn và cước đi có dòng riêng.
- [ ] Tách/gộp kiện giữ quan hệ nguồn gốc và bảo toàn tiền chuyển; không mở quyền thu đồng thời cha và con cho cùng nghĩa vụ.
- [ ] Quét trùng, bản tin khác mã cùng nghiệp vụ và đồng bộ lại không tạo thêm phí hay khoản thanh toán.
- [ ] Bản tin cũ sau POD không hạ trạng thái; kết quả mâu thuẫn được đưa vào ngoại lệ có người xử lý.
- [ ] Bảng kê phân biệt số phải thu, khai thu, tiền xác nhận và chênh lệch; POD không tự đóng lệch COD.
- [ ] Điều chỉnh sau khóa kỳ có tham chiếu và phê duyệt; quyền duyệt khác quyền quét/khai thu, chỉ người có thẩm quyền xem chứng từ cần thiết.

## Tổng kết

Phân bổ cước là bài toán bảo toàn tổng tiền và truy nguyên trách nhiệm trong khi đơn vị vật lý, thời gian giao và người giữ tiền có thể thay đổi. Trước khi chấp nhận một quy tắc, hãy kiểm tra:

- Đang tính thêm một khoản phí hay chỉ đang chia khoản phí đã có?
- Đơn vị phát sinh là đơn, kiện, vận đơn, đợt dịch vụ hay lần giao đủ điều kiện?
- Tập được phân bổ có khác tập đã giao và tập đang được phép thu không?
- Quy tắc có giữ nguyên số lịch sử và giải thích được điều chỉnh sau chia/gộp, giao một phần hoặc hoàn không?
- Một bản tin quét trùng, cập nhật đến muộn hoặc đồng bộ lại có làm tăng nghĩa vụ không?
- Có thể lần từ một dòng khấu trừ trên bảng kê về khoản cước, kiện, chứng cứ và bên chịu tiền hay không?

Một phương án tốt không chỉ cộng đúng cước ở cuối đơn. Nó còn cho kho biết phần hàng nào đang được xử lý, cho nhân viên giao nhận biết chính xác được thu bao nhiêu trong lần giao này và cho đối soát giải thích được vì sao người gửi nhận số tiền cuối cùng đó.


## Tài liệu tham khảo

Các nguồn sau hỗ trợ chuẩn hóa dữ liệu và xác định trách nhiệm; không nguồn nào quy định công thức 30.000 đồng + 7.200 đồng/kg hay cách chia trong ví dụ. Biểu phí, quyền khấu trừ COD và điều kiện giao lại phải được xác nhận bằng thỏa thuận dịch vụ thực tế. Khi tra cứu, dùng chứng từ được phân quyền, không đưa thông tin người gửi/người nhận vào tài liệu học tập.

1. [GS1 — EPCIS và Core Business Vocabulary (CBV)](https://www.gs1.org/): tra cứu chuẩn sự kiện truy xuất và từ vựng nghiệp vụ để mô tả đối tượng hàng, thời điểm, địa điểm, bước xử lý và liên kết sự kiện; hữu ích khi rà soát log quét, không thay biểu phí.
2. [UNECE — UN/CEFACT](https://unece.org/trade/uncefact): tra cứu Multi-Modal Transport Reference Data Model và Buy-Ship-Pay Reference Data Model để thống nhất liên kết lô hàng, đơn vị vận tải, bên tham gia và chứng từ; hỗ trợ truy nguyên dòng phân bổ đến phạm vi hàng.
3. [ICC — Incoterms® 2020](https://iccwbo.org/): tra cứu phân định nghĩa vụ và chi phí giữa người bán và người mua trong hợp đồng mua bán có dẫn chiếu điều kiện tương ứng; không dùng thay hợp đồng vận chuyển, chính sách chia cước từng kiện hoặc thỏa thuận thu hộ COD.
