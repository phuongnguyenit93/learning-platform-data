# Bàn giao kiện, thiết bị và số tiền cần quản lý cho nhân viên giao

> **Trọng tâm bài học:** Thiết kế việc bàn giao đầu ca để xác định được từng kiện, từng tài sản và từng khoản tiền do nhân viên giao thực nhận hoặc được giao thu. **Nguyên tắc cốt lõi:** Chỉ chuyển trách nhiệm khi có đối chiếu và xác nhận hợp lệ trên cùng phiên bản bảng kê; quét mã, phân công tuyến và COD dự kiến không tự tạo bằng chứng đã nhận hàng hoặc tiền.

## Mục tiêu học tập

- Phân biệt phân công giao hàng, quyền giữ từng kiện và kết quả của từng lần giao để không cập nhật nhầm trạng thái.
- Lập bảng kê tách biệt kiện, thiết bị, tiền mặt thực giao và nghĩa vụ COD, có bên giao/nhận cùng bằng chứng tương ứng.
- Thiết kế điều kiện xác nhận một phần, giữ lại nhóm không được tách và đổi người giữ mà vẫn truy vết được trách nhiệm.
- Tính số tiền mặt phải giữ và chênh lệch kiểm đếm mà không cộng COD chưa thu hoặc chuyển khoản trực tiếp vào tiền mặt.
- Kiểm chứng quy tắc bàn giao bằng nhật ký quét mã, phiên bản bảng kê và tiêu chí nghiệm thu cho quét trùng, sai thứ tự, mất mạng và lệch tiền.

## 1. Bàn giao là chuyển quyền giữ thực tế và trách nhiệm có bằng chứng

Trước khi nhân viên giao rời điểm khai thác, điều phối phải trả lời được ba câu hỏi: **người đó thực nhận những kiện nào, mang những tài sản nào và phải quản lý những khoản tiền nào?** Danh sách phân công trên ứng dụng chưa đủ để trả lời. Một kiện có thể đã được gán tuyến nhưng vẫn nằm trên kệ; một máy quét có thể được ghi tên người dùng nhưng đang do người khác giữ; một khoản COD có thể phải thu trong tương lai nhưng chưa phải tiền mặt đã nhận.

Trong bài này, “bàn giao” là nghiệp vụ xác nhận bên giao và bên nhận đã đối chiếu đối tượng, tình trạng, thời điểm và trách nhiệm. Đối tượng có thể là kiện hàng, tài sản hoặc một khoản tiền thực tế. Những đối tượng này cùng thuộc một phiên xuất phát nhưng không được dùng chung một trạng thái mơ hồ như “đã nhận đủ”.

Một bộ quy tắc bàn giao cần xác định:

- Căn cứ xác định kiện nào được phép mang đi giao, kiện nào còn ở kho hoặc đang chờ xử lý.
- Quy tắc chấp nhận, từ chối, bàn giao một phần và sửa sai mà không mất dấu trách nhiệm.
- Danh mục thiết bị, tiền thực giao và khoản phải thu được giao quản lý, tách biệt rõ ràng.
- Chứng từ và dữ liệu đủ đối chiếu khi có quét trùng, đồng bộ muộn, giao thiếu kiện hoặc lệch tiền.
- Tiêu chí nghiệm thu chứng minh việc rời điểm giao nhận không làm xuất hiện hai người cùng chịu trách nhiệm cho một kiện, hoặc không ai chịu trách nhiệm.

Các quy tắc và số liệu dưới đây là mô hình minh họa để thống nhất với đơn vị vận hành, không phải mức tiền hay thủ tục bắt buộc cho mọi doanh nghiệp.

## 2. Phân biệt đúng các đối tượng trước khi lập bảng kê

| Đối tượng | Ý nghĩa trong bàn giao đầu ca | Điều không được suy diễn |
|---|---|---|
| Đơn hàng | Nhu cầu thương mại của người gửi hoặc người mua; có thể gồm nhiều sản phẩm | Một đơn không mặc nhiên tương ứng một kiện hoặc một lần thu COD |
| Kiện hàng | Đơn vị vật lý được nhận diện bằng mã kiện để quét và kiểm đếm | Đã nhận một kiện không có nghĩa đã nhận đủ mọi kiện cùng đơn |
| Vận đơn | Hồ sơ dịch vụ vận chuyển; liên kết các kiện và điều kiện giao, thu tiền | Trạng thái của vận đơn không được che mất chênh lệch từng kiện |
| Lần giao | Một lần tổ chức tiếp cận người nhận để giao, có kết quả và bằng chứng riêng | Nhận kiện đầu ca không phải bằng chứng đã thực hiện một lần giao thành công |
| Bảng kê bàn giao | Danh sách có phiên bản về kiện, tài sản và khoản tiền trong một lần chuyển giao | Có tên trên bảng kê chưa chứng minh bên nhận đã nhận thực tế |
| Phiên bàn giao | Khoảng nghiệp vụ có bên giao, bên nhận, địa điểm và thời điểm xác nhận | Một ca có thể có nhiều phiên, chẳng hạn nhận bổ sung hoặc đổi người giao |

Ví dụ, đơn ĐH-712 có vận đơn VĐ-880, gồm hai kiện K-880-01 và K-880-02. Nhân viên nhận K-880-01 nhưng K-880-02 chưa ra khu chờ giao. Kết quả đúng phải thể hiện một kiện đã nhận và một kiện chưa bàn giao. Có được xuất phát với một kiện hay không còn phụ thuộc điều kiện cho phép giao một phần. Không được đánh dấu cả vận đơn “đã nhận đủ” chỉ vì quét mã vận đơn.

Nên sử dụng ba lớp trạng thái độc lập:

1. **Phân công:** dự kiến giao cho ai, tuyến nào, ca nào.
2. **Giữ hàng:** ai đã nhận và chịu trách nhiệm cho từng kiện sau xác nhận hợp lệ.
3. **Thực hiện giao:** chưa có kết quả giao, giao thành công, giao không thành công hoặc kết quả khác theo mô hình của doanh nghiệp.

Đổi tuyến là thay đổi phân công. Chuyển kiện thực tế sang người khác là một lần bàn giao tiếp theo. Hai việc có thể liên quan nhưng không thay thế nhau.

## 3. Phạm vi của một phiên và các bên tham gia

### 3.1. Ba nhóm phải kiểm soát riêng

**Hàng hóa:** mã kiện, vận đơn liên quan, tình trạng bên ngoài, niêm phong nếu có, số lượng kiện, lưu ý xử lý và điều kiện giao. Phạm vi kiểm tra là phần hai bên có quyền quan sát và xác nhận. Không biến bàn giao giao nhận thành thao tác tự ý mở hàng.

**Thiết bị, vật dụng:** điện thoại công việc, máy quét, máy in hoặc thiết bị thu tiền được cấp, pin dự phòng, túi giao, chìa khóa và vật dụng dùng chung theo mô hình thực tế. Theo dõi tài sản có mã riêng khác với vật tư cấp theo số lượng, chẳng hạn giấy in. Nếu có phương tiện bàn giao trong cùng ca thì tham chiếu biên bản phương tiện; không gộp đánh giá phương tiện vào dòng “một bộ thiết bị”.

**Tiền và nghĩa vụ thu tiền:**

- Tiền mặt thực nhận từ quỹ hoặc người bàn giao, chẳng hạn tiền lẻ phục vụ trả lại.
- Khoản ứng chi được phê duyệt với mục đích, hạn mức và người duyệt.
- Danh sách khoản dự kiến phải thu tại người nhận như COD hoặc phí được phép thu.
- Khoản tồn từ phiên trước, nếu quy trình cho phép chuyển tiếp và đã có đối chiếu riêng.

“Tiền phải quản lý” không đồng nghĩa toàn bộ là tiền đang cầm. Bảng kê phải phân loại để tránh yêu cầu nhân viên nộp cả khoản chưa thu được.

### 3.2. Trách nhiệm cần có chủ thể rõ ràng

| Vai trò | Trách nhiệm chính tại điểm bàn giao |
|---|---|
| Điều phối | Chuẩn bị phân công, điều kiện giao, phiên bản bảng kê và xử lý đổi tuyến |
| Người giao hàng tại kho | Xuất đúng kiện, đối chiếu tình trạng và xác nhận phần thực giao |
| Nhân viên giao nhận | Kiểm tra, xác nhận phần thực nhận, ghi nhận thiếu/thừa/hư hỏng trước khi rời điểm |
| Người quản lý tài sản | Cấp phát, thu hồi và ghi nhận tình trạng từng thiết bị theo quyền được giao |
| Thủ quỹ hoặc vai trò quản lý tiền | Xác nhận tiền thực giao/nhận và chứng từ, không dùng dự kiến COD thay chứng từ tiền |
| Giám sát có thẩm quyền | Quyết định ngoại lệ như cho đi một phần, đổi người giữ hoặc xử lý chênh lệch |

Một người có thể kiêm nhiệm nhiều vai trò tại điểm nhỏ, nhưng dữ liệu vẫn phải phân biệt hành động và căn cứ phê duyệt. Tên tài khoản đăng nhập không được mặc nhiên thay cho người xác nhận tiền hoặc người giữ tài sản nếu hai người khác nhau.

## 4. Luồng chuẩn từ chuẩn bị đến cho phép xuất phát

Sơ đồ dưới đây tách điểm đối chiếu, điểm chuyển trách nhiệm và quyết định xuất phát. Nhánh có chênh lệch phải quay về phạm vi đã được duyệt, không đi tắt bằng cách xác nhận toàn bộ danh sách dự kiến.

```mermaid
flowchart TD
    A["Chốt bảng kê có phiên bản và người nhận"] --> B["Quét từng kiện và kiểm tra tình trạng"]
    B --> C{"Khớp phạm vi và đủ điều kiện?"}
    C -->|Không| D["Ghi thiếu, thừa hoặc từ chối; giữ nguyên người giữ"]
    D --> E{"Có quyết định xử lý hợp lệ?"}
    E -->|Chưa| F["Chờ xử lý và chặn phần chưa được phép"]
    E -->|Có| G["Chốt phần được nhận và phần giữ lại"]
    C -->|Có| G
    G --> H["Đối chiếu thiết bị, tiền thực giao và COD riêng"]
    H --> I{"Đủ xác nhận trên cùng phiên bản?"}
    I -->|Chưa| J["Chờ xác nhận hoặc quy trình dự phòng được duyệt"]
    J --> H
    I -->|Đủ| K["Chuyển trách nhiệm đúng từng đối tượng"]
    K --> L{"Đạt điều kiện xuất phát?"}
    L -->|Không| M["Giữ chờ và nêu rõ điều kiện còn thiếu"]
    L -->|Có| N["Cho xuất phát theo phạm vi đã xác nhận"]
```

Việc tiếp tục theo quy trình dự phòng không đồng nghĩa trung tâm đã nhận bản tin: biên bản dự phòng phải chỉ rõ trách nhiệm thực tế và được đối soát khi có mạng.

### Bước 1: Chốt phạm vi dự kiến

Điều phối chọn ca, người nhận, tuyến, điểm xuất phát và tạo phiên bàn giao. Bảng kê ghi mã, số phiên bản và danh sách dự kiến. Với từng vận đơn, phải xác định quan hệ kiện và chính sách có được giao một phần hay không.

Trước khi đưa kiện vào phiên, kiểm tra các điều kiện nghiệp vụ: kiện đang được phép xuất giao, đang có mặt tại điểm, không bị giữ xử lý và không thuộc một phiên đã xác nhận cho người khác. Nếu đổi người hoặc bổ sung kiện sau khi nhân viên đã xem bảng kê, tạo thay đổi có phiên bản; không âm thầm thay nội dung người đó đang xác nhận.

### Bước 2: Đưa kiện ra khu vực đối chiếu và quét từng kiện

Người giao và người nhận đối chiếu mã kiện với bảng kê. Quét mã vận đơn chỉ được dùng để mở danh sách hoặc hỗ trợ thao tác. Nếu hệ thống cho phép xác nhận hàng loạt thì phải chỉ rõ những kiện nào nằm trong phạm vi và bằng chứng kiểm đếm tương ứng; không suy ra mọi kiện đã có mặt từ một lượt quét.

Tại mỗi dòng, ghi một trong các kết quả: khớp và chấp nhận, thiếu, thừa ngoài danh sách, mã không đọc được hoặc tình trạng không đạt. Kiện thừa không được tự thêm vào phần đã nhận khi chưa xác minh nguồn, quyền xuất và người có thẩm quyền bổ sung.

### Bước 3: Đối chiếu tình trạng và giải quyết chênh lệch

Hai bên xác nhận tình trạng bao bì, mã nhận diện, niêm phong nếu áp dụng và lưu ý xử lý. Chênh lệch phải gắn đúng mã kiện, có lý do, người ghi nhận và bằng chứng cần thiết. Trường hợp nhãn hỏng có thể phải xác minh và in lại nhãn theo quy trình riêng; không gõ một mã gần giống để hoàn tất cho nhanh.

Nếu được phép nhận một phần, phiên xác nhận rõ danh sách đã nhận và danh sách giữ lại. Nếu không được phép tách, giữ các kiện liên quan ở trạng thái chờ xử lý và điều phối lại; không ép xác nhận đủ rồi hẹn bổ sung sau.

### Bước 4: Cấp phát thiết bị và quyền sử dụng

Ghi mã tài sản, phụ kiện, tình trạng, mức pin hoặc kết quả kiểm tra phù hợp với loại thiết bị. Thực hiện thử nghiệp vụ tối thiểu cần cho ca: đăng nhập đúng tài khoản cá nhân, đọc được mã, nhận được danh sách giao và dùng được chức năng thu tiền nếu được giao nhiệm vụ đó.

Chỉ ghi kết quả kiểm tra và người thực hiện, không ghi mật khẩu, mã PIN hoặc thông tin xác thực vào biên bản. Quyền trên ứng dụng phải phù hợp người và ca, không lấy việc mượn tài khoản của người khác làm cách xử lý máy lỗi. Nếu dùng thiết bị cá nhân, vẫn phải thống nhất điều kiện được phép sử dụng và căn cứ nhận diện, không giả định tài sản cá nhân thuộc tài sản cấp phát.

### Bước 5: Kiểm đếm tiền và xác nhận danh sách phải thu

Tiền thực giao phải được kiểm đếm theo loại tiền, mệnh giá và số lượng nếu quy trình yêu cầu. Phân biệt tiền lẻ, tiền ứng chi và tiền chuyển tiếp; mỗi loại có mục đích và chứng từ riêng.

Danh sách COD dự kiến phải thể hiện căn cứ thu, số tiền và điều kiện thu. Nhân viên xác nhận đã nhận thông tin nghĩa vụ thu, không xác nhận đã nhận số tiền đó. Nếu COD áp dụng ở cấp vận đơn, không nhân tổng COD lên từng kiện. Phí giao hàng trả sau cũng không tự cộng thêm nếu đã nằm trong tổng phải thu.

### Bước 6: Xác nhận và khóa phần đã bàn giao

Trước khi xác nhận, màn hình hoặc biên bản hiển thị tổng dự kiến, thực nhận, chưa nhận, thiết bị và các nhóm tiền riêng. Cả hai bên xác nhận trên cùng một nội dung có phiên bản. Chữ ký, tài khoản hoặc hình thức xác nhận khác phải gắn được với danh tính và thẩm quyền theo quy trình nội bộ.

Một dòng kiện được chấp nhận hợp lệ mới chuyển người chịu trách nhiệm. Phiên có thể kết thúc “hoàn tất một phần” nếu chính sách cho phép, nhưng các dòng chưa nhận phải có nơi giữ và người xử lý tiếp. Nếu nhân viên chỉ xác nhận một phía hoặc dữ liệu chưa được hệ thống trung tâm chấp nhận, phải hiển thị đúng trạng thái đang chờ, không báo như đã hoàn tất.

### Bước 7: Kiểm tra điều kiện xuất phát

Xuất phát là quyết định vận hành sau bàn giao, không phải thao tác tự sửa mọi thiếu sót. Chỉ cho đi với phần kiện hợp lệ, thiết bị đáp ứng công việc, thông tin thu tiền đúng và các ngoại lệ đã được xử lý hoặc phê duyệt đúng quyền. Có thể đóng phiên bàn giao kiện nhưng vẫn chưa được xuất phát nếu thiếu thiết bị bắt buộc hoặc chưa xác nhận tiền thực nhận.

Khi đã xuất phát, mọi kiện nhận bổ sung hoặc đổi người giữ phải qua phiên mới có liên kết phiên gốc. Không sửa ngược danh sách ban đầu để tạo cảm giác kiện đã được giao từ đầu.

## 5. Mô hình trạng thái phải thể hiện được bàn giao một phần

### 5.1. Trạng thái gợi ý

Trạng thái **phiên** có thể gồm: nháp, đang đối chiếu, chờ xử lý chênh lệch, chờ xác nhận, đã xác nhận đủ, đã xác nhận một phần và đã hủy. Trạng thái **dòng kiện** có thể gồm: dự kiến, đã đối chiếu khớp, chấp nhận bàn giao, từ chối hoặc giữ lại. Đây là hai cấp khác nhau: “đã đối chiếu khớp” chưa đủ chứng minh bên nhận đã nhận trách nhiệm.

Trong thời gian một phiên còn chờ, kiện cần được giữ chỗ theo quy tắc đã thống nhất để tránh được đưa vào hai phiên cạnh tranh. Cần xác định thời hạn giữ chỗ, ai được giải phóng và cách xử lý phiên bỏ dở. Giữ chỗ không phải chuyển quyền giữ hàng.

| Tình huống | Kết quả trên kiện | Kết quả với trách nhiệm |
|---|---|---|
| Kiện đúng danh sách, đủ điều kiện, hai bên chấp nhận | Ghi nhận bàn giao thành công của đúng kiện | Chuyển từ người giữ tại điểm sang nhân viên nhận |
| Thiếu một kiện trong vận đơn nhiều kiện | Kiện thiếu chưa bàn giao; phần còn lại theo chính sách tách giao | Không chuyển trách nhiệm của kiện chưa thực nhận |
| Nhân viên từ chối vì bao bì rách | Ghi từ chối và lý do, đưa vào xử lý | Người giữ trước đó vẫn chịu trách nhiệm bảo quản cho đến chuyển giao hợp lệ khác |
| Chỉ có quét mã nhưng chưa xác nhận | Ghi nhận quan sát/đối chiếu, chưa hoàn tất | Không tự chuyển người giữ chỉ vì thiết bị phát tiếng quét |
| Phiên đã xác nhận rồi phát hiện nhập nhầm | Tạo điều chỉnh có liên kết và thẩm quyền | Không xóa lịch sử hoặc tự đổi chủ thể giữ bằng sửa dữ liệu nền |

### 5.2. Những bất biến nghiệp vụ cần giữ

- Một kiện tại một thời điểm chỉ có một chủ thể giữ hàng được hệ thống công nhận. Nếu chưa xác định được người giữ, phải tạo ngoại lệ cần xử lý, không gán đại cho một bên.
- Một dòng bàn giao phải tham chiếu mã kiện duy nhất; không dùng tổng số kiện làm bằng chứng duy nhất.
- Số kiện dự kiến bằng số kiện đã nhận cộng số kiện chưa nhận trong cùng phiên bản cuối, với các nhóm không trùng nhau. Kiện bổ sung hợp lệ làm thay đổi danh sách dự kiến qua phiên bản mới.
- Phiên xác nhận một phần không được tổng hợp thành “đã nhận đủ” ở cấp vận đơn hoặc cấp ca.
- Kết quả bàn giao không chứng minh đã giao cho người nhận cuối cùng. Bằng chứng giao hàng về sau phải tham chiếu đúng kiện, vận đơn và lần giao.
- Thiết bị và tiền thực nhận có lịch sử chuyển giao riêng; hoàn tất nhận kiện không tự hoàn tất hai phần còn lại.

## 6. Dữ liệu và bằng chứng tối thiểu để đối soát

Một bảng kê hữu ích cần đủ chi tiết để kho, điều phối và nhân viên giao cùng đọc ra một kết quả, không chỉ có tổng “35 đơn, 35 kiện”.

| Nhóm | Dữ liệu cần ghi | Dùng để giải quyết câu hỏi nào? |
|---|---|---|
| Đầu phiên | Mã phiên, phiên bản, ca/tuyến, địa điểm, bên giao, bên nhận, trạng thái và thời điểm | Hai bên đang xác nhận cùng một phạm vi hay không? |
| Dòng kiện | Mã kiện, mã vận đơn, số kiện của nhóm, người giữ trước/sau, kết quả, tình trạng, lý do ngoại lệ | Kiện nào đã chuyển trách nhiệm và kiện nào còn ở kho? |
| Tài sản | Mã thiết bị, loại, phụ kiện, tình trạng, kết quả thử, bên giao/nhận, hạn hoặc điểm hoàn trả | Thiếu máy, thiếu phụ kiện hay máy hỏng từ lúc nào? |
| Tiền thực giao | Loại khoản tiền, loại tiền tệ, số tiền kiểm đếm, chứng từ, người giao/nhận | Nhân viên đã thực nhận bao nhiêu tiền, vì mục đích gì? |
| Khoản phải thu | Mã nghĩa vụ thu, vận đơn/đối tượng liên quan, COD/phí, số tiền, điều kiện và phiên bản | Phải thu bao nhiêu, tránh thu trùng hoặc bỏ sót ở đâu? |
| Xác nhận | Người xác nhận, vai trò, thời điểm, hình thức xác nhận, phiên bản nội dung và tham chiếu bằng chứng | Ai đồng ý với nội dung nào? |
| Ngoại lệ | Mã vụ việc, đối tượng, lý do, người quyết định, quyết định và liên kết điều chỉnh | Ai cho phép phần khác chuẩn và đã khép lại chưa? |

Nhật ký quét mã nên lưu mã sự kiện, mã kiện đã đọc, loại thao tác, người thao tác, thiết bị, phiên bàn giao, thời điểm thao tác tại thiết bị và thời điểm trung tâm nhận. Khi cần, ghi kết quả xử lý như được chấp nhận, trùng, bị từ chối hoặc chờ xác minh, kèm lý do. **Thời điểm nhận bản tin không tự thay cho thời điểm nghiệp vụ.** Đồng hồ thiết bị có thể sai; thứ tự còn phải xét liên kết sự kiện và điều kiện chuyển trạng thái.

Bằng chứng phải đúng mục đích. Ảnh tình trạng đầu ca hỗ trợ xác định hiện trạng kiện; bằng chứng giao hàng hỗ trợ kết quả giao cho người nhận; bảng kê thu hộ hỗ trợ đối soát tiền. Không lấy một ảnh chụp xe chở hàng để chứng minh đã nhận đủ mọi kiện, cũng không lấy ảnh giao hàng thay chứng từ tiền đã nộp quỹ. Chỉ thu thập và cho xem thông tin người nhận cần cho công việc, tránh đưa ảnh giấy tờ hoặc dữ liệu thanh toán không cần thiết vào bảng kê xuất giao.

## 7. Quản lý tiền: tách nghĩa vụ phải thu khỏi tiền đang giữ

### 7.1. Bốn con số không được gộp

| Chỉ tiêu | Thời điểm hình thành | Ý nghĩa |
|---|---|---|
| COD dự kiến phải thu | Khi phân công những vận đơn đủ điều kiện thu | Nhiệm vụ thu tiền trong tương lai, chưa là tiền mặt |
| COD đã thu được xác nhận | Khi có kết quả thu hợp lệ của lần giao | Đã có giao dịch thu; phải phân loại tiền mặt/chuyển khoản/phương thức khác |
| Tiền mặt đang giữ theo sổ | Từ các khoản tiền mặt thực nhận, thực thu và thực chi/nộp có chứng từ | Căn cứ so với tiền mặt kiểm đếm |
| Tiền đã bàn giao quỹ | Khi bên quỹ xác nhận đã thực nhận | Khoản đã kết thúc trách nhiệm giữ tiền tại nhân viên theo chứng từ |

Một vận đơn giao không thành công có thể vẫn nằm trong tổng COD dự kiến đầu ca nhưng không làm tăng tiền mặt đang giữ. Khách trả chuyển khoản vào tài khoản doanh nghiệp, được xác nhận hợp lệ, cũng không làm tăng tiền mặt trong túi nhân viên. Ảnh khách báo đã chuyển chưa tự đủ để kết luận đã thu nếu quy trình yêu cầu xác nhận giao dịch.

Với từng loại tiền tệ và cùng một kỳ đối soát, có thể mô hình hóa:

```text
Tiền mặt phải đang giữ cuối kỳ
= tiền mặt đầu kỳ đã xác nhận
+ tiền mặt nhận thêm có chứng từ
+ các khoản thu tiền mặt hợp lệ
- các khoản chi/hoàn tiền mặt được phép và có chứng từ
- tiền mặt đã nộp, bên nhận đã xác nhận

Chênh lệch tiền mặt
= tiền mặt kiểm đếm thực tế - tiền mặt phải đang giữ theo sổ
```

Phải chỉ rõ tiền đầu kỳ đã bao gồm khoản nào để không cộng hai lần tiền lẻ hoặc ứng chi. Không cộng các loại tiền tệ khác nhau thành một số nếu chưa có quy tắc quy đổi được phê duyệt. Không tự khấu trừ tiền thiếu vào COD, lương hoặc tiền cá nhân của nhân viên.

### 7.2. Quan hệ giữa giao một phần và COD

Nếu một vận đơn có hai kiện và COD tổng 900.000 đồng, không thể kết luận mỗi kiện phải thu 450.000 đồng. Chính sách thương mại có thể yêu cầu giao đủ mới thu, có thể có số tiền được phân bổ cho từng phần, hoặc không cho giao một phần. Bảng kê phải chỉ rõ một trong các căn cứ hợp lệ đó.

Khi chưa có căn cứ thu cho phần hàng được phép mang đi, chặn thao tác thu hoặc giữ việc xuất giao theo chính sách đã thống nhất. Thay đổi số tiền phải thu cần nguồn thay đổi có thẩm quyền và phiên bản; không để nhân viên nhập số “tạm tính” không được kiểm soát tại cửa nhà khách.

### 7.3. Ví dụ số tiền đầu ca và cuối ca

Đầu ca, nhân viên nhận 300.000 đồng tiền lẻ và 100.000 đồng ứng chi, có hai chứng từ riêng. Danh sách dự kiến COD là 1.200.000 đồng. Lúc này:

- Tiền mặt thực nhận và phải bảo quản ban đầu: 400.000 đồng.
- COD dự kiến cần thực hiện thu: 1.200.000 đồng.
- Không được ghi đã nhận 1.600.000 đồng tiền mặt.

Trong ca, nhân viên thu 700.000 đồng COD tiền mặt; 300.000 đồng COD khác được khách chuyển khoản trực tiếp cho doanh nghiệp và đã xác nhận; 200.000 đồng còn lại chưa thu do chưa giao thành công. Nhân viên chi 40.000 đồng từ khoản ứng chi, đúng mục đích và có chứng từ, rồi nộp quỹ 700.000 đồng được xác nhận.

Tiền mặt phải còn giữ là `400.000 + 700.000 - 40.000 - 700.000 = 360.000 đồng`, gồm 300.000 đồng tiền lẻ và 60.000 đồng ứng chi còn lại. Nếu kiểm đếm chỉ có 350.000 đồng thì chênh lệch là âm 10.000 đồng, cần mở vụ việc đối soát; không chuyển 200.000 đồng COD chưa thu thành tiền thiếu và cũng không yêu cầu nộp thêm khoản chuyển khoản 300.000 đồng dưới dạng tiền mặt.

Phần xử lý kế toán tiếp theo nằm ngoài bước xuất giao, nhưng dữ liệu đầu ca phải cho phép đối chiếu theo cách này. Nếu đầu vào chỉ có một cột “tiền mang đi”, không thể kiểm tra trách nhiệm cuối ca một cách đáng tin cậy.

## 8. Ngoại lệ cần quyết định trước khi đưa vào sử dụng

### 8.1. Quét trùng

Hai bản tin có cùng mã sự kiện do gửi lại phải được xử lý một lần. Hai lượt quét độc lập cùng một kiện trong cùng thao tác phải được nhận diện là trùng nghiệp vụ, không tạo thêm một kiện hoặc chuyển trách nhiệm lần nữa. Vẫn giữ dấu vết phù hợp để tra cứu nguyên nhân.

Không được bỏ qua mọi sự kiện có cùng mã kiện: cùng một kiện có thể được bàn giao hợp lệ lần sau ở phiên khác. Khóa chống trùng phải xét loại thao tác, phiên và quan hệ sự kiện, không chỉ mã hàng.

### 8.2. Cập nhật sai thứ tự

Ví dụ, trung tâm nhận bản tin “xác nhận nhận kiện” trước bản tin “quét đối chiếu” vì đường truyền chậm. Hệ thống phải xét các tiền điều kiện của xác nhận. Nếu chưa chứng minh được chuỗi hợp lệ, giữ chờ xác minh hoặc từ chối có lý do, thay vì lấy thứ tự bản tin đến để ghi đè trạng thái.

Một bản tin quét đối chiếu đến muộn không được kéo kiện từ “đã nhận bàn giao” về “đang kiểm”. Tương tự, kết quả giao cho khách không được tự lấp chỗ thiếu của chứng từ nhận kiện đầu ca. Khi có xung đột, cần luồng đối soát chỉ rõ ai xác minh và bằng chứng nào được dùng.

### 8.3. Mất kết nối tại điểm xuất phát

Ghi rõ doanh nghiệp chọn chặn xuất phát hay cho phép quy trình dự phòng có kiểm soát. Nếu cho phép, cần có danh sách đã chốt, người nhận được định danh, biên bản dự phòng, người phê duyệt, giới hạn áp dụng và thời hạn đồng bộ. Chỉ các kiện nằm trong phạm vi dự phòng được phê duyệt mới được mang đi.

Trên thiết bị, tách “đã ghi cục bộ/chờ đồng bộ” khỏi “đã được trung tâm chấp nhận”. Phê duyệt xuất phát dự phòng tạo căn cứ vận hành, không biến bản tin chưa gửi thành bản tin đã đồng bộ. Khi khôi phục mạng, phải kiểm tra xung đột với những thay đổi phát sinh tại trung tâm và đối chiếu lại trách nhiệm; không tự ghi đè một phiên đã chuyển kiện cho người khác.

### 8.4. Đổi nhân viên sau khi đã nhận kiện

Nếu A đã nhận mà B sẽ giao thay, cần bàn giao A → B cho phần thực tế chuyển, kèm cập nhật phân công. Bảng kê gốc vẫn phản ánh A đã từng nhận. Tiền mặt, thiết bị và nghĩa vụ thu chưa thực hiện được chuyển riêng theo thực tế và quy tắc. Không chuyển cả tiền A đã thu cho B chỉ bằng đổi tên người phụ trách vận đơn.

### 8.5. Thiếu hoặc sai tình trạng thiết bị

Nếu máy quét không hoạt động, ghi tình trạng lỗi và cấp thiết bị khác bằng dòng tài sản mới, liên kết lần đổi. Nếu vẫn cho phép xuất phát theo cách khác, xác định ai duyệt và cách thu bằng chứng thay thế. Không báo nhân viên “đã nhận máy tốt” để hoàn tất biên bản rồi để họ chịu lỗi sau.

### 8.6. Lệch tiền thực giao hoặc số phải thu

Nếu biên bản tiền lẻ ghi 300.000 đồng nhưng kiểm đếm chỉ có 280.000 đồng, xử lý chênh lệch trước xác nhận hoặc ghi số thực nhận và phần chưa giao theo quy trình. Không bắt xác nhận 300.000 đồng bằng lời hứa bổ sung.

Nếu ứng dụng hiển thị COD khác bảng kê đã chốt, tạm dừng phần có xung đột, xác minh nguồn có thẩm quyền và phát hành bản điều chỉnh. Cần xác định những kiện không liên quan có được đi trước hay không. Không lấy số mới nhất theo thời gian hiển thị làm chân lý nếu chưa rõ đó là phiên bản được duyệt.

## 9. Sản phẩm mẫu: xuất phát với phần hàng đã xác nhận

Tại điểm giao nhận Bắc, phiên BG-061 của ca sáng dự kiến giao cho nhân viên Lan:

| Vận đơn | Kiện dự kiến | Điều kiện giao và thu |
|---|---|---|
| VĐ-880 | K-880-01, K-880-02 | COD tổng 900.000 đồng; không cho tách giao |
| VĐ-881 | K-881-01 | COD 300.000 đồng; thu khi giao thành công |
| VĐ-882 | K-882-01 | Đã thanh toán, không thu tại người nhận |

Thiết bị dự kiến cấp là máy quét MQ-17 kèm dây sạc DS-17. Tiền lẻ dự kiến cấp là 300.000 đồng. Khi kiểm tra, K-880-02 chưa có ở khu bàn giao; MQ-17 không quét được; ba kiện còn lại có mặt, bao bì nguyên vẹn.

### Cách ghi nhận phù hợp

1. K-880-02 ghi thiếu tại phiên, chưa chuyển người giữ. Vì VĐ-880 không cho tách giao, K-880-01 cũng chưa được nhận để xuất phát. Tổng dự kiến ban đầu là bốn kiện, nhưng tổng được chấp nhận lúc này chỉ có thể là hai kiện K-881-01 và K-882-01.
2. Ghi nhận máy MQ-17 lỗi tại điểm cấp, chưa ghi Lan đã nhận thiết bị hoạt động tốt. Sau khi cấp MQ-18 và dây sạc DS-18, kiểm tra đạt rồi xác nhận đúng hai tài sản đó; giữ dấu vết việc thay đổi kế hoạch.
3. Kiểm đếm và xác nhận Lan nhận thực tế 300.000 đồng tiền lẻ. Khoản dự kiến phải thu của phần được phép xuất phát là 300.000 đồng COD của VĐ-881. COD 900.000 đồng của VĐ-880 vẫn gắn với vận đơn đang giữ lại, không đưa vào nghĩa vụ thu đang thực hiện của Lan cho chuyến này.
4. Điều phối xử lý phần chưa nhận bằng bản điều chỉnh có phiên bản, nêu lý do, người giữ theo sổ và nơi giữ đã xác minh hoặc tình trạng chưa rõ vị trí của từng kiện K-880-01/K-880-02. Nếu chốt phiên dưới dạng nhận một phần thì bảng kê giữ đủ bốn dòng, phân loại hai đã nhận và hai chưa nhận. Nếu quy trình chọn hủy và lập phiên thay thế, phải liên kết phiên cũ và bảo đảm chưa có dòng nào bị chuyển trách nhiệm hai lần.
5. Khi đủ xác nhận hàng, thiết bị, tiền và quyết định xử lý ngoại lệ, Lan được xuất phát với đúng hai kiện. Khi K-880-02 được tìm thấy, việc xuất tiếp cả bộ VĐ-880 phải có phiên khác; không sửa lại BG-061 thành đã nhận đủ từ trước.

Nếu K-881-01 bị quét hai lần, tổng thực nhận vẫn là hai kiện. Nếu bản tin quét thứ hai đến sau khi đã xuất phát, trạng thái giữ kiện không bị lùi và COD không tăng thêm 300.000 đồng.

Điểm quan trọng của tình huống không phải tìm cách đạt “100% bảng kê”. Điều phối cần biết phần nào đã đi, phần nào đang ở điểm, vì sao còn lại và ai đang xử lý. Tỷ lệ hoàn tất đẹp nhưng sai thực tế làm mất căn cứ truy trách nhiệm.

### Bảng kê kết quả hoàn chỉnh và quyết định xuất phát

Để hoàn tất mẫu, giả định quy trình cho phép đóng phiên nhận một phần; thủ kho Hòa là bên giữ theo sổ của bốn kiện trước phiên. Giám sát Dung duyệt giữ lại nhóm VĐ-880, giao điều phối Nam truy tìm K-880-02; Hòa tiếp tục là đầu mối chịu trách nhiệm tồn kho của nhóm này. Không khẳng định K-880-02 đang ở một vị trí đã biết: vị trí của kiện vẫn là ngoại lệ cần xác minh.

Bản chốt **BG-061/v2**, được các bên xác nhận trên hệ thống trung tâm, giữ đủ bốn dòng ban đầu:

| Kiện | Kết quả ở BG-061/v2 | Người giữ được ghi nhận sau phiên | Căn cứ/việc tiếp theo |
|---|---|---|---|
| K-880-01 | Chưa bàn giao, giữ lại | Hòa tại điểm Bắc | Cùng nhóm không tách; lưu ở khu chờ xử lý, không chất lên chuyến của Lan |
| K-880-02 | Chưa bàn giao, thiếu khi đối chiếu | Hòa vẫn là người giữ theo sổ trước phiên | Nam truy tìm theo vụ việc ngoại lệ; vị trí thực tế chưa xác minh, không tạo xác nhận nhận giả |
| K-881-01 | Chấp nhận bàn giao | Lan | Có dòng đối chiếu và xác nhận hai bên gắn BG-061/v2 |
| K-882-01 | Chấp nhận bàn giao | Lan | Có dòng đối chiếu và xác nhận hai bên gắn BG-061/v2 |

| Nhóm trách nhiệm | Kết quả chốt | Bằng chứng/liên kết phải lưu |
|---|---|---|
| Tổng kiện | 4 dự kiến = 2 đã nhận + 2 chưa nhận; phiên xác nhận một phần | Bảng kê v2 và nhật ký từng kiện, liên kết bản v1 để thấy nội dung thay đổi |
| Tài sản | Lan nhận MQ-18 và DS-18 đã kiểm tra đạt | Xác nhận cấp tài sản; MQ-17 lỗi chưa được cấp, DS-17 không nằm trong phần Lan thực nhận |
| Tiền mặt | Lan thực nhận 300.000 đồng tiền lẻ, chưa có tiền COD thực thu ở bước này | Chứng từ tiền lẻ có kiểm đếm và xác nhận của bên giao tiền/Lan |
| Nghĩa vụ thu | Chỉ VĐ-881: 300.000 đồng khi giao thành công; VĐ-882: 0 đồng | Danh sách phải thu của chuyến; VĐ-880 còn giữ lại, không phân bổ 900.000 đồng sang chuyến này |
| Cho phép xuất phát | Được đi với K-881-01 và K-882-01 sau khi đủ xác nhận hàng, tài sản, tiền và ngoại lệ | Quyết định xuất phát tham chiếu BG-061/v2; phần chưa nhận có đầu mối xử lý |
| Nối sang cuối chuyến | Khi phát sinh lần giao, ghi mã lần giao và bằng chứng giao hàng theo kiện; khoản thu tham chiếu nghĩa vụ của VĐ-881 | Bảng kê COD phân biệt chưa thu, thu tiền mặt, thu chuyển khoản đã xác nhận và đã nộp quỹ |

Bốn lựa chọn thiết kế cần được giải thích khi bàn giao đặc tả:

1. **Giữ bốn dòng thay vì xóa hai dòng thiếu:** người rà soát nhìn được mẫu số ban đầu và lý do chỉ có hai kiện rời điểm; không biến nhận một phần thành nhận đủ bằng cách thu nhỏ danh sách không có lịch sử.
2. **Tách sổ tài sản và sổ tiền khỏi sổ kiện:** thay máy không làm đổi số kiện, còn COD chưa thu không làm tăng tiền mặt phải giữ; mỗi nhóm có chủ thể xác nhận đúng trách nhiệm.
3. **Khóa nội dung đã xác nhận theo phiên bản:** Lan, kho và thủ quỹ không thể đồng ý ba danh sách khác nhau; hàng tìm thấy sau xuất phát phải đi phiên liên kết mới, không sửa lùi BG-061.
4. **Theo dõi cả người giữ theo sổ và ngoại lệ vị trí thực tế:** biết người chịu trách nhiệm điều tra không đồng nghĩa biết kiện ở đâu; thiết kế này không che mất hàng bằng một trạng thái “ở kho” không có bằng chứng.

Các nhánh biên nghiệm thu trực tiếp từ mẫu:

| Mã | Given — điều kiện đã có | When — sự kiện mới | Then — kết quả cần quan sát |
|---|---|---|---|
| M-01 | BG-061/v2 đã được xác nhận với hai kiện | Cùng sự kiện quét K-881-01 được gửi lại hoặc có lượt quét lặp cùng nghiệp vụ | Vẫn hai kiện đã nhận, một nghĩa vụ 300.000 đồng; nhật ký đánh dấu xử lý trùng, không đổi người giữ |
| M-02 | MQ-18 đã cấp hợp lệ và BG-061/v2 đã chốt | Một bản tin đối chiếu K-881-01 từ trước xác nhận đến muộn | Ghi nhận sự kiện muộn, không lùi kiện về đang đối chiếu hoặc khôi phục MQ-17 |
| M-03 | Thiết bị có xác nhận cục bộ nhưng trung tâm chưa chấp nhận | Mạng bị ngắt và chưa có phê duyệt dự phòng | Phiên vẫn chờ đồng bộ/xác minh, chưa dùng bảng kết quả hoàn tất ở trên để cho xuất phát |
| M-04 | Bảng kê tiền lẻ dự kiến 300.000 đồng | Hai bên chỉ đếm được 280.000 đồng trước chốt | Chặn xác nhận khớp 300.000 đồng; xử lý phần 20.000 đồng thiếu hoặc chốt số thực nhận đúng quyền rồi xác nhận lại |

## 10. Quy tắc và tiêu chí nghiệm thu ở mức nghiệp vụ

Bảng sau có thể làm cơ sở trao đổi giữa điều phối, kho, quản lý tiền và đội triển khai. Các kiểm tra phải quan sát được kết quả trên dòng kiện, người giữ, bảng kê và nhật ký, không chỉ trên thông báo thành công.

| Mã | Điều kiện và thao tác | Kết quả chấp nhận được |
|---|---|---|
| BG-01 | Kiện có trong bảng kê hợp lệ, đúng người giữ, đối chiếu đạt và đủ xác nhận | Chuyển đúng một lần trách nhiệm của kiện; ghi người giao, người nhận, thời điểm và phiên bản |
| BG-02 | Chỉ quét mã vận đơn của nhóm nhiều kiện | Không tự chấp nhận toàn bộ kiện nếu chưa có căn cứ nhận đủ từng kiện theo quy trình |
| BG-03 | Thiếu một kiện của vận đơn không được tách | Không cho xuất giao phần còn lại của nhóm; giữ danh sách ngoại lệ và người xử lý |
| BG-04 | Nhận một phần được phép và đã có căn cứ thu tiền phù hợp | Phiên thể hiện phần đã/chưa nhận; tổng COD nhiệm vụ chỉ theo phạm vi được duyệt, không tự chia đều |
| BG-05 | Gửi lại cùng sự kiện nhiều lần hoặc quét lặp cùng kiện trong phiên | Số kiện nhận và nghĩa vụ tiền không tăng; có thể tra cứu việc xử lý trùng |
| BG-06 | Bản tin đối chiếu cũ đến sau xác nhận bàn giao hợp lệ | Không lùi trạng thái; ghi nhận sự kiện muộn theo quan hệ nghiệp vụ |
| BG-07 | Xác nhận đến khi thiếu tiền điều kiện hoặc xung đột người giữ | Không chuyển trách nhiệm mù; đưa chờ xác minh/từ chối có lý do, có đầu mối xử lý |
| BG-08 | Thiết bị mất mạng nhưng lưu được thao tác cục bộ | Hiển thị chờ đồng bộ; xuất phát chỉ theo quy trình dự phòng được phép, khôi phục mạng phải đối chiếu xung đột |
| BG-09 | MQ-17 lỗi trước cấp phát, thay bằng MQ-18 | Lịch sử phân biệt lỗi trước nhận và thiết bị thực nhận; không gán MQ-17 đang do nhân viên sử dụng |
| BG-10 | Giao 300.000 đồng tiền lẻ và danh sách COD 1.200.000 đồng | Tiền mặt đầu ca là 300.000 đồng, không phải 1.500.000 đồng; nghĩa vụ COD hiển thị riêng |
| BG-11 | Chỉ kiểm đếm được 280.000 đồng nhưng chứng từ dự kiến là 300.000 đồng | Không hoàn tất nhận 300.000 đồng như thể khớp; phải sửa theo quyền hoặc xử lý phần thiếu có bằng chứng |
| BG-12 | Đổi A sang B sau khi A đã nhận, chỉ đổi phân công trên ứng dụng | Không tự chuyển người giữ hoặc tiền mặt; yêu cầu bàn giao thực tế và chứng từ liên quan |
| BG-13 | Hai phiên đồng thời muốn nhận cùng một kiện | Chỉ một phiên hợp lệ có thể chuyển trách nhiệm; phiên còn lại nhận thông báo xung đột, không có hai người giữ |
| BG-14 | Chỉnh số COD sau khi người nhận đã xác nhận bảng kê | Hiển thị thay đổi, căn cứ duyệt và phiên bản; xác nhận lại phạm vi bị ảnh hưởng trước khi áp dụng |

Với mỗi trường hợp, nên nghiệm thu cả màn hình tác nghiệp và báo cáo đối soát. Một giao diện chặn quét trùng nhưng báo cáo vẫn cộng bản tin trùng là chưa đạt; một báo cáo đúng tổng nhưng không truy được kiện bị giữ lại cũng chưa đáp ứng yêu cầu bàn giao.

## 11. Câu hỏi khảo sát và chỉ số theo dõi

### 11.1. Những câu hỏi cần chốt với vận hành

- Điểm nào và hành động nào đánh dấu nhân viên thực sự nhận quyền giữ kiện? Ai được xác nhận thay trong trường hợp có người hỗ trợ bốc xếp?
- Những nhóm hàng nào phải đi đủ bộ? Nguồn quy tắc giao một phần và căn cứ phân bổ tiền phải thu nằm ở đâu?
- Khi phát hiện thiếu, kiện vẫn ở khu chờ, được đưa về kho hay bị giữ điều tra? Ai nhận xử lý và khi nào phải phản hồi?
- Điều kiện tối thiểu về thiết bị trước xuất phát là gì? Lỗi nào được dùng phương án thay thế, ai có quyền duyệt?
- Ai được cấp tiền lẻ, ứng chi; hạn mức nào; chứng từ nào chứng minh đã nhận? Có cho chuyển tiền tồn ca trước không?
- Khi mất mạng, phạm vi nào được phép đi theo biên bản dự phòng? Làm sao ngăn hai người cùng nhận một kiện khi hai thiết bị không liên lạc được?
- Nếu sửa sai sau xác nhận, ai được quyết định, cần xác nhận lại của bên nào và bên nào được thông báo?
- Cuối ca, những mã nào nối được bảng kê xuất giao với lần giao, bằng chứng giao hàng và bảng kê COD?

### 11.2. Chỉ số để phát hiện vấn đề, không thay bằng chứng

Có thể theo dõi số phiên nhận một phần, tỷ lệ kiện thiếu/thừa lúc đối chiếu, thời gian từ mở đến xác nhận phiên, số thiết bị lỗi trước cấp, số phiên còn chờ đồng bộ và số chênh lệch tiền chưa khép lại. Tách ngoại lệ trước xuất phát khỏi phát hiện sau xuất phát, vì cách khắc phục khác nhau.

Mẫu số phải rõ: tỷ lệ kiện thiếu tính trên kiện dự kiến trong cùng phạm vi, không trên số đơn. Thời gian bàn giao nên xem cả phần chờ tìm hàng và phần chờ xác nhận để biết nút thắt. Chỉ số chênh lệch tiền phải phân biệt thiếu tiền thực giao, thu sai và chưa xác nhận nộp quỹ. Không coi COD chưa thu hợp lệ của chuyến giao không thành công là tiền nhân viên làm mất.

## Lỗi thường gặp và cách sửa

| # | Biểu hiện/cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|---|
| 1 | Quét vận đơn rồi đánh dấu cả hai kiện “đã nhận đủ” dù mới thấy một kiện | Dùng hồ sơ dịch vụ thay bằng chứng hiện diện vật lý; kiện còn ở kho bị chuyển trách nhiệm nhầm sang nhân viên giao | Đối chiếu từng mã kiện, kiểm tra quy tắc đủ bộ. Sai: nhận VĐ-880 = nhận hai kiện → Đúng: chỉ ghi từng kết quả và giữ cả nhóm nếu không cho tách |
| 2 | Ghi tiền mặt đầu ca bằng tiền lẻ cộng toàn bộ COD dự kiến | Nhầm nhiệm vụ thu với tiền thực giao; cuối ca nhân viên bị coi thiếu cả phần chưa giao hoặc tiền khách chuyển trực tiếp cho công ty | Tách cột tiền thực nhận, khoản phải thu, phương thức thu và đã nộp. Ví dụ 300.000 đồng tiền lẻ + COD 1.200.000 đồng → tiền mặt đầu ca chỉ 300.000 đồng |
| 3 | Cộng mỗi lượt quét thành một kiện, hoặc chặn vĩnh viễn mọi quét cùng mã kiện | Thiếu phạm vi chống trùng; cách đầu làm tăng hàng/COD, cách sau chặn cả bàn giao hợp lệ lần tiếp theo | Nhận diện gửi lại theo mã sự kiện; nhận diện trùng nghiệp vụ theo kiện, phiên, thao tác. Giữ dấu vết nhưng không lặp tác động; cho phép phiên chuyển giao mới có căn cứ riêng |
| 4 | Bản tin quét cũ đến sau được ghi đè lên kết quả đã xác nhận | Lấy thời gian nhận bản tin làm thứ tự nghiệp vụ; báo cáo mất dấu người đang giữ kiện | Kiểm tra phiên bản, quan hệ sự kiện và tiền điều kiện. Sai: “đã nhận” → “đang kiểm” do tin muộn → Đúng: lưu sự kiện muộn, giữ kết quả hợp lệ hoặc mở vụ việc xung đột |
| 5 | Ứng dụng báo nhận thành công ngay khi lưu cục bộ và cho xuất phát lúc mất mạng | Đồng nhất ghi cục bộ với chấp nhận tại trung tâm; có thể phát sinh hai người giữ theo hai thiết bị | Hiển thị chờ đồng bộ; chặn xuất phát nếu chưa có dự phòng được duyệt. Nếu có dự phòng, lưu phạm vi, biên bản, người duyệt và đối soát xung đột khi có mạng |
| 6 | Ghi nhận MQ-17 tốt để đủ bộ rồi đưa MQ-18 cho nhân viên dùng thay | Bỏ qua nhận diện từng tài sản; lúc hoàn trả không xác định được máy nào lỗi trước hay sau cấp | Ghi MQ-17 lỗi/chưa cấp, tạo dòng cấp MQ-18 và đúng phụ kiện thực nhận, ghi kết quả thử và người xác nhận; không dùng tài khoản mượn để lấp lỗi thiết bị |
| 7 | Đổi tên người phụ trách từ A sang B rồi coi B đã nhận toàn bộ hàng và tiền A đã thu | Trộn phân công với chuyển giao thực tế; A vẫn đang cầm tiền nhưng sổ gán cho B | Tạo phiên A → B theo phần thực chuyển, kiểm đếm tiền riêng, xác nhận tài sản riêng và điều chỉnh nghĩa vụ chưa thu đúng phạm vi; giữ lịch sử A từng nhận |

## Bài thực hành

Bốn bài dưới đây độc lập, không cộng dồn hàng hoặc tiền giữa các bài. Mỗi bài yêu cầu sản phẩm có thể đối chiếu lại bằng dòng kiện, nhóm trách nhiệm và căn cứ xác nhận.

### Bài 1. Lập kết quả bàn giao đủ

Phiên BG-101/v1 tại điểm Đông dự kiến Hạnh nhận K-101-01, K-101-02 thuộc VĐ-101, COD tổng 600.000 đồng chỉ thu một lần khi giao đủ; K-102-01 thuộc VĐ-102 đã thanh toán. Cả ba kiện có mặt, bao bì đạt, đang do thủ kho Tâm giữ và không ở phiên cạnh tranh. Hạnh nhận MQ-31 cùng DS-31 đã thử đạt và 150.000 đồng tiền lẻ đã kiểm đếm. Kho, Hạnh và bên giao tiền đã xác nhận đúng phạm vi v1 tại trung tâm; điều kiện xuất phát đều đạt.

**Yêu cầu:** (1) Lập ba dòng kiện trước/sau nhận; (2) ghi thiết bị, tiền mặt và nghĩa vụ thu ở các nhóm riêng; (3) nêu tổng kiện, trạng thái phiên và quyết định xuất phát. Không phân bổ COD 600.000 đồng thành hai khoản phải thu độc lập.

### Bài 2. Phân loại nhật ký đến sai thứ tự

BG-102/v1 chỉ có K-201, đủ điều kiện xuất, do kho Bình giữ trước phiên; người nhận là An. Bảng kê và thiết bị không đổi, không có phiên cạnh tranh, không dùng quy trình dự phòng. Sau khi kết nối ổn định, trung tâm nhận các bản tin theo thứ tự sau:

| Thứ tự nhận | Mã sự kiện | Nội dung |
|---|---|---|
| 1 | E-23 | Xác nhận hai bên đúng thẩm quyền cho K-201 trên v1, tham chiếu lượt đối chiếu E-21 chưa tới trung tâm |
| 2 | E-21 | Kết quả đối chiếu K-201 trên v1: đúng mã, tình trạng đạt; xảy ra trước E-23 |
| 3 | E-21 | Gửi lại nguyên bản tin ở dòng 2 |
| 4 | E-22 | Lượt quét độc lập lặp lại cùng K-201, cùng thao tác đối chiếu ở BG-102/v1, không phải lần bàn giao mới |
| 5 | E-20 | Bản tin đối chiếu cũ của bản nháp v0, đến sau các dòng trên; không có thay đổi phạm vi đã được duyệt |

Quy tắc của bài cho phép giữ xác nhận thiếu tiền điều kiện ở hàng chờ và đánh giá lại khi nhận đủ sự kiện liên quan. Các điều kiện khác đều hợp lệ; E-21 đủ làm căn cứ đối chiếu cho xác nhận E-23.

**Yêu cầu:** Ghi cách xử lý cả năm dòng, chỉ ra thời điểm có thể chuyển trách nhiệm, số kiện thực nhận cuối cùng và ba dữ liệu nhật ký cần giữ để giải thích vì sao không đếm trùng/không lùi trạng thái.

### Bài 3. Đối soát tiền mặt và bảng kê COD

Một ca độc lập có tiền lẻ đầu ca 100.000 đồng và ứng chi 50.000 đồng, đã nhận đủ bằng hai chứng từ. COD dự kiến là 800.000 đồng: 420.000 đồng đã thu tiền mặt, 180.000 đồng khách chuyển thẳng cho doanh nghiệp đã được xác nhận, 200.000 đồng chưa thu vì chưa giao thành công. Nhân viên chi 20.000 đồng đúng mục đích từ ứng chi, có chứng từ; nộp quỹ 300.000 đồng được quỹ xác nhận. Cuối ca kiểm đếm thực tế 245.000 đồng, không có khoản khác.

**Yêu cầu:** Lập phép tính tiền mặt phải còn giữ, tính chênh lệch có dấu, phân loại ba phần COD và nêu bước xử lý chênh lệch. Giải thích tại sao không yêu cầu nhân viên nộp thêm cả 180.000 đồng chuyển khoản lẫn 200.000 đồng chưa thu dưới danh nghĩa tiền thiếu.

### Bài 4. Tổng hợp điều kiện xuất phát khi có nhiều ngoại lệ

Một phiên khác, độc lập với BG-061, có các dữ kiện sau:

- Nhân viên Minh dự kiến nhận ba kiện: P-01 và P-02 thuộc một vận đơn không cho tách giao, COD tổng 800.000 đồng; P-03 thuộc vận đơn khác, COD 250.000 đồng.
- P-01 và P-03 có mặt, P-02 chưa tìm thấy. P-03 được quét hai lần nhưng cả hai lần đều là cùng thao tác nhận trong phiên này.
- Minh nhận máy MQ-25 kèm một dây sạc, đã kiểm tra dùng được. Tiền lẻ dự kiến là 200.000 đồng nhưng hai bên kiểm đếm thực tế chỉ có 180.000 đồng.
- Trong lúc đối chiếu, kết nối bị mất. Chưa có phê duyệt quy trình xuất phát dự phòng và trung tâm chưa xác nhận bàn giao.

**Yêu cầu:** Nêu quyết định cho phạm vi hàng, thiết bị, tiền và điều kiện xuất phát, trả lời đủ bốn ý sau:

4.1. Có thể đánh dấu nhận đủ ba kiện hoặc tính hai lần COD của P-03 không? Vì sao?

4.2. Kiện nào đủ điều kiện về nhóm hàng để đưa vào phần dự kiến chấp nhận? Ai chịu trách nhiệm với phần chưa chuyển giao hợp lệ?

4.3. Có thể xác nhận Minh đã nhận 1.250.000 đồng tiền mặt, gồm 200.000 đồng tiền lẻ và 1.050.000 đồng COD dự kiến không?

4.4. Cần giải quyết những điểm nào trước khi cho xuất phát, và bằng chứng nào phải giữ lại?

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi hoàn thành</summary>

**Bài 1.** Ba dòng K-101-01, K-101-02, K-102-01 đều từ Tâm → Hạnh, chấp nhận bàn giao tại BG-101/v1. Tổng 3 dự kiến = 3 nhận + 0 chưa nhận, phiên xác nhận đủ và được xuất phát vì mọi điều kiện đã đạt. Sổ tài sản ghi MQ-31, DS-31 đã thử đạt; sổ tiền ghi 150.000 đồng tiền lẻ thực nhận. Danh sách phải thu chỉ có một nghĩa vụ COD 600.000 đồng của VĐ-101 khi giao đủ; VĐ-102 không thu. Tiền mặt lúc xuất phát là 150.000 đồng chứ không phải 750.000 đồng, vì COD chưa phải khoản đã thu.

**Bài 2.** Dòng 1 giữ E-23 chờ tiền điều kiện, chưa đổi Bình → An. Dòng 2 lưu E-21, đánh giá lại E-23 và chấp nhận chuyển trách nhiệm đúng một lần vì đã đủ căn cứ trên v1. Dòng 3 nhận diện gửi lại cùng mã E-21, không phát sinh tác động mới. Dòng 4 giữ dấu vết E-22 nhưng đánh dấu quét trùng nghiệp vụ trong cùng phiên/thao tác, không thêm kiện hay chuyển lần nữa. Dòng 5 lưu dấu vết tin cũ v0, không dùng để lùi kết quả v1. Cuối cùng chỉ một kiện K-201 do An giữ, không phải ba kiện theo số lần quét. Cần giữ ít nhất: mã sự kiện và liên kết E-23 → E-21; phiên/phiên bản, kiện và loại thao tác; thời điểm xảy ra/thời điểm nhận cùng kết quả xử lý. Các dữ liệu này giải thích cả nguồn chống trùng lẫn căn cứ tái xét xác nhận, thay vì suy luận bằng thứ tự bản tin đến.

**Bài 3.** Tiền mặt phải giữ = `100.000 + 50.000 + 420.000 - 20.000 - 300.000 = 250.000 đồng`. Chênh lệch = `245.000 - 250.000 = -5.000 đồng`. Bảng kê COD tách 420.000 đồng tiền mặt đã thu, 180.000 đồng chuyển khoản đã xác nhận, 200.000 đồng chưa thu có lý do; ba phần cộng thành 800.000 đồng dự kiến. Nộp quỹ 300.000 đồng là bước chuyển tiền đã có, không phải một khoản COD mới. Mở vụ việc chênh 5.000 đồng, kiểm đếm lại và đối chiếu chứng từ thu/chi/nộp trước khi kết luận nguyên nhân; không tự khấu trừ. Chuyển khoản không đi qua tay nhân viên và COD chưa thu chưa hình thành tiền mặt, nên không biến 380.000 đồng đó thành thiếu quỹ.

**Bài 4.**

4.1. Không. Thiếu P-02 nên không nhận đủ. Quét lặp P-03 không tạo kiện mới và không tạo thêm nghĩa vụ COD.

4.2. Chỉ P-03 đủ điều kiện về nhóm hàng để xem xét chấp nhận; P-01 phải giữ lại cùng quy tắc không tách của nhóm P-01/P-02. Tuy nhiên, do chưa có xác nhận hợp lệ hoặc quy trình dự phòng được duyệt, chưa chuyển quyền giữ chính thức của cả P-03. Chủ thể giữ trước phiên vẫn phải bảo quản và đối soát các kiện cho đến lần chuyển giao hợp lệ. Nếu vị trí kiện chưa rõ thì giữ ngoại lệ truy tìm, không suy diễn kiện đang nằm trên kệ nào.

4.3. Không. COD là khoản dự kiến phải thu, không phải tiền mặt đã giao. Tiền lẻ thực đếm mới là 180.000 đồng và đang lệch 20.000 đồng so với dự kiến; không xác nhận đã nhận 200.000 đồng. Khoản COD của phần có thể xuất giao sau khi được duyệt chỉ là 250.000 đồng, không gồm 800.000 đồng của nhóm đang giữ lại.

4.4. Chưa cho xuất phát. Cần xử lý phần hàng thiếu và phạm vi xuất giao, xử lý lệch tiền lẻ, chốt thông tin thiết bị/phụ kiện, khôi phục kết nối để xác nhận hoặc có quyết định dự phòng hợp lệ. Máy MQ-25 đã thử đạt không thay thế xác nhận nhận hàng/tiền. Giữ nhật ký quét kể cả bản trùng, kết quả kiểm đếm, lý do giữ nhóm hàng, tình trạng thiết bị, phiên bản bảng kê và danh tính người quyết định. Không cho xuất phát chỉ vì đã thao tác xong trên màn hình cục bộ.

</details>

## Câu hỏi tự kiểm tra

1. Tại sao đổi tuyến hoặc gán tên người giao trên ứng dụng chưa chứng minh người đó đã nhận kiện?
2. Một vận đơn có nhiều kiện và chỉ có một khoản COD tổng: vì sao không được tự chia đều COD cho từng kiện khi giao một phần?
3. Khi nào hai lần đọc cùng mã kiện là trùng nghiệp vụ, khi nào có thể là hai lần bàn giao hợp lệ?
4. Có bằng chứng giao hàng cho khách thì có thể tự bổ sung ngược xác nhận nhận kiện đầu ca còn thiếu không? Vì sao?
5. Người duyệt đã cho xuất phát dự phòng lúc mất mạng: trạng thái “đã đồng bộ” có được tự bật theo quyết định đó không?
6. Vì sao ảnh người nhận báo chuyển khoản và xác nhận quỹ đã nhận tiền mặt không phải hai bằng chứng thay thế được cho nhau?

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Phân công chỉ nói ai dự kiến thực hiện; quyền giữ kiện cần đối chiếu và xác nhận chuyển giao đúng kiện, đúng bên, đúng phiên bản. Nếu chỉ đổi tuyến, kiện có thể vẫn ở kho hoặc do người cũ giữ.
2. COD thuộc điều kiện thu của vận đơn, không mặc nhiên tỷ lệ theo số kiện. Phải có quy tắc đủ bộ hoặc phân bổ được duyệt cho phần giao; tự chia đều có thể thu sai và làm mất căn cứ đối soát với người gửi.
3. Gửi lại cùng sự kiện hoặc quét lặp trong cùng phiên và thao tác không tạo lần chuyển mới. Cùng kiện trong phiên kho → A rồi phiên A → B có đủ đối chiếu/xác nhận là hai bàn giao khác nhau; chỉ khóa theo mã kiện sẽ loại nhầm lịch sử hợp lệ.
4. Không. Bằng chứng giao hàng xác nhận kết quả của lần giao cho khách, không tự chứng minh ai đã nhận từ kho trước đó. Phải mở đối soát phần thiếu và ghi điều chỉnh có thẩm quyền; không làm giả lịch sử cho đủ chuỗi.
5. Không. Duyệt dự phòng tạo căn cứ vận hành trong giới hạn đã duyệt, còn đồng bộ là kết quả trung tâm thực nhận và xử lý bản tin. Giữ trạng thái chờ, liên kết biên bản dự phòng rồi kiểm tra xung đột khi mạng phục hồi.
6. Ảnh báo chuyển khoản chỉ là bằng chứng do khách cung cấp và còn phải kiểm tra theo quy trình xác nhận thu. Chứng từ quỹ nói quỹ đã thực nhận tiền từ nhân viên. Chúng khác đối tượng, thời điểm và phương thức, nên không lấy một cái để xác nhận cả thu COD lẫn nộp quỹ.

</details>

## Checklist nghiệm thu

- [ ] Bảng kê có mã phiên, phiên bản, điểm xuất phát, bên giao và bên nhận; mọi xác nhận tham chiếu cùng nội dung đã chốt.
- [ ] Từng mã kiện có kết quả riêng, không suy ra đủ kiện từ một lần quét vận đơn; tổng dự kiến bằng đã nhận cộng chưa nhận, không trùng nhóm.
- [ ] Quy tắc đủ bộ/giao một phần và căn cứ thu COD của phần xuất giao đã xác định; nhóm không được tách bị chặn đúng phạm vi.
- [ ] Mỗi dòng chưa nhận có người giữ theo sổ, tình trạng vị trí thực tế và đầu mối xử lý ngoại lệ; không tự gán kiện mất là đang có mặt.
- [ ] Mỗi tài sản/phụ kiện thực cấp có nhận diện, tình trạng và kết quả kiểm tra; thiết bị lỗi trước cấp không bị ghi đang do nhân viên sử dụng.
- [ ] Tiền lẻ, ứng chi, tiền chuyển tiếp và COD phải thu được tách nhóm; số thực giao khớp kiểm đếm hoặc có xử lý chênh lệch được duyệt trước xác nhận.
- [ ] Ca thử gửi lại cùng mã sự kiện và ca quét trùng nghiệp vụ không làm tăng kiện, tiền hoặc chuyển trách nhiệm hai lần; vẫn tra được nhật ký.
- [ ] Ca xác nhận đến trước lượt đối chiếu không chuyển trách nhiệm khi thiếu tiền điều kiện; bản tin cũ đến sau không làm lùi kết quả hợp lệ.
- [ ] Ca mất mạng hiển thị chờ đồng bộ, chặn xuất phát nếu không có dự phòng được duyệt; phục hồi mạng có kiểm tra xung đột người giữ/phiên bản.
- [ ] Đổi người sau nhận tạo bàn giao mới theo phần thực chuyển; hàng, tài sản, tiền mặt và nghĩa vụ chưa thu không tự đi theo một lần đổi phân công.
- [ ] Lần giao và bằng chứng giao hàng nối được tới kiện/vận đơn; bảng kê COD tách thu tiền mặt, chuyển khoản xác nhận, chưa thu và đã nộp quỹ để tính đúng tiền phải giữ.
- [ ] Quyền xem/sửa/xác nhận theo vai trò; biên bản không chứa mật khẩu, PIN hoặc thông tin người nhận không cần thiết; sửa sai có lịch sử và người duyệt.

## Kết luận

Bàn giao đầu ca đáng tin cậy cần ba sổ trách nhiệm nối được với nhau nhưng không bị nhập làm một: **kiện thực nhận, tài sản thực nhận và tiền thực nhận cùng nghĩa vụ phải thu**. Mã kiện và phiên bản bảng kê xác định phạm vi; xác nhận đúng thẩm quyền xác định điểm chuyển trách nhiệm; nhật ký và chứng từ giải thích được các ngoại lệ. Giữ đúng ba lớp đó giúp điều phối xử lý một phần công việc an toàn mà không phải che thiếu hàng, thiếu thiết bị hoặc lệch tiền bằng trạng thái “đã nhận đủ”.

## Tài liệu tham khảo

1. [GS1 — Serial Shipping Container Code (SSCC)](https://www.gs1.org/standards/id-keys/sscc)
   Tra cứu nguyên tắc nhận diện duy nhất đơn vị logistics; dùng khi xác định mã của đối tượng vật lý trên bảng kê, không mặc định mã đơn hàng chính là mã kiện.
2. [GS1 — EPCIS và Core Business Vocabulary](https://www.gs1.org/standards/epcis)
   Tra cứu mô hình sự kiện truy vết và từ vựng nghiệp vụ để đối chiếu ai, đối tượng nào, ở đâu và trong bước vận hành nào; không coi một sự kiện quét tự đủ thay xác nhận trách nhiệm.
3. [GS1 — Global Individual Asset Identifier (GIAI)](https://www.gs1.org/standards/id-keys/giai)
   Tra cứu định danh tài sản riêng lẻ, hỗ trợ thiết kế sổ cấp/thu hồi thiết bị theo đúng tài sản thay vì một dòng “bộ máy” không nhận diện.

Các chuẩn trên hỗ trợ nhận diện và truy vết, không tự quyết định hạn mức tiền, chính sách COD, quyền phê duyệt hay giá trị của hình thức xác nhận tại doanh nghiệp. Khi áp dụng bài học, phải đối chiếu thêm quy trình bàn giao, quy chế quỹ và điều kiện dịch vụ đã được đơn vị vận hành phê duyệt; không suy những quy tắc minh họa thành quy định của GS1.
