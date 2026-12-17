# Liên kết kết quả nhận lại hàng với yêu cầu hoàn tiền của chủ hàng

> **Trọng tâm bài học:** Liên kết từng dòng kết quả nhận lại đã xác minh với đúng dòng đơn, phần tiền đã thu và yêu cầu hoàn do chủ hàng phê duyệt. **Nguyên tắc cốt lõi:** Nhận kiện chỉ xác nhận trách nhiệm giữ hàng; chỉ bằng chứng đầy đủ và quyền hoàn còn lại mới cho phép trình hoặc thực hiện khoản hoàn, không phải một nhãn trạng thái chung.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định đúng đối tượng cần liên kết và bằng chứng cho từng dòng hoàn tiền.
- Mô tả điều kiện giải phóng tiền khi hàng về nhiều đợt, giao một phần hoặc có sai lệch thu hộ.
- Định nghĩa cách xử lý quét trùng, sự kiện sai thứ tự, thiết bị mất kết nối và sửa kết quả kiểm hàng.
- Viết tiêu chí nghiệm thu bảo đảm không hoàn sai đối tượng, sai số tiền hoặc hoàn lặp.

## 1. Bối cảnh và phạm vi: hàng đã về chưa đủ để kết luận tiền được hoàn

Trong logistics, một lần quét “đã nhận hàng hoàn” thường chỉ xác nhận rằng một kiện đã được bàn giao vào kho. Nó chưa chứng minh kiện chứa đúng hàng, đủ số lượng, thuộc đúng giao dịch và thỏa điều kiện mà chủ hàng dùng để yêu cầu hoàn tiền. Nếu nối trực tiếp trạng thái đó với lệnh chi tiền, hệ thống có thể hoàn cho hàng chưa từng được thanh toán, hoàn lặp hoặc hoàn cả đơn trong khi chỉ nhận lại một phần.

Bài học này tập trung vào việc BA thiết kế mối liên kết có kiểm soát giữa **kết quả nhận lại hàng** và **yêu cầu hoàn tiền do chủ hàng lập hoặc phê duyệt**. Phạm vi là hàng tiêu dùng thông thường, không nguy hại, không có yếu tố sinh học, đi qua các luồng đổi/trả đã được cho phép.

Để tránh nhập nhằng vai trò, ví dụ trong bài dùng mô hình: chủ hàng là bên bán, yêu cầu hoàn khoản tiền hàng cho người mua sau khi hàng trả được xác minh. Trong một dịch vụ khác, người thụ hưởng có thể là chủ hàng. Khi đặc tả, luôn ghi riêng người yêu cầu, bên chịu tiền và người thụ hưởng; không suy ra ba vai trò này từ tên “yêu cầu hoàn tiền”.

Luồng nghiệp vụ được xem xuyên suốt từ đơn hàng, xử lý tại kho, chia kiện, trung chuyển, lần giao và thu hộ đến nhận hàng hoàn. Tuy nhiên, bài chỉ đi sâu vào điểm nối giữa bằng chứng logistics và điều kiện hoàn tiền, không nhắc lại phương pháp BA cơ bản. Khoản bồi thường của nhà vận chuyển, hoàn cước vận chuyển và chi trả bảo hiểm là các nghiệp vụ khác; không trộn vào tiền hàng được hoàn nếu chưa có quy tắc riêng.

## 2. Tách rõ các đối tượng trước khi nối dữ liệu

### 2.1. Không dùng một mã để thay cho toàn bộ chuỗi

| Đối tượng | Ý nghĩa trong bài toán | Không được suy ra chỉ từ đối tượng này |
|---|---|---|
| Đơn hàng và dòng đơn hàng | Cam kết bán hàng, SKU, số lượng và cơ sở tính tiền theo dòng | Toàn bộ hàng đã giao hoặc đã được trả tiền |
| Kiện hàng | Đơn vị đóng gói, có thể chứa nhiều dòng và có thể bị tách, đóng lại | Tất cả hàng bên trong đã được kiểm hoặc đủ điều kiện hoàn |
| Vận đơn | Hồ sơ vận chuyển theo phạm vi dịch vụ; có thể liên kết một hoặc nhiều kiện theo thiết kế | Một vận đơn luôn bằng một đơn hàng hoặc một kiện |
| Lần giao | Một lần thực hiện giao nhận, có kết quả, người thực hiện và bằng chứng riêng | Một lần giao thất bại đồng nghĩa không có lần giao thành công sau đó |
| Yêu cầu trả hàng | Phạm vi hàng được cho phép đưa về, lý do và đích nhận | Đã có hàng thực tế về kho |
| Phiếu nhận lại và dòng kiểm hàng | Hàng thực nhận, số lượng, tình trạng, nguồn gốc và kết luận kiểm tra | Chủ hàng đã phê duyệt hoàn hoặc tiền đã được chi |
| Yêu cầu hoàn tiền và dòng yêu cầu | Đối tượng hưởng tiền, cơ sở, số tiền, điều kiện và trạng thái xử lý | Tiền đã đến người thụ hưởng |
| Giao dịch hoàn tiền | Kết quả thực hiện tài chính với mã giao dịch duy nhất | Toàn bộ yêu cầu nhiều dòng đã hoàn tất |

Ví dụ, một đơn được chia thành hai kiện và giao trong hai lần. Một sản phẩm bị từ chối ở lần giao thứ hai, trong khi sản phẩm khác đã được người mua nhận rồi trả sau. Cả hai có thể cùng về một kho, nhưng chỉ sản phẩm đã có khoản tiền đủ điều kiện hoàn mới được đưa vào dòng hoàn tiền tương ứng.

### 2.2. Mối liên kết nên ở cấp dòng và số lượng

Đường truy vết tối thiểu là:

```text
Dòng yêu cầu hoàn tiền
  → phân bổ kết quả nhận lại đã xác minh
  → dòng kiểm hàng + phiên bản kết luận
  → dòng yêu cầu trả hàng
  → dòng đơn hàng gốc
  → kết quả giao và khoản tiền gốc liên quan
```

Mã kiện hoàn, vận đơn hoàn, nhật ký quét và biên bản bàn giao là bằng chứng đi kèm đường này. Không nên chỉ lưu một trường “mã vận đơn hoàn” trong yêu cầu hoàn tiền rồi coi như đã đủ liên kết.

Quan hệ thực tế có thể là nhiều-nhiều:

- Một dòng yêu cầu trả hàng về trong nhiều kiện hoặc nhiều ngày.
- Một kiện hoàn chứa nhiều SKU, thậm chí hàng của nhiều yêu cầu đã được cho phép gom chung.
- Một kết quả nhận lại được phân bổ từng phần cho các dòng yêu cầu, nếu nghiệp vụ cho phép và mỗi đơn vị chỉ được sử dụng một lần.
- Một yêu cầu hoàn tiền được xử lý bằng nhiều giao dịch chi tiền, nhưng tổng chi vẫn chịu trần đã duyệt.

Vì vậy cần bảng phân bổ, thay vì nối bằng cách so khớp tổng tiền hoặc tên người nhận. Các trường quan trọng gồm `refund_line_id`, `receipt_line_id`, `receipt_revision`, `order_line_id`, `allocated_qty`, `allocated_amount` và người hoặc quy tắc thực hiện phân bổ. Có thể dùng số sê-ri khi hàng được quản lý theo đơn vị riêng; nếu không, phải kiểm soát tổng số lượng theo lô hoặc dòng nguồn. SKU giống nhau không đủ để phân biệt hàng của hai đơn khác nhau.

## 3. Xây dựng kết quả nhận lại có thể dùng làm căn cứ

### 3.1. Tách nhận trách nhiệm giữ hàng khỏi chấp nhận hoàn tiền

Một quy trình nhận lại thường có các mốc sau:

1. **Nhận bàn giao bao kiện:** quét mã, ghi người giao, người nhận, địa điểm, thời điểm và tình trạng niêm phong. Từ đây kho có trách nhiệm giữ kiện theo biên bản.
2. **Mở và kiểm đếm:** xác định hàng thực có, SKU, số lượng, phụ kiện và dấu hiệu bất thường.
3. **Đối chiếu nguồn:** liên kết với yêu cầu trả và dòng đơn, đối chiếu kết quả giao, khoản đã thanh toán hoặc COD.
4. **Kết luận theo quy tắc:** phần nào đủ điều kiện, phần nào chờ chủ hàng xử lý, phần nào bị từ chối kèm lý do.
5. **Công bố kết quả được duyệt:** tạo phiên bản kết quả có thể dùng cho yêu cầu hoàn tiền.

Mốc 1 không thay cho mốc 5. Ngược lại, không nhất thiết phải chờ toàn bộ các kiện của đơn về đủ mới xử lý phần đã xác minh, nếu chủ hàng cho phép hoàn từng phần.

### 3.2. Phân loại số lượng không chồng lấn

Với mỗi dòng thực nhận thuộc phạm vi trả đã nhận diện, có thể chia số lượng thành:

```text
Số lượng thực nhận đã nhận diện
  = Số lượng được chấp nhận làm căn cứ hoàn
  + Số lượng đang chờ kết luận
  + Số lượng không được chấp nhận làm căn cứ hoàn
```

Ba nhóm này phải loại trừ nhau tại cùng một phiên bản kết luận. “Không được chấp nhận làm căn cứ hoàn” không có nghĩa hàng đã rời kho; quyết định xử lý vật lý như lưu giữ, trả lại hoặc nhập tồn được ghi riêng.

Các trường hợp chưa xác định được đơn nguồn, thừa hàng ngoài phạm vi cho phép hoặc sai SKU được đưa vào nhóm ngoại lệ riêng. Không cố gán vào một đơn gần giống để khép số lượng. Số lượng chưa về cũng không phải số lượng bị từ chối: đó là phần còn thiếu so với phạm vi dự kiến, cần tiếp tục theo dõi.

### 3.3. Dữ liệu và bằng chứng tối thiểu

| Nhóm dữ liệu | Nội dung cần ghi | Dùng để quyết định điều gì |
|---|---|---|
| Nguồn hàng | Chủ hàng, đơn gốc, dòng đơn, yêu cầu trả, SKU, đơn vị tính, sê-ri/lô nếu có | Có đúng hàng của yêu cầu không |
| Hành trình | Kiện đi/kiện hoàn, vận đơn, lần giao liên quan, các lần bàn giao | Hàng đã qua ai, sự kiện nào giải thích phần trả |
| Nhận thực tế | Phiếu nhận, điểm nhận, số lượng thực nhận, tình trạng bao kiện và sản phẩm | Đã nhận trách nhiệm và đã kiểm được phần nào |
| Kết luận | Số lượng theo từng nhóm, mã lý do, người duyệt, thời điểm hiệu lực, phiên bản quy tắc | Phần nào được dùng làm căn cứ hoàn |
| Chứng cứ | Nhật ký quét, ảnh kiểm hàng, biên bản bàn giao, bằng chứng giao hàng (POD) | Có thể kiểm chứng kết luận và giải quyết tranh chấp không |
| Tiền gốc | Khoản đã thanh toán, phân bổ theo dòng, COD phải thu/thực thu/đã nộp | Có khoản tiền hợp lệ để hoàn và trần là bao nhiêu |

Bằng chứng phải gắn đúng đối tượng và đúng thời điểm. Một ảnh kiện ở cổng kho không chứng minh đủ số lượng sản phẩm bên trong. POD ghi người mua chỉ nhận một phần phải được liên kết tới phần giao đó, không chỉ tới vận đơn chung. Tài liệu chứa thông tin người nhận và thanh toán chỉ được hiển thị cho vai trò có nhiệm vụ đối soát; không sao chép tràn lan vào ghi chú tự do.

## 4. Thiết kế điều kiện liên kết với yêu cầu hoàn tiền

### 4.1. Một dòng yêu cầu cần qua các “cổng” rõ ràng

Đối với luồng hoàn sau nhận lại trong bài, một dòng chỉ chuyển sang đủ điều kiện trình duyệt khi:

- Đã nhận diện đúng chủ hàng, đơn và dòng đơn gốc.
- Có kết quả kiểm hàng hợp lệ, đã được người có thẩm quyền công bố.
- Số lượng phân bổ không vượt phần được chấp nhận và chưa được sử dụng cho quyền hoàn khác.
- Chính sách áp dụng cho dòng hàng cho phép hoàn, không phải chỉ đổi sang hàng khác.
- Khoản tiền gốc và người thụ hưởng đã được đối chiếu; không dùng phần chưa thu làm cơ sở hoàn tiền hàng.
- Không còn ngoại lệ được cấu hình là chặn đối với chính dòng đó.

Luồng hoàn trước khi nhận lại, nếu doanh nghiệp có, là ngoại lệ có phê duyệt và kiểm soát rủi ro riêng. Không mô tả nó như việc bỏ qua các cổng của luồng đang học.

### 4.2. Phân biệt số lượng đủ điều kiện và số tiền được phép hoàn

Không mặc định lấy số lượng nhân giá niêm yết. BA phải hỏi chủ hàng về đơn giá sau khuyến mại, phân bổ giảm giá cả đơn, hàng tặng, thuế, phí và cách làm tròn. Các quy tắc đó cần được ghi thành phiên bản, có ví dụ số và người chịu trách nhiệm phê duyệt.

Để kiểm soát trần, có thể định nghĩa tại cấp dòng:

```text
A = Quyền hoàn tiền lũy kế đã được duyệt cho các phần hàng hợp lệ
S = Tổng tiền hoàn thành công đã xác nhận cho cùng quyền hoàn
R = Tổng tiền đang được giữ chỗ cho các giao dịch chưa kết thúc

Số tiền còn có thể tạo giao dịch mới = max(0, A - S - R)
```

`A` được tính theo chính sách đã chốt và không vượt khoản tiền gốc đủ điều kiện hoàn của dòng. Khoản đã giải quyết bằng đổi hàng, tín dụng mua hàng hoặc một phương thức khác phải được ghi nhận để không tiếp tục tạo thêm quyền hoàn tiền cho cùng phần hàng. `S` và `R` phải bao quát các kênh, không chỉ yêu cầu đang mở trên một màn hình.

Ví dụ, `A = 320.000 đồng`, đã hoàn thành công `S = 200.000 đồng`, còn một giao dịch `R = 120.000 đồng` đang chờ kết quả. Không còn hạn mức để tạo giao dịch mới. Timeout không chứng minh giao dịch 120.000 đồng thất bại; cần tra cứu kết quả trước khi giải phóng phần giữ chỗ.

### 4.3. Bảng quyết định cho các tình huống thường gặp

| Kết quả logistics/đối chiếu | Ảnh hưởng tới dòng hoàn tiền | Việc tiếp theo |
|---|---|---|
| Chỉ nhận bao kiện, chưa kiểm bên trong | Chưa có số lượng đủ điều kiện | Kiểm đếm và xác định nguồn |
| Đúng hàng, đủ bằng chứng, đủ điều kiện | Có thể phân bổ vào quyền hoàn theo chính sách | Trình chủ hàng duyệt hoặc áp dụng cơ chế duyệt đã được cho phép |
| Chỉ một phần số lượng đạt | Tách phần đủ điều kiện và phần chờ | Không nâng cả yêu cầu thành hoàn tất |
| Hàng ngoài phạm vi trả hoặc không rõ đơn nguồn | Không tự phân bổ | Tạo ngoại lệ để xác minh |
| Người nhận từ chối, chưa trả tiền phần đó | Không phát sinh hoàn tiền hàng cho phần chưa thu | Theo dõi hoàn vật lý và điều chỉnh COD phải thu tương ứng |
| Người nhận trả hàng sau khi đã trả tiền | Có thể phát sinh quyền hoàn nếu đạt các cổng | Đối chiếu tiền gốc và kết quả kiểm |
| Hàng được nhận nhưng đã giải quyết bằng đổi hàng | Không tự tạo thêm hoàn tiền | Kiểm tra quyết định đổi/hoàn trên cùng phần hàng |
| COD có chênh lệch chưa giải thích | Áp dụng phạm vi chặn đã được chủ hàng quy định | Mở vụ việc đối soát; không tự trừ chênh lệch vào tiền hoàn |
| Hai nguồn cho kết luận khác nhau | Giữ phần bị ảnh hưởng ở trạng thái chờ | Xác minh bằng chứng và người có quyền kết luận |

Nhận lại hàng và quyết định hoàn có thể đi qua các bộ phận khác nhau. Kho xác nhận thực tế; chủ hàng quyết định điều kiện thương mại; bộ phận tài chính xác nhận nguồn tiền và kết quả chi; nhà vận chuyển cung cấp chứng từ giao nhận, thu hộ. Một nút “hoàn tất nhận hàng” của nhân viên kho không nên đồng thời là phê duyệt chi tiền.

## 5. Mô hình trạng thái: liên kết nhưng không đồng nhất

Nên theo dõi ít nhất ba trục trạng thái độc lập:

- **Nhận lại:** chưa nhận, đã nhận bao kiện, đang kiểm, đã công bố kết quả; có chi tiết số lượng chờ/đạt/không đạt.
- **Yêu cầu hoàn tiền:** mới tạo, chờ đối chiếu, chờ duyệt, đã duyệt, đã giải quyết một phần, đã giải quyết hết hoặc kết thúc không hoàn.
- **Giao dịch chi:** đã tạo, đang xử lý, thành công, thất bại xác định hoặc chưa rõ kết quả.

“Đã giải quyết hết” ở cấp yêu cầu nghĩa là từng dòng đã có kết quả cuối cùng và không còn khoản đang xử lý. Nó không nhất thiết có nghĩa đã hoàn toàn bộ số tiền ban đầu được đề nghị. Cần hiển thị riêng số tiền đề nghị, được duyệt, đã hoàn, đang xử lý và bị từ chối.

```mermaid
flowchart TD
    A["Nhận bàn giao kiện hoàn"] --> B["Kiểm đếm và liên kết dòng nguồn"]
    B --> C{"Bằng chứng và kết luận đã đủ căn cứ?"}
    C -->|Chưa| H["Chờ xác minh; chưa tạo quyền hoàn"]
    H --> B
    C -->|Đủ| D["Đối chiếu tiền đã thu và phương án đổi hoặc hoàn"]
    D --> E{"Có phần hợp lệ được chủ hàng duyệt?"}
    E -->|Không| X["Ghi lý do từ chối hoặc tiếp tục chờ"]
    E -->|Có| F["Giữ chỗ hạn mức còn lại"]
    F --> G["Gửi và xác minh giao dịch chi"]
    G --> I{"Kết quả chi đã xác định?"}
    I -->|Chưa| J["Giữ chỗ và tra cứu cùng giao dịch"]
    J --> G
    I -->|Rồi| K["Ghi nhận thành công hoặc giải phóng giữ chỗ khi thất bại xác định"]
    K --> L["Đối chiếu từng dòng trước khi đóng yêu cầu"]
```

Sơ đồ áp dụng cho phần hàng đã được phép trả. Nhánh chờ bằng chứng không tạo quyền hoàn; nhánh chưa rõ kết quả chi giữ nguyên phần tiền đang giữ chỗ, nên hai loại “chờ” không được gộp chung.

Các chuyển trạng thái cần ghi cả điều kiện và bằng chứng. Ví dụ: chỉ sự kiện công bố kết quả kiểm hàng phiên bản hợp lệ mới giải phóng điều kiện “chờ kết quả nhận lại”; sự kiện quét kiện ở cửa kho không được làm việc đó.

Đối với yêu cầu gồm nhiều dòng, quy tắc tổng hợp phải rõ. Có thể có một dòng đã hoàn, một dòng đang kiểm và một dòng bị từ chối. Nếu giao diện chỉ có trạng thái “đã nhận” hoặc “đã hoàn”, người vận hành không biết phần nào còn phải xử lý.

## 6. Luồng xử lý từ bàn giao đến xác nhận tiền hoàn

1. **Mở phạm vi trả được cho phép.** Liên kết dòng đơn, số lượng dự kiến, lý do, cách giải quyết dự kiến và địa điểm nhận. Nếu cho phép đổi phương án đổi sang hoàn, lưu quyết định chuyển và người duyệt.
2. **Tiếp nhận hành trình hoàn.** Ghi kiện và vận đơn hoàn, bảng kê từng lần bàn giao. Khi đóng lại kiện hoặc thay nhãn, giữ quan hệ mã cũ–mã mới để một hàng không xuất hiện như hai lần trả độc lập.
3. **Kiểm thực tế.** Ghi số lượng ở cấp dòng, bằng chứng và ngoại lệ. Nhận một kiện không được tự điền toàn bộ số lượng dự kiến thành thực nhận.
4. **Đối chiếu kết quả giao và thu tiền.** Xác định phần đã giao, bị từ chối, đã thanh toán hoặc chưa thu. Dùng đúng lần giao có bằng chứng, không dùng trạng thái vận đơn mới nhất để thay lịch sử.
5. **Công bố kết quả và phân bổ.** Gắn phiên bản kết quả được duyệt tới dòng yêu cầu hoàn. Kiểm tra nguồn hàng, số lượng chưa sử dụng và quyền hoàn còn lại ngay khi ghi nhận phân bổ.
6. **Trình quyền hoàn.** Tính tiền theo chính sách, nêu rõ phần chờ và lý do. Chủ hàng có thể duyệt phần đạt trước nếu cấu hình cho phép; việc duyệt không được xóa ngoại lệ của phần còn lại.
7. **Thực hiện và đối soát chi.** Tạo giao dịch với mã chống thực hiện lặp, giữ chỗ số tiền, ghi kết quả từ kênh chi và xác minh giao dịch chưa rõ kết quả.
8. **Thông báo và đóng phần việc.** Gửi đúng kết quả đã xác nhận cho bên được phép xem. Chỉ đóng yêu cầu khi tất cả phần hàng và tiền liên quan đã có quyết định cuối; phần hàng vật lý còn chờ xử lý có thể tiếp tục theo một hồ sơ tác nghiệp riêng được liên kết.

Mỗi bước nên có hàng đợi công việc, người phụ trách và hạn xử lý do doanh nghiệp lựa chọn. Không đặt một thời hạn hoàn tiền chung trong đặc tả mà chưa được chủ hàng và bên vận hành thống nhất.

## 7. Xử lý dữ liệu vận hành không “sạch”

### 7.1. Quét trùng và gửi lại thông điệp

Có hai mức trùng cần phân biệt:

- **Trùng kỹ thuật:** cùng một sự kiện được gửi lại do mạng lỗi. Giữ `event_id` ổn định để không cộng thêm số lượng hoặc phát sinh quyền hoàn lần nữa.
- **Trùng nghiệp vụ:** hai thiết bị tạo hai sự kiện khác mã nhưng cùng ghi nhận một kiện hoặc cùng đơn vị hàng. Phải đối chiếu đối tượng nguồn, loại nghiệp vụ và phiên bản; không chỉ dựa vào `event_id`.

Không được loại bỏ mọi lần quét cùng mã kiện. Một kiện được quét ở kho trung chuyển rồi kho nhận hoàn là hai mốc hợp lệ. Cần phân biệt “ghi nhận mốc hành trình” với “ghi nhận số lượng thực nhận”. Chỉ mốc kiểm đếm hợp lệ mới bổ sung số lượng, và thao tác sửa phải là phiên bản điều chỉnh chứ không cộng lại như một lần nhận mới.

### 7.2. Cập nhật sai thứ tự

Mỗi sự kiện cần có thời điểm phát sinh, thời điểm hệ thống nhận, nguồn gửi và số thứ tự hoặc phiên bản trong phạm vi tác nghiệp. Không lấy thứ tự tải lên làm toàn bộ thứ tự nghiệp vụ, cũng không tin tuyệt đối đồng hồ thiết bị.

Nếu kết quả kiểm đến trước sự kiện bàn giao bao kiện, hệ thống có thể giữ ở trạng thái “chờ đủ căn cứ” và hiển thị việc cần đối chiếu. Chỉ khi chuỗi bằng chứng được xác nhận nhất quán mới dùng kết quả đó cho quyền hoàn. Khi sự kiện cũ đến muộn, nó được bổ sung vào lịch sử, không được kéo trạng thái công bố mới về trạng thái cũ hay tự ghi đè kết luận đã duyệt.

### 7.3. Mất kết nối tại kho

Thiết bị có thể cho phép lưu kiểm đếm tạm kèm mã tác nghiệp duy nhất khi mất mạng. Người vận hành cần nhìn thấy “đã lưu trên thiết bị, chưa được hệ thống xác nhận”, thay vì thấy một trạng thái giống hoàn tất trực tuyến.

Khi đồng bộ:

- Kiểm tra lại quyền thao tác, phạm vi trả và phiên bản hiện tại.
- Giữ dấu vết thời điểm phát sinh thực tế và thời điểm nhận lên máy chủ.
- Phát hiện cùng một kiện đã được thiết bị khác xử lý; đưa xung đột cho người có quyền giải quyết.
- Không khởi tạo giao dịch chi tiền chỉ từ bản ghi ngoại tuyến chưa được kiểm tra và công bố.

Nếu thiết bị gửi lại cùng gói dữ liệu nhiều lần, kết quả nghiệp vụ phải giống như nhận một lần, không tăng số lượng lẫn hạn mức hoàn.

### 7.4. Sửa kết luận sau khi đã duyệt hoặc đã chi

Không xóa kết quả kiểm hàng cũ để thay bằng một con số mới. Lưu phiên bản trước, lý do sửa, bằng chứng bổ sung, người sửa và người duyệt. Sau đó đánh giá ảnh hưởng:

| Thời điểm phát hiện sai | Cách xử lý cần đặc tả |
|---|---|
| Chưa duyệt quyền hoàn | Tính lại phần hợp lệ, giữ lịch sử thay đổi |
| Đã duyệt, chưa tạo giao dịch | Tạm chặn phần bị ảnh hưởng, yêu cầu duyệt lại |
| Giao dịch đang xử lý/chưa rõ kết quả | Xác minh trạng thái chi trước; không tự giải phóng tiền giữ chỗ |
| Tiền đã hoàn thành công | Tạo ngoại lệ tài chính để xử lý theo thẩm quyền; không đổi thành “chưa hoàn” hoặc tự thu hồi tiền |

Nếu kết luận mới làm `A` nhỏ hơn `S + R`, hệ thống phải báo vượt quyền hoàn và ngừng tạo giao dịch mới. Việc hiển thị hạn mức còn lại bằng 0 không được che mất khoản chênh lệch cần giải quyết.

## 8. Sản phẩm mẫu: giao một phần, nhận lại nhiều đợt và lệch COD

### 8.1. Dữ kiện minh họa

Đây là tình huống giả định để thiết kế quy tắc, không phải chính sách áp dụng chung. Tất cả số tiền là đồng Việt Nam. Đơn DH-240 gồm:

| Dòng đơn | Số lượng đặt | Đơn giá dùng để hoàn trong ví dụ | Thành tiền |
|---|---:|---:|---:|
| A | 3 | 200.000 | 600.000 |
| B | 2 | 120.000 | 240.000 |
| **Tổng** | **5** | | **840.000** |

Không có khuyến mại, thuế/phí tách riêng hoặc khoản hoàn trước đó. Chủ hàng cho phép hoàn từng phần sau khi kiểm hàng đạt và phê duyệt. Mỗi đơn vị được giải quyết đúng một lần, không vừa đổi vừa hoàn.

Kết quả giao:

| Kiện đi | Hàng trong kiện | Kết quả lần giao | COD thực thu theo bằng chứng |
|---|---|---|---:|
| K01 | 2 A + 1 B | Lần G01: nhận đủ | 520.000 |
| K02 | 1 A + 1 B | Lần G02: chỉ nhận 1 A, từ chối 1 B | 200.000 |

Như vậy, người mua đã nhận 3 A và 1 B, đã trả 720.000 đồng; 1 B trị giá 120.000 đồng bị từ chối và chưa thu tiền. Hệ thống phải ghi riêng phần từ chối của G02, không giữ nguyên COD phải thu 320.000 đồng cho K02 sau khi kết quả giao một phần đã được xác nhận.

Chủ hàng lập yêu cầu hoàn tiền YHT-71 cho **2 A và 1 B đã được thanh toán**, tổng đề nghị 520.000 đồng, gắn với yêu cầu trả YTL-71. Riêng 1 B bị từ chối của G02 có hồ sơ hoàn vật lý YTL-72, không nằm trong quyền hoàn tiền hàng của YHT-71.

### 8.2. Hàng về kho và cách phân bổ

| Kiện hoàn | Nguồn | Hàng thực nhận | Kết luận ban đầu | Tiền đủ điều kiện trình duyệt |
|---|---|---|---|---:|
| R01 | YTL-71 | 1 A + 1 B đã trả tiền | Đúng hàng, kiểm đạt | 320.000 |
| R02 | YTL-71 | 1 A đã trả tiền | Bao bì ngoài móp, chờ xác minh tình trạng sản phẩm | 0 |
| R03 | YTL-72 | 1 B bị từ chối, chưa thu tiền | Nhận đúng hàng hoàn từ G02 | 0 |

Kho đã nhận tổng cộng 4 sản phẩm nhưng không được suy ra quyền hoàn tiền bằng giá trị của cả 4 sản phẩm. Ban đầu chỉ kết quả R01 làm căn cứ cho 320.000 đồng; R02 còn 200.000 đồng chờ kết luận; R03 không có khoản tiền đã thu để hoàn.

Sau khi chủ hàng duyệt phần R01 và kênh chi xác nhận hoàn thành công 320.000 đồng, YHT-71 là **đã giải quyết một phần**, không phải đã hoàn tất. Nếu R02 được kiểm lại và công bố kết quả đạt, quyền hoàn lũy kế tăng lên 520.000 đồng sau khi phần này được chủ hàng phê duyệt. Phần có thể thực hiện thêm là 200.000 đồng khi không còn giao dịch giữ chỗ khác. Không tạo lại giao dịch 520.000 đồng.

Khi cả hai phần đã hoàn thành công:

```text
Tiền người mua đã trả:                   720.000
Tiền hoàn theo YHT-71:                   520.000
Tiền ứng với hàng người mua giữ lại:     200.000  (1 A)
Tiền của B bị từ chối ở G02:                   0  (chưa từng thu)
```

Các con số trên kiểm tra tính nhất quán của ví dụ, không thay thế đối soát thực tế với giao dịch chi.

### 8.3. Cùng ví dụ nhưng phát sinh lỗi dữ liệu

- R01 được quét hai lần ở cùng thao tác nhận. Nhật ký có thể giữ cả hai dấu vết quét, nhưng phiếu kiểm vẫn chỉ ghi 1 A + 1 B. Quyền hoàn ban đầu vẫn là 320.000 đồng, không thành 640.000 đồng.
- Kết quả kiểm R02 được lưu khi mất mạng. Sau đồng bộ, bản kiểm đến trước bản ghi bàn giao được tải lên muộn. Hệ thống giữ phần này chờ xác nhận chuỗi bàn giao, không tự tăng hạn mức hoàn chỉ vì đã nhận được thông điệp kiểm.
- Bảng kê tiền thu hộ xác nhận phải nộp 720.000 đồng nhưng mới có bằng chứng nộp 700.000 đồng. Chênh lệch 20.000 đồng là vụ việc đối soát COD, không phải bằng chứng người mua chỉ trả 700.000 đồng và cũng không phải lý do tự giảm YHT-71 còn 500.000 đồng.

Với chênh lệch COD, BA phải chốt chủ hàng có chặn hoàn cho phần nào, ai xác minh, chứng từ nào mở chặn và ai chịu trách nhiệm tài trợ khoản chi trong thời gian đối soát. Có thể luồng hoàn và luồng truy tìm tiền thiếu chạy song song nếu được cho phép, hoặc phần liên quan bị giữ lại. Không tự chọn một phương án bằng cách gộp hai sổ tiền làm một.

### 8.4. Sản phẩm đầu ra và ba quyết định thiết kế

Bộ đầu ra gồm bảng phân bổ dưới đây, bảng quyết định ở mục 4.3 và các tiêu chí AC01–AC15 ở mục 9. Các mã dòng kiểm sau được đặt riêng để minh họa khả năng truy vết, không thay đổi mã hồ sơ gốc.

| Dòng nhận và phiên bản | Dòng đơn / nguồn trả | Số lượng phân bổ cho YHT-71 | Quyền hoàn sau duyệt | Kết quả cuối của phần hợp lệ |
|---|---|---:|---:|---|
| R01-A/v1 | DH-240/A, YTL-71 | 1 A | 200.000 | Thuộc giao dịch chi đợt 1, đã xác nhận thành công |
| R01-B/v1 | DH-240/B, YTL-71 | 1 B | 120.000 | Thuộc cùng giao dịch chi đợt 1, không tạo thêm một khoản chi độc lập |
| R02-A/v2 | DH-240/A, YTL-71 | 1 A | 200.000 | Chỉ đưa vào chi đợt 2 sau kết luận kiểm và phê duyệt bổ sung |
| R03-B/v1 | DH-240/B, YTL-72, từ chối tại G02 | 0 | 0 | Chỉ khép hồ sơ nhận hàng vật lý, không phân bổ cho YHT-71 |
| **Tổng cho YHT-71** | **2 A + 1 B đã thanh toán** | **3 sản phẩm** | **520.000** | **Hai đợt chi 320.000 và 200.000, không còn giữ chỗ** |

1. **Phân bổ theo dòng và phiên bản, không theo tổng số kiện.** R01 và R02 cùng cấp quyền cho YHT-71 nhưng R03 không cấp quyền, dù cả ba đều đã vào kho. Phiên bản v2 của R02 thay kết luận chờ bằng kết luận đạt; không cộng thêm một lần thực nhận cho cùng sản phẩm.
2. **Tách trần được duyệt khỏi kết quả chi.** Đợt 1 thành công 320.000 đồng vẫn để yêu cầu mở vì R02 chưa có quyết định. Khi R02 được duyệt, kiểm tra lại trần còn lại trước khi giữ chỗ 200.000 đồng; không lấy tổng duyệt mới 520.000 đồng làm số chi đợt 2.
3. **Tách đối soát COD khỏi quyền của người đã trả tiền.** POD và xác nhận thu ghi 720.000 đồng là bằng chứng khoản người mua đã trả; bảng kê nộp 700.000 đồng phản ánh nghĩa vụ nộp thiếu 20.000 đồng. Hai loại chứng từ quyết định hai việc khác nhau, nên không dùng khoản thiếu nộp để tự giảm quyền hoàn.

Để khép kín nhánh ngoại lệ trong **sản phẩm mẫu này**, giả định bổ sung rằng chủ hàng đã cho phép tiếp tục hoàn khi khoản người mua trả được xác minh độc lập; chủ hàng cấp tiền hoàn trong lúc vụ việc nộp thiếu COD được đối soát riêng. Bộ phận đối soát giữ hồ sơ chênh lệch 20.000 đồng cùng người phụ trách và bảng kê nộp tiền; không coi việc hoàn xong YHT-71 là đã giải quyết khoản thiếu. Nếu chưa có chấp thuận này trong một triển khai thực tế, dòng bị ảnh hưởng phải chờ đúng quy tắc chặn, không suy diễn từ ví dụ.

Sau khi đợt 2 được xác nhận thành công và các dòng YHT-71 đều có quyết định cuối, yêu cầu này được đóng với đề nghị = duyệt = đã hoàn = 520.000 đồng, giữ chỗ = 0, phần hàng người mua giữ lại = 1 A trị giá 200.000 đồng. YTL-72 kết thúc nghiệp vụ nhận vật lý theo quy trình riêng; vụ đối soát COD vẫn mở cho đến khi có bằng chứng xử lý chênh lệch. Đây là kết thúc từng hồ sơ có liên kết, không phải đóng toàn bộ công việc chỉ vì một giao dịch đã thành công.

## 9. Tiêu chí nghiệm thu có thể kiểm thử

Các tiêu chí dưới đây áp dụng cho chính sách minh họa ở trên. Khi triển khai, thay bằng quy tắc được chủ hàng phê duyệt nhưng giữ cách diễn đạt ở cấp đối tượng và bằng chứng.

| Mã | Điều kiện và thao tác | Kết quả cần quan sát |
|---|---|---|
| AC01 | Chỉ quét nhận kiện R01, chưa công bố kiểm hàng | Không tạo quyền hoàn; hiển thị rõ còn chờ kiểm |
| AC02 | Công bố R01 đạt và liên kết đúng YTL-71, DH-240 | Đề xuất tối đa 320.000 đồng cho phần này, có truy vết tới từng dòng nhận |
| AC03 | R02 còn chờ kiểm, R01 đã hoàn thành công | YHT-71 hiển thị 320.000 đã hoàn, 200.000 còn chờ; không đánh dấu giải quyết hết |
| AC04 | Gửi lại cùng sự kiện nhận hoặc kiểm R01 | Không tăng số lượng, phân bổ hoặc số tiền; vẫn truy được lần gửi lại |
| AC05 | Hai sự kiện khác mã cùng cố nhận một đơn vị nguồn | Ngăn cộng lặp hoặc mở xung đột để xử lý; không âm thầm tạo hai quyền hoàn |
| AC06 | R03 là B chưa thu tiền ở G02 | Nhận kho thành công nhưng không đưa 120.000 đồng vào tiền hoàn YHT-71 |
| AC07 | Kết quả kiểm R02 đến trước bằng chứng bàn giao | Giữ phần thiếu căn cứ ở trạng thái chờ; bổ sung sự kiện muộn không ghi đè kết luận mới |
| AC08 | Thiết bị lưu kiểm khi mất mạng rồi đồng bộ nhiều lần | Hiển thị tình trạng đồng bộ; chỉ công bố một kết quả hợp lệ, không phát sinh chi từ bản tạm |
| AC09 | R02 được duyệt đạt sau khi R01 đã hoàn 320.000 đồng | Quyền hoàn lũy kế 520.000 đồng sau phê duyệt tiền, chỉ còn tối đa 200.000 đồng để chi mới |
| AC10 | Có giao dịch 200.000 đồng đang timeout, người dùng bấm thực hiện lại | Không tạo giao dịch chi độc lập vượt hạn mức; tra cứu/gửi lại theo cùng định danh tác nghiệp |
| AC11 | Đối soát COD thấy đã nộp thiếu 20.000 đồng | Mở ngoại lệ đúng phạm vi, áp dụng cơ chế chặn đã cấu hình; không tự sửa tiền người mua đã trả hoặc trừ vào yêu cầu |
| AC12 | Sửa kết luận sau khi tiền đã chi thành công | Giữ giao dịch thành công và kết quả cũ; tạo phiên bản, ngoại lệ và người xử lý, không xóa lịch sử |
| AC13 | Hai người đồng thời phân bổ phần R01 vào hai yêu cầu | Tổng phân bổ được chấp nhận không vượt số lượng và quyền hoàn của nguồn; một thao tác phải bị từ chối hoặc chờ xử lý |
| AC14 | Một phần hàng đã được chốt đổi sản phẩm | Không dùng lại cùng phần hàng để phát sinh hoàn tiền nếu chưa có quyết định chuyển phương án hợp lệ |
| AC15 | Kho đủ quyền công bố kiểm hàng nhưng không có quyền duyệt tiền | Kho cập nhật kết quả vật lý được, không tự phê duyệt hay thực hiện chi |

Ngoài số tiền cuối cùng, kiểm thử phải quan sát lịch sử phiên bản, nguồn chứng cứ, phần giữ chỗ, ngoại lệ còn mở và thông báo cho người vận hành. Chỉ kiểm tra một nhãn trạng thái trên màn hình là chưa đủ.

## 10. Những quyết định BA phải chốt với các bên

Trước khi bàn giao đặc tả, cần có câu trả lời nhất quán cho các câu hỏi sau:

- Nhận bao kiện, kiểm đủ và công bố kết luận là ba sự kiện riêng hay thao tác ghép? Nếu ghép, điều kiện và quyền hạn nào bảo đảm không bỏ kiểm?
- Chủ hàng cho hoàn từng phần hay yêu cầu đủ bộ? “Đủ bộ” được xác định theo dòng hàng, bộ sản phẩm hay cả yêu cầu?
- Người yêu cầu, người thụ hưởng và bên cấp tiền là ai? Tài khoản thụ hưởng đã được xác minh từ quy trình nào?
- Những điều kiện nào chặn một dòng, những điều kiện nào chặn cả yêu cầu? Ai được mở chặn và phải đính kèm bằng chứng gì?
- Cách tính tiền sau giảm giá, phí và làm tròn là gì? Dùng phiên bản chính sách tại thời điểm nào, ai phê duyệt ngoại lệ?
- Nếu hàng về sai kho, sai mã, thừa hoặc thiếu, ai giữ trách nhiệm vật lý trong lúc xác minh nguồn?
- Kết quả giao một phần và COD đã được chốt tới cấp dòng chưa? Nếu không, cần tác vụ phân bổ được kiểm soát trước khi hoàn.
- Khi thay nhãn, đóng lại kiện hoặc gom hàng, làm sao bảo toàn nguồn hàng và tránh nhận lặp?
- Giao dịch chi chưa rõ kết quả được tra cứu và giữ chỗ bao lâu theo thỏa thuận vận hành? Ai theo dõi đến khi có kết luận?
- Khi một kết luận bị sửa sau chi, ai được xử lý chênh lệch và thông báo cho bên liên quan?

Đầu ra hữu ích là một bộ liên kết gồm: sơ đồ đối tượng cấp dòng, bảng quyết định điều kiện hoàn, bảng chuyển trạng thái có bằng chứng, mẫu dữ liệu phân bổ, quyền thao tác và các ca nghiệm thu. Không chỉ có sơ đồ luồng “kho nhận hàng → tài chính hoàn tiền”.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Quét kiện về kho là chuyển yêu cầu sang được hoàn | Nhầm nhận trách nhiệm giữ hàng với kiểm hàng; hàng thiếu hoặc sai SKU vẫn được giải phóng tiền | Sai: nhận kiện → duyệt tiền. Đúng: nhận kiện → kiểm dòng → công bố kết luận → đối chiếu tiền và phê duyệt |
| 2 | Nối yêu cầu bằng một mã vận đơn hoặc SKU chung | Một vận đơn chứa nhiều kiện, cùng SKU thuộc nhiều đơn; có thể hoàn nhầm hàng của đơn khác | Lưu dòng đơn, dòng trả, dòng nhận và phiên bản trong phân bổ; kiểm tra chủ hàng và số lượng nguồn còn lại trước khi ghi |
| 3 | Hoàn 120.000 đồng cho B của R03 vì đã nhận đúng hàng | B bị từ chối tại G02 và chưa thu tiền; làm phát sinh tiền hoàn không có khoản gốc | Dùng POD giao một phần và bảng thu COD theo dòng; nhận vật lý R03 nhưng quyền hoàn tiền hàng bằng 0 |
| 4 | Lấy lần tải lên mới nhất làm kết luận hoặc cộng mọi lần quét | Mạng chập chờn tạo bản gửi lại, sự kiện cũ đến muộn ghi đè bản mới; tăng số lượng và trần sai | Chặn lặp theo mã tác nghiệp lẫn nguồn hàng; giữ lịch sử thời điểm phát sinh/tiếp nhận và phiên bản, chuyển xung đột sang chờ |
| 5 | Timeout giao dịch thì xóa giữ chỗ và tạo khoản chi khác | Chưa biết thất bại nhưng lại cho chi thêm; hai khoản có thể cùng thành công | Giữ chỗ, tra cứu cùng giao dịch và dùng định danh chống lặp; chỉ giải phóng khi có kết quả thất bại xác định |
| 6 | Trừ tiền COD thiếu nộp khỏi tiền hoàn cho người mua | Trộn tiền đã thu với tiền nhân viên đã nộp; người mua bị chịu khoản lệch nội bộ | Lập hồ sơ chênh lệch riêng; áp dụng phạm vi chặn và nguồn cấp tiền đã được phê duyệt, không tự sửa bằng chứng thực thu |
| 7 | Sửa kết quả kiểm cũ hoặc đóng cả yêu cầu khi một phần đã hoàn | Mất căn cứ truy trách nhiệm; phần hàng đang kiểm và ngoại lệ bị bỏ sót | Tạo phiên bản sửa cùng người duyệt; hiển thị đề nghị/duyệt/đã chi/giữ chỗ theo dòng và chỉ đóng khi mọi dòng có quyết định cuối |

## Bài thực hành

Bốn bài dưới đây là bốn ca độc lập; không cộng tiền, số lượng hoặc kết quả giữa các bài. Các dữ kiện mới là giả định học tập cho hàng tiêu dùng thông thường trong luồng trả đã được cho phép. Bài 2 giữ nguyên tình huống DH-240; các câu nhỏ trong bài đó cùng dùng một bộ dữ kiện.

### Bài 1. Lập phân bổ từ hai dòng nhận

Đơn DH-301 có 2 hộp X, mỗi hộp 150.000 đồng; POD xác nhận giao đủ và thu đủ 300.000 đồng, bảng kê nộp khớp. YTL-301 cho phép trả 2 X, chủ hàng cho hoàn từng phần, không có giảm giá hay phí. Kiện RH-301 chứa 2 X: dòng kiểm PX-1 có 1 X đã công bố đạt, PX-2 có 1 X còn chờ xác minh thiếu phụ kiện. Chưa có đổi hàng, quyền hoàn đã duyệt hay giao dịch chi nào.

**Yêu cầu:** Lập bảng cho hai dòng gồm nguồn đơn, số lượng thực nhận, đạt/chờ, số lượng có thể phân bổ và tiền đề xuất trình chủ hàng. Nêu trạng thái của yêu cầu sau khi chủ hàng chỉ duyệt và chi thành công phần đạt, cùng bằng chứng cần có để xử lý phần còn lại.

### Bài 2. Tính hạn mức có giao dịch chưa rõ kết quả

Xét nhánh độc lập của DH-240: YHT-71 đề nghị hoàn cho 2 A giá 200.000 đồng/sản phẩm và 1 B giá 120.000 đồng/sản phẩm đã được người mua thanh toán; không có giảm giá/phí. R01 chứa 1 A + 1 B, R02 chứa 1 A còn lại; R03 chứa 1 B bị từ chối chưa thu tiền và không thuộc quyền hoàn YHT-71. R01 đã kiểm đạt, chủ hàng đã duyệt 320.000 đồng. Hệ thống đã hoàn thành công 200.000 đồng và đang giữ chỗ 120.000 đồng cho giao dịch chưa rõ kết quả. R02 chưa được công bố kết quả kiểm. R03 đã nhận đúng hàng.

1. Số lượng hàng đã nhận vật lý có đủ để kết luận toàn bộ YHT-71 được hoàn không? Vì sao?
2. Hệ thống còn được tạo một giao dịch chi mới bao nhiêu tiền cho phần R01?
3. Nếu thông điệp nhận R01 được tải lên lần nữa với cùng mã sự kiện, những dữ liệu nghiệp vụ nào không được tăng?
4. Nếu R02 được công bố đạt và chủ hàng phê duyệt quyền hoàn tương ứng, trước khi kết quả giao dịch 120.000 đồng được xác định, hạn mức chi mới tối đa là bao nhiêu?
5. Nếu kênh chi sau đó xác nhận giao dịch 120.000 đồng thất bại chắc chắn, hạn mức chi mới tối đa là bao nhiêu, giả sử chưa có giao dịch mới nào khác?
6. Chênh lệch COD thiếu nộp 20.000 đồng có tự làm giảm quyền hoàn không?

**Đầu ra:** Trả lời lần lượt sáu câu, ghi rõ A, S, R và phép tính ở các câu về hạn mức. Giả sử không có chặn COD khác sau khi khoản thực thu đã được xác minh; không tự coi timeout là thất bại.

### Bài 3. Đối chiếu nhật ký ngoại tuyến và phiên bản

Đơn DH-302 có 1 sản phẩm Z đã giao, đã thu 180.000 đồng; YTL-302 cho phép trả Z. Không có khoản hoàn hay giữ chỗ trước đó. Nhật ký cho cùng dòng nhận PR-302 như sau; số phiên bản chỉ áp dụng trong hồ sơ kiểm PR-302.

| Bản ghi | Nguồn và nội dung | Thứ tự máy chủ nhận |
|---|---|---:|
| E-K1 | Thiết bị kho lưu ngoại tuyến kết quả kiểm v1: đạt 1 Z; chưa có bằng chứng bàn giao đã xác nhận | 1 |
| E-K1 gửi lại | Cùng mã tác nghiệp và nội dung E-K1 | 2 |
| E-BG | Biên bản bàn giao xác nhận nhận 1 Z; nghiệp vụ bàn giao xảy ra trước kiểm v1 | 3 |
| E-K2 | Người có thẩm quyền công bố v2 thay v1: 1 Z chờ xác minh sai phụ kiện, chưa đạt | 4 |
| E-K1 đến muộn | Lại gửi kết quả v1 cũ sau khi v2 đã công bố | 5 |

**Yêu cầu:** Lập kết quả xử lý sau từng bản ghi: số lượng thực nhận duy nhất, phiên bản kết luận được dùng, trạng thái chờ và số tiền được trình duyệt. Chỉ ra người phải xử lý ngoại lệ, điều kiện để thoát chờ và ít nhất hai tiêu chí nghiệm thu chống lặp/sai thứ tự. Trong bài này chỉ kết luận đã được công bố hợp lệ mới cấp quyền trình duyệt.

### Bài 4. Thiết kế quy tắc tổng hợp và trách nhiệm

Đơn DH-303 có 2 M giá 250.000 đồng mỗi sản phẩm và 1 N giá 100.000 đồng, không giảm giá/phí. POD G-31 xác nhận đã giao 2 M và thu 500.000 đồng; POD G-32 xác nhận người nhận từ chối N, thu 0. Bảng kê yêu cầu nộp 500.000 đồng, chứng từ mới xác nhận nộp 480.000 đồng. YTL-303 cho phép trả 2 M đã thanh toán; hồ sơ YTL-304 đưa N bị từ chối về kho riêng.

Hai M cùng về kiện RM-303, đã công bố kiểm đạt nhưng chủ hàng đã chốt đổi hàng cho 1 M và duyệt hoàn tiền 250.000 đồng cho M còn lại. N về RN-304 đã nhận đúng. Chưa có giao dịch chi. Chính sách đã được chủ hàng phê duyệt cho ca này: tiếp tục hoàn khi bằng chứng người mua đã trả đủ phần M được xác minh; chủ hàng cấp tiền, đối soát khoản nộp thiếu chạy riêng. Bộ phận tài chính đã xác minh điều kiện đó. Kho không có quyền duyệt chi.

**Yêu cầu:** Viết bảng phân bổ ba sản phẩm vào đổi/hoàn/nhận vật lý không hoàn; xác định A, S, R và hạn mức trước chi. Đề xuất ba trục trạng thái, người phụ trách khoản COD lệch và ít nhất bốn tiêu chí Given–When–Then, gồm chống vừa đổi vừa hoàn, chặn chi lặp, phân quyền và điều kiện đóng từng hồ sơ. Không tự ra lệnh thu hồi khoản thiếu hay bù trừ vào tiền người mua.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

### Đáp án Bài 1

| Dòng nhận | Nguồn | Thực nhận | Đạt / chờ | Có thể phân bổ để trình | Tiền đề xuất |
|---|---|---:|---|---:|---:|
| PX-1 | DH-301/X, YTL-301 | 1 X | 1 đạt / 0 chờ | 1 X | 150.000 đồng |
| PX-2 | DH-301/X, YTL-301 | 1 X | 0 đạt / 1 chờ | 0 | 0 đồng tại thời điểm này |

Trước phê duyệt, 150.000 đồng là số đề xuất, chưa phải A đã duyệt. Sau khi chủ hàng duyệt và kênh chi xác nhận phần PX-1 thành công, A = S = 150.000 đồng, R = 0; yêu cầu đã giải quyết một phần, PX-2 vẫn chờ. Cần bằng chứng kiểm phụ kiện và kết luận phiên bản được công bố cho PX-2, rồi quyết định chủ hàng về phần đó. Không ghi PX-2 bị từ chối chỉ vì chưa kiểm xong, vì chờ và không đạt là hai kết quả khác nhau.

### Đáp án Bài 2

Tại đầu bài: A = 320.000 đồng, S = 200.000 đồng, R = 120.000 đồng. Sau khi phần R02 được duyệt: A = 520.000 đồng, S và R chưa đổi. Khi giao dịch 120.000 đồng được xác nhận thất bại và giải phóng giữ chỗ: R = 0, S vẫn bằng 200.000 đồng.

1. Không. Nhận vật lý không thay thế kiểm hàng và phê duyệt. R02 đang chờ; R03 là hàng chưa thu tiền nên không tạo quyền hoàn tiền hàng.
2. Bằng 0: `320.000 - 200.000 - 120.000 = 0`. Giao dịch chưa rõ kết quả vẫn chiếm phần giữ chỗ.
3. Không tăng số lượng thực nhận, số lượng phân bổ, quyền hoàn hay số tiền chi. Có thể ghi nhận thêm dấu vết truyền lại để kiểm tra lỗi mạng.
4. Sau khi phần R02 được duyệt và không còn chặn khác, quyền hoàn lũy kế là 520.000 đồng. Hạn mức mới là `520.000 - 200.000 - 120.000 = 200.000 đồng`.
5. Sau khi xác nhận thất bại và giải phóng đúng phần giữ chỗ, hạn mức là `520.000 - 200.000 = 320.000 đồng`. Không được đồng thời coi giao dịch đó là đã thành công.
6. Không tự động. Phải giữ riêng bằng chứng người mua đã trả, nghĩa vụ nộp tiền và tiền đã nộp; xử lý việc chặn hoặc tiếp tục hoàn theo quyết định đã được cho phép.

### Đáp án Bài 3

| Sau bản ghi | Thực nhận được xác nhận, không cộng lặp | Kết luận có thể dùng để trình | Trạng thái và tiền đề xuất |
|---|---|---|---|
| E-K1 | 0 đã xác nhận; có khai báo tạm 1 Z | Chưa có bản công bố hợp lệ | Chờ xác minh chuỗi bàn giao; 0 đồng |
| E-K1 gửi lại | Không đổi | Không đổi | Giữ chờ, không tăng lượng hoặc tiền |
| E-BG | 1 Z | v1 vẫn là dữ liệu tạm, cần người có thẩm quyền kiểm tra/công bố | Chờ công bố; 0 đồng |
| E-K2 | 1 Z | v2 đã công bố: 1 Z đang chờ, 0 đạt | Chờ xác minh phụ kiện; 0 đồng |
| E-K1 đến muộn | Vẫn 1 Z | Giữ v2, v1 chỉ thêm dấu vết gửi muộn | Không lùi kết luận về v1; 0 đồng |

Một sản phẩm đã ở kho nhưng trạng thái xác nhận dữ liệu có thể chậm hơn: không diễn giải hàng tạm chưa xác nhận là kiện chưa từng đến. Quản lý kiểm hàng/chủ hàng có thẩm quyền phải đối chiếu phụ kiện và duyệt kết luận mới, có bằng chứng; không tự cho bản v1 cũ thay thế v2.

- **AC-B3.1:** Given E-K1 đã được nhận, When E-K1 gửi lại, Then không thêm dòng thực nhận hoặc quyền hoàn; nhật ký vẫn truy được lần truyền lại. Điều này ngăn mạng lỗi làm tăng số lượng.
- **AC-B3.2:** Given v2 đã công bố, When v1 đến muộn, Then v2 còn hiệu lực và tiền đề xuất không tăng; phát hiện xung đột thì chuyển đúng người xác minh. Điều này tránh dùng thứ tự tải lên thay thứ tự kết luận hợp lệ.

### Đáp án Bài 4

| Phần hàng | Phương án đã chốt | Quyền hoàn tiền hàng |
|---|---|---:|
| 1 M thứ nhất, DH-303/YTL-303 | Đổi hàng, theo dõi hồ sơ đổi có liên kết | 0 |
| 1 M thứ hai, DH-303/YTL-303 | Hoàn tiền, đã được duyệt | 250.000 đồng |
| 1 N, G-32/YTL-304 | Nhận vật lý hàng từ chối chưa thu tiền | 0 |

A = 250.000 đồng, S = 0, R = 0 nên hạn mức mới 250.000 đồng. Khi ghi nhận giao dịch đang xử lý, R tăng lên 250.000 đồng và hạn mức mới bằng 0; chỉ khi có thành công xác nhận mới chuyển tương ứng từ R sang S. Khoản nộp thiếu là 500.000 − 480.000 = 20.000 đồng, do bộ phận đối soát COD theo dõi với bên có trách nhiệm nộp và bộ phận tài chính; không phân bổ thiếu hụt này cho người mua. Có thể tiếp tục phần hoàn vì chính sách và bằng chứng cấp tiền đã được xác nhận trong đề.

Ba trục: nhận lại đã công bố, có hai M đạt; yêu cầu tiền đã duyệt 250.000 đồng rồi cập nhật theo giao dịch; giao dịch chưa tạo → đang xử lý → kết quả xác định. N và phần đổi M có hồ sơ tác nghiệp riêng, không biến thành dòng hoàn tiền chỉ để đóng chung màn hình.

- **AC-B4.1:** Given 1 M đã chốt đổi, When phân bổ lại M đó cho hoàn tiền mà không có quyết định chuyển hợp lệ, Then từ chối và nêu nguồn đã sử dụng. Nhờ vậy một phần hàng không nhận hai quyền lợi.
- **AC-B4.2:** Given đã giữ chỗ 250.000 đồng, When thao tác gửi lại hoặc tạo khoản chi khác cho cùng quyền, Then không làm tổng chi và giữ chỗ vượt A. Timeout không mở thêm hạn mức.
- **AC-B4.3:** Given tài khoản kho chỉ có quyền công bố kiểm, When tài khoản đó duyệt hoặc thực hiện chi, Then từ chối quyền và giữ nhật ký; người có quyền tài chính thực hiện theo quyết định chủ hàng.
- **AC-B4.4:** Given giao dịch 250.000 đồng đã thành công và dòng hoàn không còn phần chờ, When đóng yêu cầu hoàn tiền, Then cho đóng riêng hồ sơ tiền với S = 250.000 đồng, R = 0; hồ sơ đổi chỉ đóng theo điều kiện đổi đã được duyệt và vụ COD vẫn mở tới khi đối soát xong. Không dùng một nhãn đóng để che công việc còn lại.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao mã kiện hoàn và trạng thái vận đơn không đủ làm khóa duy nhất cho một dòng hoàn tiền?
2. Ba số “thực nhận”, “được chấp nhận làm căn cứ hoàn” và “quyền hoàn đã duyệt” khác nhau như thế nào?
3. Vì sao không nên xóa tất cả lần quét trùng mã kiện, dù phải ngăn nhận hàng lặp?
4. Khi thiết bị tải lên một bản kiểm cũ sau bản đã công bố mới hơn, căn cứ nào quyết định bản được dùng và người vận hành cần nhìn thấy gì?
5. Yêu cầu đã được đánh dấu “đã duyệt” có chứng minh tiền đã về người thụ hưởng không? Cần bằng chứng bổ sung nào?
6. Tại sao quyền công bố kết quả kiểm hàng và quyền phê duyệt tiền cần được tách, kể cả khi quy trình muốn xử lý nhanh?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Một kiện có thể chứa nhiều dòng hoặc nhiều nguồn trả, còn vận đơn không chứng minh khoản nào đã được thu và kiểm đạt. Cần nối dòng đơn, dòng trả, dòng nhận/phiên bản và lượng phân bổ để xác định đúng nguồn tiền, không suy diễn từ trạng thái toàn kiện.
2. Thực nhận là lượng hàng kho đang ghi nhận trách nhiệm; lượng được chấp nhận dựa trên kiểm và chính sách; quyền hoàn đã duyệt là trần tiền cho phần hợp lệ sau quyết định chủ hàng. Vì khác căn cứ và đơn vị đo nên không thể dùng một con số hoặc một trạng thái thay cả ba.
3. Cùng kiện được quét ở các điểm bàn giao khác nhau là lịch sử hợp lệ, không phải lần nhận tồn mới. Chỉ ngăn tác động cộng lặp của cùng sự kiện/tác nghiệp; giữ dấu vết hành trình để truy trách nhiệm qua từng bên giữ hàng.
4. Dùng phiên bản kết luận hợp lệ trong đúng phạm vi tác nghiệp, quyền công bố và chuỗi chứng cứ, không chỉ thời điểm hệ thống nhận. Hiển thị bản đang có hiệu lực, bản đến muộn và ngoại lệ cần xử lý để người kho không nhầm rằng trạng thái vừa bị lùi.
5. Không. Duyệt chỉ cho phép xử lý trong hạn mức; phải có kết quả giao dịch chi đã được xác minh, mã tham chiếu và số tiền thành công mới ghi nhận đã hoàn. Nếu chưa rõ kết quả, vẫn giữ chỗ và theo dõi đối soát.
6. Kho xác nhận sự thật vật lý, trong khi chủ hàng quyết định thương mại và tài chính xác nhận tiền. Tách quyền giúp phát hiện sai lệch và ngăn một thao tác nhận kiện tự biến thành chi tiền; có thể tổ chức hàng đợi và phê duyệt đã được cho phép để nhanh hơn nhưng không bỏ cổng kiểm soát.

</details>

## Checklist nghiệm thu

- [ ] Mỗi dòng hoàn truy được chủ hàng, dòng đơn, dòng trả, dòng nhận/phiên bản và phần tiền gốc liên quan; không chỉ có mã vận đơn.
- [ ] Kiện, vận đơn và lần giao được phân biệt; POD giao một phần chỉ cấp căn cứ cho đúng phần đã nhận và đã trả tiền.
- [ ] Quét nhận bao kiện không tự công bố kiểm hàng hoặc phê duyệt tiền; quyền kho và quyền tài chính đã kiểm thử tách biệt.
- [ ] Tổng đạt/chờ/không đạt khớp lượng thực nhận đã nhận diện; hàng thừa, sai SKU và chưa rõ nguồn nằm trong ngoại lệ riêng.
- [ ] Tổng lượng phân bổ không vượt nguồn còn lại kể cả khi hai người xử lý đồng thời; phần đã chốt đổi không tự cấp thêm hoàn tiền.
- [ ] A, S, R hiển thị riêng, bao quát các kênh và không cấp giao dịch mới vượt quyền còn lại; timeout vẫn giữ chỗ.
- [ ] Bản gửi lại, quét nghiệp vụ trùng và sự kiện đến muộn không tăng lượng hoặc lùi phiên bản; nhật ký vẫn đủ để truy vết.
- [ ] Tác nghiệp ngoại tuyến có nhãn chưa xác nhận; sau đồng bộ kiểm lại nguồn, quyền và kết luận trước khi cho trình duyệt.
- [ ] COD phải thu/thực thu/đã nộp được đối chiếu riêng; phạm vi chặn, người mở chặn và người theo dõi chênh lệch đã được chốt.
- [ ] Sửa kết luận sau duyệt/chi tạo phiên bản và ngoại lệ; đóng yêu cầu chỉ khi từng dòng có quyết định cuối, không che hồ sơ còn mở và không lộ chứng từ cho vai trò không được phép.

## Kết luận

Điểm nối đáng tin cậy không phải là “có hàng ở kho thì hoàn tiền”, mà là **mỗi phần tiền có một phần hàng, một giao dịch gốc và một chuỗi bằng chứng hợp lệ để đối chiếu**. BA cần giữ riêng nhận trách nhiệm vật lý, kết luận kiểm hàng, quyền hoàn được duyệt và kết quả chi. Khi liên kết được quản lý ở cấp dòng, có phiên bản và có kiểm soát số lượng lẫn tiền, doanh nghiệp mới xử lý được hàng về từng phần, quét lặp, dữ liệu đến muộn và lệch COD mà không đánh mất trách nhiệm qua từng lần bàn giao.

## Tài liệu tham khảo

1. [GS1 — EPCIS and CBV Implementation Guideline 2.0](https://ref.gs1.org/guidelines/epcis-cbv/2.0.0/)
   Tra cách biểu diễn sự kiện chuỗi cung ứng và phân biệt dữ liệu quan sát hành trình với dữ liệu giao dịch; dùng để rà cấu trúc bằng chứng nhận lại, không dùng để suy ra quyền hoàn tiền.
2. [Shopify — Return, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/Return)
   Tra mô hình yêu cầu trả gắn đơn và các dòng trả, cùng liên kết đến luồng hoàn, đổi và vận chuyển ngược; dùng như ví dụ đối chiếu mô hình nghiệp vụ, không coi là chính sách chung của logistics.
3. [Shopify — Refund, GraphQL Admin API](https://shopify.dev/docs/api/admin-graphql/latest/objects/Refund)
   Tra liên kết giữa hồ sơ hoàn, dòng hàng và giao dịch; tài liệu nêu rõ có hồ sơ hoàn chưa chứng minh tiền đã được trả, nên phải kiểm tra trạng thái giao dịch liên quan.

Các quy tắc phân bổ, trần A/S/R và phạm vi chặn COD trong bài là thiết kế minh họa cần chủ hàng phê duyệt, không phải quy định do các nguồn này áp đặt. Các trang “latest” có thể đổi phiên bản; khi đặc tả tích hợp cần chốt phiên bản cùng bên triển khai, còn bài học chỉ dùng để đối chiếu tác động đến nhận hàng và đối soát.
