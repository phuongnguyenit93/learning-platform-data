# Xác minh khoản thanh toán đã nhận và tránh dựa riêng vào ảnh chuyển tiền

> **Trọng tâm bài học:** xác minh khoản tiền đã vào đúng nơi nhận được ủy quyền và được phân bổ cho đúng nghĩa vụ COD của phạm vi giao, thay vì kết luận từ ảnh chuyển tiền. **Nguyên tắc cốt lõi:** tách bằng chứng tiền, quyền bàn giao, POD và đối soát; bản tin hoặc lần quét lặp không được tạo thêm tiền hay tạo ra một lần bàn giao không có thật.

## Mục tiêu học tập

- Phân biệt khai báo chuyển tiền, khoản nhận được xác nhận và số tiền đã phân bổ hợp lệ cho một nghĩa vụ COD.
- Thiết kế điều kiện mở quyền bàn giao theo kiện, lần giao và phiên bản COD đã duyệt.
- Tính số còn phải thu, số dư chờ phân bổ và trách nhiệm nộp tiền mặt khi khách trả nhiều lần hoặc nhiều hình thức.
- Xử lý bản tin trùng, cập nhật sai thứ tự và mất kết nối mà không thu trùng hoặc ghi giao thành công sai.
- Viết tiêu chí nghiệm thu có thể đối chiếu bằng nguồn xác minh, nhật ký quét mã, POD và bảng kê COD.

## Bài toán vận hành: khách đã chuyển chưa chắc đơn vị thu hộ đã nhận

Trong giao hàng thu hộ COD, câu nói “đã chuyển tiền” có thể chỉ một trong nhiều việc khác nhau: khách vừa nhập lệnh, ứng dụng đang xử lý, tài khoản khách đã bị trừ tiền, hoặc tài khoản thụ hưởng đã được ghi có. Với nhân viên giao nhận, khác biệt này quyết định có được bàn giao hàng và có được kết thúc trách nhiệm thu hộ hay không.

Bài học tập trung vào cách phân tích quy trình xác minh khoản thu trong logistics: từ số phải thu của lần giao, bằng chứng khoản tiền thực nhận, quyết định bàn giao đến bảng kê COD. Đây không phải hướng dẫn xử lý tài khoản ngân hàng hay quy định một phương thức thanh toán áp dụng cho mọi doanh nghiệp. Các chính sách cho phép giao khi chưa thu đủ, thu từng phần, hoàn tiền hoặc xử lý vượt số phải thu phải được đơn vị có thẩm quyền phê duyệt rõ ràng.

**Nguyên tắc cốt lõi:** ảnh chuyển tiền là thông tin khách cung cấp để hỗ trợ tra cứu, không tự chứng minh khoản tiền đã vào đúng nơi nhận và đã được phân bổ cho đúng nghĩa vụ COD. Quyết định giao hàng phải dựa trên nguồn xác nhận được doanh nghiệp chấp nhận, số tiền được phân bổ hợp lệ và chính sách bàn giao hiện hành.

Hai rủi ro cần tránh đồng thời:

- Giao hàng khi tiền chưa được xác nhận, giao dịch bị treo, nhầm tài khoản hoặc một khoản thu bị dùng cho nhiều lần giao.
- Giữ hàng hoặc yêu cầu khách trả lại lần nữa dù tiền đã nhận, chỉ vì ứng dụng giao nhận chưa đồng bộ kịp.

## Phân biệt các đối tượng trước khi viết quy tắc

Một trạng thái “đã thanh toán” gắn chung vào đơn hàng thường không đủ cho vận hành giao nhận. BA cần xác định ít nhất các đối tượng sau:

| Đối tượng | Vai trò trong xác minh COD | Không nên suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu mua bán và các khoản khách có nghĩa vụ thanh toán | Một khoản thu cho đơn không có nghĩa tất cả kiện đã giao |
| Kiện hàng | Đơn vị vật lý được quét, lưu kho, trung chuyển và bàn giao | Quét kiện tại điểm giao không chứng minh đã nhận tiền |
| Vận đơn | Tham chiếu dịch vụ vận chuyển và trách nhiệm theo thiết kế của doanh nghiệp | Không mặc định luôn có quan hệ một-một với đơn hoặc kiện |
| Lần giao | Một lần thực hiện giao cho người nhận, có kết quả và bằng chứng riêng | Lần giao trước đã thu tiền không có nghĩa lần giao sau phải thu lại |
| Nghĩa vụ thu COD | Số tiền được duyệt phải thu cho phạm vi giao cụ thể, có phiên bản và tiền tệ | Không tự lấy tổng giá trị đơn làm số phải thu ở mọi lần giao |
| Khoản tiền nhận | Một khoản ghi có hoặc một lần nhận tiền mặt được xác nhận theo chính sách | Cùng số tiền không đồng nghĩa cùng một khoản nhận |
| Phân bổ khoản thu | Liên kết một phần hoặc toàn bộ khoản nhận với một nghĩa vụ COD | Không phân bổ tổng vượt giá trị khoản nhận |
| Bảng kê COD | Tổng hợp nghĩa vụ, thực thu, hình thức thu, người giữ tiền và đối soát | Không đồng nhất tiền khách trả trực tiếp với tiền nhân viên phải nộp |

Khi một đơn có nhiều kiện, BA phải hỏi ai được quyết định chia số COD cho từng phần giao. Số phải thu cho kiện hoặc nhóm kiện phải đến từ quy tắc được duyệt, không phải phép chia đều hay tỷ lệ giá trị hàng do nhân viên tự chọn. Phí vận chuyển, giảm giá, khoản trả trước và điều chỉnh COD có thể làm kết quả khác với phép chia đó.

Một lần giao không phát sinh nghĩa vụ mới chỉ vì nhân viên quét lại mã. Nếu khách đã trả trước cho một phần hàng nhưng giao chưa thành công, khoản tiền vẫn phải được giữ trong hồ sơ đúng đối tượng để xử lý giao lại, hoàn trả hoặc phân bổ lại theo phê duyệt, không được biến mất cùng trạng thái lần giao.

## Nguồn xác minh và giá trị của từng loại bằng chứng

### Ảnh chuyển tiền có ích ở đâu?

Ảnh có thể cung cấp số tiền khách khai báo, thời điểm khai báo, mã tham chiếu và thông tin tài khoản nhận để tìm giao dịch. Tuy nhiên, ảnh có thể phản ánh lệnh đang chờ xử lý, giao dịch của lần khác, khoản gửi nhầm người nhận hoặc nội dung không còn khớp với diễn biến sau đó. Ngay cả ảnh trung thực cũng không chứng minh nghĩa vụ COD hiện tại đã được thanh toán.

Ứng dụng nên ghi nhận “khách khai báo đã chuyển” hoặc “đã tiếp nhận bằng chứng”, thay vì cho thao tác tải ảnh tự chuyển thành “đã thu đủ”. Không cần kết luận khách gian lận khi bằng chứng chưa đủ; cần chuyển sang xác minh qua nguồn phù hợp.

### Nguồn nào đủ điều kiện?

| Nguồn hoặc dấu hiệu | Giá trị nghiệp vụ | Giới hạn sử dụng |
|---|---|---|
| Ảnh, thông báo trên điện thoại khách | Hỗ trợ tìm khoản thanh toán | Không tự mở quyền bàn giao |
| Tài khoản khách bị trừ tiền | Thể hiện diễn biến phía gửi theo thông tin được cung cấp | Chưa chứng minh đúng bên thụ hưởng đã nhận |
| Thông báo giao dịch từ ngân hàng hoặc bên cung cấp thanh toán qua kênh doanh nghiệp đã xác thực | Có thể là nguồn xác nhận nếu trạng thái và ý nghĩa nghiệp vụ đã được thống nhất | Không mặc định mọi trạng thái “success” đều là đã ghi có khả dụng |
| Tra cứu khoản ghi có trên nguồn chính thức của tài khoản nhận được chỉ định | Xác nhận nhận tiền trong phạm vi dữ liệu nguồn thể hiện | Vẫn phải ghép đúng nghĩa vụ, kiểm tra trùng và phân bổ |
| Nhân sự tài chính xác minh qua công cụ được cấp quyền | Đường xử lý dự phòng khi tự động hóa gián đoạn | Phải lưu người xác minh, nguồn, tham chiếu và phạm vi phê duyệt |
| Tiền mặt được đếm và tiếp nhận tại điểm giao | Xác nhận thu tiền mặt theo quy trình của đơn vị | Chưa phải bằng chứng nhân viên đã nộp tiền về đơn vị |

BA phải làm rõ “xác nhận thành công” có nghĩa gì với từng kênh: đã tiếp nhận lệnh, đã thu từ người trả, đã ghi có cho bên nhận, hay bên cung cấp có cam kết thanh toán đáp ứng chính sách doanh nghiệp. Đây là thỏa thuận nghiệp vụ của luồng thu tiền, không chỉ là tên trường trạng thái trong tích hợp.

Danh sách tài khoản nhận phải do doanh nghiệp quản lý. Tài khoản của đơn vị vận chuyển hoặc tài khoản do chủ hàng chỉ định chỉ được dùng khi có ủy quyền và cơ chế đối soát tương ứng. Không yêu cầu khách chuyển vào tài khoản cá nhân ngoài quy trình để “xác nhận nhanh”. Không yêu cầu mật khẩu, mã OTP hoặc quyền đăng nhập ngân hàng của khách.

## Chuỗi xác minh trước khi cho phép bàn giao

Sơ đồ dưới đây mô tả luồng bắt buộc thu đủ. Nhánh thiếu dữ kiện quay về xác minh hoặc xử lý theo thẩm quyền; không có đường tắt từ ảnh sang giao thành công.

```mermaid
flowchart TD
    A["Xác định kiện, lần giao và COD hiệu lực"] --> B["Tiếp nhận khai báo và tham chiếu của khách"]
    B --> C["Tra cứu nguồn xác nhận được chấp nhận"]
    C --> D{"Đã xác nhận đúng bên nhận và khoản tiền?"}
    D -->|Chưa| E["Giữ đang xác minh hoặc chuyển xử lý dự phòng"]
    E --> C
    D -->|Có| F["Ghép nghĩa vụ và kiểm tra khoản nhận trùng"]
    F --> G["Phân bổ trong giới hạn số tiền còn khả dụng"]
    G --> H{"Đủ COD hiệu lực và không còn chặn?"}
    H -->|Chưa| I["Hiển thị còn thiếu hoặc chờ phân bổ có thẩm quyền"]
    I --> C
    H -->|Có| J["Mở quyền thanh toán cho đúng phạm vi giao"]
    J --> K["Kiểm tra điều kiện giao nhận và bàn giao thực tế"]
    K --> L["Ghi POD, nhật ký quét và bảng kê COD"]
```

Một quy trình rõ ràng có thể gồm sáu bước:

1. **Xác định phạm vi giao:** các kiện thực tế, vận đơn, lần giao hiện hành, người có quyền nhận và số COD được duyệt cho phạm vi đó.
2. **Hiển thị chỉ dẫn thanh toán được cấp phép:** tài khoản hoặc mã thanh toán của kênh được chỉ định, số tiền và tham chiếu cần thiết. Không để nhân viên tự thay nơi nhận trong lúc giao.
3. **Ghi nhận khai báo của khách:** đánh dấu đang xác minh, lưu tham chiếu cần thiết; ảnh chỉ là tệp hỗ trợ nếu thực sự cần.
4. **Lấy kết quả từ nguồn được chấp nhận:** kiểm tra khoản nhận đã xác nhận, đúng tài khoản, đúng tiền tệ, không bị hủy hoặc đảo trước thời điểm quyết định theo dữ liệu hiện có.
5. **Ghép và phân bổ:** xác định khoản nhận thuộc nghĩa vụ nào, đã được dùng ở đâu, phần còn được phép phân bổ là bao nhiêu. Nếu chưa đủ thông tin, giữ ở hàng đợi xử lý thay vì đoán.
6. **Ra quyết định và ghi bằng chứng giao:** chỉ mở quyền bàn giao khi đủ điều kiện; sau bàn giao, ghi kết quả lần giao và bằng chứng giao hàng (POD). Cập nhật bảng kê COD theo thực tế thu và trách nhiệm giữ tiền.

Không phải mọi bước đều do tài xế làm. Nhân viên giao nhận cần nhìn được thông điệp ngắn như “đang chờ xác minh”, “còn phải thu 250.000 đồng”, “đủ điều kiện thanh toán cho lần giao này” hoặc “cần đối soát thủ công”. Nhân sự tài chính cần chi tiết khoản nhận và phân bổ. Người có quyền điều chỉnh nghĩa vụ COD cần công cụ riêng và dấu vết phê duyệt.

### Điều kiện mở quyền bàn giao

Có thể diễn đạt quy tắc của một luồng **bắt buộc thu đủ trước bàn giao** như sau:

```text
Cho phép bàn giao về mặt thanh toán khi:
- Nghĩa vụ COD đang hiệu lực, đúng phạm vi kiện/lần giao và đúng phiên bản;
- Tổng phân bổ hợp lệ từ các khoản nhận đã xác nhận bằng số phải thu;
- Không còn xung đột phân bổ hoặc chặn đối soát áp dụng cho nghĩa vụ đó.

Được mở quyền về thanh toán không đồng nghĩa hàng đã giao.
Vẫn phải kiểm tra các điều kiện giao nhận khác và ghi POD sau bàn giao thực tế.
```

Nếu đơn vị có chính sách giao trước, công nợ hoặc miễn thu có phê duyệt, đó là một căn cứ bàn giao khác, phải lưu người duyệt, lý do và số tiền chưa thu. Không đổi nhãn “chưa thu” thành “đã thu” để vượt chặn giao hàng.

## Ghép đúng khoản tiền với nghĩa vụ COD

### Khóa ghép mạnh và tình huống mơ hồ

Tham chiếu thanh toán riêng cho nghĩa vụ hoặc phiên thanh toán giúp giảm nhầm lẫn. Nhưng BA vẫn phải quy định hành vi khi khách bỏ nội dung, dùng nội dung cũ, chuyển gộp nhiều vận đơn hoặc nhờ người khác chuyển.

- Mã giao dịch của nguồn nhận cần được đặt trong phạm vi nguồn/tài khoản tương ứng để nhận diện một khoản nhận.
- Mã tham chiếu do hệ thống phát hành giúp xác định nghĩa vụ, nhưng không thay thế xác nhận số tiền thực nhận.
- Tên người gửi, số tiền và khoảng thời gian chỉ là dấu hiệu hỗ trợ. Hai khách có thể chuyển cùng số tiền trong cùng thời điểm.
- Chuyển từ tài khoản của người khác không tự động là sai; phải xác minh căn cứ liên kết với nghĩa vụ theo quy trình được duyệt, không dựa vào tên giống hay khác.
- Một ảnh được gửi hai lần không tạo hai khoản thu. Hai khoản nhận thực sự có cùng số tiền cũng không được gộp làm một chỉ vì trông giống nhau.

Khoản tiền chưa ghép được phải ở trạng thái chờ phân bổ. Có tiền vào tài khoản nhưng chưa xác định được khoản đó thuộc lần giao nào thì không dùng nó để tự động xác nhận một nghĩa vụ bất kỳ.

### Các ràng buộc về số tiền

Với cùng tiền tệ và tại thời điểm chốt kiểm tra:

```text
Đã phân bổ hợp lệ cho nghĩa vụ
  = Tổng các dòng phân bổ đang hiệu lực
    từ khoản nhận đã xác nhận theo nguồn được chấp nhận

Còn phải thu = max(0, Số phải thu được duyệt - Đã phân bổ hợp lệ)

Tổng phân bổ hiệu lực của một khoản nhận
  không vượt số tiền được phép sử dụng của khoản nhận đó.
```

“Số tiền được phép sử dụng” phải xét các phần đã hoàn, đã đảo hoặc đang bị giữ xử lý theo chính sách, không phải luôn bằng số ghi có ban đầu. Không cộng lẫn các tiền tệ hoặc bù trừ giữa hai nghĩa vụ khi chưa có căn cứ cho phép.

Nếu khách chuyển nhiều hơn số phải thu, chỉ phần được phân bổ hợp lệ mới làm giảm nghĩa vụ. Phần vượt phải có chủ sở hữu xử lý và quyết định hoàn hoặc phân bổ khác được duyệt. Không xem phần vượt là doanh thu, không tự chuyển cho cá nhân, không tự bù sang vận đơn khác. Việc có cho giao trong khi phần vượt còn chờ xử lý hay không phải được viết rõ trong chính sách.

## Tách trạng thái thanh toán, giao hàng và đối soát

Một mô hình dễ vận hành là giữ ba trục trạng thái riêng:

| Trục | Ví dụ trạng thái | Câu hỏi trả lời |
|---|---|---|
| Xác minh và phân bổ thanh toán | Chưa có khoản nhận; đang xác minh; nhận thiếu; đủ phân bổ; cần xử lý ngoại lệ | Có đủ căn cứ xác nhận nghĩa vụ COD này đã được đáp ứng chưa? |
| Kết quả giao | Chưa giao; đang giao; giao một phần; giao thành công; giao không thành công | Kiện nào thực sự đã được bàn giao trong lần giao nào? |
| Đối soát và trách nhiệm tiền | Chưa đưa vào bảng kê; chờ đối chiếu; lệch; đã đối soát | Tiền đang ở đâu, ai chịu trách nhiệm và sổ sách đã khớp chưa? |

Bảng chuyển trạng thái minh họa cho luồng thu đủ:

| Sự kiện | Kết quả thanh toán | Có mở quyền bàn giao vì thanh toán? |
|---|---|---|
| Khách đưa ảnh chuyển tiền | Đang xác minh | Không |
| Nguồn chính thức vẫn báo đang xử lý | Đang xác minh | Không |
| Khoản nhận đã xác nhận nhưng chưa ghép chắc chắn | Chờ phân bổ/ngoại lệ | Không |
| Phân bổ hợp lệ nhưng nhỏ hơn số phải thu | Nhận thiếu, hiển thị phần còn thiếu | Không cho giao toàn bộ phạm vi đang yêu cầu |
| Tổng phân bổ hợp lệ bằng số phải thu, không có chặn | Đủ phân bổ | Có, nếu các điều kiện giao nhận khác cũng đạt |
| Có xác nhận tiền nhưng lần giao thất bại | Giữ lịch sử khoản nhận và xử lý tiếp theo chính sách | Không ghi giao thành công |
| Có đảo/điều chỉnh sau khi đã bàn giao | Mở ngoại lệ và cập nhật nghĩa vụ tiền theo quyết định có thẩm quyền | Không xóa POD hoặc giả vờ chưa từng giao |

“Đã đối soát” có thể xảy ra sau bàn giao. Nếu chính sách chấp nhận nguồn xác nhận tức thời đủ tin cậy, không cần đợi đến bảng kê cuối ngày để giao. Ngược lại, việc có tên trong một bảng kê lập trước cũng không thay thế chứng cứ tiền đã thực nhận.

## Sản phẩm mẫu: giao một phần, trả nhiều lần và thông báo đến muộn

### Dữ kiện giả định

Đơn `DH-520` gồm hai kiện thông thường `K-A`, `K-B`, thuộc vận đơn `VD-520`. Chính sách cho phép giao tách kiện, nhưng mỗi phần giao phải thu đủ số COD đã duyệt trước khi bàn giao:

| Phạm vi | Nghĩa vụ được duyệt | Tình trạng lúc bắt đầu |
|---|---:|---|
| Kiện K-A, lần giao LG-A1 | 600.000 đồng | Chưa thu, chưa giao |
| Kiện K-B, lần giao sau | 400.000 đồng | Chưa thu, chưa giao |
| Toàn đơn | 1.000.000 đồng | Chưa thu |

Các số trên đã bao gồm mọi thành phần phải thu theo phê duyệt trong tình huống; không phát sinh phí khác. Tài khoản nhận do doanh nghiệp chỉ định. Trong ca mẫu, khách chuyển trực tiếp vào tài khoản của doanh nghiệp; nhân viên không nhận tiền mặt. Nguồn xác minh của doanh nghiệp cung cấp các khoản ghi có được chấp nhận cho quy trình này. Không có khoản hoàn, đảo hoặc chặn tranh chấp trong ví dụ.

### Diễn biến và cách hiểu

| Thời điểm hệ thống nhận thông tin | Dữ kiện | Kết luận vận hành |
|---|---|---|
| 14:05 | Khách gửi ảnh khai báo chuyển 600.000 đồng cho K-A | LG-A1 đang xác minh; chưa tính thực thu |
| 14:07 | Nguồn xác nhận khoản nhận `RC-01` là 350.000 đồng, đúng tài khoản và tham chiếu K-A | Phân bổ 350.000 đồng cho LG-A1; còn thiếu 250.000 đồng |
| 14:08 | Nhận lại thông báo về chính `RC-01` | Không tạo thêm khoản thu; tổng vẫn là 350.000 đồng |
| 14:10 | Xác nhận khoản nhận riêng `RC-02` là 250.000 đồng, đủ căn cứ ghép cho K-A | Tổng phân bổ LG-A1 là 600.000 đồng; mở quyền thanh toán cho giao K-A |
| 14:12 | Nhân viên bàn giao K-A, ghi POD và quét đúng kiện | K-A đã giao; K-B chưa giao; toàn đơn chưa hoàn tất |
| 15:00 | Thông báo cũ “đang xử lý” của RC-02, phát sinh trước xác nhận cuối, mới đến hệ thống | Không hạ RC-02 về đang xử lý chỉ vì bản tin đến sau |

Sau các sự kiện trên:

- Tổng khoản nhận thực tế được xác nhận: `350.000 + 250.000 = 600.000 đồng`.
- Đã phân bổ cho phần giao K-A: `600.000 đồng`; còn phải thu của K-A: `0 đồng`.
- Còn phải thu của phần K-B: `400.000 đồng`.
- Giá trị 600.000 đồng trên ảnh không được cộng thêm. Bản tin trùng RC-01 cũng không được cộng thêm.
- Nếu đây là tiền khách chuyển trực tiếp vào tài khoản được chỉ định của doanh nghiệp, nhân viên giao nhận không vì thế phát sinh nghĩa vụ nộp thêm 600.000 đồng tiền mặt.

Một biến thể cần phân biệt: nếu mới có RC-01 mà nhân viên chỉ định giao một phần nhỏ hơn của K-A, hệ thống không được tự giảm COD theo tỷ lệ. Phải có phạm vi giao mới được phép và nghĩa vụ được duyệt lại trước khi quyết định. Nếu không, 350.000 đồng chỉ là nhận thiếu cho nghĩa vụ 600.000 đồng.

### Bộ đầu ra hoàn chỉnh cho ca DH-520

Tại mốc chốt 15:00, hồ sơ quyết định giao và bảng kê phải cho phép tái dựng cả khoản tiền lẫn hàng đã bàn giao, không chỉ có một nhãn “đã thanh toán”. Mẫu sau là đầu ra nghiệp vụ của tình huống giả định trên:

| Thành phần | Giá trị phải lưu hoặc hiển thị |
|---|---|
| Phạm vi quyết định | DH-520 / VD-520 / K-A / LG-A1; nghĩa vụ được duyệt 600.000 đồng còn hiệu lực tại lúc quyết định |
| Dòng phân bổ 1 | RC-01 → nghĩa vụ LG-A1: 350.000 đồng, nguồn đã xác nhận; thông báo lặp chỉ là lịch sử tiếp nhận |
| Dòng phân bổ 2 | RC-02 → nghĩa vụ LG-A1: 250.000 đồng, nguồn đã xác nhận; thông báo đang xử lý cũ không ghi đè xác nhận mới |
| Kết quả kiểm tra lúc 14:10 | Phải thu 600.000 đồng; đã phân bổ hợp lệ 600.000 đồng; còn thu 0 đồng; mở quyền thanh toán cho K-A, không áp dụng cho K-B |
| Kết quả vật lý lúc 14:12 | K-A đã bàn giao ở LG-A1, có POD liên kết lần quét đúng kiện; không tự sinh POD cho K-B |
| Nghĩa vụ còn mở | K-B còn 400.000 đồng; lần giao sau chưa thực hiện; đơn DH-520 chưa hoàn tất |
| Bảng kê COD cho K-A | Hai khoản nhận chuyển trực tiếp: 350.000 đồng và 250.000 đồng; tổng 600.000 đồng; số tiền mặt nhân viên phải nộp từ ca này là 0 đồng |
| Trạng thái đối soát | Chờ đối chiếu nếu chưa có bằng chứng đã đối soát cuối kỳ; không đổi thành đã đối soát chỉ vì đã đủ điều kiện giao |

Bộ quy tắc và tiêu chí chấp nhận đi kèm:

| Mã | Quy tắc | Tiêu chí Given–When–Then |
|---|---|---|
| KA-01 | Ảnh không tạo khoản nhận | **Given** chỉ có ảnh 600.000 đồng, **When** nhân viên yêu cầu giao K-A, **Then** thực thu xác nhận bằng 0 và điều kiện thanh toán vẫn bị chặn. |
| KA-02 | Tính tiền theo khoản nhận có định danh | **Given** RC-01 đã phân bổ 350.000 đồng, **When** cùng thông báo được gửi lại, **Then** tổng vẫn 350.000 đồng, còn phải thu 250.000 đồng và không tạo dòng phân bổ hiệu lực thứ hai. |
| KA-03 | Mở quyền đúng phạm vi, không tự ghi POD | **Given** RC-01 và RC-02 đã phân bổ đủ 600.000 đồng, **When** đánh giá LG-A1 lúc 14:10, **Then** chỉ K-A đủ điều kiện về thanh toán; K-A chỉ được ghi đã giao sau bàn giao và POD lúc 14:12. |
| KA-04 | Dùng diễn biến tại nguồn, không dùng thứ tự nhận đơn thuần | **Given** RC-02 đã có xác nhận mới, **When** bản tin đang xử lý cũ đến lúc 15:00, **Then** lưu lịch sử đến muộn nhưng không giảm tổng phân bổ hợp lệ. |
| KA-05 | Giao tách không xóa nghĩa vụ phần còn lại | **Given** K-A đã giao và K-B chưa giao, **When** lập tổng hợp DH-520, **Then** báo giao một phần, còn COD 400.000 đồng cho K-B và không ghi thêm tiền mặt phải nộp từ khoản chuyển trực tiếp. |

**Vì sao chọn thiết kế này:**

1. **Phân bổ theo nghĩa vụ của phạm vi giao:** K-A đủ 600.000 đồng không cho phép giao cả K-B. Liên kết đến lần giao và nghĩa vụ được duyệt ngăn một nhãn chung ở cấp đơn che mất phần chưa thu.
2. **Lưu khoản nhận tách khỏi lần nhận thông báo:** RC-01 vẫn chỉ là một khoản 350.000 đồng dù nhận nhiều bản tin. Ngược lại, RC-02 là khoản riêng nên được cộng khi đã xác nhận và ghép đúng.
3. **Tách mở quyền khỏi kết quả vật lý:** mốc 14:10 giải thích vì sao được giao; POD 14:12 chứng minh kiện nào đã giao. Nếu giao thất bại sau 14:10, tiền vẫn được giữ trong hồ sơ chứ không bị xóa hoặc coi hàng đã giao.
4. **Tách chuyển trực tiếp khỏi tiền mặt giữ hộ:** bảng kê có 600.000 đồng đã thu qua tài khoản nhưng không bắt nhân viên nộp lại 600.000 đồng tiền mặt. Đối soát phải truy được nguồn nhận và người chịu trách nhiệm xử lý khoản tiền.

**Nhánh biên:** nếu RC-02 đến trước RC-01 nhưng cả hai đều đã được nguồn xác nhận và có đủ căn cứ phân bổ, kết quả cuối vẫn là 600.000 đồng; chỉ thứ tự mở quyền thay đổi theo lúc hệ thống có đủ căn cứ. Nếu RC-02 thực chất chưa ghép chắc chắn, giữ nó ở chờ phân bổ, không lấy phần vừa bằng 250.000 đồng còn thiếu làm bằng chứng ghép. Trường hợp đó chưa mở quyền giao toàn bộ K-A.

## Ngoại lệ BA phải đưa vào quy trình

### Mất kết nối tại điểm giao

Khi thiết bị không lấy được xác nhận, cần hiển thị rõ “chưa có kết quả xác minh mới”, thời điểm đồng bộ cuối và hướng xử lý. Không dùng bộ nhớ đệm cũ hoặc ảnh khách đưa để suy ra một khoản nhận mới.

Đường dự phòng có thể là bộ phận được cấp quyền xác minh trên nguồn chính thức, sau đó ghi quyết định có định danh và căn cứ để thiết bị đồng bộ lại. Nếu không có đường xác minh được chính sách cho phép, giữ kết quả ở đang xác minh và xử lý giao lại/giữ hàng theo quy trình. Không chặn thời gian chờ bằng cách ghi giả “đã thu”.

Nếu dữ liệu đã được xác nhận trước khi mất mạng, việc dùng nó để tiếp tục giao cần có điều kiện cụ thể: đúng nghĩa vụ và phiên bản, chưa được dùng cho lần giao khác, còn hiệu lực theo chính sách, cùng cơ chế chống bàn giao trùng. “Ngoại tuyến” không phải quyền bỏ qua kiểm soát.

### Khách bị trừ tiền nhưng phía nhận chưa thấy

Ghi nhận một vụ việc đang xác minh và cung cấp tham chiếu tra cứu. Không kết luận giao dịch thất bại chỉ vì hết thời gian chờ của ứng dụng. Không mặc định yêu cầu khách chuyển lại; việc này có thể tạo thu trùng khi khoản đầu về muộn.

Nếu sau giải thích khách chọn một phương án thanh toán bổ sung được quy trình cho phép, phải ghi liên kết hai lần thanh toán, hướng xử lý khoản đến muộn và trách nhiệm theo dõi. Một yêu cầu hủy ở phía ứng dụng cũng không tự chứng minh dòng tiền đã bị hủy ở ngân hàng.

### Chuyển nhầm tài khoản hoặc nhầm tham chiếu

- Sai tham chiếu nhưng đúng tài khoản được chỉ định: chuyển hàng đợi ghép thủ công nếu có đủ căn cứ; lưu người quyết định và nguồn đối chiếu.
- Chuyển vào tài khoản không thuộc phạm vi thu được ủy quyền: không xác nhận nghĩa vụ COD đã thanh toán chỉ dựa vào ảnh; áp dụng quy trình hỗ trợ chuyển nhầm và quyết định giao hàng riêng.
- Một khoản chuyển gộp: tạo các dòng phân bổ cho từng nghĩa vụ được xác định, kiểm tra tổng không vượt khoản nhận; chưa rõ phần nào thì không đoán.

### Thu tiền mặt sau khi đã có khoản chuyển

Trước khi nhận tiền mặt, thiết bị phải kiểm tra phần còn phải thu từ dữ liệu có thẩm quyền. Nếu chỉ thu phần còn thiếu, phải ghi rõ tiền mặt bao nhiêu, chuyển khoản bao nhiêu. Nếu phát hiện đã nhận trùng, giữ nguyên lịch sử hai khoản thực nhận và mở xử lý tiền thừa. Không xóa một khoản để làm bảng kê có vẻ khớp.

### Điều chỉnh hoặc đảo khoản nhận sau bàn giao

Sự kiện tài chính muộn không thay đổi việc kiện đã được bàn giao thực tế. Hệ thống cần liên kết khoản điều chỉnh với khoản gốc, tính lại phần tiền hợp lệ theo quyết định có thẩm quyền, mở chênh lệch và giao người xử lý. Không tự quy trách nhiệm cho nhân viên giao nhận chỉ vì phát sinh chênh lệch; cần đối chiếu căn cứ xác nhận mà họ đã có tại thời điểm giao.

## Dữ liệu và nhật ký phục vụ truy vết

Mức dữ liệu nên đủ trả lời bốn câu hỏi: **thu cho cái gì, tiền đến đâu, dựa trên nguồn nào, ai quyết định giao**.

| Nhóm dữ liệu | Nội dung cần xác định |
|---|---|
| Đối tượng logistics | Mã đơn, vận đơn, kiện, lần giao, phạm vi hàng và phiên bản nghĩa vụ COD |
| Nghĩa vụ | Số phải thu, tiền tệ, căn cứ điều chỉnh, thời điểm hiệu lực, người duyệt |
| Khoản nhận | Mã khoản nhận nội bộ, nguồn, mã giao dịch tại nguồn, tài khoản nhận được che phù hợp, số tiền, hình thức thu |
| Xác minh | Trạng thái gốc, ý nghĩa nghiệp vụ, thời điểm sự kiện tại nguồn, thời điểm nhận, kết quả tra cứu bổ sung |
| Phân bổ | Khoản nhận nào, nghĩa vụ nào, số tiền, trạng thái hiệu lực, người hoặc quy tắc tạo phân bổ |
| Quyết định giao | Kết quả kiểm tra, căn cứ xác nhận, số tiền còn phải thu lúc quyết định, người thực hiện hoặc người phê duyệt ngoại lệ |
| Bàn giao | Nhật ký quét mã, POD, kết quả từng kiện và thời điểm thực tế |
| Đối soát | Mã bảng kê, khoản chuyển trực tiếp, tiền mặt nhân viên giữ, chứng từ nộp tiền và chênh lệch cần xử lý |

Không cần đưa toàn bộ sao kê vào màn hình tài xế. Chỉ hiển thị thông tin tối thiểu cho công việc, che dữ liệu tài khoản theo vai trò. Nếu lưu ảnh, phải có mục đích, quyền truy cập và thời hạn lưu phù hợp chính sách doanh nghiệp; tránh để ảnh chứa giao dịch không liên quan bị chia sẻ trong nhóm chat vận hành.

Nhật ký quét mã và nhật ký tiền bổ sung cho nhau, không thay thế nhau. Một lần quét “giao thành công” không được tự sinh khoản tiền nhận; một khoản tiền nhận không được tự sinh POD. Việc sửa nhầm phải tạo dấu vết điều chỉnh, không xóa lịch sử để làm đẹp báo cáo.

## Tác động công nghệ nhìn từ vận hành giao nhận

BA không cần thiết kế hạ tầng thanh toán trong bài toán này, nhưng cần mô tả kết quả vận hành khi công nghệ hoạt động không như luồng thuận:

| Tình huống công nghệ | Tác động nếu thiếu quy tắc | Yêu cầu nghiệp vụ cần có |
|---|---|---|
| Thông báo gửi lặp | Tăng giả thực thu, mở giao khi thực tế còn thiếu | Xử lý lặp không tạo thêm khoản nhận/phân bổ; cùng khoản chỉ tác động số dư đúng một lần |
| Bản tin đến sai thứ tự | Từ đã nhận quay lại chờ hoặc từ thất bại thành đủ tiền không có căn cứ | Phân biệt thời điểm sự kiện và thời điểm tiếp nhận; dùng phiên bản, lịch sử và nguồn tra cứu có thẩm quyền |
| Hai thiết bị cùng xác nhận | Hai lần giao dùng chung một khoản nhận | Kiểm tra phân bổ và điều kiện bàn giao trên dữ liệu thống nhất tại thời điểm chấp nhận thao tác |
| Nguồn thanh toán chậm | Tài xế chờ, khách trả thêm hoặc hàng bị giao sai | Có trạng thái đang xác minh, thời hạn chuyển xử lý và đường dự phòng được duyệt |
| Mất mạng rồi gửi lại thao tác | Ghi thêm khoản tiền mặt hoặc POD trùng | Giữ mã thao tác để nhận diện lần gửi lại; đồng bộ không nhân đôi nghiệp vụ |
| COD được điều chỉnh khi tài xế đang giao | Thiết bị dùng số cũ và xác nhận sai số còn phải thu | Phát hiện phiên bản cũ, yêu cầu tải lại hoặc xin phê duyệt theo quy trình |

Không áp dụng quy tắc máy móc “thành công là trạng thái cuối không bao giờ đổi”. Bản tin đang xử lý cũ không được hạ kết quả mới, nhưng một sự kiện đảo tiền hợp lệ phát sinh sau đó vẫn phải được ghi nhận như sự kiện mới có liên kết với khoản gốc.

## Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí sau là mẫu để BA hoàn thiện cùng vận hành, tài chính và bên cung cấp nguồn xác nhận; không thay thế việc chốt chính sách của từng đơn vị.

| Ca kiểm thử | Dữ kiện đầu vào | Kết quả phải quan sát được |
|---|---|---|
| Chỉ có ảnh | Nghĩa vụ 600.000 đồng; khách tải ảnh 600.000 đồng; chưa có khoản nhận được xác nhận | Hiển thị đang xác minh; thực thu xác nhận bằng 0; chưa mở bàn giao theo luồng thu đủ |
| Đã nhận nhưng chưa ghép | Có khoản ghi có 600.000 đồng, không đủ căn cứ xác định vận đơn | Khoản nhận chờ phân bổ; không tự chọn đơn gần nhất để mở giao |
| Nhận thiếu | Xác nhận và phân bổ 350.000 đồng cho nghĩa vụ 600.000 đồng | Còn phải thu 250.000 đồng; chưa giao toàn bộ phạm vi của nghĩa vụ đó |
| Nhận nhiều lần | Thêm khoản riêng 250.000 đồng, đã ghép và hợp lệ | Tổng đúng 600.000 đồng; mở điều kiện thanh toán, chưa tự ghi POD |
| Thông báo trùng | Gửi lại sự kiện của khoản 350.000 đồng nhiều lần | Không tăng số tiền, không thêm dòng phân bổ hiệu lực trùng |
| Hai khoản giống số tiền | Hai mã khoản nhận riêng, cùng 300.000 đồng, được nguồn xác nhận | Không loại nhầm một khoản chỉ vì số tiền và thời gian gần nhau; chỉ phân bổ khi đủ căn cứ |
| Dùng khoản thu hai lần | Khoản 600.000 đồng đã phân bổ hết cho LG-A1; thiết bị khác muốn phân bổ lại | Từ chối vượt phân bổ; giữ nguyên lịch sử và thông báo lý do |
| Đến sai thứ tự | Đã có xác nhận mới, sau đó nhận trạng thái đang xử lý cũ của cùng khoản | Không hạ trạng thái chỉ theo thứ tự nhận; lưu được cả lịch sử sự kiện |
| Mất mạng, chưa xác nhận | Ảnh đã có, nguồn xác minh không truy cập được | Không tự xác nhận đủ tiền; có đường xử lý dự phòng hoặc giữ chờ theo chính sách |
| Thay đổi COD | Thiết bị đang dùng phiên bản 1; nguồn có phiên bản 2 trước quyết định giao | Không chấp nhận quyết định dựa trên số tiền cũ mà không xử lý xung đột |
| Giao một phần | Chỉ K-A đủ tiền và đã có POD | K-A đã giao, K-B chưa giao; nghĩa vụ K-B còn 400.000 đồng; toàn đơn không bị đóng nhầm |
| Nộp tiền cuối ca | 600.000 đồng khách chuyển trực tiếp vào tài khoản doanh nghiệp | Bảng kê nhận diện hình thức chuyển trực tiếp; không tạo thêm nghĩa vụ nộp tiền mặt 600.000 đồng cho tài xế |
| Đảo tiền sau giao | Có sự kiện điều chỉnh hợp lệ liên kết khoản đã thu | Mở ngoại lệ tài chính, giữ POD và căn cứ quyết định tại thời điểm giao; không xóa khoản gốc |
| Thu thừa | Nhận 650.000 đồng cho nghĩa vụ 600.000 đồng | Chỉ phân bổ 600.000 đồng; 50.000 đồng được theo dõi riêng; quyết định giao theo chính sách tiền thừa đã duyệt |

Ngoài từng kết quả trên, cần nghiệm thu khả năng giải thích: người được cấp quyền phải tra được vì sao một lần giao được mở hoặc bị chặn mà không cần yêu cầu tài xế gửi ảnh qua nhiều nhóm chat.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Tải ảnh 600.000 đồng là đổi ngay thành đã thu đủ | Nhầm khai báo phía khách với tiền thực nhận; có thể giao hàng khi tiền chưa vào đúng nơi | Sai: ảnh → đã thu. Đúng: ảnh → đang xác minh; chỉ phân bổ sau xác nhận từ nguồn được chấp nhận. |
| Ghép khoản chuyển chỉ vì bằng số còn thiếu | Không có tham chiếu đáng tin cậy; khoản tiền của vận đơn khác bị sử dụng nhầm | Giữ khoản nhận chờ phân bổ, xác minh căn cứ và người duyệt trước khi liên kết nghĩa vụ; không tự chọn đơn gần thời điểm nhất. |
| Cộng tiền lần nữa khi thông báo hoặc thao tác đồng bộ được gửi lại | Dùng từng bản tin làm một khoản thu; thực thu bị tăng giả và mở quyền giao sai | Nhận diện khoản theo nguồn, tài khoản và mã giao dịch phù hợp; gửi lại cùng khoản không tạo thêm khoản nhận hay dòng phân bổ hiệu lực. |
| Dùng trạng thái của bản tin nhận sau cùng bất kể thời điểm nguồn | Mạng làm đảo thứ tự tiếp nhận; kết quả đã nhận bị hạ về đang xử lý | Đối chiếu thời điểm/phiên bản sự kiện với nguồn có thẩm quyền. Bản tin cũ chỉ bổ sung lịch sử; sự kiện đảo tiền hợp lệ mới phải mở ngoại lệ riêng. |
| Đóng toàn đơn hoặc tự sinh POD khi một phần COD đã đủ | Gộp trục tiền với trục giao và bỏ qua phạm vi kiện | Mở quyền chỉ cho nghĩa vụ tương ứng; sau bàn giao mới ghi POD từng kiện/lần giao, giữ phần hàng và COD còn lại mở. |
| Yêu cầu tài xế nộp lại tiền mặt bằng số khách chuyển trực tiếp | Bảng kê không phân biệt hình thức thu và nơi nhận; gây lệch trách nhiệm hoặc thu trùng | Tách cột chuyển trực tiếp, tiền mặt thực giữ và chứng từ nộp; chỉ tính nghĩa vụ nộp tiền mặt từ khoản tiền nhân viên thực sự giữ. |
| Mất mạng thì ghi đã thu dựa vào ảnh, hoặc bắt khách chuyển lại ngay | Không có đường dự phòng được duyệt; dễ giao thiếu tiền hoặc phát sinh hai khoản thanh toán | Giữ đang xác minh, nêu thời điểm đồng bộ cuối; dùng nhân sự được cấp quyền xác nhận qua nguồn chính thức và lưu căn cứ. Nếu chưa xác minh được thì xử lý chờ/giao lại theo chính sách. |

## Bài thực hành

Các bài độc lập, số tiền đều là đồng Việt Nam, hàng thông thường và người thực hiện có đúng thẩm quyền đã nêu. Mỗi bài áp dụng luồng thu đủ trước bàn giao; không có hoàn, đảo, phí hay điều chỉnh khác ngoài dữ kiện đề bài.

### Bài 1. Phân biệt tiền vào tài khoản với tiền được phân bổ

Một nghĩa vụ COD cho lần giao **LG-81** là **800.000 đồng**. Doanh nghiệp chỉ chấp nhận khoản nhận đã được xác minh và phân bổ. Không có khoản trả trước.

1. Khách gửi ảnh khai báo chuyển 800.000 đồng.
2. Nguồn được chấp nhận xác nhận khoản **RC-A** là 500.000 đồng, đủ căn cứ ghép cho LG-81.
3. Thông báo RC-A được gửi lặp một lần.
4. Có khoản **RC-B** là 300.000 đồng vào đúng tài khoản nhận nhưng chưa đủ căn cứ xác định thuộc LG-81 hay một vận đơn khác.
5. Chưa có POD.

**Đầu ra:** lập kết quả gồm số đã phân bổ hợp lệ, còn phải thu, điều kiện bàn giao, cách xử lý RC-B và dữ kiện không được cộng thêm. Sau đó lập kết quả thứ hai cho nhánh riêng: RC-B được xác minh chắc chắn thuộc LG-81 và được phân bổ hợp lệ.

### Bài 2. Bản tin cũ, bản tin trùng và quét kiện

LG-92 có COD **700.000 đồng**, gắn một kiện K-92. Nguồn xác nhận **RC-92** đúng tài khoản, tiền tệ và tham chiếu, đã nhận 700.000 đồng tại 09:03; hệ thống đã phân bổ đủ ngay khi nhận xác nhận này. Đến 09:05, hệ thống nhận bản tin “đang xử lý” phát sinh lúc 09:01 của chính RC-92. Đến 09:06 nhận lại thông báo đã nhận của cùng khoản. Nhân viên quét K-92 hai lần tại điểm giao, nhưng chưa bàn giao và chưa có POD. Không có chặn khác.

**Đầu ra:** ghi kết quả sau mỗi sự kiện đến muộn/gửi lặp/quét lặp: tổng phân bổ, trạng thái mở quyền thanh toán và trạng thái giao. Nêu những lịch sử cần giữ và lý do không cộng tiền hoặc tự ghi giao thành công.

### Bài 3. Xác minh dự phòng khi mất kết nối

LG-93 có COD **600.000 đồng**. Trước khi mất mạng, hệ thống đã xác nhận và phân bổ **RC-93A = 250.000 đồng**, vẫn còn hiệu lực. Khách đưa ảnh khai báo thêm 350.000 đồng nhưng thiết bị chưa có kết quả nguồn. Chính sách cho phép bộ phận tài chính dùng kênh nội bộ được kiểm soát để xác nhận dự phòng và cho phép nhân viên tiếp tục giao sau xác nhận đầy đủ.

Sau khi tra cứu trên công cụ nguồn chính thức được cấp quyền, **TC-01** xác nhận khoản **RC-93B = 350.000 đồng** vào đúng tài khoản được chỉ định, đúng LG-93, chưa phân bổ nơi khác. Hồ sơ **XM-93** ghi nguồn, mã khoản nhận, thời điểm xác minh và người xác minh; khoản này được phân bổ theo quy trình dự phòng đã duyệt. Hai khoản đều là khách chuyển trực tiếp vào tài khoản doanh nghiệp. Chưa có bàn giao thực tế.

**Đầu ra:** so sánh quyết định trước và sau XM-93; liệt kê dữ liệu cần chuyển về hệ thống khi nối mạng, cách xử lý thông báo tự động RC-93B đến sau và số tiền mặt nhân viên phải nộp. Không dùng việc mất mạng làm căn cứ bỏ qua POD.

### Bài 4. Thiết kế đầu ra cho giao một phần và tiền chờ phân bổ

DH-204 / VD-204 gồm K-X và K-Y. Nghĩa vụ được duyệt riêng cho K-X là **400.000 đồng**, K-Y là **600.000 đồng**. LG-X1 chỉ giao K-X. Khoản **RC-204 = 600.000 đồng** đã được xác nhận vào tài khoản doanh nghiệp. Người có thẩm quyền chỉ duyệt phân bổ **400.000 đồng cho K-X**; **200.000 đồng còn lại chờ quyết định**, chưa được phép phân bổ cho K-Y. Chính sách cho phép giao phần đã đủ COD trong khi số dư chưa phân bổ được theo dõi riêng. K-X sau đó được bàn giao và có POD; K-Y chưa giao. Không nhận tiền mặt.

**Đầu ra:**

- Lập bảng tổng hợp khoản nhận, phân bổ, số dư chờ xử lý, COD còn lại từng phần và trách nhiệm tiền mặt.
- Viết ít nhất ba quy tắc kèm tiêu chí Given–When–Then cho mở quyền K-X, bảo toàn K-Y chưa giao và ngăn dùng lại phần RC-204 đã phân bổ.
- Xử lý yêu cầu từ thiết bị khác muốn tự dùng cả 600.000 đồng của RC-204 cho K-Y; nêu ai phải xử lý 200.000 đồng còn lại mà không giả định đã hoàn tiền.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Trước khi RC-B được ghép chắc chắn, chỉ có **500.000 đồng** được phân bổ hợp lệ cho LG-81; còn phải thu **300.000 đồng**, chưa đủ điều kiện bàn giao. RC-B nằm ở chờ phân bổ, phải xác minh theo quy trình có thẩm quyền, không tự ghép vì bằng phần còn thiếu. Ảnh 800.000 đồng và bản tin lặp RC-A không tạo tiền mới. Tổng dòng tiền đã xác nhận vào tài khoản là 800.000 đồng nhưng chưa đồng nghĩa cả số đó thuộc LG-81. Ở nhánh RC-B đã được xác minh và phân bổ đúng, tổng phân bổ là **800.000 đồng**, còn thu **0 đồng** và đủ điều kiện về thanh toán; vẫn chưa được ghi hàng đã giao khi chưa bàn giao/POD.

**Bài 2.** Cả ba bước đều giữ tổng phân bổ **700.000 đồng**, còn thu **0 đồng**, điều kiện thanh toán đã mở nhưng kiện **chưa giao**. Bản tin 09:01 đến lúc 09:05 không ghi đè xác nhận 09:03 vì phản ánh diễn biến cũ; thông báo lặp 09:06 không phải khoản nhận mới. Hai lần quét không tạo tiền và không thay POD. Giữ thời điểm nguồn, thời điểm tiếp nhận, mã khoản nhận, kết quả xử lý lặp và nhật ký từng lần quét với liên kết thao tác; không xóa dấu vết chỉ để báo cáo có một dòng.

**Bài 3.** Trước XM-93, chỉ xác nhận **250.000 đồng**, còn **350.000 đồng**, chưa cho bàn giao bằng căn cứ ảnh. Sau xác minh và phân bổ dự phòng hợp lệ, tổng là **600.000 đồng**, còn **0 đồng**, được mở quyền thanh toán cho LG-93 theo chính sách đã cho. Chỉ ghi đã giao sau bàn giao thật và POD. Khi nối mạng, đồng bộ hồ sơ XM-93, nguồn và mã RC-93B, số tiền, phạm vi/phiên bản nghĩa vụ, người và thời điểm xác minh, dòng phân bổ, căn cứ quyết định cùng nhật ký quét/POD nếu sau đó có giao. Thông báo tự động RC-93B phải nối về chính khoản đã ghi, không cộng thêm 350.000 đồng. Nhân viên phải nộp **0 đồng tiền mặt** vì cả hai khoản đều chuyển trực tiếp; vẫn cần đối soát nguồn và bảng kê.

**Bài 4.** Bảng tổng hợp tối thiểu:

| Đối tượng | Kết quả đúng |
|---|---|
| RC-204 | Nhận 600.000 đồng; phân bổ K-X 400.000 đồng; số dư chờ quyết định 200.000 đồng |
| K-X / LG-X1 | Phải thu 400.000 đồng; đã phân bổ 400.000 đồng; còn 0 đồng; đã giao có POD |
| K-Y | Phải thu 600.000 đồng; đã phân bổ 0 đồng; còn 600.000 đồng; chưa giao |
| Trách nhiệm tiền | Khách chuyển trực tiếp 600.000 đồng; tiền mặt phải nộp từ ca này 0 đồng; tài chính theo dõi số dư 200.000 đồng |

Ba tiêu chí mẫu:

1. **Given** K-X có nghĩa vụ 400.000 đồng và phân bổ hợp lệ đúng 400.000 đồng, **When** yêu cầu mở quyền LG-X1, **Then** mở điều kiện thanh toán theo chính sách; không tự ghi POD. Vì mở quyền và thực hiện giao là hai sự kiện khác nhau.
2. **Given** K-X đã có POD còn K-Y chưa giao, **When** tổng hợp DH-204, **Then** báo giao một phần và giữ COD K-Y **600.000 đồng**. Vì 200.000 đồng chưa phân bổ không tự làm giảm nghĩa vụ K-Y.
3. **Given** RC-204 đã phân bổ 400.000 đồng cho K-X, **When** thiết bị khác đề nghị dùng cả 600.000 đồng cho K-Y, **Then** từ chối vì vừa dùng lại phần đã phân bổ vừa thiếu phê duyệt cho số dư. Lưu yêu cầu và lý do từ chối để truy vết.

Tài chính hoặc vai trò được ủy quyền phải xác định cách xử lý **200.000 đồng** theo chính sách, lưu người duyệt và liên kết khoản gốc. Chưa có quyết định thì tiếp tục chờ; không tự hoàn, tự bù trừ, đổi thành doanh thu hay báo khoản đó đã được xử lý xong. Tổng COD còn lại của hàng chưa giao vẫn là 600.000 đồng, khác với 200.000 đồng tiền đã nhận nhưng chưa có phân bổ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao khoản ghi có vào đúng tài khoản vẫn có thể chưa đủ để xác nhận COD của một lần giao?
2. Điều kiện thanh toán đã mở khác với giao thành công và đã đối soát như thế nào?
3. Vì sao không dùng riêng số tiền, tên người gửi hoặc một mã giao dịch không có phạm vi nguồn để loại trùng?
4. Bản tin đang xử lý cũ đến muộn khác với sự kiện đảo tiền hợp lệ sau bàn giao ở điểm nào?
5. Khách chuyển trực tiếp 600.000 đồng vào tài khoản doanh nghiệp có làm nhân viên phát sinh nghĩa vụ nộp 600.000 đồng tiền mặt không? Vì sao?
6. Cần giữ những căn cứ tối thiểu nào để giải thích quyết định giao mà không chia sẻ toàn bộ sao kê hoặc thông tin đăng nhập ngân hàng?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Đúng nơi nhận chưa đồng nghĩa đúng nghĩa vụ.** Khoản nhận có thể chưa ghép được, đã phân bổ hết cho phạm vi khác hoặc cần xử lý ngoại lệ. Chỉ phần được xác nhận và phân bổ hợp lệ mới được dùng để tính COD của lần giao đang xét.
2. **Đó là ba trục độc lập.** Mở điều kiện thanh toán cho phép xét tiếp điều kiện bàn giao; giao thành công phải có thực tế bàn giao và POD đúng phạm vi; đã đối soát cần kết quả khớp nguồn, bảng kê và trách nhiệm tiền. Tự chuyển cả ba cùng lúc sẽ che thiếu hàng hoặc lệch tiền.
3. **Các dấu hiệu này không bảo đảm duy nhất.** Hai khoản thật có thể cùng tiền và tên, còn mã giao dịch có thể chỉ duy nhất trong một nguồn/tài khoản. Cần định danh theo phạm vi nguồn đã thống nhất để vừa không nhân đôi một khoản, vừa không loại nhầm hai khoản thật.
4. **Một bên là thông tin cũ, một bên là diễn biến tài chính mới.** Không dùng thứ tự đến để hạ xác nhận mới bằng trạng thái đang xử lý cũ; nhưng phải ghi nhận đảo tiền hợp lệ, mở xử lý chênh lệch và giữ POD cùng căn cứ lúc quyết định giao.
5. **Không.** Tiền đã vào nơi nhận của doanh nghiệp, không nằm trong tay nhân viên. Bảng kê ghi hình thức chuyển trực tiếp và đối soát khoản đó, chỉ phát sinh nghĩa vụ nộp tiền mặt với khoản nhân viên thực sự thu và giữ theo quy trình.
6. **Giữ liên kết logistics và căn cứ quyết định.** Cần phạm vi kiện/lần giao, nghĩa vụ và phiên bản, khoản nhận/nguồn/tham chiếu, số phân bổ, người hoặc quy tắc xác minh, thời điểm quyết định, nhật ký quét và POD nếu có giao. Phân quyền và che dữ liệu giúp kiểm tra được quyết định mà không lộ giao dịch không liên quan; tuyệt đối không cần mật khẩu hay OTP của khách.

</details>

## Checklist nghiệm thu

- [ ] Phạm vi kiện, vận đơn, lần giao và phiên bản nghĩa vụ COD được xác định trước khi kiểm tra quyền bàn giao.
- [ ] Ca chỉ có ảnh hoặc thông tin trừ tiền phía gửi giữ trạng thái đang xác minh, không tăng thực thu xác nhận.
- [ ] Mỗi nguồn xác nhận có ý nghĩa trạng thái đã thống nhất; khoản nhận phải đúng nơi nhận được ủy quyền và tiền tệ.
- [ ] Ca khoản nhận chưa đủ căn cứ ghép giữ chờ phân bổ; cùng số tiền không tự mở quyền giao.
- [ ] Tổng phân bổ một khoản không vượt phần còn được phép sử dụng; kiểm thử cả hai thiết bị cùng dùng một khoản.
- [ ] Bản tin trùng và thao tác gửi lại không tạo thêm tiền, phân bổ hoặc POD; lịch sử thao tác vẫn truy được.
- [ ] Bản tin đang xử lý cũ đến muộn không hạ xác nhận mới; sự kiện đảo hợp lệ mở ngoại lệ và không xóa POD.
- [ ] Giao một phần chỉ kết thúc đúng kiện/lần giao có POD, giữ COD của phần còn lại theo phê duyệt, không chia tiền tùy ý.
- [ ] Khi mất mạng, ca chưa xác minh có đường xử lý được duyệt hoặc tiếp tục chờ; mọi xác nhận dự phòng có người, nguồn và tham chiếu để đồng bộ.
- [ ] Bảng kê tách tiền chuyển trực tiếp, tiền mặt thực giữ, số dư chưa phân bổ và chênh lệch; không buộc nhân viên nộp lại khoản chuyển trực tiếp.
- [ ] Có thể truy ngược quyết định mở/chặn giao đến khoản nhận, phân bổ, thời điểm quyết định, nhật ký quét và POD theo quyền truy cập mà không lộ dữ liệu ngân hàng không cần thiết.

## Điểm chốt khi phân tích nghiệp vụ

Một thiết kế COD đáng tin cậy không hỏi duy nhất “có ảnh chuyển tiền chưa?” mà trả lời được toàn bộ chuỗi: **đúng nghĩa vụ, đúng bên nhận, đúng khoản tiền, đúng phân bổ, đúng quyết định giao và đúng trách nhiệm đối soát**. Tách các bước này giúp giữ hàng và tiền khớp nhau ngay cả khi giao một phần, trả nhiều lần, quét trùng, cập nhật sai thứ tự hoặc mất kết nối.

## Tài liệu tham khảo

Các nguồn dưới đây dùng để đối chiếu việc xác nhận tiền, nhận diện sự kiện và truy vết; không mặc định một tên trạng thái của nhà cung cấp áp dụng cho mọi đơn vị COD. Chính sách nguồn được chấp nhận, ngoại lệ giao và trách nhiệm đối soát phải được các bên có thẩm quyền thống nhất.

1. [Stripe Docs — Fulfill orders](https://docs.stripe.com/checkout/fulfillment) — Tra cứu cách gắn kết quả thanh toán được xác nhận với quyết định hoàn tất nghĩa vụ giao hàng, thay vì dựa riêng vào màn hình do người trả cung cấp.
2. [Stripe Docs — Webhooks](https://docs.stripe.com/webhooks) — Tra cứu hành vi sự kiện lặp và thứ tự sự kiện; dùng để xây tiêu chí không cộng trùng khoản thu hoặc ghi đè kết quả mới bằng bản tin cũ.
3. [ISO 20022 — Trang chính thức](https://www.iso20022.org/) — Tra cứu danh mục thông điệp Payments và Cash Management, tham chiếu giao dịch và thông tin báo cáo khoản tiền; giúp làm rõ dữ kiện cần có từ nguồn xác nhận trước khi phân bổ COD.
4. [NAPAS — Trang chính thức](https://napas.com.vn/) — Tra cứu thông tin dịch vụ chuyển tiền NAPAS 247 và VietQR để đối chiếu kênh thanh toán và thông tin bên nhận; không xem mã QR hoặc ảnh giao dịch là chứng cứ thay thế khoản nhận đã xác minh.
