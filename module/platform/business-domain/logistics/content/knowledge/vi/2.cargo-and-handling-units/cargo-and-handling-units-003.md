# Quan hệ giữa một vận đơn với nhiều kiện và nhiều lần giao

> Một vận đơn gom phạm vi dịch vụ, không biến nhiều kiện thành một vật thể và không biến nhiều lần giao thành một lần duy nhất. Kết quả giao, bằng chứng nhận và khoản thu phải có phạm vi đủ rõ để chỉ ra kiện nào đã hoàn tất, kiện nào còn mở và lần giao nào tạo ra kết quả đó.

## Mục tiêu học tập

- Phân biệt thành phần vận đơn, phạm vi lần giao và kết quả riêng của từng kiện.
- Thiết kế quan hệ chi tiết kiện–lần giao để giữ lịch sử hẹn lại, giao thành công và phần chưa thực hiện.
- Tính số lần thực hiện và kết quả tổng hợp từ đúng tập kiện, không đếm lượt quét hoặc bản gửi lại.
- Kiểm chứng POD, sự kiện đến muộn và khoản thu COD theo đúng phạm vi bằng chứng.
- Lập quy tắc nghiệm thu cho giao một phần, giao lại và kết thúc hỗn hợp mà không đóng nhầm nghĩa vụ tiền.

Trong vận hành logistics, câu “vận đơn đã giao lần hai” thường thiếu hai thông tin quan trọng: lần thứ hai của **kiện nào**, và kết quả của **từng kiện** trong lần đó. Một vận đơn ba kiện có thể được mang đi giao cùng nhau, tách thành nhiều lượt, hoặc chỉ một kiện phải giao lại. Nếu lấy số lần giao hay trạng thái trên đầu vận đơn để thay cho lịch sử từng kiện, nhân viên dễ đóng sớm phần hàng chưa giao và ghi thu hộ trùng.

Bài học xây dựng mô hình quan hệ phục vụ phân tích nghiệp vụ, đối chiếu nhật ký quét mã, bằng chứng giao hàng và bảng kê COD. Mã, tiền và chính sách trong ví dụ là dữ liệu giả định. Không có số lần giao tối đa, quy tắc thu tiền hay điều kiện hoàn hàng chung được suy ra từ bài này.

## 1. Xác định đúng bốn đối tượng và phạm vi bài học

| Đối tượng | Vai trò trong bài | Điều không được đồng nhất |
| --- | --- | --- |
| Đơn hàng | Yêu cầu thương mại gắn với hàng và bên mua/bán | Một đơn không mặc nhiên chỉ có một vận đơn |
| Vận đơn | Hồ sơ định danh phạm vi dịch vụ vận chuyển đang xét | Không phải bản thân kiện, chuyến xe hay lần giao |
| Kiện hàng | Đơn vị vật lý được nhận diện và bàn giao riêng trong tình huống | Một nhãn vận đơn trên ba kiện không đủ phân biệt ba vật thể |
| Lần giao | Một lần thực hiện giao cuối có phạm vi kiện, thời điểm, người thực hiện và kết quả | Không phải một bản quét, một lần gửi dữ liệu hay toàn bộ chuyến xe |

“Vận đơn” ở đây là đối tượng nghiệp vụ của một dịch vụ giao nhận giả định, không phải cách giải thích pháp lý cho mọi loại chứng từ vận tải. Khi khảo sát một doanh nghiệp, cần chốt ý nghĩa của mã vận đơn, mã kiện và mã lần giao trước khi đưa chúng vào yêu cầu.

Phạm vi phân tích chính là **một vận đơn chứa nhiều kiện**, còn việc một đơn được tách sang nhiều vận đơn là ngữ cảnh bên ngoài. Trong mô hình minh họa, một kiện chỉ thuộc **một vận đơn đang có hiệu lực cho dịch vụ giao cuối đang xét**. Nếu doanh nghiệp có chuyển nhà thầu hoặc cấp vận đơn thay thế, phải quản lý liên kết và hiệu lực lịch sử; không được tự áp dụng ràng buộc này cho toàn bộ chuỗi vận tải của mọi mô hình.

## 2. Tại sao không thể chỉ lưu danh sách kiện và một kết quả giao chung?

Giả sử vận đơn `VD-730` có `K-A`, `K-B`, `K-C`. Nhân viên nhận hai kiện A và B cho lần giao `LG-01`, trong khi C còn chờ xử lý tại bưu cục. Khách nhận A nhưng xin hẹn lại B.

Một trường `VD-730.status = DELIVERED` sẽ che khuất cả B và C. Một trường `VD-730.status = FAILED` lại phủ nhận kết quả thật của A. Còn `attempt_count = 1` trên đầu vận đơn không nói được C đã được giao thử hay chưa.

Cần ít nhất ba lớp dữ liệu:

1. **Thành phần vận đơn:** những kiện nào thuộc phạm vi dịch vụ đang được theo dõi.
2. **Phạm vi từng lần giao:** trong lần `LG-01`, nhân viên thực sự được giao và thực hiện việc giao cho những kiện nào.
3. **Kết quả theo kiện trong lần giao:** A đã giao, B hẹn lại, C không thuộc lần này.

Lớp thứ ba là nơi gắn kết quả, lý do, bằng chứng và liên kết tiền. Nếu chỉ có quan hệ `vận đơn → lần giao`, hệ thống không đủ dữ liệu để giải thích kết quả hỗn hợp.

## 3. Quan hệ vận đơn, kiện và lần giao

### 3.1. Quan hệ thành phần: một vận đơn có nhiều kiện

Danh sách kiện của vận đơn phải chứa **mã từng kiện**, không chỉ một số lượng như “3 kiện”. Số lượng dùng để kiểm tra đủ/thiếu; danh sách mã dùng để xác định chính xác kiện nào đang ở đâu.

Ví dụ cấu trúc nghiệp vụ:

| Vận đơn | Kiện | Thuộc phạm vi từ | Thuộc phạm vi đến | Ghi chú |
| --- | --- | --- | --- | --- |
| `VD-730` | `K-A` | Khi chấp nhận danh sách nhận gửi | Chưa kết thúc | COD phân bổ 250.000 đồng |
| `VD-730` | `K-B` | Khi chấp nhận danh sách nhận gửi | Chưa kết thúc | COD phân bổ 350.000 đồng |
| `VD-730` | `K-C` | Khi chấp nhận danh sách nhận gửi | Chưa kết thúc | COD phân bổ 400.000 đồng |

Trong ví dụ này, danh sách đã được chốt trước khi giao. “Đã chốt ba kiện” không có nghĩa hãng đã nhận đủ hàng vật lý: việc nhận giữ vẫn cần bằng chứng tiếp nhận. Nếu một kiện bị đóng gói lại thành hai kiện mới, phải có nghiệp vụ thay đổi thành phần và truy nguyên; không sửa số lượng từ 3 sang 4 mà bỏ mất quan hệ trước–sau.

### 3.2. Quan hệ thực hiện: một lần giao có thể bao gồm nhiều kiện

Một lượt đến địa chỉ của cùng người nhận có thể bao gồm A và B. Nếu tổ chức dùng một mã lần giao cho lượt đó, cần một bản ghi chi tiết cho mỗi kiện:

| Mã lần giao | Mã kiện | Kết quả riêng | Căn cứ |
| --- | --- | --- | --- |
| `LG-01` | `K-A` | Đã giao | Bằng chứng nhận A và khoản thu gắn A |
| `LG-01` | `K-B` | Chưa giao, hẹn lại | Lý do, thời điểm và thông tin tiếp tục giữ B |

Không tự thêm C vào bảng chỉ vì C có cùng vận đơn. Có mặt trong vận đơn là quan hệ dịch vụ; có mặt trong lần giao là quan hệ thực hiện.

Một chuyến xe đi 40 địa chỉ không vì vậy được coi là một lần giao của mọi kiện. Cần phân biệt mã chuyến, điểm dừng và lần giao. Bài sử dụng `LG` cho một lần thực hiện tại một điểm nhận cụ thể; doanh nghiệp có định nghĩa khác phải nêu rõ và điều chỉnh quan hệ cho nhất quán.

### 3.3. Quan hệ qua thời gian: một kiện có thể xuất hiện trong nhiều lần giao

B hẹn lại ở `LG-01`, được giao thành công ở `LG-02`. Hai bản ghi phải cùng tồn tại. Không sửa dòng của `LG-01` thành “đã giao” để phản ánh hiện tại, vì như vậy lịch sử hẹn lại bị mất và báo cáo hiệu quả lần giao đầu sẽ sai.

Khi một lần giao chứa nhiều kiện và một kiện xuất hiện trong nhiều lần giao, **quan hệ giữa kiện và lần giao là nhiều–nhiều theo thời gian**, được thể hiện bằng các dòng chi tiết. Một dòng có khóa nghiệp vụ `(mã lần giao, mã kiện)` trong phạm vi hệ thống giả định này. Nếu kết quả của dòng cần điều chỉnh, phải lưu dấu vết hiệu chỉnh thay vì tạo thêm dòng thứ hai như một lần giao mới.

```mermaid
flowchart LR
    DH["Đơn hàng: yêu cầu thương mại"] --> VD["Vận đơn VD-730: phạm vi dịch vụ"]
    VD --> A["Kiện K-A"]
    VD --> B["Kiện K-B"]
    VD --> C["Kiện K-C"]
    L1["Lần giao LG-01"] --> DA["Chi tiết LG-01 / K-A: đã giao"]
    L1 --> DB["Chi tiết LG-01 / K-B: hẹn lại"]
    DA --> A
    DB --> B
    L2["Lần giao LG-02"] --> D2B["Chi tiết LG-02 / K-B: đã giao"]
    L2 --> D2C["Chi tiết LG-02 / K-C: hẹn lại"]
    D2B --> B
    D2C --> C
    L3["Lần giao LG-03"] --> D3C["Chi tiết LG-03 / K-C: đã giao"]
    D3C --> C
    DA --> POD["Bằng chứng giao: đúng phạm vi kiện"]
    D2B --> POD
    D3C --> POD
```

Sơ đồ thể hiện các quan hệ, không yêu cầu triển khai một bảng cơ sở dữ liệu cho mỗi ô. Điểm cần bảo toàn là khả năng truy vấn từ vận đơn đến từng kiện, từ kiện đến toàn bộ các lần giao và từ một kết quả đến đúng bằng chứng.

## 4. Định nghĩa vòng đời lần giao trước khi tính số lần

“Đã phân công”, “đã xuất đi giao” và “đã thực hiện giao” là ba mốc có thể khác nhau. Không chốt định nghĩa sẽ khiến hai báo cáo dùng cùng tên nhưng cho số khác nhau.

Một quy ước của dịch vụ học tập:

| Mốc | Ý nghĩa | Có tính là một lần giao đã thực hiện cho kiện không? |
| --- | --- | --- |
| Lập lịch hoặc hẹn giao | Dự kiến sẽ giao, chưa thực hiện | Không |
| Phân công cho nhân viên | Đã có người phụ trách, chưa chứng minh đã đến thực hiện | Không |
| Nhận kiện để đi giao | Có bằng chứng nhận giữ; kiện đang trong nhiệm vụ | Chưa đủ để tính theo quy ước này |
| Thực hiện tại điểm nhận và có kết quả được ghi nhận | Có thời điểm, phạm vi kiện, người thực hiện, kết quả và căn cứ | Có, với đúng kiện được thực hiện |
| Hủy phân công trước khi đến giao | Không phát sinh thực hiện giao | Không; lưu lịch sử hủy riêng |
| Gửi lại bản kết quả do mất kết nối | Cùng lần thực hiện đã có | Không tăng thêm |

Số lần giao của một kiện được tính bằng **số mã lần giao khác nhau có chi tiết thực hiện hợp lệ của kiện đó**, không bằng số dòng quét. Nếu doanh nghiệp định nghĩa lần giao theo thời điểm xuất đi, cần đặt tên chỉ tiêu phù hợp và vẫn phân biệt lượt xuất với kết quả thực hiện. Không lấy quy ước của bài làm chuẩn bắt buộc.

Trong ví dụ ở mục 3:

- A được thực hiện giao một lần: `LG-01`.
- B được thực hiện hai lần: `LG-01`, `LG-02`.
- C được thực hiện hai lần: `LG-02`, `LG-03`.
- Toàn vận đơn có ba mã lần giao khác nhau, nhưng có năm dòng thực hiện giao theo kiện.

Không cộng 1 + 2 + 2 để nói khách được đến giao năm lượt. Ngược lại, không dùng ba lượt của vận đơn để nói mọi kiện đều đã có ba lần giao.

Một kiện bị thiếu khi nhân viên nhận hàng không được tự tính “giao không thành công do khách”. Cần ghi đúng là chưa nhận đủ để thực hiện, giao người xử lý sai lệch và giữ khả năng xác minh vị trí thực tế.

## 5. Tách trạng thái kiện, kết quả lần giao và trạng thái tổng hợp

### 5.1. Kết quả lần giao là sự việc tại một thời điểm

Kết quả `LG-01/K-B = hẹn lại` không bị xóa khi B giao thành công ở lần sau. Nó mô tả một lần thực hiện đã kết thúc. Trạng thái hiện tại của B có thể thay đổi từ chờ giao lại sang đang giao rồi đã giao, nhưng kết quả lịch sử vẫn giữ nguyên.

Lý do hẹn lại, từ chối, không liên hệ được hay sai địa chỉ cần tách nhau theo quy trình. Không gom mọi kết quả chưa giao thành “khách từ chối”, vì chúng có thể dẫn đến người quyết định, bằng chứng và bước tiếp theo khác nhau.

### 5.2. Trạng thái kiện phản ánh phần việc đang còn mở

Sau `LG-01`, có thể mô tả:

- A: đã giao, có POD hợp lệ.
- B: chưa giao; đã kết thúc một lần thực hiện; đang chờ lịch giao lại; bên giữ được xác nhận là bưu cục sau khi nhận lại B.
- C: chưa tham gia lần giao đầu; vẫn ở khu xử lý của bưu cục theo bằng chứng giữ hàng.

Nếu chưa có xác nhận B đã quay về bưu cục, không ghi bưu cục đang giữ B chỉ vì nhân viên đóng nhiệm vụ. Cần thể hiện bên giữ được xác nhận gần nhất và ngoại lệ chờ bàn giao lại.

### 5.3. Trạng thái vận đơn là một kết luận có quy tắc

Nên chốt bảng quyết định thay vì để người dùng đoán ý nghĩa của một nhãn:

| Điều kiện đã xác minh trên toàn bộ kiện thuộc phạm vi | Kết quả giao nhận tổng hợp được phép |
| --- | --- |
| Chưa kiện nào giao, vẫn có công việc vận chuyển/giao mở | Chưa hoàn tất; có thể kèm tiến độ chi tiết |
| Có kiện đã giao và có kiện chưa đạt kết quả kết thúc | Giao một phần, còn mở |
| Mọi kiện đều có bằng chứng giao hợp lệ, không có điều chỉnh đang làm kết quả mất hiệu lực | Giao đủ |
| Có kiện giao thành công và có kiện đã được xác nhận nhận hoàn, tất cả phần việc hàng đã có kết quả kết thúc | Kết thúc hỗn hợp: giao và hoàn; không gọi là giao đủ |
| Mới có yêu cầu hoàn hoặc kế hoạch hoàn | Chưa được kết luận đã hoàn; vẫn theo dõi bên giữ và chặng hoàn |
| Mất hàng, hỏng hàng hoặc tranh chấp đang xử lý | Ngoại lệ đang mở, hoặc kết quả kết thúc riêng sau quyết định hợp lệ; không tự coi là giao/hoàn |

Đây là bảng quy tắc giả định cho bài học; tên nhãn hiển thị có thể khác giữa các hệ thống. Trường hợp đã kết thúc phần hàng nhưng COD còn thiếu nộp phải thể hiện hai trạng thái độc lập, chẳng hạn “giao đủ; đối soát tiền còn mở”.

Nếu phạm vi vận đơn thay đổi có phê duyệt, phải biết tập kiện nào được dùng làm mẫu số tại thời điểm báo cáo. Không xóa kiện chưa giao khỏi danh sách để làm tỷ lệ giao đủ tăng lên.

## 6. Bằng chứng phải gắn với đúng phạm vi

POD là bằng chứng giao hàng, nhưng một tệp chữ ký không tự nói rõ đã nhận những gì. Cần chỉ ra mã bằng chứng, lần giao, tập kiện được xác nhận, người nhận hoặc vai trò nhận, thời điểm và điều kiện chấp nhận theo dịch vụ.

Một POD có thể xác nhận nhiều kiện nếu chính sách cho phép và người nhận thực sự xác nhận danh sách đó. Khi ấy dùng quan hệ “POD áp dụng cho các chi tiết nào”, không nhân bản tệp thành ba bằng chứng độc lập để tăng số liệu. Nếu chỉ ký nhận A, không dùng tệp đó để đóng B và C.

| Dữ liệu/bằng chứng | Có thể hỗ trợ kết luận | Không tự đủ để kết luận |
| --- | --- | --- |
| Quét mã kiện khi nhận đi giao | Thiết bị đã đọc mã; nếu thuộc quy trình nhận giữ thì có thể là một phần căn cứ nhận kiện | Khách đã nhận kiện |
| Danh sách phân công | Phạm vi dự kiến của nhân viên | Nhân viên thực nhận đủ, hoặc đã thực hiện giao |
| Kết quả có định danh lần giao và kiện | Sự việc được báo cáo đúng phạm vi | Kết quả đã được chấp nhận nếu còn thiếu căn cứ bắt buộc |
| POD hợp lệ theo quy trình | Xác nhận giao cho đúng tập kiện ghi trên POD | Đã thu đủ COD hoặc đã nộp tiền cho đơn vị |
| Khoản thu gắn lần giao/kiện | Có bản ghi tiền đã thu được xác nhận | Bên thu đã nộp hoặc chủ hàng đã nhận tiền |
| Bảng kê nộp được bên nhận tiền xác nhận | Tiền bàn giao thuộc phạm vi đối chiếu đã được nhận | Mọi khoản thu khác của vận đơn đã khớp |

Bằng chứng có thể bị đính nhầm hoặc điều chỉnh sau xác minh. Yêu cầu nghiệp vụ phải nêu ai được đề nghị sửa, ai phê duyệt, điều gì khiến kết quả cần xem xét lại và cách giữ lịch sử. Không cho phép người nhập chỉ xóa POD để đưa kiện đã nhận trở về trạng thái chưa giao mà không có dấu vết.

## 7. Nhật ký quét, bản gửi trùng và dữ liệu sai thứ tự

Cùng một lần giao có thể phát sinh nhiều sự kiện: nhận đi giao, đến điểm, ghi lý do hẹn lại, nhận chữ ký, ghi khoản thu, kết thúc thực hiện, bàn giao lại kiện chưa giao. Quan hệ “một lần giao → nhiều sự kiện” không có nghĩa “mỗi sự kiện → một lần giao mới”.

Tối thiểu cần nhận diện được:

- Nguồn phát sinh và mã sự kiện trong phạm vi nguồn.
- Mã vận đơn, mã kiện hoặc tập kiện, mã lần giao liên quan.
- Thời điểm xảy ra sự việc và thời điểm hệ thống tiếp nhận dữ liệu.
- Loại sự kiện, người/điểm thực hiện, kết quả và mã bằng chứng liên quan.
- Quan hệ với sự kiện trước hoặc sự kiện điều chỉnh khi cần giải thích.

Các trường trên là hợp đồng dữ liệu minh họa, không tuyên bố đó là schema bắt buộc của một chuẩn ngành. GS1 EPCIS là nguồn tham khảo cho mô hình dữ liệu sự kiện và phân biệt thời điểm sự việc với thời điểm ghi nhận; quy tắc công nhận lần giao và COD vẫn do dịch vụ xác lập.

### 7.1. Bản gửi trùng không tạo lần giao hay khoản thu mới

Ví dụ thiết bị gửi lại `EV-B-DEL-02` của `LG-02/K-B` sau khi mất mạng. Nếu nguồn và mã sự kiện trùng, nội dung nghiệp vụ trùng, đây là bản gửi lại của cùng sự việc. Không tăng số lần giao của B, không nhân đôi POD và không tạo thêm khoản thu 350.000 đồng.

Nếu cùng mã sự kiện nhưng số tiền hay mã kiện khác nhau, không coi đó là một bản lặp vô hại. Phải giữ bằng chứng bất nhất và chuyển xử lý; không nhận bản cuối chỉ vì đến sau. Cơ chế định danh sự kiện cũng không thay thế kiểm tra một nghiệp vụ bị báo bằng hai mã sự kiện khác nhau.

Không chống trùng chỉ bằng `(mã kiện, loại kết quả)`: B có thể có hai lần hẹn lại thực sự ở hai lần giao khác nhau. Xóa một trong hai sẽ làm sai lịch sử và chính sách giao lại.

### 7.2. Dữ liệu đến muộn phải được gắn lại lịch sử, không kéo lùi hiện tại

Sau khi B đã có kết quả giao ở `LG-02`, máy chủ mới nhận được sự kiện “nhận B đi giao” phát sinh trước đó. Sự kiện đến muộn có thể bổ sung hành trình của `LG-02`; không vì thế đưa B từ đã giao trở về đang giao.

Không chỉ sắp theo đồng hồ thiết bị rồi chọn dòng cuối. Cần kiểm tra định danh lần giao, điều kiện chuyển trạng thái, bằng chứng và quan hệ nghiệp vụ. Nếu đồng hồ sai hoặc bằng chứng mâu thuẫn, đưa vào luồng xác minh, không tự bịa thứ tự chắc chắn.

### 7.3. Mất kết nối không đồng nghĩa thất bại giao

Một kết quả đang nằm trên thiết bị có thể chưa xuất hiện ở máy chủ. Màn hình trung tâm nên thể hiện đang chờ đồng bộ/xác minh trong phạm vi phù hợp, không tự tạo thêm lần giao để lấp khoảng trống dữ liệu. Trước khi điều phối giao lại cần kiểm tra kết quả đang treo, bên giữ kiện và khả năng đã giao nhưng chưa đồng bộ.

Sau khi dữ liệu được tiếp nhận, kết quả chỉ được công nhận nếu đáp ứng căn cứ bắt buộc. Không dùng lý do “mất mạng” để bỏ qua thiếu POD hoặc thiếu thông tin kiện.

## 8. COD đi cùng phạm vi giao nhưng có vòng đời riêng

Một vận đơn nhiều kiện có thể có các chính sách khác nhau: không cho giao tách; cho giao tách nhưng thu theo phần được nhận; hoặc có điều kiện thanh toán riêng. Người phân tích phải chốt chính sách trước, không mặc định chia tổng COD cho số kiện.

Dịch vụ minh họa trong bài **cho phép giao tách theo kiện** và có bảng phân bổ đã được chủ hàng duyệt:

| Kiện | COD cần thu khi giao kiện này | Khoản thu hợp lệ phát sinh khi nào? |
| --- | ---: | --- |
| A | 250.000 đồng | Khi giao A và xác nhận thu theo quy trình |
| B | 350.000 đồng | Khi giao B và xác nhận thu theo quy trình |
| C | 400.000 đồng | Khi giao C và xác nhận thu theo quy trình |
| Tổng | 1.000.000 đồng | Không thu lặp tổng này ở mỗi lần giao |

Phí vận chuyển của tình huống được thanh toán riêng, không nằm trong COD. Chưa giao C thì 400.000 đồng của C chưa phải tiền mà nhân viên đã thu rồi làm thiếu. Ngược lại, đã ghi nhận thu 350.000 đồng của B nhưng nộp thiếu thì không được giảm COD B để làm bảng kê cân.

Liên kết tiền nên giúp truy được chuỗi: **kiện → chi tiết lần giao → giao dịch thu → bảng kê nộp/đối soát**. Một khoản nộp có thể gộp tiền của nhiều lần giao; khi đó phải biết nó đối chiếu những khoản thu nào. Đếm số tệp bảng kê không cho biết số lần giao hay số kiện giao thành công.

## 9. Ví dụ hoàn chỉnh: ba kiện, ba lần giao và một chênh lệch nộp tiền

### 9.1. Dữ kiện và điều kiện đã chốt

Đơn `DH-730` phát sinh vận đơn `VD-730`, gồm A, B và C như bảng COD ở mục 8. Cả ba đã được hãng nhận gửi có bằng chứng. Người nhận có cùng một địa chỉ, dịch vụ cho nhận từng kiện và xin hẹn lại kiện chưa nhận. Các lần giao trong tình huống đều được nhân viên ghi nhận thực hiện tại địa chỉ; chúng không phải chỉ là kế hoạch.

Bưu cục quản lý danh sách kiện và xác nhận mọi lần nhận lại hàng chưa giao. Một lần giao dùng một mã `LG`; mỗi kiện thực hiện trong lần ấy có một dòng kết quả riêng. Không có quy tắc tự động hoàn sau một số lần mặc định. Lần giao mới chỉ được lập khi có yêu cầu tiếp tục hợp lệ và không còn phân công xung đột cho cùng kiện.

### 9.2. Nhật ký thực hiện rút gọn

| Mốc | Phạm vi và căn cứ | Kết quả được xác nhận |
| --- | --- | --- |
| Ngày 1, nhận đi giao | `LG-01` được giao A và B; C còn ở khu xử lý tại bưu cục | Phạm vi LG-01 chỉ gồm A và B |
| Ngày 1, thực hiện LG-01 | Khách nhận A, có `POD-A-01` xác nhận A và thu `THU-A-01` 250.000 đồng; khách xin hẹn lại B | A đã giao; B có một lần chưa giao; C chưa có lần thực hiện nào |
| Ngày 1, bàn giao lại | Bưu cục xác nhận nhận lại B; C vẫn được xác nhận đang giữ tại đây | B và C ở bưu cục; A không còn thuộc hàng cần giao lại |
| Ngày 2, thực hiện LG-02 | Phạm vi B và C; khách nhận B, có `POD-B-02` và `THU-B-02` 350.000 đồng; xin hẹn lại C vì chưa thu xếp thanh toán | B đã giao; C có một lần chưa giao |
| Ngày 2, gửi lại dữ liệu | Cùng `EV-B-DEL-02` của B được gửi hai lần do kết nối chập chờn | Một sự việc, một kết quả giao và một khoản thu B |
| Ngày 2, sự kiện đến muộn | Bản “nhận B đi giao LG-02” đến sau bản giao thành công, đúng phạm vi và quan hệ lịch sử | Bổ sung lịch sử LG-02; B vẫn đã giao |
| Ngày 2, bàn giao lại C | Bưu cục xác nhận nhận lại C, lịch tiếp theo được chấp thuận | C chờ giao lại; không còn treo ở nhân viên cũ |
| Ngày 3, thực hiện LG-03 | Chỉ gồm C; khách nhận C, `POD-C-03` và `THU-C-03` xác nhận 400.000 đồng | C đã giao; kết quả hàng toàn vận đơn là giao đủ |
| Kỳ nộp tiền | Ba khoản thu tổng 1.000.000 đồng; bên nhận quỹ xác nhận nhận 990.000 đồng thuộc đúng ba khoản này | Chênh lệch cần xử lý 10.000 đồng; giao đủ không đồng nghĩa đối soát xong |
| Sau xác minh và nộp bổ sung | Biên nhận bổ sung 10.000 đồng tham chiếu cùng hồ sơ chênh lệch | Nộp đủ trong phạm vi đối chiếu; không tạo một lần giao mới |

Nguyên nhân của chênh lệch chưa được suy đoán từ số tiền. Cần hồ sơ xác minh, người phụ trách và căn cứ xử lý. Nếu có phí được phép khấu trừ, phải có thỏa thuận và chứng từ riêng; ví dụ này không cho khấu trừ phí.

### 9.3. Sản phẩm đầu ra: bảng kết quả và số lần

| Kiện | Các lần thực hiện | Lần tạo kết quả giao hợp lệ | POD áp dụng | COD thực thu |
| --- | --- | --- | --- | ---: |
| A | LG-01 | LG-01 | POD-A-01, chỉ A | 250.000 |
| B | LG-01, LG-02 | LG-02 | POD-B-02, chỉ B | 350.000 |
| C | LG-02, LG-03 | LG-03 | POD-C-03, chỉ C | 400.000 |
| Toàn vận đơn | Ba mã LG khác nhau; năm dòng theo kiện | Ba kiện khác nhau đã giao | Ba bằng chứng theo phạm vi | 1.000.000 |

Ngay sau LG-01, kết quả phải là **1/3 kiện đã giao, 250.000 đồng thực thu**. Ngay sau LG-02 là **2/3 kiện đã giao, 600.000 đồng thực thu**, dù máy chủ nhận lại bản giao B nhiều lần. Sau LG-03 là **3/3 kiện đã giao, 1.000.000 đồng thực thu**. Tại mốc nộp 990.000 đồng, còn mở **10.000 đồng tiền đã thu nhưng chưa khớp nộp**; không có kiện nào vì vậy tự trở thành chưa giao.

Các tỷ lệ theo kiện không nói rằng đã giao cùng tỷ lệ số sản phẩm, khối lượng hay giá trị. Muốn báo cáo theo chỉ tiêu khác phải có dữ liệu và mẫu số tương ứng.

### 9.4. Quy tắc nghiệm thu cho đầu ra này

| Mã | Điều kiện đầu vào | Kết quả cần đạt | Kết quả phải chặn |
| --- | --- | --- | --- |
| R1 | LG-01 chỉ gồm A, B | Tạo đúng hai dòng chi tiết | Tự thêm C vì cùng vận đơn |
| R2 | POD-A-01 chỉ xác nhận A | A giao thành công, B/C còn theo dõi | Đánh dấu toàn bộ VD-730 đã giao |
| R3 | B được hẹn lại rồi giao ở LG-02 | Giữ cả hai kết quả lịch sử | Sửa kết quả LG-01 của B thành thành công |
| R4 | C chưa thuộc LG-01 | Không cộng LG-01 vào số lần của C | Tăng số lần theo đầu vận đơn cho mọi kiện |
| R5 | EV-B-DEL-02 gửi lặp, nội dung khớp | Một kết quả và khoản thu 350.000 | Tổng thực thu tăng lên 950.000 sau LG-02 |
| R6 | Sự kiện nhận đi giao B đến muộn | Lưu đúng lịch sử, không hạ trạng thái đã giao | Dùng thứ tự nhận dữ liệu để ghi đè hiện tại |
| R7 | Giao đủ ba kiện, nộp 990.000/1.000.000 | Giao nhận kết thúc, chênh lệch tiền còn mở | Tự coi tiền đã khớp hoặc giảm khoản thu |
| R8 | Nộp bổ sung 10.000 có xác nhận | Cập nhật hồ sơ đối soát và đóng phần chênh lệch theo quyền | Tạo giao dịch thu khách mới hoặc lần giao thứ tư |

### 9.5. Vì sao chọn cấu trúc này?

1. **Chi tiết lần giao bảo toàn phạm vi:** cùng LG-01 nhưng A và B có kết quả khác nhau, còn C không bị gán một lần thất bại không tồn tại.
2. **Lịch sử khác trạng thái hiện tại:** lưu LG-01 của B giúp đánh giá giao lần đầu và giải thích vì sao LG-02 được mở; trạng thái B đã giao không xóa lịch sử đó.
3. **Bằng chứng và tiền có liên kết nhưng không thay thế nhau:** POD chứng minh kết quả giao đúng phạm vi; khoản thu và khoản nộp trả lời những câu hỏi tài chính khác nhau.
4. **Định danh ổn định chống tăng giả:** mã lần giao, mã chi tiết, sự kiện và khoản thu được kiểm tra theo phạm vi, nên đồng bộ lặp không biến thành hoạt động mới.

### 9.6. Nhánh ngoại lệ độc lập: C được hoàn thay vì giao lần ba

Xét một phương án khác, không cộng với dòng chính: sau LG-02, người có quyền chấp thuận hoàn C, rồi bên nhận hoàn xác nhận đã nhận lại C có chứng từ. Khi đó chỉ A và B giao thành công, C đã nhận hoàn; kết quả hàng là **giao hai, hoàn một**, không phải giao đủ. COD thực thu chỉ là **600.000 đồng** theo chính sách đã nêu. Phần 400.000 của C chưa thu không trở thành thiếu nộp.

Trước khi có xác nhận nhận hoàn, C vẫn là kiện đang trong luồng hoàn. Một yêu cầu hoàn không đủ để kết thúc trách nhiệm giữ hàng. Việc hoàn cũng cần tham chiếu kiện và quan hệ với vận đơn gốc để không mất dấu phần dịch vụ còn lại.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hậu quả vận hành | Hướng sửa |
| --- | --- | --- |
| Lưu một dòng kết quả cho cả vận đơn | Không diễn đạt được nhận A, hẹn lại B, chưa giao C | Tạo phạm vi chi tiết theo kiện trong từng lần giao |
| Mỗi lần quét là một lần giao | Quét nhiều thao tác hoặc gửi lại làm tăng giả số lần | Tách sự kiện khỏi lần thực hiện có định danh |
| Dùng số lần ở đầu vận đơn cho mọi kiện | C bị tính đã giao thử khi chưa hề được mang đi | Tính theo tập lần có chi tiết thực hiện hợp lệ của từng kiện |
| Xóa dòng hẹn lại khi lần sau thành công | Sai lịch sử và chỉ tiêu thành công lần đầu | Giữ kết quả lịch sử; dẫn kết quả hiện tại từ dữ liệu hợp lệ |
| Chữ ký của một kiện áp dụng cho mọi kiện cùng mã vận đơn | Đóng sớm kiện thiếu, mất căn cứ tranh chấp | Ràng buộc POD với tập kiện được xác nhận cụ thể |
| Giao lại cả vận đơn khi một kiện chưa xong | Giao trùng A hoặc yêu cầu khách trả lại tiền đã thu | Lập phạm vi giao lại từ các kiện còn đủ điều kiện |
| Chia đều COD theo số kiện hoặc thu tổng ở mỗi lượt | Thu sai số tiền, tạo trùng khoản thu | Dùng chính sách thanh toán và phân bổ được duyệt |
| Lấy bản tin đến sau làm trạng thái đúng | Mất kết nối làm hành trình đi lùi | Kiểm tra quan hệ sự kiện, bằng chứng và điều kiện chuyển trạng thái |

## Bài thực hành

Các bài dưới đây độc lập với nhau và với ví dụ VD-730; không cộng dồn dữ liệu giữa các bài. Dùng cùng quy ước “lần giao được thực hiện có kết quả”, giao tách theo kiện và chỉ thu COD của phần được nhận, trừ khi đề nêu khác.

### Bài 1. Lập phạm vi và kết quả của một lần giao

Vận đơn `VD-X` có X1, X2, X3. Nhân viên nhận X1 và X3 cho `LG-X1`. Tại điểm giao, khách nhận X1 có POD chỉ xác nhận X1; X3 được hẹn lại. X2 vẫn ở bưu cục và chưa có lần giao nào. COD phân bổ lần lượt X1: 120.000, X2: 180.000, X3: 300.000 đồng. Khách đã trả đúng tiền của X1.

Hãy lập bảng chi tiết LG-X1, bảng trạng thái từng kiện và số lần đã thực hiện của từng kiện. Nêu kết quả tổng hợp vận đơn, số thực thu và số tiền thuộc phần chưa giao.

### Bài 2. Đọc lịch sử có bản gửi trùng và đến muộn

Y1 thuộc `VD-Y`. `LG-Y1` đã thực hiện và kết thúc với lý do người nhận hẹn lại. `LG-Y2` giao Y1 thành công, thu 450.000 đồng, có POD hợp lệ. Nguồn thiết bị gửi hai bản cùng mã `E-Y2`, cùng nội dung thành công của LG-Y2. Sau đó mới nhận sự kiện Y1 được nhân viên nhận đi giao LG-Y2; sự kiện này phát sinh trước khi khách nhận.

Hãy xác định số lần giao thật, số kết quả giao thành công và số tiền thực thu. Nêu cách xử lý sự kiện đến muộn và điều cần làm nếu bản thứ hai cùng mã E-Y2 ghi số tiền 500.000 đồng thay vì 450.000 đồng.

### Bài 3. Tổng hợp hàng và tiền ở kết quả hỗn hợp

`VD-Z` có Z1 COD 200.000 và Z2 COD 500.000 đồng. LG-Z1 giao Z1 thành công, thu đủ 200.000; Z2 được thực hiện nhưng khách từ chối. Yêu cầu hoàn Z2 đã được duyệt, đang chờ xác nhận chủ hàng nhận hoàn. Bảng kê của đúng khoản thu Z1 được bên nhận quỹ xác nhận 190.000 đồng, không có phí được khấu trừ.

Hãy mô tả trạng thái hiện tại của từng kiện, trạng thái tổng hợp vận đơn và các khoản tiền còn mở. Sau đó nêu thay đổi khi chủ hàng xác nhận nhận hoàn Z2; không giả định đã nộp bổ sung.

### Bài 4. Thiết kế phạm vi giao lại và bộ nghiệm thu

`VD-T` có T1 COD 150.000, T2 COD 250.000 và T3 COD 400.000 đồng. Ở `LG-T1`, nhân viên thực hiện giao T1 và T2: T1 được nhận với POD đúng T1, thu đủ 150.000; T2 được hẹn lại. T3 vẫn ở bưu cục và chưa được thực hiện giao. Bưu cục đã xác nhận nhận lại T2. Chủ hàng cho giao tách theo kiện; phí thanh toán riêng. Điều phối dự kiến `LG-T2` gồm T2 và T3, nhưng thiết bị cũ đang giữ một bản gửi lại nội dung thành công của T1, cùng mã sự kiện đã được chấp nhận ở LG-T1. Chưa phát sinh kết quả LG-T2.

Hãy lập: (a) bảng phạm vi hợp lệ cho LG-T2; (b) bảng số lần đã thực hiện và COD tại mốc trước LG-T2; (c) bốn tiêu chí Given–When–Then kiểm tra loại T1 khỏi giao lại, bản gửi trùng, tính lần chỉ sau thực hiện và tiền chưa thu. Giải thích vì sao không sao chép toàn bộ danh sách kiện của vận đơn vào lần giao mới.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** LG-X1 có đúng hai dòng: X1 đã giao và X3 hẹn lại. Không có dòng thực hiện của X2. Số lần của X1/X2/X3 tương ứng **1/0/1**; trạng thái X1 đã giao, X2 chưa thực hiện giao, X3 chờ giao lại và vẫn phải theo dõi bên giữ. Vận đơn giao một phần. Thực thu **120.000 đồng**; **480.000 đồng** còn gắn với phần chưa giao, không phải tiền đã thu bị thiếu nộp. POD của X1 không đủ đóng X2 hay X3 vì bằng chứng chỉ xác nhận X1.

2. **Bài 2:** Y1 có **hai lần thực hiện**, nhưng chỉ **một kết quả giao thành công** hợp lệ và một khoản thu **450.000 đồng**. Bản gửi lại nội dung khớp không tạo LG-Y3. Sự kiện nhận đi giao bổ sung lịch sử LG-Y2, không hạ trạng thái đã giao. Nếu cùng mã E-Y2 có nội dung tiền khác, đây là xung đột cần giữ dấu vết và xác minh theo quyền, không tự chọn 500.000 chỉ vì nhận sau. Không xóa lần hẹn lại LG-Y1, vì nó là sự việc đã thực hiện khác với lần giao thành công.

3. **Bài 3:** Z1 đã giao; Z2 đang trong luồng hoàn, chưa thể ghi đã nhận hoàn. Vận đơn giao một phần và phần hàng Z2 còn mở. Đã thu **200.000**, nộp được xác nhận **190.000**, chênh lệch **10.000 đồng** cần xử lý. COD **500.000 đồng** của Z2 chưa thu không cộng thành thiếu nộp 510.000. Khi chủ hàng nhận hoàn có bằng chứng, kết quả hàng chuyển sang kết thúc hỗn hợp một giao/một hoàn; đối soát 10.000 vẫn còn mở. Không sửa kết quả Z1 để làm khớp tiền vì hàng và nộp COD là hai vòng đời độc lập.

4. **Bài 4:** LG-T2 chỉ dự kiến T2 và T3; T1 đã giao nên không được phân công giao lại chỉ vì cùng VD-T. Trước khi LG-T2 được thực hiện, kết quả đúng là:

   | Kiện | Có trong kế hoạch LG-T2? | Số lần đã thực hiện | Kết quả hiện tại | COD đã thu | COD thuộc phần chưa giao |
   | --- | --- | ---: | --- | ---: | ---: |
   | T1 | Không | 1 | Đã giao, POD chỉ T1 | 150.000 | 0 |
   | T2 | Có | 1 | Hẹn lại, bưu cục đã nhận lại | 0 | 250.000 |
   | T3 | Có | 0 | Chưa thực hiện giao, bưu cục giữ | 0 | 400.000 |

   Bốn tiêu chí nghiệm thu:

   - **Given** T1 đã giao hợp lệ, **When** lập LG-T2 từ các kiện còn đủ điều kiện, **Then** phạm vi chỉ gồm T2/T3 và không có khoản thu lại T1.
   - **Given** bản tin T1 có cùng nguồn, mã sự kiện và nội dung đã chấp nhận, **When** thiết bị gửi lại, **Then** chỉ lưu dấu vết tiếp nhận; số lần T1 vẫn 1, thực thu vận đơn vẫn 150.000 đồng.
   - **Given** LG-T2 mới là kế hoạch, **When** xem chỉ tiêu số lần đã thực hiện, **Then** T2/T3 vẫn là 1/0; chỉ tăng tương ứng khi có thực hiện hợp lệ đúng phạm vi.
   - **Given** T2/T3 chưa giao và chưa thu 650.000 đồng, **When** đối chiếu tiền trước LG-T2, **Then** không ghi 650.000 là tiền đã thu thiếu nộp. Đề chưa cung cấp số nộp của khoản thu T1 nên chưa tính được chênh lệch nộp tiền của khoản này.

   Không sao chép cả vận đơn vì quan hệ thành phần khác quan hệ thực hiện: làm vậy sẽ tạo nhiệm vụ và khoản thu trùng cho T1, đồng thời làm sai số lần của T3 ngay từ khi còn là kế hoạch.

</details>

## 10. Những câu hỏi phải chốt với đơn vị vận hành

Trước khi nghiệm thu yêu cầu cho mô hình nhiều kiện/nhiều lần giao, cần có câu trả lời rõ ràng cho các điểm sau:

- Mã vận đơn nhận diện phạm vi nào; từng kiện được phân biệt bằng gì; khi đổi nhãn có giữ được lịch sử không?
- Mã lần giao nhận diện lượt đến điểm nhận, nhiệm vụ của nhân viên hay một thực thể khác? Điều kiện tính “đã thực hiện” là gì?
- Một lần có được chứa nhiều kiện của cùng hoặc khác vận đơn không? Quy tắc tham chiếu nào ngăn gán nhầm?
- Mỗi kiện được phép thuộc bao nhiêu phân công đang có hiệu lực, ai giải phóng phân công khi đổi nhân viên?
- Được phép giao tách không? Nếu có, COD và phí được phân bổ, thu và đối soát theo phạm vi nào?
- POD dùng cho một hay nhiều kiện; người nhận ký cho phạm vi nào và bằng cách nào nhận biết phạm vi ấy?
- Khi hai nguồn báo một kết quả khác nhau, ai xác minh và dữ liệu nào được giữ làm căn cứ?
- Khi không có mạng, người điều phối tránh mở giao lại trùng bằng thông tin nào?
- Nhận hoàn, mất hàng đã giải quyết và giao thành công là những kết quả kết thúc nào; ai được xác nhận?

Đầu ra hữu ích của người phân tích không chỉ là sơ đồ quan hệ, mà còn là bảng quy tắc chuyển trạng thái, phạm vi bằng chứng và bộ tình huống nghiệm thu. Những thứ này giúp nhân viên biết chính xác **kiện nào còn cần hành động và vì sao**, thay vì dựa vào một màu trạng thái trên đầu vận đơn.

## Câu hỏi tự kiểm tra

1. Vì sao phải có dòng chi tiết kiện–lần giao thay vì chỉ lưu kết quả ở đầu vận đơn?
2. Ba lần giao khác nhau tạo năm dòng thực hiện theo kiện có đồng nghĩa nhân viên đến địa chỉ năm lượt không? Cần biết gì trước khi báo cáo?
3. Một POD có thể xác nhận nhiều kiện không, và điều kiện nào ngăn áp dụng nhầm cho kiện ngoài phạm vi?
4. Nếu sự kiện nhận đi giao đến sau POD hợp lệ, có nên đưa kiện về “đang giao” không? Vì sao?
5. Kiện chưa giao có COD 400.000 đồng có tự tạo khoản thiếu nộp 400.000 đồng không?
6. Vì sao khi kiện giao thành công ở lần sau vẫn phải giữ kết quả hẹn lại của lần trước?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Dòng chi tiết xác định **kiện nào thực hiện trong lần nào**, có kết quả và bằng chứng nào. Kết quả đầu vận đơn không diễn đạt được A đã nhận, B hẹn lại và C chưa tham gia cùng lúc; thiếu chi tiết sẽ khiến tổng hợp sai hoặc đóng sớm phần còn mở.
2. Không. Năm dòng là năm cặp kiện–lần giao, còn ba mã lần giao có thể đại diện ba lượt đến địa chỉ theo quy ước của bài. Phải chốt định nghĩa lượt thực hiện, phạm vi điểm nhận và mã nào đại diện lượt đó; không cộng số lần của từng kiện để suy số lượt đến.
3. Có, nếu dịch vụ cho phép và người nhận xác nhận rõ danh sách kiện. Cần liên kết POD với đúng tập kiện/chi tiết lần giao, người nhận và thời điểm; không dùng chữ ký chỉ A để xác nhận B chỉ vì cùng vận đơn.
4. Không tự động. Nếu sự kiện đến muộn phù hợp bằng chứng và quan hệ của cùng lần giao thì bổ sung lịch sử, không kéo lùi hiện tại. Nếu có mâu thuẫn phải xác minh; thứ tự máy chủ nhận không phải thứ tự nghiệp vụ chắc chắn.
5. Không. Đó là tiền thuộc phần chưa giao, chưa được thu theo chính sách minh họa. Thiếu nộp chỉ được xác định khi đối chiếu khoản đã thu với số nộp được xác nhận trong cùng phạm vi và điều kiện khấu trừ; không suy từ tổng COD kế hoạch.
6. Kết quả cũ mô tả một sự việc đã kết thúc, còn trạng thái hiện tại được dẫn từ bằng chứng mới. Giữ lịch sử giúp giải thích giao lại và tính hiệu quả lần đầu; sửa lần cũ thành thành công sẽ xóa mất căn cứ vận hành.

</details>

## Checklist nghiệm thu

- [ ] Danh sách thành phần vận đơn có mã từng kiện và phạm vi hiệu lực rõ ràng.
- [ ] Mỗi dòng chi tiết trỏ đúng một kiện và một lần giao; không tự thêm kiện cùng vận đơn.
- [ ] Định nghĩa “đã thực hiện giao” phân biệt được kế hoạch, phân công, nhận đi giao và thực hiện tại điểm nhận.
- [ ] Chỉ tiêu số lần đếm mã lần giao hợp lệ theo từng kiện, không đếm bản quét hoặc lượt gửi lại.
- [ ] POD có danh sách kiện/chi tiết được xác nhận, người nhận, thời điểm và căn cứ chấp nhận.
- [ ] Kết quả hẹn lại được giữ sau khi lần sau thành công; hiệu chỉnh có dấu vết và quyền phê duyệt.
- [ ] Giao lại chỉ gồm kiện còn đủ điều kiện, không có phân công xung đột hoặc giao lại kiện đã hoàn tất.
- [ ] Sự kiện trùng, cùng mã khác nội dung và sự kiện đến muộn có kết quả xử lý riêng, không làm tăng tiền hoặc kéo lùi trạng thái vô căn cứ.
- [ ] Tổng hợp phân biệt giao đủ, giao một phần, đang hoàn và đã nhận hoàn; mẫu số không bị giảm để che kiện chưa giao.
- [ ] COD đã thu, tiền chưa thu và tiền đã nộp được đối chiếu riêng; giao nhận kết thúc không tự đóng chênh lệch tiền.

## 11. Ghi nhớ

Một vận đơn có thể bao gồm nhiều kiện; mỗi kiện có thể đi qua nhiều lần giao, và mỗi lần giao có thể tạo kết quả khác nhau cho các kiện trong phạm vi. Muốn giữ đúng quan hệ, phải lưu chi tiết kiện–lần giao, bảo toàn lịch sử, ràng buộc POD và tiền với đúng phần việc, rồi mới tổng hợp lên vận đơn.

Khi đọc một nhật ký mới, hãy lần theo chuỗi: **tập kiện của vận đơn → phạm vi lần giao → kết quả từng kiện → bằng chứng → khoản thu → đối soát**. Nếu thiếu một mắt xích, không lấp bằng giả định rằng các kiện cùng vận đơn đã có cùng hành trình hoặc cùng kết quả.

## Tài liệu tham khảo

- [GS1: What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): tra cứu định danh đơn vị logistics và việc nối đơn vị vật lý với thông tin; các mã K-A/K-B/K-C trong bài là mã học tập, không tuyên bố là SSCC hợp lệ.
- [GS1: The difference between the GINC and the GSIN](https://support.gs1.org/support/solutions/articles/43000734353-what-is-the-difference-between-the-ginc-and-the-gsin-): đối chiếu các phạm vi nhóm logistics khác nhau; không ánh xạ máy móc vận đơn nội bộ trong ví dụ sang một khóa GS1 cụ thể.
- [GS1: EPCIS and CBV Linked Data Model, ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu sự kiện đối tượng, danh sách đối tượng và thời điểm sự việc/ghi nhận; không lấy mô hình sự kiện để suy ra chính sách số lần giao, bằng chứng nhận hay COD của doanh nghiệp.
