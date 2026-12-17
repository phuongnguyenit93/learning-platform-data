# Tính khoản bồi thường, hoàn phí hoặc từ chối theo chính sách áp dụng

> **Trọng tâm bài học:** Chuyển kết luận tra soát theo từng kiện và phần hàng thành ba kết quả tách biệt: bồi thường hàng hóa, hoàn phí và điều chỉnh COD. **Nguyên tắc cốt lõi:** Chỉ tính từ chứng cứ đã xác minh và phiên bản chính sách áp dụng; phải kiểm soát trần lũy kế, khoản đã trả và khoản đang giữ chỗ để không trả trùng.

## Mục tiêu học tập

- Phân biệt đối tượng tính tiền ở cấp đơn hàng, kiện hàng, vận đơn và lần giao; chỉ ra khóa liên kết của từng dòng quyền lợi.
- Tính tổn thất ròng, giới hạn khai giá, trần lũy kế và khoản phải trả thêm theo chính sách giả định.
- Đối chiếu nhật ký quét mã, POD và bảng kê COD để tách giao trễ thật, đồng bộ muộn, thiếu thu và thiếu chuyển trả.
- Lập quyết định chấp nhận, chấp nhận một phần, chờ chứng cứ hoặc từ chối cho từng nội dung với lý do kiểm chứng được.
- Thiết kế tiêu chí nghiệm thu ngăn chi trùng, đảo trạng thái do sự kiện đến muộn và gộp sai COD vào bồi thường hàng hóa.

Trong tra soát logistics, xác nhận một kiện bị mất chưa đồng nghĩa với việc có thể lấy ngay số tiền người gửi yêu cầu để chi trả. Người xử lý còn phải xác định đúng đối tượng tổn thất, chính sách có hiệu lực, phần trách nhiệm của đơn vị vận chuyển, giới hạn chi trả, khoản đã thanh toán và người có quyền nhận tiền. Ngược lại, thiếu một ảnh chụp không luôn đồng nghĩa với việc được từ chối toàn bộ hồ sơ.

Bài học này tập trung vào cách phân tích nghiệp vụ để biến kết quả tra soát thành một phép tính có thể giải thích và nghiệm thu. Các chính sách, mã hàng và con số dưới đây là **giả định phục vụ học tập**, chỉ áp dụng cho hàng tiêu dùng thông thường, không nguy hiểm. Chúng không thay thế hợp đồng hoặc quy định pháp luật thực tế.

## 1. Tách đúng đối tượng trước khi tính tiền

Một đơn bán hàng có thể được chia thành nhiều kiện, một vận đơn có thể theo dõi nhiều kiện, và một kiện có thể phát sinh nhiều lần giao. Chính sách của từng dịch vụ phải xác định rõ quan hệ này; không mặc định một mã vận đơn luôn bằng một kiện hàng.

| Đối tượng | Ý nghĩa trong hồ sơ | Sai lầm cần tránh |
|---|---|---|
| Đơn hàng | Thỏa thuận mua bán giữa người bán và người mua, chứa các dòng hàng | Lấy toàn bộ giá trị đơn làm giá trị mất dù chỉ một phần chưa giao |
| Kiện hàng | Đơn vị vật lý được đóng gói, quét và bàn giao | Nhân đôi tổn thất vì kiện có nhiều lần quét |
| Vận đơn | Hồ sơ dịch vụ vận chuyển gắn với điều kiện dịch vụ và cước | Hoàn toàn bộ cước vận đơn khi chỉ một kiện đủ điều kiện hoàn |
| Lần giao | Một lần nhân viên thực hiện giao kiện cho người nhận | Tính mỗi lần giao thất bại thành một khoản bồi thường riêng |
| Dòng hàng/số lượng | Đơn vị xác định giá trị thực tế bị mất hoặc hỏng | Bồi thường cả hộp khi chỉ hai trong bốn sản phẩm bị ảnh hưởng |
| Dòng COD | Nghĩa vụ thu hộ và chuyển trả tiền đã thu | Gộp thiếu tiền thu hộ vào tổn thất hàng hóa mà không đối soát |
| Yêu cầu khiếu nại | Tập hợp các nội dung người yêu cầu đề nghị giải quyết | Coi một nội dung bị từ chối là lý do từ chối mọi nội dung khác |

Mỗi dòng tính tiền cần truy ngược được đến kiện và phần hàng liên quan. Với hoàn phí, dòng tính còn phải chỉ rõ dòng cước gốc. Với COD, phải truy được đến bằng chứng thu và kỳ đối soát. Đây là điều kiện để không trả trùng khi có nhiều hồ sơ cùng đề cập một sự cố.

Một kết quả giải quyết nên có ba tổng riêng:

- **Bồi thường hàng hóa:** bù phần tổn thất hàng đủ điều kiện.
- **Hoàn phí dịch vụ:** trả lại phần phí theo quy tắc dịch vụ.
- **Điều chỉnh COD:** chuyển trả hoặc sửa sổ tiền thu hộ, không phải khoản bồi thường hàng hóa.

Chỉ cộng thành tổng lệnh thanh toán sau khi xác nhận các khoản cùng người thụ hưởng, cùng loại tiền và đã được phê duyệt. Vẫn phải giữ riêng từng loại khoản trên chứng từ.

## 2. Chốt căn cứ chính sách và thời điểm áp dụng

Trước khi tính, người phân tích cần làm rõ những câu hỏi có tác động trực tiếp đến số tiền:

1. Dịch vụ nào thực sự được chấp nhận lúc nhận hàng? Có khai giá và mua mức bảo vệ nào không?
2. Phiên bản chính sách nào gắn với thời điểm chấp nhận dịch vụ? Có phụ lục hợp lệ ưu tiên hơn chính sách chuẩn không?
3. Thời hạn gửi yêu cầu và thời hạn bổ sung chứng từ tính từ sự kiện nào?
4. Mức trần tính theo đơn, kiện, vận đơn hay sự cố? Có phần trần đã dùng cho lần chi trả trước không?
5. Cước hoàn lấy theo cước niêm yết hay cước thực thu sau giảm giá? Phí thu hộ và phí dịch vụ bổ sung có thuộc diện hoàn không?
6. Bồi thường và hoàn phí được cộng, chọn mức cao hơn hay loại trừ nhau?
7. Ai có quyền yêu cầu, ai được nhận tiền và cần phê duyệt ở cấp nào?

Không dùng ngày người xử lý mở màn hình làm ngày chọn chính sách. Việc thay đổi chính sách sau khi nhận hàng không tự làm thay đổi cam kết cũ. Mọi ngoại lệ thương mại phải được ghi riêng với người duyệt và lý do, không sửa ngược phép tính chuẩn để trông như chính sách đã quy định như vậy.

### Bộ chính sách giả định dùng xuyên suốt bài

Đơn vị vận chuyển hư cấu **An Lộ** áp dụng chính sách `AL-HH-03` cho dịch vụ nội địa hàng thông thường trong các ví dụ dưới đây:

| Nội dung | Quy tắc giả định |
|---|---|
| Chọn phiên bản | Lưu phiên bản được chấp nhận khi đơn vị vận chuyển nhận hàng; các ví dụ đều dùng `AL-HH-03` |
| Chủ thể yêu cầu | Người gửi đứng tên dịch vụ hoặc người được người gửi ủy quyền hợp lệ; xác minh người nhận tiền trước khi chi |
| Hạn gửi yêu cầu | Trong 7 ngày lịch kể từ POD của phần hàng bị khiếu nại; với phần không giao được, kể từ thông báo xác nhận mất. Ngày xảy ra sự kiện là ngày 0 |
| Căn cứ trách nhiệm | Có kết luận từ tra soát rằng tổn thất thuộc trách nhiệm vận chuyển; nếu chưa xác định được thì chờ xác minh, chưa chi cũng chưa kết luận từ chối |
| Giá trị hàng | Giá trị mua hàng được chứng minh bằng chứng từ hợp lệ, không gồm lợi nhuận kỳ vọng; trừ phần thu hồi hoặc đã được bù đắp cho chính tổn thất đó |
| Có khai giá hợp lệ | Bồi thường không vượt giá trị bảo vệ đã chấp nhận cho phần hàng bị ảnh hưởng; tổng bồi thường hàng hóa tối đa 5.000.000 đồng/vận đơn, tính cả các lần giải quyết trước |
| Không khai giá hợp lệ | Không áp dụng trần khai giá từng phần; tổng bồi thường hàng hóa tối đa 1.000.000 đồng/vận đơn, nhưng vẫn không vượt tổn thất hợp lệ |
| Cước cơ sở | Cước vận chuyển thực thu đã phân bổ cho từng kiện tại lúc nhận hàng, sau giảm giá; không gồm phí COD, phí khai giá hay phụ phí khác |
| Mất kiện do vận chuyển | Hoàn 100% cước cơ sở của đúng kiện mất |
| Giao trễ có trách nhiệm | Hoàn 50% cước cơ sở của đúng kiện giao trễ so với hạn cam kết đã tính các ngoại lệ được chấp nhận |
| Hỏng nhưng đã giao | Không tự phát sinh hoàn cước do hỏng; có thể bồi thường hàng. Nếu đồng thời đủ điều kiện giao trễ thì xét hoàn trễ riêng |
| Trùng lý do hoàn cước | Một kiện chỉ được nhận mức hoàn cước cao nhất trong các lý do hợp lệ, không cộng nhiều mức trên cùng dòng cước |
| COD | Tiền đã thu có chứng cứ và đã đến hạn đối soát là khoản phải chuyển trả; xử lý riêng, không tiêu hao trần bồi thường hàng hóa |
| Khoản không hỗ trợ | Không bồi thường doanh thu kỳ vọng, uy tín hoặc lợi nhuận bị bỏ lỡ theo chính sách này |

Trong các ví dụ, tiền đều là VND và là số tiền cuối cùng dùng cho phép tính theo chính sách giả định. Không cộng thêm một lần thuế hoặc một lớp phụ phí vào số đã chốt. Nếu hệ thống thực tế tách thuế, BA cần yêu cầu kế toán xác định cách điều chỉnh chứng từ thay vì tự suy ra.

Thời hạn, mức trần và loại trừ trên chỉ là dữ kiện của bài học. Khi áp dụng ngoài thực tế, cần thay bằng điều kiện dịch vụ và căn cứ hợp lệ của tổ chức, không sao chép thành quy tắc chung cho ngành.

## 3. Từ chứng cứ vận hành đến kết luận đủ điều kiện

Hệ thống nên yêu cầu một kết luận có căn cứ cho từng nội dung khiếu nại, không chỉ một nhãn chung như “đã giải quyết”.

| Câu hỏi nghiệp vụ | Chứng cứ thường cần đối chiếu | Ảnh hưởng đến tính tiền |
|---|---|---|
| Đơn vị vận chuyển đã nhận đúng kiện nào? | Quét nhận, bảng kê nhận hàng, cân nặng, bàn giao có xác nhận | Xác định phạm vi trách nhiệm, tránh bồi thường kiện chưa được nhận |
| Mất ở chặng nào và đã kết luận mất chưa? | Nhật ký quét, bảng kê xuất/nhập, biên bản thiếu kiện, kết quả tìm kiếm | Không dùng việc thiếu một lần quét làm bằng chứng duy nhất kết luận mất |
| Đã giao đủ phần hàng đang bị khiếu nại chưa? | POD theo kiện, số lượng thực giao, xác nhận phần từ chối hoặc thiếu | Tách phần đã hoàn thành khỏi phần còn tổn thất |
| Hỏng bao nhiêu, còn giá trị gì? | Biên bản hiện trạng, ảnh có nguồn gốc, kiểm đếm, kết luận sửa chữa/thu hồi | Xác định số lượng và tổn thất ròng, không lấy toàn bộ giá trị đơn |
| Có thực sự trễ không? | Hạn cam kết, thời điểm giao thực tế, sự kiện ngoại lệ được duyệt | Thời điểm đồng bộ muộn không tự chứng minh giao trễ |
| Đã thu và đã trả bao nhiêu COD? | Biên nhận thu tiền, POD có thông tin COD, sổ thu, bảng kê nộp, giao dịch chuyển trả | Xác định tiền đã thu chưa trả, không nhầm với tiền chưa thu vì chưa giao |
| Đã có người khác được bù cho cùng phần mất chưa? | Hồ sơ liên quan, quyết định cũ, chứng từ nhận bù đắp/thu hồi | Trừ phần trùng cùng tổn thất; không tự trừ khoản không liên quan |

POD là bằng chứng giao hàng, không phải luôn là một chữ ký chung cho mọi kiện. Nếu một ảnh chỉ thể hiện người nhận với một kiện, không được mặc nhiên dùng để chứng minh cả ba kiện đã giao. Ngược lại, trạng thái tổng của vận đơn chưa cập nhật không phủ nhận một POD hợp lệ theo kiện.

### Bốn tình huống dữ liệu phải xử lý trước khi tính

**Quét trùng.** Hai bản ghi cùng `event_id` hoặc cùng khóa sự kiện đã xác nhận chỉ là một lần quét. Việc đếm hai bản ghi không tạo hai lần nhận hàng, hai lần giao hay hai khoản COD. Nếu là hai sự kiện khác nhau thật, không xóa chúng chỉ vì có cùng loại trạng thái.

**Cập nhật sai thứ tự.** Sự kiện “về kho” tải lên sau POD không tự kéo kiện từ “đã giao” về “đang ở kho”. Cần đối chiếu thời điểm phát sinh, nguồn ghi nhận, trình tự bàn giao và tính hợp lệ. Trường hợp mâu thuẫn chưa giải thích được phải treo phần quyết định bị ảnh hưởng, không chọn bản ghi có lợi cho một bên.

**Mất kết nối.** Cần lưu cả thời điểm giao thực tế được xác thực và thời điểm hệ thống nhận dữ liệu. Chỉ dùng thời điểm thực tế đã được chấp nhận để so SLA; không cho phép nhân viên tự nhập lùi giờ mà không có căn cứ xác minh.

**Lệch COD.** Trạng thái “đã giao” không đủ để kết luận đã thu đúng toàn bộ số tiền. Phải xác định số phải thu theo phần thực giao, số thực thu có chứng cứ, số đã nộp và số đã chuyển cho người gửi. Mỗi chênh lệch có một chủ thể chịu trách nhiệm và một đường xử lý riêng.

## 4. Mô hình phép tính bồi thường hàng hóa

### 4.1. Xác định tổn thất ròng đúng phần hàng

Với mỗi phần hàng bị ảnh hưởng, ghi nhận:

- `G`: giá trị hàng bị mất/hỏng đã được chứng minh và được chấp nhận. Nếu chỉ hỏng một phần có thể sửa, `G` là chi phí khôi phục hợp lý đã được chấp nhận, không vượt giá trị phần hàng đó trước hỏng.
- `S`: giá trị thu hồi được thực tế của phần hàng đó mà bên yêu cầu giữ hoặc đã nhận.
- `O`: khoản bù đắp đã thực nhận từ nguồn khác cho cùng tổn thất, chưa nằm trong `S`.
- `D`: giá trị bảo vệ đã chấp nhận phân bổ cho đúng phần hàng này, nếu có khai giá hợp lệ.

```text
Tổn thất ròng N = max(0, G - S - O)

Có khai giá hợp lệ:   Mức đủ điều kiện E = min(N, D)
Không khai giá hợp lệ: Mức đủ điều kiện E = N
```

Không trừ hai lần một khoản thu hồi vừa nằm trong `S` vừa nằm trong `O`. Không trừ doanh thu của phần hàng khác, không coi tiền người gửi hoàn cho người mua là khoản người gửi đã được bù đắp. Khoản bù đắp mới đang đề nghị nhưng chưa được nhận không được giả định là đã thu hồi.

Nếu kiện có nhiều mặt hàng giá trị khác nhau, không phân bổ khai giá bằng cách chia đều số lượng một cách tùy tiện. Ưu tiên mức phân bổ được chấp nhận khi nhận hàng. Khi dữ liệu này thiếu, áp dụng cách phân bổ có trong chính sách; nếu chính sách chưa quy định thì yêu cầu quyết định có thẩm quyền, không tự phát minh một quy tắc sau sự cố.

### 4.2. Áp trần và trừ khoản đã trả

```text
T = 5.000.000 nếu vận đơn có khai giá hợp lệ
    1.000.000 nếu vận đơn không có khai giá hợp lệ

E_total = tổng E của các phần hàng thuộc cùng vận đơn,
          gồm các phần đã quyết định ở lần trước
Quyền lợi hàng hóa lũy kế A = min(E_total, T)
Bồi thường còn phải trả B = max(0, A - P)
```

`P` là bồi thường hàng hóa đã thực trả cho cùng vận đơn và cùng phạm vi quyền lợi đã đưa vào `E_total`. Khoản hoàn cước hay tiền COD đã chuyển không thuộc `P`. Khoản đã duyệt nhưng chưa trả phải được giữ chỗ riêng để một hồ sơ khác không tạo thêm lệnh chi vượt quyền lợi còn lại.

Đây là phép tính lũy kế, không phải mỗi lần mở lại hồ sơ được hưởng lại một trần mới. Nếu có nhiều người thụ hưởng hoặc các dòng đủ điều kiện vượt trần chung, phải áp dụng thứ tự/phương pháp phân bổ đã được chấp nhận trong chính sách trước khi tạo dòng chi. Không tự ưu tiên người gửi yêu cầu trước chỉ vì hệ thống duyệt nhanh hơn.

Nếu phát hiện `P > A` sau khi sửa dữ kiện, không sinh khoản chi âm để tự lấy tiền từ người nhận. Tạo hồ sơ điều chỉnh/thu hồi riêng, có phê duyệt và căn cứ. Giữ nguyên lịch sử phép tính cũ.

### 4.3. Cách tính hoàn phí

Với từng kiện, lấy cước cơ sở thực thu `F` đã lưu từ khi nhận hàng:

```text
Hoàn do mất = F nếu kết luận mất thuộc trách nhiệm vận chuyển, ngược lại bằng 0
Hoàn do trễ = 50% × F nếu đủ điều kiện giao trễ, ngược lại bằng 0
Quyền lợi hoàn cước của kiện = max(Hoàn do mất, Hoàn do trễ)
Hoàn cước còn phải trả = max(0, tổng quyền lợi hoàn cước - số đã hoàn cùng phạm vi)
```

Giữ các lý do đủ điều kiện để giải thích nhưng chỉ phát sinh một quyền lợi cao nhất trên cùng dòng cước. Cước không nằm trong trần 5.000.000 hoặc 1.000.000 đồng của hàng hóa ở chính sách giả định này.

Lưu số tiền theo đơn vị đồng. Nếu tỷ lệ tạo ra phần lẻ, làm tròn xuống đến đồng một lần ở dòng quyền lợi cuối cùng của kiện rồi mới cộng tổng; chính sách và hệ thống phải dùng cùng một cách làm tròn. Các ví dụ trong bài không có số lẻ.

## 5. Sản phẩm mẫu: giao một phần, mất một kiện và lệch COD

### 5.1. Dữ kiện đã được xác minh

Người gửi Minh An có đơn bán hàng `DH-240`, được đóng thành ba kiện dưới vận đơn `VD-240`. Tất cả là hàng tiêu dùng thông thường. Giá trị bảo vệ hợp lệ bằng giá trị chứng từ từng kiện; các số tiền chưa từng được bồi thường hoặc hoàn cước trước đó.

| Kiện | Hàng trong kiện | Giá trị chứng minh/khai giá | Cước cơ sở thực thu | COD phải thu nếu giao kiện |
|---|---|---:|---:|---:|
| `K1` | Một thiết bị gia dụng nhỏ | 1.200.000 | 60.000 | 1.200.000 |
| `K2` | Một bộ đồ dùng gia đình | 800.000 | 40.000 | 800.000 |
| `K3` | Một bộ chăn mỏng | 500.000 | 30.000 | 500.000 |
| Tổng | Ba kiện | 2.500.000 | 130.000 | 2.500.000 |

D0, D1… là các ngày liên tiếp trong ví dụ. Hạn giao cả ba kiện là **D2 lúc 18:00**; không có ngoại lệ SLA được duyệt.

| Sự kiện | Kết quả được chấp nhận sau tra soát |
|---|---|
| Nhận hàng D0 | Bảng kê và quét nhận xác nhận đủ `K1`, `K2`, `K3`; cùng phiên bản `AL-HH-03` |
| Giao `K1` | POD hợp lệ ghi giao D2 lúc 15:00, thu đủ 1.200.000 đồng |
| Đồng bộ `K1` | Thiết bị mất kết nối, tải POD lên D3 lúc 09:00; một bản sao cùng `event_id` được nhận lúc 09:01 |
| Tình trạng `K2` | Nhận tại điểm trung chuyển nhưng không bàn giao ra được; D4 có kết luận mất thuộc trách nhiệm vận chuyển, không có giá trị thu hồi |
| Giao `K3` | POD hợp lệ D3 lúc 10:00, thu đủ 500.000 đồng; hàng nguyên vẹn |
| Bản ghi đến muộn | Sự kiện nhập kho của `K3` phát sinh D2 được tải lên sau POD; đã đối chiếu bảng kê và không làm đảo trạng thái giao |
| Đối soát COD | Đến hạn D4, đã chuyển người gửi 1.500.000 đồng. Chứng cứ thu và bảng kê xác nhận tổng COD thực thu 1.700.000 đồng, không có khoản khấu trừ hợp lệ |
| Khiếu nại D5 | Người gửi hợp lệ đề nghị bồi thường mất `K2`, hoàn toàn bộ 130.000 đồng cước và xử lý chênh lệch COD |

Hồ sơ D5 nằm trong hạn 7 ngày của từng nội dung liên quan: mất `K2` tính từ thông báo D4; giao trễ `K3` tính từ POD D3. Sự kiện đồng bộ của `K1` không biến D3 thành ngày giao thực tế.

### 5.2. Tính từng loại khoản

**Bồi thường hàng hóa.** Chỉ `K2` mất. Giá trị được chứng minh và bảo vệ đều là 800.000 đồng, không có thu hồi hoặc bù đắp khác:

```text
N_K2 = max(0, 800.000 - 0 - 0) = 800.000
E_K2 = min(800.000, 800.000)   = 800.000
A    = min(800.000, 5.000.000) = 800.000
B    = max(0, 800.000 - 0)     = 800.000 đồng
```

Không bồi thường thêm 1.700.000 đồng của `K1` và `K3` vì hai kiện này đã giao, không có tổn thất hàng hóa được xác nhận.

**Hoàn cước.**

| Kiện | Kết luận | Phép tính | Hoàn cước |
|---|---|---:|---:|
| `K1` | Giao đúng hạn theo POD đã xác thực | 0% × 60.000 | 0 |
| `K2` | Mất thuộc trách nhiệm vận chuyển | 100% × 40.000 | 40.000 |
| `K3` | Giao trễ, không có ngoại lệ hợp lệ | 50% × 30.000 | 15.000 |
| Tổng | Chưa có hoàn trước | 40.000 + 15.000 | **55.000** |

Yêu cầu hoàn 130.000 đồng không được chấp nhận toàn bộ. Phần chấp nhận là 55.000 đồng; phần không đủ điều kiện là 75.000 đồng, gồm 60.000 đồng của `K1` và 15.000 đồng còn lại của `K3`.

**COD.** Số phải thu đối với phần đã giao là 1.700.000 đồng; chứng cứ cũng xác nhận thực thu đúng số này. Phần 800.000 đồng dự kiến thu khi giao `K2` chưa phát sinh vì `K2` chưa giao, không phải tiền đơn vị vận chuyển đang giữ.

```text
COD đến hạn còn phải chuyển = 1.700.000 - 1.500.000 = 200.000 đồng
```

Đây là thiếu chuyển trả COD, không phải thiếu thu từ người nhận. Cần xử lý khoản phải trả 200.000 đồng và xác định trách nhiệm tại khâu đối soát/nộp tiền. Không yêu cầu người nhận đóng lại số đã có chứng cứ thu, không đưa 200.000 đồng này vào bồi thường mất hàng và không bồi thường thêm 800.000 đồng COD dự kiến của `K2` sau khi đã tính giá trị hàng mất.

### 5.3. Kết quả quyết định

| Loại khoản | Số tiền mới phải trả | Căn cứ |
|---|---:|---|
| Bồi thường hàng hóa | 800.000 | Giá trị `K2` đủ điều kiện, trong trần |
| Hoàn cước | 55.000 | Mất `K2` và giao trễ `K3` |
| COD còn phải chuyển | 200.000 | Thực thu có chứng cứ, đến hạn nhưng chưa chuyển đủ |
| Tổng lệnh thanh toán mới nếu cùng người nhận | **1.055.000** | Ba loại khoản riêng, không gồm 1.500.000 COD đã chuyển trước |

Kết quả toàn hồ sơ là **chấp nhận một phần**, không phải “từ chối” vì yêu cầu hoàn toàn bộ cước không được duyệt. Đồng thời, quyết định bồi thường không làm trạng thái giao hàng của `K2` thành “đã giao”. Trạng thái vật lý, trạng thái giải quyết khiếu nại và trạng thái thanh toán là ba chiều khác nhau.

### 5.4. Phiếu quyết định và điểm phân tích thiết kế

Đầu ra của hồ sơ giả định `KN-240` có thể dùng làm hợp đồng nghiệm thu nghiệp vụ như sau. Người thụ hưởng là Minh An đã được xác minh; dữ liệu dưới đây chỉ dùng mã tham chiếu, không chép số tài khoản hay ảnh POD vào phiếu học tập.

| Thuộc tính đầu ra | Giá trị hoàn chỉnh cho `KN-240` |
|---|---|
| Phạm vi và chính sách | `DH-240 / VD-240 / K1,K2,K3`; `AL-HH-03` được chấp nhận D0 |
| Kết luận từng kiện | `K1`: đã giao đúng hạn; `K2`: xác nhận mất; `K3`: đã giao trễ |
| Quyết định yêu cầu | `PARTIALLY_ACCEPTED`; bồi thường hàng 800.000 đồng, hoàn cước 55.000 đồng; không chấp nhận phần cước còn lại 75.000 đồng |
| Nghĩa vụ COD liên kết | COD thực thu 1.700.000 đồng, đã chuyển 1.500.000 đồng, còn phải chuyển 200.000 đồng đến hạn; giữ riêng khỏi quyền lợi hàng hóa |
| Chứng cứ quyết định | Bảng kê nhận D0; kết luận mất `K2` D4; POD thực tế `K1` D2 và `K3` D3; bảng kê COD D4 |
| Dòng thanh toán | `KN-240-HANG` 800.000; `KN-240-CUOC` 55.000; `KN-240-COD` 200.000 đồng; mỗi khóa dòng chỉ tạo một nghĩa vụ chi |
| Điều kiện phát hành | Người tính và người duyệt đối chiếu chứng cứ, xác nhận chưa chi/giữ chỗ ở hồ sơ khác; phê duyệt rồi mới tạo lệnh |
| Điều kiện đóng | Đã xác nhận trả đủ các dòng hàng/cước; dòng COD đã trả hoặc được theo dõi ở hồ sơ liên kết còn mở với chủ trì cụ thể theo quy trình; đã lưu thông báo kết quả |

Ba lựa chọn thiết kế quyết định chất lượng đầu ra:

1. **Dòng quyền lợi gắn đúng đối tượng:** Bồi thường gắn `K2`, hoàn phí gắn dòng cước `K2` và `K3`, COD gắn chứng cứ thu của `K1` và `K3`. Cách này giữ nguyên phần giao thành công và không biến COD dự kiến của kiện mất thành tiền đã thu.
2. **Tách tính, duyệt và thực trả:** Phiếu 1.055.000 đồng là đề nghị chi trước khi kế toán xác nhận thanh toán. Giữ chỗ sau duyệt và khóa dòng khi phát hành ngăn hai nhân viên cùng tạo khoản chi cho một quyền lợi.
3. **Giữ hai mốc thời gian và lịch sử sự kiện:** Mốc giao đã xác thực quyết định SLA; mốc đồng bộ dùng truy vết. Vì vậy, quét trùng và sự kiện nhập kho cũ không làm tăng số tiền hay đảo trạng thái giao thành công.

**Tiêu chí nghiệm thu đầu-cuối:**

| Given — Dữ kiện | When — Hành động | Then — Kết quả phải quan sát |
|---|---|---|
| Hồ sơ `KN-240` có đúng bộ chứng cứ đã nêu, chưa chi trước | Người xử lý tính và trình duyệt | Ba loại khoản lần lượt là 800.000, 55.000 và 200.000 đồng; tổng đề nghị 1.055.000 đồng, có lý do không hoàn 75.000 đồng |
| POD `K1` được gửi lại với cùng `event_id` | Hệ thống tiếp nhận bản sao | Chỉ một sự kiện giao và một khoản COD thực thu 1.200.000 đồng; kết quả phiếu không đổi |
| Quyết định được duyệt, lệnh đã tạo nhưng thiết bị báo lỗi kết nối | Nhân viên gửi lại cùng khóa dòng quyết định | Trả về lệnh hiện hữu, không tạo khoản chi thứ hai; chưa ghi thực trả nếu chưa có xác nhận giao dịch |
| Các dòng của quyết định đã được xác nhận trả đủ, callback cùng mã giao dịch đến lần hai | Kế toán nhận cập nhật | Tổng thực trả mới của quyết định vẫn là 1.055.000 đồng, không nhân đôi khoản đã trả; lưu vết tiếp nhận bản trùng |

**Nhánh ngoại lệ:** Nếu xuất hiện POD mới cho `K2` sau phê duyệt, đưa riêng dòng bồi thường mất vào xem xét lại và xác minh POD có thuộc đúng kiện, đúng lần giao hay không. Nếu lệnh chưa thực trả, chỉ điều chỉnh sau khi xác nhận hủy/đổi lệnh cũ; nếu đã trả, mở hồ sơ điều chỉnh có duyệt. Không tự kéo `K2` sang “đã giao”, xóa lịch sử hay lấy lại 800.000 đồng từ COD của người gửi.

## 6. Ví dụ hỏng một phần và đã được trả một phần

Một ca độc lập `VD-315` có một kiện chứa bốn sản phẩm cùng loại, mỗi sản phẩm có giá trị chứng minh 400.000 đồng. Tổng giá trị hàng là 1.600.000 đồng. Mức bảo vệ khai giá được chấp nhận là 1.200.000 đồng, phân bổ rõ 300.000 đồng/sản phẩm từ lúc nhận hàng.

Hai sản phẩm hỏng không thể sửa do lỗi vận chuyển; hai sản phẩm còn lại nguyên vẹn. Người gửi giữ phần hỏng có giá trị thu hồi thực tế tổng cộng 100.000 đồng. Người gửi đã thực nhận 200.000 đồng từ một nguồn bù đắp khác cho đúng phần hỏng này; khoản đó không bao gồm giá trị thu hồi. Hồ sơ gửi đúng hạn, kiện giao đúng hạn, cước cơ sở 80.000 đồng.

```text
G = 2 × 400.000 = 800.000
S = 100.000
O = 200.000
N = max(0, 800.000 - 100.000 - 200.000) = 500.000
D của phần hỏng = 2 × 300.000 = 600.000
E = min(500.000, 600.000) = 500.000
A = min(500.000, 5.000.000) = 500.000
```

Đơn vị vận chuyển đã thực trả bồi thường 150.000 đồng cho đúng phần hỏng này ở một đợt trước. Khi bổ sung đủ chứng từ, **bồi thường còn trả là 350.000 đồng**, không phải trả mới 500.000 đồng. Cước không được hoàn vì chỉ có hỏng hàng đã giao đúng hạn theo `AL-HH-03`.

Nếu giá trị tổn thất ròng là 700.000 đồng thay vì 500.000 đồng, mức đủ điều kiện chỉ là 600.000 đồng do giới hạn bảo vệ của hai sản phẩm. Không được lấy toàn bộ mức khai giá 1.200.000 đồng để che phủ riêng hai sản phẩm hỏng, bỏ qua phân bổ đã chấp nhận.

## 7. Khi nào chờ bổ sung, khi nào từ chối, khi nào số chi bằng không?

Ba kết quả này không đồng nghĩa với nhau.

| Tình huống | Cách xử lý phù hợp | Không nên làm |
|---|---|---|
| Có dấu vết bàn giao nhưng chưa xác minh được POD mâu thuẫn | Chờ tra soát phần liên quan; ghi rõ việc cần làm và người phụ trách | Gắn “đã giao” để từ chối ngay hoặc chi tiền khi chưa có căn cứ |
| Thiếu chứng từ giá trị nhưng vẫn còn thời gian bổ sung theo quy trình | Yêu cầu đúng chứng từ còn thiếu, nêu hạn và tác động nếu không bổ sung | Yêu cầu lại toàn bộ hồ sơ đã có hoặc tự ước giá hàng |
| Hàng có tổn thất hợp lệ nhưng khoản đã bù đắp/đã chi đủ quyền lợi | Chấp nhận căn cứ tổn thất, số phải trả thêm bằng 0 | Ghi “không có mất hàng” hoặc tạo khoản chi mới để đóng hồ sơ |
| Có bằng chứng rõ tổn thất xảy ra trước khi đơn vị vận chuyển nhận phần hàng đang xét | Từ chối trách nhiệm đối với phần đó, dẫn căn cứ bàn giao cụ thể | Từ chối các kiện khác đã nhận và có tổn thất độc lập |
| POD hợp lệ, giao đúng hạn; chỉ đề nghị hoàn cước vì đồng bộ muộn | Từ chối nội dung hoàn do trễ, giải thích hai mốc thời gian | Thay ngày giao thực tế bằng ngày tải dữ liệu lên |
| Đòi bồi thường lợi nhuận kỳ vọng ngoài phạm vi `AL-HH-03` | Từ chối khoản đó theo phạm vi chính sách, vẫn xét tổn thất hàng hợp lệ | Từ chối toàn bộ yêu cầu hàng hóa chỉ vì có thêm một khoản không hỗ trợ |
| Yêu cầu ngoài thời hạn giả định | Kiểm tra đúng mốc bắt đầu, thời điểm tiếp nhận và ngoại lệ được phê duyệt trước khi kết luận | Tính hạn từ một trạng thái tổng không đúng phần hàng |

Với ngoại lệ đóng gói, không được chỉ ghi “đóng gói không đạt” như một kết luận tự chứng minh. Cần chỉ ra tiêu chuẩn đã thông báo/chấp nhận, hiện trạng khi nhận hàng, mối liên hệ giữa thiếu sót đóng gói với phần hỏng và kết luận trách nhiệm theo chính sách. Nếu chưa có quy tắc chia trách nhiệm, không tự đặt tỷ lệ 50/50 cho thuận tiện.

POD có chữ ký xác nhận đã nhận kiện không mặc nhiên là cam kết từ bỏ mọi khiếu nại về hư hỏng bên trong. Giá trị của chữ ký, kiểm đếm và thời hạn báo hỏng phải được giải thích theo chính sách thực sự áp dụng.

Thông báo từ chối cần nêu: nội dung nào bị từ chối, dữ kiện quyết định, điều khoản/phiên bản áp dụng và cách đề nghị xem xét lại khi có chứng cứ mới. Không suy diễn người gửi gian dối chỉ từ việc thiếu giấy tờ hoặc dữ liệu chưa khớp.

## 8. Dữ liệu quyết định cần lưu để vận hành và kiểm toán

Không chỉ lưu số tiền cuối. Khi nhân viên kho, giao nhận, tra soát và kế toán cùng tham gia, mỗi nhóm cần nhìn thấy căn cứ phù hợp với trách nhiệm của mình.

| Nhóm dữ liệu | Nội dung cần lưu |
|---|---|
| Phạm vi hồ sơ | Mã khiếu nại, vận đơn, kiện, dòng hàng, số lượng bị ảnh hưởng, người yêu cầu/ủy quyền |
| Chính sách | Mã phiên bản, thời điểm nhận hàng, loại dịch vụ, khai giá được chấp nhận, tham chiếu phụ lục và ngoại lệ |
| Kết luận vận hành | Loại tổn thất, khâu trách nhiệm, mốc giao thực tế/hạn giao, chứng cứ và người xác nhận |
| Đầu vào phép tính | `G`, `S`, `O`, `D`, cước cơ sở theo kiện, trần vận đơn, số đã trả/đang giữ chỗ |
| Kết quả từng dòng | Đủ điều kiện hay không, lý do, số trước trần, phần bị giới hạn, quyền lợi lũy kế, số trả mới |
| COD | Phải thu theo phần giao, thực thu, đã nộp, đã chuyển, hạn đối soát, chênh lệch và đơn vị chịu xử lý |
| Phê duyệt | Người tính, người duyệt, thời điểm, căn cứ ngoại lệ nếu có; không dùng một trường ghi chú thay quy trình duyệt |
| Thanh toán | Người thụ hưởng đã xác minh, số tiền theo loại khoản, mã lệnh chi, trạng thái thực trả, giao dịch xác nhận |
| Thay đổi | Phiên bản quyết định, lý do sửa, chứng cứ mới, liên kết quyết định trước; không ghi đè mất lịch sử |

Có thể dùng các mã kết quả nội bộ như `ACCEPTED`, `PARTIALLY_ACCEPTED`, `REJECTED`, `PENDING_EVIDENCE`. Tuy nhiên, “đã duyệt” không có nghĩa là “đã trả”; “đã trả” cũng không có nghĩa là kiện đã được tìm thấy hoặc đã giao xong.

Chỉ chia sẻ bằng chứng và thông tin thanh toán cho đúng vai trò cần xử lý. Ảnh POD, số điện thoại, địa chỉ và tài khoản nhận tiền không phải nội dung cần xuất đầy đủ trong mọi báo cáo quản trị.

## 9. Quy tắc chuyển trạng thái và ngăn trả trùng

Một luồng quyết định có thể được mô tả như sau:

```mermaid
flowchart TD
    A["Đã tiếp nhận theo từng nội dung"] --> B["Xác minh chứng cứ và chính sách"]
    B --> C{"Đủ căn cứ quyết định?"}
    C -->|Chưa| D["Chờ bổ sung và giao người theo dõi"]
    D --> B
    C -->|Có| E["Tính từng loại khoản và kiểm tra lũy kế"]
    E --> F["Đề xuất quyết định và lý do từng dòng"]
    F --> G{"Phê duyệt kết quả"}
    G -->|Có dòng phải trả| H["Giữ chỗ và tạo lệnh theo khóa dòng"]
    H --> I["Xác nhận giao dịch thực trả"]
    I --> J["Thông báo và kiểm tra điều kiện đóng"]
    G -->|Từ chối hoặc không phải trả thêm| K["Thông báo căn cứ và quyền xem xét lại"]
    K --> J
    J --> L["Đóng hồ sơ hoặc giữ liên kết COD còn mở"]
```

Nhánh từ chối đi từ đề xuất quyết định đến phê duyệt từ chối và thông báo kết quả, không tạo lệnh chi. Hồ sơ chấp nhận một phần có thể chứa cả dòng trả tiền và dòng từ chối. Việc cho phép đóng hồ sơ khi các dòng COD còn mở hay không phải được quy định rõ; nếu tách thành hồ sơ đối soát khác, cần có liên kết và người chịu trách nhiệm, không làm chênh lệch biến mất khỏi công việc đang theo dõi.

Các quy tắc cần đưa vào yêu cầu hệ thống:

- Chỉ chuyển sang đủ căn cứ tính cho phần hàng đã có kết luận trách nhiệm và đầu vào số tiền hợp lệ. Phần độc lập đã rõ có thể được giải quyết trước nếu quy trình cho phép.
- Khi một quyết định được duyệt, giữ chỗ quyền lợi dự kiến trả. Hồ sơ khác cùng vận đơn phải nhìn thấy phần này để không cùng dùng hết trần còn lại.
- Gửi lại yêu cầu tạo lệnh chi sau lỗi kết nối phải trả về lệnh cũ theo khóa quyết định/dòng quyền lợi, không tạo khoản thanh toán thứ hai.
- Callback thanh toán trùng không tăng tổng đã trả hai lần. Trạng thái “gửi lệnh thành công” chưa phải bằng chứng tiền đã chuyển.
- Sự kiện giao hàng đến sau khi đã duyệt mất hàng phải mở ngoại lệ xem xét lại, không tự xóa quyết định hay tự thu hồi tiền. Cần xác minh có đúng kiện đã mất và có làm thay đổi tổn thất thực tế không.
- Nếu quyết định thay đổi sau khi đã tạo lệnh nhưng chưa trả, phải xác nhận lệnh cũ được hủy hoặc điều chỉnh an toàn trước khi phát hành lệnh mới.
- Không tự bù trừ tiền COD thuộc người gửi với khoản trách nhiệm nhân viên hoặc khoản khác nếu chưa có căn cứ và thẩm quyền bù trừ.

Mục tiêu công nghệ ở đây là giữ tính nhất quán của bàn giao, quyền lợi và dòng tiền. Không cần đưa công nghệ mới vào chỉ để thay thế việc chốt chính sách trách nhiệm còn mơ hồ.

## 10. Tiêu chí nghiệm thu gắn với hoạt động kho và giao nhận

| Ca nghiệm thu | Dữ kiện chính | Kết quả phải quan sát được |
|---|---|---|
| Giao một phần | Một vận đơn có ba kiện, chỉ một kiện mất | Chỉ phần hàng và cước đủ điều kiện của kiện mất được tính; các kiện đã giao giữ nguyên kết quả |
| Quét/POD trùng | Nhận hai lần cùng `event_id` | Một sự kiện nghiệp vụ, không nhân COD hoặc quyền lợi |
| Đồng bộ muộn | POD thực tế trước hạn, tải lên sau hạn và được xác minh | Không hoàn cước do trễ chỉ vì giờ tải lên muộn |
| Sai thứ tự dữ liệu | Nhập kho cũ đến sau POD hợp lệ | Không hạ trạng thái kiện; có thể tra được lý do sắp xếp và xác thực sự kiện |
| Hỏng một phần | Hai trong bốn sản phẩm hỏng, có mức khai giá phân bổ | Chỉ hai sản phẩm vào phép tính và dùng đúng phần khai giá, không toàn kiện |
| Chạm trần | Không khai giá, tổn thất hợp lệ 1.400.000 đồng, chưa chi trước | Quyền lợi hàng hóa tối đa 1.000.000 đồng theo chính sách giả định; phần vượt trần có lý do |
| Chi nhiều lần | Quyền lợi lũy kế 500.000 đồng, đã trả 150.000 đồng | Chỉ đề nghị thêm 350.000 đồng; lần nhấn gửi lại không tăng số chi |
| COD của phần chưa giao | Kiện mất có COD dự kiến 800.000 đồng, chưa thu | Không ghi 800.000 đồng thành tiền đã thu còn phải trả bên cạnh bồi thường hàng |
| Thiếu chuyển COD | Thực thu 1.700.000 đồng, đã chuyển 1.500.000 đồng và đến hạn | Mở khoản phải chuyển 200.000 đồng riêng, không làm giảm trần hàng hóa |
| Quyết định thay đổi | Có bằng chứng mới sau khi đã thanh toán | Tạo phiên bản xem xét lại và nghiệp vụ điều chỉnh có duyệt, không xóa lịch sử hay chi âm tự động |

Ngoài số tiền, cần nghiệm thu cả mã lý do, tham chiếu bằng chứng, phiên bản chính sách và thông báo kết quả. Một phép tính đúng nhưng gắn sai kiện hoặc trả sai người vẫn là kết quả nghiệp vụ sai.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Lấy toàn bộ giá trị đơn để bồi thường dù chỉ một kiện mất | Nhầm đơn bán hàng với đơn vị tổn thất; trả cả phần đã giao | Gắn dòng tính với kiện và số lượng thực mất. Sai: 2.500.000 đồng của `VD-240` → Đúng: 800.000 đồng của `K2` |
| Áp chính sách đang hiển thị hôm xử lý | Không lưu phiên bản lúc nhận hàng; thay đổi quyền lợi sau sự cố | Khóa mã phiên bản theo lần chấp nhận dịch vụ; ngoại lệ được duyệt thành dòng riêng, không sửa hồi tố `AL-HH-03` |
| Trừ tiền COD đã chuyển vào bồi thường đã trả `P` | Trộn ba sổ nghĩa vụ; người gửi bị giảm sai quyền lợi hàng | Chỉ đưa bồi thường hàng cùng phạm vi vào `P`; theo dõi COD và cước riêng. Với `VD-240`, 1.500.000 đồng COD không làm giảm 800.000 đồng bồi thường |
| Dùng giờ đồng bộ để tính giao trễ hoặc coi hai POD trùng là hai lần thu | Không phân biệt sự kiện và bản truyền dữ liệu; hoàn phí sai, nhân đôi COD | Lưu mốc phát sinh/tiếp nhận, xác thực POD, xử lý trùng theo khóa sự kiện. `K1` giao D2 không thành giao D3 do mất kết nối |
| Mỗi hồ sơ mới được dùng lại toàn bộ trần | Không tra khoản đã chi và đang giữ chỗ; nhiều nhân viên tạo tổng lệnh vượt quyền lợi | Tính lũy kế cùng vận đơn; kiểm tra giữ chỗ tại thời điểm duyệt và phát hành. Hồ sơ đang chờ trả phải chiếm quyền lợi tương ứng |
| Cộng hoàn mất và hoàn trễ trên cùng cước kiện | Nhầm hai lý do với hai dòng cước độc lập; hoàn vượt phí đã thu | Lấy mức hoàn cao nhất hợp lệ. Cước 40.000 đồng, mất 100% và trễ 50% → hoàn 40.000, không phải 60.000 đồng |
| Thiếu chứng từ thì từ chối toàn bộ hoặc tự chia trách nhiệm 50/50 | Bỏ qua phần hồ sơ đã rõ và thẩm quyền xác nhận; quyết định không giải thích được | Chuyển phần thiếu sang chờ bổ sung với đầu việc cụ thể; giải quyết phần độc lập đủ căn cứ nếu được phép, chỉ chia trách nhiệm theo quy tắc đã chấp nhận |

## Bài thực hành

Các ca dưới đây độc lập với nhau và độc lập với `VD-240`, `VD-315`. Đều áp dụng `AL-HH-03`, yêu cầu hợp lệ, đúng hạn và tổn thất thuộc trách nhiệm vận chuyển trừ khi đề nêu khác.

### Bài 1 — Ca A: Không khai giá, mất toàn bộ một kiện

Một vận đơn có một kiện không khai giá. Giá trị chứng minh của hàng mất là 1.450.000 đồng, không có thu hồi hoặc bù đắp khác. Cước cơ sở đã thu là 70.000 đồng. Chưa chi bồi thường hoặc hoàn cước lần nào. Người gửi còn yêu cầu 300.000 đồng lợi nhuận bị bỏ lỡ.

Hãy xác định bồi thường hàng, hoàn cước, phần yêu cầu không được hỗ trợ và tổng số tiền mới phải trả.

### Bài 2 — Ca B: Yêu cầu hoàn vì hệ thống cập nhật chậm

Một kiện có cước cơ sở 44.000 đồng. Hạn giao là 18:00 D2. POD được xác minh cho thấy đã giao lúc 17:30 D2, nhưng mất kết nối nên 08:00 D3 mới đồng bộ. Hàng đủ và nguyên vẹn. Chỉ có yêu cầu hoàn cước do trễ.

Hãy xác định kết quả và hai mốc thời gian phải nêu trong giải thích.

### Bài 3 — Ca C: Hỏng hàng có khai giá và khoản đã trả

Một kiện giao đúng hạn chứa một sản phẩm. Giá trị chứng minh phần hỏng không thể sửa là 900.000 đồng; giá trị thu hồi bên yêu cầu giữ lại là 100.000 đồng. Không có bù đắp từ nguồn khác. Mức bảo vệ khai giá hợp lệ cho sản phẩm là 600.000 đồng. Trước đó đã trả bồi thường hàng 250.000 đồng cho cùng phần hỏng. Cước cơ sở 50.000 đồng, không có lý do hoàn nào khác.

Hãy tính quyền lợi lũy kế, bồi thường còn trả và hoàn cước.

### Bài 4 — Tổng hợp hoàn phí, COD và dữ liệu sự kiện

Ca độc lập `VD-642` gồm hai kiện hàng nguyên vẹn, không có bồi thường hàng hoặc hoàn cước trước đó. Hạn giao là D2 lúc 18:00, không có ngoại lệ SLA. Cước cơ sở `K41` là 40.000 đồng, `K42` là 30.000 đồng; COD phải thu lần lượt là 600.000 và 400.000 đồng. POD đã xác minh cho `K41` ghi D2 lúc 16:00 nhưng tải lên D3, kèm một bản sao cùng `event_id`. POD `K42` ghi D3 lúc 10:00. Sự kiện nhập kho `K42` phát sinh D2 tải lên sau POD đã được đối chiếu hợp lệ. Hai POD và bảng kê xác nhận đã thu đủ 1.000.000 đồng; đến hạn đối soát chỉ chuyển 900.000 đồng, không có khấu trừ hợp lệ. Người gửi yêu cầu hoàn cả 70.000 đồng cước và xử lý COD. Người yêu cầu hợp lệ, nộp đúng hạn.

Hãy lập bảng quyết định gồm bồi thường hàng, hoàn cước từng kiện, COD còn phải chuyển, phần cước không được hoàn và tổng đề nghị chi mới. Viết ba tiêu chí Given–When–Then lần lượt cho POD trùng, nhập kho cũ đến muộn và gửi lại lệnh chi sau lỗi kết nối; chỉ rõ trường hợp nào không được thay đổi trạng thái hoặc số tiền.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4</summary>

**Bài 1 — Ca A.** Tổn thất ròng 1.450.000 đồng, trần không khai giá 1.000.000 đồng, nên bồi thường hàng 1.000.000 đồng. Hoàn cước 70.000 đồng do mất. Không hỗ trợ 300.000 đồng lợi nhuận kỳ vọng. Phần giá trị hàng vượt trần 450.000 đồng cũng không được chi. Tổng trả mới là **1.070.000 đồng**, kết quả chấp nhận một phần.

**Bài 2 — Ca B.** Không đủ điều kiện hoàn do trễ, số hoàn bằng **0 đồng**. Giải thích bằng thời điểm giao thực tế 17:30 D2 so với hạn 18:00 D2; thời điểm đồng bộ 08:00 D3 là thời điểm nhận dữ liệu, không phải thời điểm giao. Kết luận này phụ thuộc việc POD và thời điểm thực tế đã được xác minh như đề bài, không áp dụng tự động cho mọi giờ giao nhập tay.

**Bài 3 — Ca C.** Tổn thất ròng `900.000 - 100.000 = 800.000` đồng. Quyền lợi lũy kế `min(800.000, 600.000, 5.000.000) = 600.000` đồng. Bồi thường còn trả `600.000 - 250.000 = 350.000` đồng. Hoàn cước bằng **0 đồng** vì hỏng hàng đã giao đúng hạn không tạo quyền hoàn cước theo chính sách giả định.

**Bài 4.** Bảng quyết định:

| Loại khoản | Kết quả | Giải thích |
|---|---:|---|
| Bồi thường hàng | 0 | Hai kiện nguyên vẹn, không có tổn thất đủ điều kiện |
| Hoàn cước `K41` | 0 | POD xác thực D2 lúc 16:00 trước hạn; tải lên D3 không phải giao trễ |
| Hoàn cước `K42` | 15.000 | Giao trễ, bằng 50% × 30.000 đồng |
| COD còn phải chuyển | 100.000 | Đã thu 1.000.000, đến hạn nhưng mới chuyển 900.000 đồng |
| Cước không được hoàn | 55.000 | 40.000 của `K41` cộng 15.000 phần còn lại của `K42` |
| Tổng đề nghị chi mới | **115.000** | Hoàn cước 15.000 cộng COD 100.000 đồng, lưu hai loại khoản riêng |

Ba tiêu chí nghiệm thu tối thiểu:

1. **Given** POD `K41` đã ghi nhận, **When** nhận cùng `event_id` lần nữa, **Then** chỉ một giao dịch thu 600.000 đồng và một lần giao có hiệu lực; tổng thực thu vẫn 1.000.000 đồng vì bản sao không tạo nghiệp vụ mới.
2. **Given** POD hợp lệ của `K42` cùng sự kiện nhập kho phát sinh trước đó, **When** nhập kho được tải lên muộn, **Then** kiện vẫn đã giao trễ và hoàn cước vẫn 15.000 đồng; nhật ký giữ đủ hai thời điểm, không dùng thứ tự đến để đảo trạng thái.
3. **Given** lệnh hoàn cước/COD đã tạo theo khóa dòng quyết định nhưng phản hồi bị mất, **When** gửi lại cùng khóa, **Then** nhận lại lệnh cũ, không tăng tổng nghĩa vụ 115.000 đồng và chưa đánh dấu thực trả nếu chưa có xác nhận giao dịch. Cách này tránh nhân đôi khoản chi do mất kết nối.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao “chấp nhận khiếu nại mất hàng” vẫn có thể có số bồi thường trả thêm bằng 0 mà không phải từ chối?
2. Khi nào một khoản COD dự kiến của kiện mất trở thành tiền đã thu cần chuyển trả? Có thể suy ra chỉ từ giá trị COD trên vận đơn không?
3. Trần theo vận đơn khác giới hạn khai giá cho phần hàng bị ảnh hưởng như thế nào?
4. Vì sao gửi lệnh chi thành công chưa đủ để đưa số tiền vào khoản đã thực trả `P`?
5. Hai dòng quét có cùng loại sự kiện nhưng khác mã có luôn phải xóa bớt một dòng không? Cần kiểm tra gì trước khi dùng chúng để tính quyền lợi?
6. Nếu tìm thấy kiện sau khi đã trả bồi thường mất, vì sao không được tự xóa quyết định hoặc trừ ngay tiền COD của người gửi?

<details>
<summary>Mở đáp án câu hỏi 1–6</summary>

1. **Có thể đã trả đủ hoặc tổn thất ròng đã được bù đắp hết.** Kết luận mất thuộc trách nhiệm vẫn đúng; số phải trả thêm bằng 0 phản ánh quyền lợi lũy kế trừ khoản cùng phạm vi đã chi, không phủ nhận sự cố.
2. **Chỉ ghi tiền đã thu khi có chứng cứ thu hợp lệ; kiểm tra thêm hạn đối soát và số đã chuyển.** COD dự kiến là số phải thu nếu giao đúng phần hàng, không chứng minh người nhận đã nộp tiền. Kiện mất chưa giao trong ví dụ không sinh khoản COD đã thu.
3. **Giới hạn khai giá chặn ở phần hàng; trần vận đơn chặn tổng quyền lợi hàng hóa.** Phải xác định đúng phần `D` trước rồi kiểm soát tổng lũy kế với `T`; phần khai giá của hàng nguyên vẹn không tự chuyển sang che phần hỏng.
4. **Thành công khi gửi chỉ chứng minh đã tiếp nhận yêu cầu chi.** Cần xác nhận giao dịch thực trả mới cộng vào `P`; trong thời gian chờ, giữ chỗ quyền lợi và liên kết lệnh để hồ sơ khác không dùng lại phần đó.
5. **Không.** Hai lần quét thật có thể cùng loại nhưng thuộc hai lần bàn giao/lần giao khác nhau. Kiểm tra khóa sự kiện, kiện, thời điểm phát sinh, nguồn và chứng từ bàn giao để phân biệt bản truyền trùng với hoạt động thực; không xóa chứng cứ chỉ để làm số liệu gọn.
6. **Vì chứng cứ mới cần xác minh và quyết định cũ đã tạo nghĩa vụ có lịch sử.** Mở xem xét lại đúng kiện, cập nhật tổn thất thực tế và xử lý điều chỉnh có duyệt; COD là nghĩa vụ riêng, không được dùng để tự thu hồi khoản khác khi chưa có căn cứ và thẩm quyền.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng tổn thất chỉ rõ vận đơn, kiện, dòng hàng và số lượng bị ảnh hưởng; không lấy giá trị toàn đơn thay cho phần mất/hỏng.
- [ ] Phiên bản chính sách, thời điểm chấp nhận dịch vụ và căn cứ ngoại lệ đã lưu; mốc tính hạn khớp đúng phần hàng bị khiếu nại.
- [ ] Giá trị `G, S, O, D` có chứng cứ; cùng một khoản thu hồi không bị trừ hai lần và không phân bổ khai giá lại tùy tiện sau sự cố.
- [ ] Phép tính lũy kế bao gồm đúng phần đã quyết định, áp đúng trần vận đơn và đối chiếu số thực trả; khoản duyệt chờ trả có giữ chỗ riêng.
- [ ] Hoàn phí dùng cước cơ sở thực thu phân bổ theo kiện, lấy mức cao nhất trên cùng dòng và làm tròn đúng một quy tắc đã chốt.
- [ ] Kết quả thử POD trùng chỉ tạo một sự kiện nghiệp vụ; cập nhật nhập kho đến muộn không đảo POD hợp lệ hoặc nhân COD.
- [ ] Ca mất kết nối so SLA bằng thời điểm giao thực tế đã xác thực, đồng thời vẫn truy được thời điểm tiếp nhận dữ liệu.
- [ ] COD đã đối chiếu số phải thu theo phần giao, thực thu, đã nộp, đã chuyển và hạn đối soát; chênh lệch có chủ trì xử lý riêng khỏi trần hàng hóa.
- [ ] Thử gửi lại lệnh/callback không sinh chi trùng; trạng thái thực trả chỉ đổi khi có xác nhận giao dịch và người thụ hưởng đã xác minh.
- [ ] Dòng chờ chứng cứ, số trả thêm bằng 0 và từ chối có mã lý do riêng; quyết định sửa đổi giữ lịch sử, thông báo có căn cứ và không xuất thừa dữ liệu POD/thanh toán cho người không có quyền.

## Kết luận

Một quyết định bồi thường đáng tin cậy phải trả lời được bốn câu: **mất phần nào, ai chịu trách nhiệm, chính sách nào cho phép trả và đã trả bao nhiêu cho cùng phần đó**. Sau đó mới áp tổn thất ròng, mức bảo vệ, trần chung và khoản đã thanh toán.

Giữ riêng bồi thường hàng, hoàn phí và COD; tính theo kiện/phần hàng nhưng kiểm soát trần ở đúng cấp vận đơn; dựa vào nhật ký bàn giao và POD đã xác minh thay vì trạng thái tổng đơn lẻ. Nhờ vậy, quyết định vừa phục vụ được người gửi, vừa đủ rõ để kho, giao nhận, tra soát và kế toán thực hiện nhất quán.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để tra cứu cấu trúc trách nhiệm, chứng cứ, giới hạn và thủ tục yêu cầu của từng phạm vi dịch vụ. Chúng không xác nhận mức trần, tỷ lệ hoàn cước hay thời hạn giả định của `AL-HH-03`; khi làm dự án phải chọn đúng quốc gia, sản phẩm và phiên bản hợp đồng.

1. [FedEx — Service Guide](https://www.fedex.com/en-us/service-guide.html)  
   Tra phần điều kiện vận chuyển và khiếu nại để đối chiếu cách quy định giá trị khai báo, giới hạn trách nhiệm, chứng cứ và thời hạn; không mang điều kiện một dịch vụ áp cho dịch vụ khác.
2. [UPS — Trang chính thức](https://www.ups.com/)  
   Chọn quốc gia áp dụng, tìm “Terms and Conditions of Service” và “Claims” để kiểm tra phạm vi bồi thường, hồ sơ tổn thất, chủ thể yêu cầu và quy trình giải quyết theo dịch vụ cụ thể.
3. [Liên minh Bưu chính Thế giới — UPU](https://www.upu.int/)  
   Tra “Universal Postal Convention” và các “Regulations” liên quan đến inquiries, liability và indemnities để phân biệt tra soát, trách nhiệm và bồi thường trong phạm vi bưu chính quốc tế; không coi đây là chính sách mặc định cho vận chuyển nội địa.
