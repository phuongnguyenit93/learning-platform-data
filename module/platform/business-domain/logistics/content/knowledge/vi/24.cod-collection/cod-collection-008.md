# Giao hàng đã thanh toán trước nhưng vận đơn vẫn hiển thị cần thu hộ

> **Trọng tâm bài học:** Xử lý mâu thuẫn giữa khoản người mua đã thanh toán và chỉ thị thu hộ còn hiển thị trên vận đơn, bằng cách nối bằng chứng dòng tiền với đúng phạm vi hàng và phiên bản chỉ thị. **Nguyên tắc cốt lõi:** Không thu thêm hoặc tự bỏ COD theo một màn hình hay ảnh chụp đơn lẻ; mọi thay đổi phải có thẩm quyền, giữ nguyên lịch sử thực thu và tách kết quả giao hàng khỏi kết quả tiền.

## Mục tiêu học tập

- Phân biệt thanh toán của đơn hàng, nghĩa vụ thu trên vận đơn, kiện được bàn giao và kết quả từng lần giao.
- Xác định bằng chứng, phạm vi phân bổ và vai trò có quyền chấp nhận điều chỉnh COD.
- Tính số còn phải thu và số thu vượt mà không khấu trừ hai lần khoản trả trước.
- Thiết kế quy tắc xử lý quét trùng, phiên bản sai thứ tự, biên nhận đến muộn và mất kết nối tại điểm giao.
- Kiểm chứng POD, nhật ký quét, biên nhận và bảng kê COD bằng tiêu chí nghiệm thu quan sát được.

Một người nhận đưa bằng chứng đã trả tiền cho chủ hàng, trong khi ứng dụng giao nhận vẫn yêu cầu thu COD. Nếu nhân viên thu thêm ngay theo màn hình, khách có thể bị thu hai lần. Nếu nhân viên tự xóa COD theo ảnh chụp của khách, đơn vị vận chuyển có thể giao hàng mà chưa có chỉ thị hợp lệ, đồng thời thiếu căn cứ đối soát với chủ hàng.

Bài học này phân tích cách xác minh mâu thuẫn, điều chỉnh nghĩa vụ thu hộ và tiếp tục giao hàng có kiểm soát. Phạm vi là hàng hóa thông thường, thanh toán hợp pháp, người có thẩm quyền và sổ sách minh bạch. Các mã, số tiền, thời hạn và quy tắc trong ví dụ là giả định học tập, không đại diện cho quy trình của một hãng vận chuyển cụ thể.

## 1. Hiểu đúng mâu thuẫn trước khi xử lý

Thông báo “đã thanh toán” và trường “COD cần thu” trả lời hai câu hỏi khác nhau:

- **Thanh toán của đơn hàng:** người mua đã trả khoản nào, trả cho ai, giao dịch có được bên nhận tiền xác nhận hay chưa?
- **Chỉ thị thu hộ trên vận đơn:** đơn vị vận chuyển hiện được chủ hàng yêu cầu thu khoản nào khi giao, chỉ thị nào đang có hiệu lực?

Một bên có tiền không làm bên kia tự động biết và thay đổi chỉ thị. Ngược lại, COD bằng không trên vận đơn chỉ cho biết không phải thu COD theo chỉ thị hiện hành; nó không chứng minh người mua đã thanh toán. COD có thể bằng không vì chủ hàng cho trả sau, miễn thu hoặc chuyển nghĩa vụ sang kênh khác theo thỏa thuận.

BA cần tách ba sự thật có thể cùng tồn tại:

| Sự thật | Ví dụ | Điều chưa thể kết luận |
|---|---|---|
| Người mua đã trả tiền hàng | Chủ hàng xác nhận nhận đủ 1.200.000 đồng | Phí giao hàng 30.000 đồng cũng đã trả |
| Chủ hàng đã gửi yêu cầu bỏ thu hộ | Yêu cầu điều chỉnh có mã và người phê duyệt | Yêu cầu đã được chấp nhận, thiết bị giao hàng đã nhận bản mới |
| Thiết bị còn hiển thị COD cũ | Nhân viên đang dùng dữ liệu tải lúc đầu ca | Chủ hàng chưa nhận tiền, hoặc được phép tiếp tục thu số cũ |

Mục tiêu nghiệp vụ là xác định **số tiền hợp lệ còn phải thu tại lần giao này**, không phải làm mọi màn hình cùng hiện một nhãn “đã thanh toán”.

## 2. Xác định đúng đối tượng bị ảnh hưởng

Không dùng mã đơn hàng thay cho mọi đối tượng trong chuỗi giao nhận.

| Đối tượng | Vai trò trong tình huống | Sai sót nếu nhầm lẫn |
|---|---|---|
| Đơn hàng | Ghi nhận thỏa thuận mua bán, các dòng hàng và khoản thanh toán của người mua | Áp một khoản trả trước của một dòng hàng cho toàn bộ đơn |
| Kiện hàng | Đơn vị đóng gói và quét bàn giao thực tế | Nhân đôi nghĩa vụ COD vì một vận đơn có hai kiện |
| Vận đơn | Gắn dịch vụ vận chuyển, bên trả phí và chỉ thị thu hộ của lô hàng được nhận vận chuyển | Chỉ sửa một vận đơn khi đơn hàng đã tách thành nhiều vận đơn |
| Lần giao | Một lần thực hiện giao tại thời điểm cụ thể, có người giao, kết quả và bằng chứng | Dùng kết quả lần trước để kết luận lần sau đã thu hoặc đã giao |
| Giao dịch thanh toán | Một dòng tiền có mã riêng, người trả, bên nhận, số tiền, đơn vị tiền tệ và trạng thái | Tính một giao dịch được gửi lại nhiều lần thành nhiều khoản trả trước |
| Chỉ thị điều chỉnh COD | Quyết định có thẩm quyền về việc còn thu bao nhiêu, phạm vi và thời điểm hiệu lực | Xem tin nhắn khách gửi là lệnh sửa nghĩa vụ thu hộ |

Quan hệ thực tế phải được tra cứu từ dữ liệu. Một đơn có thể tách thành nhiều kiện hoặc nhiều vận đơn; một vận đơn có thể trải qua nhiều lần giao. Không mặc định mỗi lần quét mã là một khoản phải thu mới.

**Quy tắc phân bổ bắt buộc:** khoản thanh toán và chỉ thị điều chỉnh phải chỉ rõ phạm vi: toàn đơn, các dòng hàng, các vận đơn hay một phần nghĩa vụ cụ thể. Nếu có nhiều vận đơn, phải biết khoản nào đã phân bổ cho từng vận đơn, còn bao nhiêu chưa phân bổ và khoản nào đã được thu trước đó. Tổng phân bổ không được vượt số tiền thực sự được chấp nhận để phân bổ.

## 3. Xác minh bằng chứng và quyền thay đổi COD

### 3.1. Không coi ảnh chuyển khoản là quyết định cuối cùng

Ảnh chụp do người nhận cung cấp là đầu mối tra soát. Ảnh có thể thiếu mã tham chiếu, không thể hiện đúng bên nhận, liên quan đơn khác hoặc chỉ cho biết lệnh chuyển đang được xử lý. Nhân viên ghi nhận thông tin cần thiết, nhưng không tự chuyển nghĩa vụ thu hộ sang bằng không chỉ dựa trên ảnh.

Quy trình học tập trong bài sử dụng ba lớp căn cứ:

1. **Bằng chứng dòng tiền:** xác nhận giao dịch từ nguồn mà bên nhận tiền đã thỏa thuận sử dụng để đối soát. Phải phân biệt giao dịch khởi tạo, chờ xử lý, thất bại và giao dịch được chấp nhận làm căn cứ thanh toán. Trạng thái đủ điều kiện sử dụng phải được quy định theo kênh thanh toán cụ thể.
2. **Đối chiếu phạm vi:** giao dịch khớp người mua hoặc tham chiếu hợp lệ, đúng đơn, đúng tiền tệ và đúng khoản hàng/phí. Một khoản tiền chưa xác định thuộc đơn nào chưa đủ để bỏ COD cho đơn đang giao.
3. **Chỉ thị có thẩm quyền:** chủ hàng hoặc vai trò được ủy quyền hợp lệ xác nhận điều chỉnh, hệ thống vận chuyển chấp nhận và ban hành phiên bản mới. Nếu hợp đồng cho phép điều chỉnh tự động từ nguồn thanh toán, quyền đó phải được cấu hình và truy vết, không suy ra từ một thông báo bất kỳ.

### 3.2. Phân công trách nhiệm rõ ràng

| Vai trò | Trách nhiệm | Giới hạn |
|---|---|---|
| Người nhận | Cung cấp tham chiếu giao dịch, xác nhận khoản đã trả | Không tự sửa chỉ thị thu hộ của chủ hàng |
| Nhân viên giao nhận | Ghi nhận mâu thuẫn, giữ hàng và tiền theo quy trình, thực hiện chỉ thị hợp lệ | Không sửa tiền đã thu thành chưa thu; không tự đánh dấu thanh toán trước |
| Điều phối hoặc bộ phận hỗ trợ | Mở hồ sơ ngoại lệ, kiểm tra phạm vi, liên hệ đầu mối đã được chỉ định | Không phê duyệt thay đổi ngoài hạn mức được giao |
| Chủ hàng hoặc người được ủy quyền | Xác nhận khoản đã nhận và yêu cầu điều chỉnh phù hợp | Phải xác định rõ vận đơn và số tiền, không chỉ nói “khách trả rồi” |
| Bộ phận đối soát | Đối chiếu giao dịch, chỉ thị, biên nhận và bảng kê; xử lý khoản lệch | Không dùng sửa trạng thái giao hàng để che khoản lệch tiền |
| Người phê duyệt ngoại lệ | Cho phép phương án thuộc quyền đã được xác định | Phê duyệt phải có danh tính, căn cứ, phạm vi và dấu thời gian |

Không có đủ xác nhận thì kết luận là **chưa xác định được chỉ thị mới**, không kết luận khách nói sai. Tạm giữ bước hoàn tất có rủi ro, ghi lý do và chuyển đúng đầu mối xử lý.

## 4. Mô hình dữ liệu tối thiểu để BA làm rõ

Tên trường dưới đây là gợi ý để thống nhất nghĩa, không phải thiết kế kỹ thuật bắt buộc.

| Nhóm | Dữ liệu cần có | Mục đích vận hành |
|---|---|---|
| Liên kết | Mã đơn, mã vận đơn, danh sách kiện, mã lần giao | Xác định hàng, tiền và bằng chứng thuộc lần xử lý nào |
| Chỉ thị gốc | COD tiền hàng, phí được phép thu tại cửa, bên trả từng loại phí, tiền tệ | Biết chính xác yêu cầu trước điều chỉnh |
| Thanh toán trước | Mã giao dịch, bên nhận tiền, số tiền xác nhận, trạng thái đủ điều kiện, khoản được phân bổ | Tránh khấu trừ nhầm tiền hoặc khấu trừ hai lần |
| Điều chỉnh | Mã yêu cầu, số tiền trước/sau, lý do, phạm vi, người yêu cầu/phê duyệt, thời điểm hiệu lực, phiên bản | Truy vết việc thay đổi nghĩa vụ thu hộ |
| Đồng bộ | Phiên bản tại máy chủ, phiên bản tại thiết bị, thời điểm tải, xác nhận nhận bản mới | Nhận biết màn hình cũ và quyết định có thể giao tiếp hay không |
| Thu tại cửa | Mã biên nhận, khoản thu, hình thức thu, người thực thu, thời điểm, trạng thái nộp tiền | Phân biệt đã thu của khách với đã nộp về đơn vị vận chuyển |
| Kết quả giao | Kiện giao thực tế, kiện còn lại, lý do, bằng chứng giao hàng (POD) | Không biến điều chỉnh COD thành bằng chứng đã giao đủ |
| Ngoại lệ | Mã hồ sơ, trạng thái xác minh, người phụ trách, hạn xử lý, kết luận | Theo dõi việc chưa xử lý xong qua các lần bàn giao |

Chỉ lưu dữ liệu cần cho đối chiếu và truy vết, giới hạn quyền xem thông tin thanh toán. Không yêu cầu người nhận đưa mật khẩu, mã xác thực hay toàn bộ lịch sử tài khoản.

### Các trục trạng thái độc lập

Có thể biểu diễn độc lập như sau:

```text
Trạng thái giao nhận:
Đang đi giao → Giao một phần / Giao đủ / Chưa giao được

Trạng thái chỉ thị thu hộ:
Đang hiệu lực → Có mâu thuẫn, chờ xác minh
               → Chỉ thị mới đã được chấp nhận
               → Thiết bị đã xác nhận phiên bản mới

Trạng thái dòng tiền:
Chưa thu tại cửa / Đã thu tại cửa / Đã nộp / Đã đối soát
Kèm hồ sơ hoàn trả nếu phát sinh thu trùng
```

Đơn đã trả trước vẫn có thể chưa giao được. Hàng đã giao đủ vẫn có thể còn hồ sơ thu trùng chưa hoàn. Hoàn tất giao nhận không tự đóng ngoại lệ tài chính.

## 5. Quy tắc tính số tiền còn phải thu

Cần chọn một quy ước thống nhất để tránh vừa dùng số COD đã điều chỉnh, vừa trừ lại khoản thanh toán trước.

Trong mô hình học tập này:

- `C`: tổng nghĩa vụ thu tại cửa hiện hành cho phạm vi vận đơn, **đã bao gồm** các điều chỉnh được chấp nhận do thanh toán trước, giảm thu hoặc thay đổi bên trả phí.
- `T`: tiền đã thực thu tại cửa và được phân bổ vào nghĩa vụ đó. Mỗi biên nhận chỉ tính một lần; tiền người mua trả trực tiếp cho chủ hàng không nằm trong `T`.
- `R = max(0, C - T)`: số còn phải thu, chỉ được dùng khi không có mâu thuẫn đang chờ xử lý.
- `X = max(0, T - C)`: số thu vượt nghĩa vụ hiện hành cần đưa vào hồ sơ xử lý. Không tự coi `X` là khoản đã hoàn.

Nếu nghĩa vụ thay đổi sau khi đã thu tiền, phải xác định tác động với từng khoản thu và hồ sơ hoàn/điều chỉnh tương ứng. Không xóa biên nhận cũ để làm công thức ra số đẹp.

Ví dụ độc lập:

| Tình huống | Chỉ thị hiện hành `C` | Đã thu tại cửa `T` | Còn thu `R` | Diễn giải |
|---|---:|---:|---:|---|
| Toàn bộ tiền hàng và phí đã được điều chỉnh khỏi thu tại cửa | 0 | 0 | 0 | Không thu thêm nếu chỉ thị mới đã có hiệu lực |
| Chỉ tiền hàng đã trả trước, vẫn thu phí giao hàng | 30.000 | 0 | 30.000 | Màn hình phải ghi rõ đây là phí, không phải tiền hàng |
| Đã có biên nhận thu phí ở lần giao trước | 30.000 | 30.000 | 0 | Lần giao sau không thu lại cùng khoản phí |
| Đã thu 1.230.000 rồi mới có điều chỉnh hợp lệ về 0 | 0 | 1.230.000 | 0 | Có `X = 1.230.000`, phải mở xử lý thu trùng, chưa thể kết thúc tài chính |

Không dùng riêng tổng tiền của đơn để tính `R` cho từng vận đơn. Với giao một phần, phải có quy tắc phân bổ được phê duyệt cho phần giao, khoản được thu ngay và khoản để lại. Nếu chính sách chưa quy định, BA ghi nhận khoảng trống cần quyết định, không tự chia đều theo số kiện.

## 6. Luồng xử lý từ lúc phát hiện đến tiếp tục giao

Sơ đồ dưới đây mô tả nhánh có mâu thuẫn COD. Bước xác nhận phiên bản chỉ áp dụng sau khi chỉ thị được chấp nhận; không đồng nhất việc nhận yêu cầu với việc đã được phép giao không thu.

```mermaid
flowchart TD
    A["Quét kiện và xác định vận đơn, lần giao"] --> B["Phát hiện thông tin trả trước trái với COD hiển thị"]
    B --> C["Mở ngoại lệ, giữ nguyên hàng và chưa thu thêm"]
    C --> D["Đối chiếu giao dịch, khoản hàng và phí"]
    D --> E{"Đủ căn cứ và đúng thẩm quyền?"}
    E -->|Chưa| F["Chờ xác minh, ghi người giữ hàng và đầu mối xử lý"]
    F --> D
    E -->|Có| G["Chấp nhận chỉ thị điều chỉnh và phiên bản mới"]
    G --> H{"Thiết bị xác nhận đúng bản hiện hành?"}
    H -->|Chưa| F
    H -->|Có| I["Giao đúng kiện, ghi POD và thực thu đúng chỉ thị"]
    I --> J["Đối chiếu nhật ký, biên nhận và bảng kê COD"]
    J --> K{"Còn khoản lệch hoặc việc chưa xử lý?"}
    K -->|Có| L["Giữ hồ sơ riêng có người phụ trách, không xóa lịch sử"]
    K -->|Không| M["Đóng ngoại lệ có bằng chứng"]
```

### Bước 1: Nhận diện đúng lần giao

Nhân viên quét kiện và kiểm tra vận đơn, mã lần giao, người nhận và số tiền đang hiển thị. Quét mã chỉ xác nhận thao tác với đúng đối tượng; không xác nhận khách đã trả tiền. Khi có thông tin trả trước mâu thuẫn, mở hồ sơ ngoại lệ gắn với lần giao đó.

### Bước 2: Ngăn thao tác gây thu trùng hoặc giao không đủ căn cứ

Hiển thị cảnh báo mâu thuẫn và tạm chặn hoàn tất quy trình “giao và thu theo số cũ”. Chưa thu thêm trong lúc xác minh, chưa tự chuyển thành đã giao. Nếu cần chuyển sang luồng giao không thu, phải nhận được quyết định hợp lệ theo quy trình bên dưới.

Trong thời gian chờ, xác định rõ ai giữ hàng và hàng ở đâu. Nếu không thể tiếp tục chờ tại địa chỉ, ghi “chưa hoàn tất do chờ xác minh COD” hoặc lý do tương ứng trong bộ mã đã duyệt. Không ghi khách từ chối thanh toán nếu khách đang yêu cầu kiểm tra một khoản có tranh chấp.

### Bước 3: Xác minh khoản thanh toán và phạm vi

Đầu mối xử lý kiểm tra tham chiếu thanh toán, bên nhận, số tiền, trạng thái và phân bổ. Xác định khách đã trả tiền hàng, phí giao, phụ phí nào; khoản nào chưa được xác nhận. Nếu đơn có nhiều vận đơn, liệt kê rõ vận đơn cần đổi và những vận đơn không bị tác động.

### Bước 4: Nhận và chấp nhận chỉ thị điều chỉnh

Người có thẩm quyền gửi yêu cầu cụ thể, chẳng hạn: “VD-820 giảm COD từ 1.230.000 đồng xuống 0 đồng; chủ hàng chịu phí vận chuyển 30.000 đồng; áp dụng trước khi thu tại cửa; giao dịch PT-820 đã được xác nhận”. Hệ thống kiểm tra quyền, phiên bản, biên nhận đã có và hồ sơ liên quan trước khi chấp nhận.

Đối với giả định này, tiền khách trả chủ hàng và phí chủ hàng trả đơn vị vận chuyển là hai quan hệ đối soát riêng. Đưa COD về 0 không xóa khoản phí vận chuyển mà chủ hàng còn phải thanh toán theo thỏa thuận.

### Bước 5: Xác nhận nhân viên đang dùng đúng chỉ thị

Ứng dụng tải phiên bản mới và phản hồi đã nhận. Màn hình hiển thị số còn thu, các thành phần hàng/phí và mã điều chỉnh tham chiếu. Không chỉ đổi một dòng chữ trong khi nút thu tiền hoặc phiếu giao vẫn dùng số cũ.

Tại thời điểm xác nhận kết quả giao, hệ thống kiểm tra lại phiên bản mà thao tác dựa vào. Nếu đã có chỉ thị mới hơn, phải yêu cầu tải lại hoặc chuyển ngoại lệ; không âm thầm nhận một kết quả có số tiền cũ.

### Bước 6: Giao hàng và ghi nhận bằng chứng thực tế

Nhân viên thực hiện giao theo phạm vi được phép, ghi kiện nào giao thành công, kiện nào chưa giao và bằng chứng tương ứng. COD bằng 0 thì không phát sinh biên nhận thu tiền giả trị giá bằng số COD cũ; ghi nhận “không thu tại cửa theo chỉ thị…” thay vì “đã thu tiền mặt”.

### Bước 7: Đối soát cuối ca và đóng hồ sơ

Kiểm tra vận đơn, phiên bản chỉ thị, POD, nhật ký thu và bảng kê COD. Chỉ đóng ngoại lệ khi đã xác định được kết quả tiền và kết quả hàng, hoặc đã tách phần việc còn mở sang hồ sơ có người chịu trách nhiệm. Việc khách không phải trả thêm chưa đủ chứng minh tiền đã được hoàn hoặc chủ hàng đã được quyết toán.

## 7. Sản phẩm mẫu: xử lý vận đơn còn COD cũ từ đầu đến cuối

### Dữ kiện

Đơn `DH-820` gồm hai kiện `K-820-A` và `K-820-B`, cùng vận đơn `VD-820`. Tiền hàng là 1.200.000 đồng, phí vận chuyển là 30.000 đồng. Chỉ thị ban đầu yêu cầu thu tại cửa tổng 1.230.000 đồng, một nghĩa vụ cho cả vận đơn, không phải 1.230.000 đồng cho mỗi kiện.

Trong tình huống này, chủ hàng có quyền yêu cầu điều chỉnh COD, đồng ý thu cả tiền hàng và phí từ người mua qua kênh của mình, đồng thời chịu trách nhiệm trả phí vận chuyển cho đơn vị giao nhận. Chỉ thị mới được áp dụng sau khi đơn vị vận chuyển chấp nhận. Chưa có khoản thu nào tại cửa và chưa giao kiện nào.

| Thời điểm minh họa | Sự kiện | Cách hiểu nghiệp vụ |
|---|---|---|
| 08:30 | Thiết bị tải chỉ thị phiên bản 17, COD 1.230.000 đồng | Đây là dữ liệu hợp lệ tại thời điểm tải |
| 08:45 | Chủ hàng xác nhận giao dịch `PT-820` đủ 1.230.000 đồng thuộc đúng đơn | Có căn cứ dòng tiền, chưa chứng minh thiết bị đã biết |
| 08:48 | Yêu cầu `DC-820` được chấp nhận, tạo phiên bản 18, COD 0; phí chuyển sang chủ hàng trả | Chỉ thị hiện hành tại máy chủ đã thay đổi |
| 09:00 | Lần giao `LG-820-1`; thiết bị mất kết nối vẫn hiện phiên bản 17 | Không được dùng sự cũ của màn hình để thu thêm |
| 09:04 | Nhân viên báo mâu thuẫn; đầu mối kiểm tra hồ sơ | Hàng chưa được ghi giao thành công, chưa phát sinh thu tiền |
| 09:08 | Có kết nối lại, thiết bị nhận phiên bản 18 | Nhân viên nhìn thấy số cần thu 0 và mã điều chỉnh |
| 09:12 | Cả hai kiện được giao; có POD gắn `LG-820-1` | Ghi giao đủ, không thu tại cửa theo phiên bản 18 |

### Kết quả cần thể hiện trên các chứng từ

- Nhật ký quét giữ nguyên các lần quét thực tế. Không xóa quét lúc 09:00 để che việc thiết bị từng dùng bản cũ.
- POD ghi đủ hai kiện đã nhận và lần giao tương ứng. POD chứng minh kết quả bàn giao hàng, không thay xác nhận thanh toán của chủ hàng.
- Nhật ký COD ghi số tiền thực thu tại cửa bằng 0, lý do và chỉ thị phiên bản 18. Không ghi 1.230.000 đồng là tiền nhân viên đã thu hoặc đã nộp.
- Bảng kê COD thể hiện nghĩa vụ thu sau điều chỉnh 0 và thực thu 0, kèm liên kết `DC-820` nếu mẫu có phần điều chỉnh. Nghĩa vụ phí 30.000 đồng của chủ hàng được theo dõi ở đối soát phí, không cộng thành tiền mặt nhân viên phải nộp.
- Giao dịch `PT-820` thuộc luồng người mua trả chủ hàng. Nó không xuất hiện như một lần thu COD thứ hai của đơn vị vận chuyển.

Điểm quyết định là **chỉ thị phiên bản 18 hợp lệ và thiết bị đã nhận đúng**, không phải riêng việc khách trình ảnh chụp hay việc nhân viên quét lại kiện.

### Sản phẩm đầu ra: hồ sơ quyết định và tiêu chí chấp nhận

| Thành phần hồ sơ hoàn chỉnh | Giá trị/kết quả của tình huống |
|---|---|
| Phạm vi | Đơn `DH-820`, vận đơn `VD-820`, hai kiện A/B, lần giao `LG-820-1` |
| Căn cứ thay đổi | Giao dịch `PT-820` đã được chủ hàng xác nhận, yêu cầu `DC-820` được chấp nhận; có danh tính và quyền của người yêu cầu/phê duyệt |
| Nghĩa vụ và thực thu | Bản 18: `C = 0`; không thu tại cửa nên `T = 0`, `R = 0`, `X = 0`; khoản 1.230.000 đồng trả chủ hàng không cộng vào `T` |
| Hàng và bằng chứng | Giao đủ hai kiện; POD gắn đúng lần giao và nhật ký quét còn nguyên; không tạo biên nhận tiền mặt cho khoản chủ hàng nhận |
| Đối soát | Bảng kê COD: nghĩa vụ 0, thực thu 0, tham chiếu `DC-820`; phí 30.000 đồng do chủ hàng trả được theo dõi riêng |
| Điều kiện đóng | Xác nhận thiết bị dùng bản 18, hàng và tiền khớp chứng từ, không còn ngoại lệ chưa có người phụ trách |

Bộ quy tắc nghiệm thu cho hồ sơ này:

1. **Given** thiết bị còn bản 17 và đã xuất hiện mâu thuẫn trả trước, **When** nhân viên yêu cầu hoàn tất giao/thu theo số 1.230.000 đồng, **Then** không chấp nhận hoàn tất theo số cũ; giữ trạng thái chờ và ghi người giữ hàng. Lý do là bản đang hiển thị chưa đủ để giải quyết mâu thuẫn.
2. **Given** `DC-820` hợp lệ đã được chấp nhận và thiết bị xác nhận bản 18, **When** cả hai kiện được bàn giao có POD, **Then** ghi giao đủ, không thu tại cửa và không tạo khoản tiền mặt phải nộp. Phí do chủ hàng trả vẫn nằm ở đối soát phí.
3. **Given** đã hoàn tất theo bản 18, **When** cùng sự kiện hoàn tất được gửi lại hoặc bản 17 đến muộn, **Then** không nhân đôi kết quả giao và không khôi phục COD cũ; vẫn lưu dấu lần gửi lại để truy vết.
4. **Nhánh biên độc lập:** nếu sau khi nhận bản 18 chỉ giao được kiện A, **Then** kết quả là giao một phần, kiện B vẫn có người giữ và vị trí; `C = T = R = 0` không thay đổi nếu không có chỉ thị khác. Lần giao B phải lập POD riêng và kiểm tra chỉ thị hiện hành, không tự tạo lại tiền hàng.

Ba điểm phân tích thiết kế:

- **Tách quyết định khỏi bằng chứng đầu vào:** giao dịch xác nhận là căn cứ, còn chỉ thị được chấp nhận mới đổi nghĩa vụ. Cách tách này ngăn ảnh chụp hoặc yêu cầu chưa duyệt trở thành lệnh giao không thu.
- **Ràng buộc phiên bản tại thời điểm hoàn tất:** tải dữ liệu đầu ca không đảm bảo dữ liệu còn hiện hành tại cửa. Kiểm tra lại bản dùng để xác nhận giúp ngăn thu theo số cũ khi thay đổi xảy ra giữa ca.
- **Tách sổ hàng, sổ COD và đối soát phí:** POD chứng minh hai kiện đã giao; bảng kê COD chứng minh không có thu tại cửa; phí chủ hàng trả là nghĩa vụ khác. Nhờ vậy không quy tiền chủ hàng nhận thành tiền nhân viên đang giữ.

## 8. Các nhánh ngoại lệ phải có quy tắc riêng

### 8.1. Chỉ trả tiền hàng, chưa trả phí

Khách đã trả 1.200.000 đồng nhưng chủ hàng không nhận phần phí 30.000 đồng, và người nhận vẫn là bên trả phí theo chỉ thị được duyệt. Sau xác minh, COD tiền hàng có thể về 0 nhưng khoản thu tại cửa vẫn là 30.000 đồng. Màn hình và chứng từ cần tách rõ hai thành phần. Không yêu cầu khách trả lại cả 1.230.000 đồng, cũng không tự miễn phí.

### 8.2. Giao một phần hoặc nhiều lần giao

Nếu chỉ giao `K-820-A`, phải ghi chính xác `K-820-B` chưa giao. Việc đơn đã trả trước đủ không cho phép đánh dấu giao đủ. Chỉ thị COD bằng 0 có phạm vi toàn vận đơn vẫn phải được tra cứu ở lần giao kiện còn lại; không tạo lại tiền hàng phải thu vì mở lần giao mới.

Nếu chỉ thanh toán trước cho phần hàng A, cần biết giá trị đã phân bổ cho A và quy tắc thu cho B. Phí thu một lần phải được đánh dấu đã thu theo biên nhận để lần giao sau không thu lại. Hàng chưa giao hoặc trả về có thể tạo nghĩa vụ hoàn tiền theo thỏa thuận mua bán, nhưng không được tự biến khoản đã trả chủ hàng thành khoản đơn vị vận chuyển đang giữ.

### 8.3. Quét trùng và thông báo thanh toán trùng

Quét cùng kiện hai lần không tạo hai kiện được giao và không nhân đôi COD. Gửi lại cùng mã giao dịch hoặc mã điều chỉnh không làm giảm nghĩa vụ lần thứ hai. Dấu vết lần gửi lại vẫn có thể được lưu phục vụ vận hành, nhưng tác động nghiệp vụ chỉ áp dụng một lần.

Phải phân biệt “lặp lại cùng sự kiện” với “hai khoản thanh toán thật có mã khác nhau”. Trường hợp sau cần xác minh thu dư, không được tự bỏ một khoản để khớp số dự kiến.

### 8.4. Cập nhật sai thứ tự

Thiết bị nhận phiên bản 18 trước, sau đó nhận lại phiên bản 17 do chậm đường truyền. Không cho số cần thu quay về 1.230.000 đồng. Việc quyết định phiên bản hiện hành phải dựa trên chuỗi điều chỉnh đã được chấp nhận, không chỉ dựa vào đồng hồ trên thiết bị.

Một biên nhận thực thu gửi muộn cũng không được bỏ qua vì COD hiện đã bằng 0. Phải đưa tiền đã thu vào đối soát và mở xử lý thu trùng nếu phù hợp. Sự kiện đến muộn là dữ kiện cần xử lý, không phải lý do xóa lịch sử.

### 8.5. Mất kết nối ngay tại điểm giao

Không mặc định dữ liệu lưu trên thiết bị còn đúng khi đã xuất hiện mâu thuẫn. Trong quy trình học tập này, trường hợp có mâu thuẫn COD phải kết nối lại để xác minh chỉ thị trước khi hoàn tất giao theo luồng thông thường.

Nếu đơn vị có luồng ngoại lệ qua đầu mối điều phối được ủy quyền, BA phải làm rõ: cách xác thực đầu mối, mã phê duyệt, vận đơn và lần giao áp dụng, số còn thu, thời hạn, bằng chứng lưu tạm và cách đối soát sau khi kết nối lại. Không đủ căn cứ thì tạm dừng, bảo quản hàng và ghi lý do. Một cuộc gọi không xác định người có quyền không thay cho chỉ thị hợp lệ.

### 8.6. Nhân viên đã thu thêm trước khi phát hiện

Giữ nguyên biên nhận, số tiền, người giữ tiền và dấu thời gian thực tế. Mở hồ sơ thu trùng, xác định hai bên nhận tiền, khoản nào cần hoàn và ai có trách nhiệm hoàn. Không trừ âm COD của vận đơn khác, lấy tiền ca sau bù vào hoặc ghi khách chưa trả để che khoản thu.

Bên có trách nhiệm hoàn trả thực hiện theo phê duyệt và kênh phù hợp. Trạng thái phải phân biệt “đã yêu cầu hoàn”, “đã phê duyệt”, “đã thực hiện” và “đã có xác nhận hoàn theo tiêu chí của kênh”. Chỉ kết luận đã hoàn khi có bằng chứng tương ứng. Nếu nhân viên hoàn trực tiếp theo quy trình được phép, phải có chứng từ và ghi rõ tác động đến tiền đang giữ, không xóa thu ban đầu.

### 8.7. Thanh toán trước bị đảo hoặc xác định nhầm đơn

Đây là ngoại lệ mới, không sửa ngược lịch sử thành “khách chưa từng thanh toán”. Ghi nhận sự kiện đảo/đính chính và chuyển người có thẩm quyền quyết định nghĩa vụ còn lại. Nếu hàng đã giao, không mở lại COD trên một lần giao đã kết thúc để giả định nhân viên còn có thể thu. Khoản phải thu tiếp theo cần một phương án hợp lệ riêng và có người phụ trách.

## 9. Đối soát tiền khi kết thúc ca giao

Có hai câu hỏi riêng:

1. **Đúng nghĩa vụ với vận đơn chưa?** So sánh số cần thu theo chỉ thị hiệu lực, các điều chỉnh và thực thu đã phân bổ.
2. **Đúng tiền nhân viên đang giữ chưa?** So sánh tiền mặt thực thu, tiền đã hoàn hợp lệ và tiền đã nộp, không trộn với tiền khách trả trực tiếp cho chủ hàng hoặc trả qua kênh số không do nhân viên giữ.

Trong một ca giả định không có tiền đầu ca và không có dòng tiền khác:

```text
Tiền mặt còn phải bàn giao cuối ca
= Tiền mặt đã thực thu từ khách
- Tiền mặt đã hoàn có chứng từ và được phép
- Tiền mặt đã nộp có xác nhận
```

Ví dụ độc lập với `VD-820`: nhân viên đã thu nhầm 500.000 đồng, khoản thu vẫn được ghi đầy đủ. Nếu chưa hoàn, chưa nộp, tiền phải bàn giao vẫn là 500.000 đồng dù chỉ thị COD mới đã về 0. Đồng thời tồn tại hồ sơ thu vượt 500.000 đồng chờ giải quyết. Nếu được phép hoàn ngay 500.000 đồng và có chứng từ hợp lệ, tiền còn giữ về 0; bảng kê phải thể hiện cả thu và hoàn, không xóa cả hai.

Bảng kê cần phân biệt ít nhất: COD gốc, điều chỉnh được chấp nhận, nghĩa vụ hiện hành, tiền thu thực tế, hoàn có chứng từ, tiền đã nộp và khoản đang treo. “Chênh lệch bằng 0” sau khi giấu một dòng tiền không phải tiêu chí đóng hồ sơ.

## 10. Tiêu chí nghiệm thu gắn với bằng chứng vận hành

Các tiêu chí sau dùng quy trình giả định trong bài. Khi đưa vào dự án, BA cần xác nhận quyền hạn, quy tắc hiệu lực và cơ chế ngoại lệ với đơn vị vận hành.

| Ca kiểm tra | Điều kiện và thao tác | Kết quả phải quan sát được |
|---|---|---|
| Thanh toán trước đủ | Có giao dịch hợp lệ, điều chỉnh đã chấp nhận, thiết bị dùng bản mới; giao đủ | Không thu thêm; POD đủ kiện; bảng kê không phát sinh tiền nhân viên chưa hề thu |
| Chỉ có ảnh thanh toán | Người nhận đưa ảnh nhưng chưa có đối chiếu và chỉ thị mới | Mở ngoại lệ; không tự bỏ COD; không ép hoàn tất theo số cũ trong lúc mâu thuẫn chưa giải quyết |
| Chỉ trả tiền hàng | Tiền hàng được bỏ thu, phí 30.000 đồng vẫn thuộc người nhận | Hiển thị và thu đúng 30.000 đồng; biên nhận xác định rõ khoản phí |
| Nhiều vận đơn | Khoản trả trước chỉ phân bổ cho một vận đơn | Chỉ vận đơn đúng phạm vi được điều chỉnh; tổng phân bổ không vượt khoản được chấp nhận |
| Giao một phần | Hai kiện, thực tế chỉ bàn giao một kiện | POD và trạng thái thể hiện một phần; không đánh dấu đủ; lần sau không tạo lại nghĩa vụ đã bỏ/đã thu |
| Quét trùng | Gửi lại cùng sự kiện quét hoặc hoàn tất | Không nhân đôi kiện giao, biên nhận hay khoản thu; vẫn truy được lần gửi lại |
| Điều chỉnh gửi trùng | Nhận lại cùng mã điều chỉnh | Chỉ thay đổi nghĩa vụ một lần; không tiếp tục giảm tiền |
| Sai thứ tự | Bản 18 đã hiệu lực, bản 17 đến sau | Không lùi phiên bản hoặc tăng lại số thu theo bản cũ; ghi nhận sự kiện cũ |
| Có thay đổi khi đang xác nhận | Màn hình dựa trên bản 17, máy chủ đã có bản 18 | Chặn xác nhận với bản cũ, yêu cầu tải lại hoặc đi luồng ngoại lệ đã duyệt |
| Mất kết nối có mâu thuẫn | Thiết bị còn dữ liệu cũ, chưa xác minh được chỉ thị mới | Không hoàn tất theo suy đoán; có trạng thái chờ và người chịu trách nhiệm về hàng |
| Biên nhận đến muộn | Tiền đã thu nhưng sự kiện gửi sau điều chỉnh về 0 | Không bỏ biên nhận; đưa thực thu vào đối soát và xử lý phần vượt |
| Thu trùng | Có tiền trả chủ hàng và biên nhận thu thêm tại cửa | Giữ lịch sử; mở hồ sơ hoàn đúng bên chịu trách nhiệm; không ghi đã hoàn khi mới đề nghị |

Ngoài kết quả màn hình, bộ bằng chứng nghiệm thu phải kiểm tra được nhật ký quét, phiên bản chỉ thị, mã điều chỉnh, POD, biên nhận và bảng kê COD. Chỉ kiểm tra “màn hình hiện 0” sẽ bỏ sót nguy cơ bảng kê vẫn bắt nhân viên nộp tiền hoặc phiếu in vẫn yêu cầu khách thanh toán.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Thấy ảnh chuyển khoản thì đổi COD thành 0 | Nhầm đầu mối tra soát với xác nhận dòng tiền và quyền điều chỉnh; có thể bỏ thu sai đơn | Ghi tham chiếu, đối chiếu bên nhận/trạng thái/phạm vi, nhận chỉ thị hợp lệ rồi xác nhận bản mới trên thiết bị |
| COD đã điều chỉnh còn 20.000 đồng nhưng tiếp tục trừ tiền hàng trả trước | Dùng đồng thời số trước điều chỉnh và số sau điều chỉnh, tạo số âm hoặc miễn cả phí | Đúng: dùng `C` sau điều chỉnh, chỉ trừ `T` là thực thu tại cửa; tiền trả chủ hàng không trừ lần nữa |
| Hai kiện cùng vận đơn bị gán hai nghĩa vụ thu nguyên giá | Đồng nhất kiện với vận đơn; người nhận bị thu gấp đôi hoặc bảng kê tăng sai | Gắn nghĩa vụ đúng phạm vi vận đơn, quét từng kiện chỉ cập nhật hàng; quy tắc phân bổ phải được duyệt nếu cần chia khoản thu |
| COD bằng 0 thì đánh dấu giao đủ hoặc đóng hồ sơ tài chính | Trộn trạng thái hàng với tiền; mất dấu kiện chưa giao hoặc tiền thu vượt chưa hoàn | Chỉ ghi kiện có POD là đã giao; giữ hồ sơ hoàn/đối soát riêng cho khoản tiền còn mở |
| Bản cũ đến sau ghi đè bản mới; biên nhận đến muộn lại bị bỏ | Dùng thứ tự nhận thông điệp thay cho ý nghĩa sự kiện, vừa thu lại sai vừa che thực thu | Chỉ thị phải theo chuỗi phiên bản chấp nhận; biên nhận thật vẫn đưa vào sổ thu một lần và kiểm tra thu vượt |
| COD về 0 thì xóa biên nhận đã thu hoặc ghi đã hoàn ngay | Muốn bảng kê khớp nhanh nhưng làm mất dòng tiền, không còn biết ai giữ tiền | Giữ thu ban đầu, mở hồ sơ thu trùng; ghi hoàn thành dòng riêng chỉ khi có phê duyệt và bằng chứng thực hiện |
| Cộng tiền khách trả chủ hàng vào tiền mặt nhân viên phải nộp | Không phân biệt bên nhận tiền và kênh thu; nhân viên bị quy thiếu quỹ | Bảng kê tách tiền trả chủ hàng, thu tại cửa theo từng hình thức, hoàn và nộp; chỉ tính tiền mặt thực sự nhân viên giữ |

## Bài thực hành

Các bài dưới đây là những ca độc lập; không cộng tiền hoặc sự kiện giữa các bài.

### Bài 1. Xác định khoản còn thu

Đơn `DH-101` có một kiện, vận đơn `VD-101`, tiền hàng 600.000 đồng và phí 25.000 đồng do người nhận trả. Chủ hàng xác nhận đã nhận đúng 600.000 đồng tiền hàng. Chỉ thị bản 3 đã được chấp nhận và thiết bị đã xác nhận: tiền hàng thu tại cửa 0, phí 25.000 đồng vẫn thu người nhận. Chưa thu tại cửa, chưa giao hàng.

**Yêu cầu đầu ra:** ghi `C, T, R, X`; viết nội dung tiền phải thu trên màn hình; liệt kê ba nhóm bằng chứng cần kiểm tra trước khi hoàn tất giao. Giải thích tại sao không trừ thêm 600.000 đồng khỏi bản 3.

### Bài 2. Phạm vi nhiều vận đơn và quét trùng

Đơn `DH-202` tách thành `VD-202-A` (một kiện, tiền hàng 400.000 đồng) và `VD-202-B` (một kiện, tiền hàng 500.000 đồng); mọi phí do chủ hàng trả. Chủ hàng nhận trước đúng 400.000 đồng chỉ dành cho A. Điều chỉnh A về COD 0 đã được chấp nhận và thiết bị đã nhận, còn B giữ COD 500.000 đồng. Chưa thu tại cửa ở cả hai vận đơn. Nhân viên quét kiện A hai lần với cùng mã sự kiện; chưa có POD.

**Yêu cầu đầu ra:** lập bảng `C, T, R` cho A và B; viết quy tắc áp dụng giao dịch trả trước và sự kiện quét gửi lại; xác định trạng thái giao hàng nào chưa thể kết luận. Nêu bằng chứng ngăn dùng một khoản trả trước cho cả hai vận đơn.

### Bài 3. Biên nhận đến muộn sau điều chỉnh

`VD-303` có COD bản 9 là 300.000 đồng, phí do chủ hàng trả. Chủ hàng đã xác nhận nhận đủ tiền hàng qua kênh của mình lúc 10:45. Lúc 10:55 nhân viên chưa biết việc đó và thu tiền mặt 300.000 đồng theo bản 9, lập biên nhận `TN-303` lưu trên thiết bị đang mất kết nối. Điều chỉnh được người có quyền chấp nhận lúc 11:00 thành bản 10, COD 0. Lúc 11:10 thiết bị nhận bản 10 và gửi biên nhận thực thu lên máy chủ, sau đó một thông điệp bản 9 đến muộn. Tiền vẫn do nhân viên giữ; chưa hoàn, chưa nộp; không có dòng tiền khác.

**Yêu cầu đầu ra:** tính `C, T, R, X` và tiền mặt còn phải bàn giao; lập quy tắc xử lý biên nhận đến muộn, bản 9 đến muộn và hồ sơ thu trùng. Nêu hai bằng chứng bắt buộc trước khi ghi nhận đã hoàn tiền. Không suy diễn nhân viên đã nộp hay đã hoàn chỉ vì COD hiện bằng 0.

### Bài 4. Tổng hợp giao một phần qua hai lần giao

Đơn `DH-945` có hai kiện thuộc cùng vận đơn `VD-945`, tiền hàng 800.000 đồng và phí giao 20.000 đồng. Ban đầu người nhận trả cả hai tại cửa. Chủ hàng xác nhận đã nhận trước 800.000 đồng tiền hàng, chưa nhận phí. Chủ hàng gửi điều chỉnh, được chấp nhận ở phiên bản 6: tiền hàng thu tại cửa bằng 0, phí vẫn thu người nhận 20.000 đồng, chỉ thu một lần cho vận đơn vào lần giao thành công đầu tiên.

Ở lần giao `LG-945-1`, thiết bị nhận bản 6, nhân viên giao kiện A, thu 20.000 đồng tiền mặt có biên nhận `TN-945`. Kiện B chưa giao được và được ghi nhận đang do nhân viên giữ để bàn giao về điểm lưu giữ. Ứng dụng gửi lại cùng sự kiện thu do chưa nhận được phản hồi, sau đó nhận một bản chỉ thị phiên bản 5 cũ. Ngày sau phát sinh `LG-945-2` để giao kiện B. Không có thanh toán hoặc điều chỉnh mới nào khác, không có hoàn tiền hay khoản nộp tiền trước lúc cuối ca ngày đầu.

**Yêu cầu đầu ra:**

1. Xác định nghĩa vụ hiện hành và số còn thu khi giao kiện B.
2. Ghi kết quả hàng lần đầu và số tiền mặt phải bàn giao cuối ca đầu.
3. Viết quy tắc xử lý sự kiện thu gửi lại và chỉ thị cũ.
4. Lập danh sách bằng chứng cần kiểm tra để không thu lần hai.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

### Bài 1

- `C = 25.000`, `T = 0`, `R = 25.000`, `X = 0`. Bản 3 đã phản ánh việc bỏ thu tiền hàng, nên trừ tiếp 600.000 đồng là khấu trừ hai lần.
- Màn hình ghi: “Tiền hàng: 0 đồng; phí vận chuyển người nhận trả: 25.000 đồng; còn thu tại cửa: 25.000 đồng; chỉ thị bản 3”. Không chỉ ghi mơ hồ “COD tiền hàng 25.000 đồng”.
- Kiểm tra: (1) giao dịch được chủ hàng xác nhận và phân bổ đúng đơn/vận đơn; (2) điều chỉnh có thẩm quyền đã chấp nhận cùng xác nhận thiết bị dùng bản 3 hiện hành; (3) nhật ký quét/lần giao, biên nhận đã có nếu có và POD tương ứng khi bàn giao. Mỗi nhóm trả lời một câu hỏi khác nhau về tiền, chỉ thị và hàng.

### Bài 2

| Vận đơn | C | T | R |
|---|---:|---:|---:|
| VD-202-A | 0 | 0 | 0 |
| VD-202-B | 500.000 | 0 | 500.000 |

Khoản 400.000 đồng được phân bổ cho A đúng một lần, không làm B về 0. Hồ sơ phân bổ phải liên kết mã giao dịch, số tiền, A và mã điều chỉnh của A, đồng thời kiểm tra tổng phân bổ không vượt 400.000 đồng. Quét trùng cùng mã sự kiện không nhân đôi số kiện hoặc tạo thu tiền. Chưa có POD thì chưa thể kết luận A đã bàn giao thành công, dù A không còn thu COD; B cũng chưa có căn cứ giao thành công.

### Bài 3

- Theo bản 10: `C = 0`, biên nhận thật tính một lần nên `T = 300.000`, `R = 0`, `X = 300.000`. Tiền mặt còn phải bàn giao là 300.000 đồng vì chưa có hoàn hoặc nộp; `X` là nghĩa vụ cần xử lý, không phải khoản tiền tự biến mất khỏi quỹ.
- Nhận `TN-303` dù đến sau bản 10, giữ thời điểm thực thu và người giữ tiền. Nếu gửi lại cùng biên nhận thì không tăng `T` lần nữa. Bản 9 đến muộn không khôi phục COD cũ vì bản 10 là chỉ thị hiện hành đã chấp nhận.
- Mở hồ sơ thu trùng nối xác nhận chủ hàng nhận tiền với `TN-303`, xác định bên chịu trách nhiệm hoàn và người xử lý. Không xóa thu hoặc bù trừ sang vận đơn khác.
- Trước khi ghi đã hoàn cần (1) phê duyệt hoàn đúng phạm vi, số tiền, bên nhận và kênh được phép; (2) chứng từ thực hiện cùng xác nhận hoàn đáp ứng tiêu chí của kênh. Chỉ có yêu cầu hoặc phê duyệt chưa chứng minh tiền đã về đúng người.

### Bài 4

1. Phiên bản 6 xác định `C = 20.000`. Biên nhận `TN-945` được tính một lần nên `T = 20.000`, `R = 0`, `X = 0`. Không trừ thêm 800.000 đồng khỏi `C` vì khoản tiền hàng đã được phản ánh trong điều chỉnh. Lần giao B không thu lại tiền hàng hoặc phí khi không có chỉ thị mới.
2. Lần đầu là giao một phần, chỉ kiện A có bằng chứng bàn giao cho người nhận. Kiện B còn lại phải có dấu vết người giữ và bàn giao thực tế về điểm lưu giữ, không ghi giao thành công chỉ vì khách đã trả tiền hàng. Tiền mặt bàn giao cuối ca đầu là 20.000 đồng; 800.000 đồng chủ hàng nhận không phải tiền nhân viên giữ.
3. Sự kiện thu gửi lại không sinh biên nhận thứ hai; phiên bản 5 không ghi đè phiên bản 6. Giữ dấu gửi lại và bản cũ để truy vết nhưng không nhân đôi tác động tài chính.
4. Trước lần giao thứ hai, đối chiếu vận đơn, chỉ thị bản 6 còn hiệu lực, biên nhận `TN-945`, dữ liệu đã đồng bộ và danh sách kiện còn lại. Khi các căn cứ khớp nhau, giao B không thu lại. POD lần hai vẫn phải lập cho phần hàng thực nhận vì biên nhận thu phí không thay bằng chứng giao kiện B.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao COD bằng 0 không đủ để kết luận người mua đã thanh toán?
2. Vì sao ảnh chuyển khoản không tự trở thành chỉ thị bỏ thu hộ, ngay cả khi số tiền trông có vẻ đúng?
3. Một vận đơn có hai kiện và ba lần giao: có được tạo lại toàn bộ COD mỗi lần quét hoặc mỗi lần giao không? Vì sao?
4. Trong công thức `R = max(0, C - T)`, vì sao tiền khách trả thẳng chủ hàng không thuộc `T`?
5. Có thể dùng cùng một quy tắc “bỏ mọi sự kiện cũ” cho cả chỉ thị cũ và biên nhận đến muộn không?
6. Hàng đã giao đủ và màn hình COD bằng 0, nhưng đang chờ hoàn thu trùng: phần việc nào có thể hoàn tất, phần nào phải còn mở?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. COD bằng 0 chỉ nói không còn khoản phải thu tại cửa theo chỉ thị hiện hành. Chủ hàng có thể cho trả sau hoặc chuyển kênh thu; muốn kết luận đã thanh toán phải có căn cứ dòng tiền và phạm vi tương ứng.
2. Ảnh là đầu mối xác minh, có thể sai bên nhận, sai đơn hoặc giao dịch còn chờ. Ngoài xác nhận dòng tiền còn cần chỉ thị có thẩm quyền được chấp nhận và thiết bị dùng đúng phiên bản trước khi hoàn tất.
3. Không. Kiện là đối tượng bàn giao và lần giao là một lần thực hiện, không phải nghĩa vụ mới. Phải theo dõi COD ở đúng phạm vi cùng phân bổ, biên nhận đã có và quy tắc giao một phần để tránh thu lại cùng khoản.
4. `T` chỉ ghi thực thu tại cửa; khoản trả chủ hàng đã được xét qua điều chỉnh `C`. Cộng nó vào `T` sẽ khấu trừ hai lần và có thể quy nhầm tiền chủ hàng nhận thành tiền nhân viên phải nộp.
5. Không. Chỉ thị cũ không thay bản hiện hành, nhưng biên nhận đến muộn ghi một dòng tiền thật nên phải đối soát một lần theo định danh. Bỏ biên nhận sẽ mất dấu tiền đang giữ và khoản cần hoàn.
6. Có thể hoàn tất kết quả giao hàng nếu POD đầy đủ, nhưng hồ sơ hoàn/thu trùng phải còn mở có người phụ trách và bằng chứng tiến độ. COD bằng 0 không chứng minh đã hoàn tiền, đã nộp tiền hoặc đã quyết toán với chủ hàng.

</details>

## Checklist nghiệm thu

- [ ] Liên kết đúng mã đơn, từng vận đơn, danh sách kiện và từng lần giao; không dùng một mã thay cho tất cả đối tượng.
- [ ] Khoản trả trước có tham chiếu, bên nhận, trạng thái đủ điều kiện và phân bổ; tổng phân bổ không vượt khoản được chấp nhận.
- [ ] Mỗi thay đổi COD có người có quyền, căn cứ, số trước/sau, phạm vi, phiên bản và thời điểm hiệu lực.
- [ ] Thiết bị và thao tác hoàn tất dùng đúng chỉ thị hiện hành; thử bản cũ đến sau để xác nhận không lùi nghĩa vụ.
- [ ] Công thức dùng `C` sau điều chỉnh và `T` thực thu đúng một lần, không trừ lại tiền trả trực tiếp cho chủ hàng.
- [ ] Màn hình, phiếu giao, nút thu và bảng kê đều phân biệt tiền hàng với phí, đúng bên trả phí và đúng số còn thu.
- [ ] Giao một phần chỉ ghi kiện có POD; kiện chưa giao có vị trí, người giữ và chứng từ bàn giao tiếp theo.
- [ ] Quét trùng, gửi lại giao dịch và biên nhận không tạo thêm kiện giao, thu tiền hoặc giảm COD lần nữa.
- [ ] Mất kết nối khi có mâu thuẫn dẫn tới chờ xác minh hoặc luồng ngoại lệ đã duyệt, không tự thu cũ hay tự bỏ thu.
- [ ] Biên nhận đến muộn vẫn được đối soát; tiền thu vượt có hồ sơ riêng, không xóa thu hoặc bù trừ vận đơn khác.
- [ ] Số tiền mặt còn giữ khớp thu trừ hoàn/nộp có chứng từ; không trộn tiền trả chủ hàng hay kênh không do nhân viên giữ.
- [ ] Đóng ngoại lệ có bằng chứng hàng và tiền; hồ sơ chưa hoàn có người chịu trách nhiệm, quyền truy cập dữ liệu thanh toán được giới hạn.

## Kết luận

Trong tình huống đã thanh toán trước nhưng vận đơn còn COD, BA phải nối được ba chuỗi bằng chứng: **tiền đã đi đâu, ai có quyền thay đổi chỉ thị thu và hàng đã được bàn giao đến đâu**. Quy tắc tốt giúp nhân viên không thu trùng, không tự ý giao bỏ thu và không phải nộp một khoản tiền chưa từng nhận. Lịch sử phải giữ được cả bản cũ, điều chỉnh và sự kiện thực tế để mọi bên đối soát minh bạch sau mỗi lần bàn giao.

## Tài liệu tham khảo

Các nguồn sau giúp tra cứu nền tảng pháp lý và mô hình sự kiện; không thay thế việc xác nhận hợp đồng, quyền điều chỉnh COD và quy trình hoàn tiền của đơn vị. Quy tắc số tiền và phiên bản trong ví dụ là quy ước học tập, không phải điều khoản được trích nguyên từ các nguồn này.

1. [Luật Bưu chính số 49/2010/QH12 — Cổng Văn bản Chính phủ](https://vanban.chinhphu.vn/)
   - Tra cứu theo số văn bản để đọc khung về hợp đồng cung ứng, quyền và nghĩa vụ trong dịch vụ bưu chính; dùng khi làm rõ trách nhiệm bàn giao, chứng từ và điều khoản dịch vụ liên quan hàng gửi.
2. [Luật Giao dịch điện tử số 20/2023/QH15 — Cổng Văn bản Chính phủ](https://vanban.chinhphu.vn/)
   - Tra cứu theo số văn bản về thông điệp dữ liệu, giá trị pháp lý và việc sử dụng thông tin điện tử; hỗ trợ xác định yêu cầu lưu, đối chiếu và truy vết chỉ thị, biên nhận điện tử, không mặc nhiên coi mọi ảnh chụp là xác nhận thanh toán.
3. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
   - Tra cứu cách mô tả sự kiện truy xuất hàng hóa theo đối tượng, thời điểm, địa điểm và ngữ cảnh nghiệp vụ; hỗ trợ thiết kế nhật ký quét/bàn giao, không dùng sự kiện quét thay cho xác nhận thu tiền.
