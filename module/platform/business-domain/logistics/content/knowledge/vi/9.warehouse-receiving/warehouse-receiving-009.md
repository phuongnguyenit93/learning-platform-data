# Chốt số lượng nhập và xử lý phần còn chờ xác minh

> Chốt số lượng nhập là xác nhận một kết quả có phạm vi và có căn cứ tại một mốc dữ liệu, không phải làm cho số thực nhận bằng số dự kiến. Phần chưa rõ phải còn được nhìn thấy bằng đúng đơn vị, vị trí hoặc bên giữ đã xác nhận, người xử lý và điều kiện được phép chốt tiếp; một lần quét hoặc chữ ký tổng không thay thế được những thông tin đó.

## Mục tiêu học tập

- Phân biệt lượng nhận giữ, lượng kiểm đạt, lượng được cấp dùng và lượng đã hoàn thành nghĩa vụ nguồn tại cùng mốc chốt.
- Lập bảng đối chiếu nhận vào, bàn giao ra và phần còn giữ theo đúng dòng hàng, lô, đơn vị hoặc tập mã kiện.
- Thiết kế hồ sơ phần còn chờ có câu hỏi xác minh, phạm vi bị chặn, chủ xử lý, hạn phản hồi và điều kiện kết thúc.
- Xử lý nhận bổ sung, kết luận kiểm và chứng cứ đến muộn mà không tạo thêm hàng hoặc xóa báo cáo đã phát hành.
- Kiểm chứng tiêu chí nghiệm thu khi nhận từng phần, trả/thay hàng, quét trùng và đối soát COD chưa khớp.

## Bối cảnh và phạm vi

Một chuyến xe có thể đã dỡ xong nhưng kho chưa xác định được danh tính của một kiện. Một phiếu nhập có thể đã xác nhận nhận giữ 96 cuốn vở, trong đó tám cuốn còn chờ kiểm, trong khi bên mua vẫn cần được cung cấp đủ 100 cuốn đạt yêu cầu. Nếu chỉ có một cột “số lượng nhập”, các nhóm vận hành, mua hàng, tồn kho và chăm sóc khách hàng có thể cùng dùng con số đó cho bốn kết luận khác nhau.

Bài học tập trung vào nghiệp vụ chốt lượng tại kho: xác định phần nào đã đủ căn cứ, ghi nhận phần còn mở, tiếp nhận bổ sung và hiệu chỉnh có lịch sử. Tất cả mã, số tiền, mốc giờ, ngưỡng và quyền phê duyệt trong các tình huống là giả định phục vụ học tập, không phải cấu hình bắt buộc của mọi hệ thống hoặc kết luận về trách nhiệm pháp lý, kế toán hay bồi thường.

## 1. Phải nói rõ đang chốt con số nào

Câu “đã nhập 96” chỉ có giá trị khi trả lời đủ: **96 đơn vị gì, của ai, thuộc dòng hoặc kiện nào, trong lần nhận nào, được kiểm đến mức nào và có hiệu lực vào thời điểm nào?** Trước khi thiết kế nút chốt hoặc báo cáo, cần thống nhất tên gọi nghiệp vụ.

| Lớp kết quả | Câu hỏi được trả lời | Căn cứ điển hình | Không được tự suy ra |
|---|---|---|---|
| Dự kiến đến | Theo yêu cầu và phiên bản thông báo, kho đang đợi bao nhiêu? | Dòng yêu cầu, ASN, danh sách kiện có hiệu lực | Hàng đã rời bên gửi hoặc đã ở kho |
| Quan sát tại cửa nhận | Nhân viên đã nhìn thấy/đếm được gì trong phạm vi kiểm? | Danh sách mã riêng biệt, phiếu đếm, ảnh theo kiện | Mọi vật thể đã được chấp thuận nhận giữ |
| Nhận giữ thực tế | Kho đã chấp nhận giữ phần hàng nào từ bên giao? | Kết quả hai bên xác nhận, phạm vi, bảo lưu, mốc bàn giao | Đủ số lượng thương mại, đạt chất lượng, sẵn sàng cấp dùng |
| Kết quả chất lượng | Phần nào đạt, không đạt hoặc còn phải kiểm? | Quyết định kiểm của người có quyền, lượng và lô liên quan | Đã có vị trí hợp lệ hoặc đã được giải phóng mọi chặn khác |
| Được phép cấp dùng/chuyển tiếp | Phần nào có thể được giao cho công đoạn sau? | Danh tính, quyền, chất lượng, vị trí và điều kiện đều đạt | Đã xuất thực tế hoặc đã giao người nhận cuối |
| Hoàn thành nghĩa vụ nguồn | Nhà cung cấp/bên gửi còn phải bổ sung hay giải quyết phần nào? | Chính sách chấp nhận, lượng đạt, quyết định thay thế/hủy đã duyệt | Mọi hàng nhận giữ đều làm giảm phần còn phải cung cấp |

Trong bài, “nhận giữ” là một kết luận vận hành về hàng do kho đang quản lý; “chấp nhận chất lượng” là một kết luận riêng. Tên trạng thái thực tế trong WMS/ERP có thể khác. Không lấy tên một nút của phần mềm làm định nghĩa nghiệp vụ chung cho cả mạng logistics.

Kho tiếp nhận kiện để chuyển tiếp còn cần phân biệt **nhận kiện** với **nhập sản phẩm vào tồn phục vụ đơn hàng**. Một kiện chứa năm món được nhận nguyên niêm phong có thể tạo một kết quả nhận giữ ở cấp kiện; nó không tự tạo năm món tồn có thể bán. Kết quả nào cần xác minh đến dòng hàng, lô hoặc số sê ri phải có bằng chứng đúng cấp đó.

## 2. Khóa phạm vi, đơn vị và phiên bản trước khi chốt

### 2.1. Một tập chốt cần có khóa nghiệp vụ

Tập chốt không nên được định nghĩa bằng câu “mọi thứ vừa quét trên máy”. Nó phải gắn với một lần tiếp nhận đã xác định, ví dụ:

- Chủ hàng hoặc bên được ghi nhận quyền đối với hàng.
- Kho và khu vực nhận, thời điểm hoặc ca tiếp nhận.
- Chứng từ nguồn, dòng nguồn và phiên bản phạm vi đã được chấp thuận.
- Mã lần bàn giao và bên giao/bên nhận có quyền xác nhận.
- Loại đối tượng: lượng sản phẩm theo đơn vị, tập cá thể theo sê ri, hay tập mã kiện.
- Lô, quy cách, đơn vị tính và mức kiểm bắt buộc nếu có.
- Mốc chốt dữ liệu: báo cáo chỉ sử dụng những căn cứ đã được hệ thống chấp nhận đến khi nào.

Chốt theo từng phần được cho phép chỉ khi chính sách đã xác định rõ phần nào có thể độc lập. Với hàng đếm theo cá thể, danh sách sê ri là phần quan trọng của kết quả, không chỉ là một con số. Với hàng theo lượng, phải giữ đủ chiều phân biệt để không bù thừa lô này cho thiếu lô khác.

### 2.2. Đơn hàng, kiện, vận đơn và lần giao không cùng mẫu số

**Đơn hàng** biểu diễn nhu cầu hoặc nghĩa vụ thương mại. **Kiện** là đơn vị hàng vật lý đang được theo dõi. **Vận đơn** tập hợp phạm vi dịch vụ vận chuyển. **Lần giao** là một lượt thực hiện đưa phần hàng đến người nhận theo chỉ dẫn.

Các mối quan hệ đó giúp tổng hợp nhưng không cho phép thay bằng chứng của nhau:

- Đã nhận hai kiện trên vận đơn ba kiện thì không được chốt cả vận đơn nhận đủ.
- Một đơn có hàng từ hai kho không hoàn tất chỉ vì một kho đã đóng phiếu nhập.
- Một kiện đã được chấp nhận tại kho không có nghĩa một lần giao người nhận cuối đã thành công.
- POD của một phần kiện không tự đóng phần thiếu tại một lần nhận kho trước đó.
- Hủy một lần giao không làm hàng đã nhận ở kho biến mất khỏi sổ nhận giữ.

Nếu một kiện có quan hệ với nhiều dòng nguồn, hồ sơ chốt cần chỉ ra lượng của từng dòng đã được kiểm. Không chia đều lượng theo số kiện chỉ vì thiếu bảng kê chi tiết.

### 2.3. Phiên bản thông báo và phiên bản kết quả phải tách nhau

Thông báo hàng đến có thể được sửa từ 100 xuống 96 trước khi hàng xuất, hoặc một tệp sửa có thể đến sau khi kho đã nhận thực tế. Hai trường hợp không giống nhau. Kho phải biết bản sửa có quyền thay phạm vi nào, hiệu lực từ lúc nào và đã được bên nào chấp thuận.

Một nguyên tắc dùng được là: **giữ bản dự kiến tại thời điểm quyết định và nối rõ mọi bản sửa về sau**, thay vì sửa cột dự kiến cho bằng thực tế. Bản thông báo mới không được sửa một phép đếm cũ, chứng minh hàng chưa nhìn thấy hoặc xóa hồ sơ thiếu chưa được giải quyết.

## 3. Tách ba phép đối chiếu thay vì tìm một số tổng khớp

### 3.1. Đối chiếu nghĩa vụ dự kiến với kết quả được chấp nhận

Với một dòng nhu cầu đã khóa phiên bản và dùng cùng đơn vị, có thể biểu diễn:

```text
Nghĩa vụ còn hiệu lực = lượng đã được chấp nhận thực hiện + lượng còn phải xử lý
```

“Được chấp nhận thực hiện” ở đây phải theo đúng điều kiện nguồn. Nếu bên mua chỉ chấp nhận hàng đạt, một lượng đã nhận giữ nhưng đang chờ kiểm hoặc bị loại chưa đủ để hoàn thành nghĩa vụ đó. Bên có quyền có thể quyết định nhận giảm, chấp nhận khác biệt hoặc hủy phần còn lại, nhưng phải có quyết định riêng; nhân viên nhập không được tự chốt giảm cho sạch hàng chờ.

Mỗi phần còn phải xử lý cần thuộc một lý do rõ, như chưa được giao, có mặt nhưng chưa xác định danh tính, chờ kiểm, không đạt chờ trả/thay, hoặc đang tranh chấp phạm vi. Đây là các **lý do công việc** có thể chồng nhau; không tự cộng các lượng có hai lý do chặn thành hai lần thiếu.

### 3.2. Đối chiếu nhận giữ vật lý

Đối với một phạm vi không có biến đổi vật lý và dùng cùng đơn vị:

```text
Lượng đang nhận giữ = lượng đã nhận vào được xác nhận
                   - lượng đã bàn giao ra được xác nhận
```

Phải tính cả các lần nhận bổ sung, trả ra, xuất phục vụ đơn và chuyển kho hợp lệ trong đúng phạm vi thời gian. Không trừ một lệnh xuất mới lập hoặc đề nghị trả hàng chưa có bàn giao thực tế. Không cộng một bản gửi lại cùng kết quả nhận.

Việc đổi trạng thái “chờ kiểm” sang “đạt” không tạo thêm một lượt nhận vào. Hàng vẫn là phần lượng đang giữ đó. Ngược lại, nhà cung cấp giao hàng thay thế thực tế là một lần nhận mới cần bằng chứng riêng, dù dùng cùng dòng nhu cầu ban đầu.

### 3.3. Đối chiếu thành phần hàng đang giữ

Có thể chia lượng đang giữ thành các nhóm không đếm kép theo **kết luận vận hành được chọn cho báo cáo**:

```text
Đang giữ = phần đủ điều kiện công đoạn sau
         + phần đang giữ nhưng chưa đủ điều kiện công đoạn sau
```

Nhóm chưa đủ điều kiện phải tra xuống được từng lý do chặn. Một lượng vừa chờ kiểm vừa chờ xác nhận chủ hàng vẫn chỉ nằm một lần trong tổng đang giữ. Báo cáo có thể đếm số hồ sơ theo lý do để quản lý công việc, nhưng phải gắn nhãn đó là số hồ sơ hoặc lượng bị ảnh hưởng có giao nhau, không gọi là tổng tồn chờ độc lập.

Tồn đủ điều kiện cũng không luôn bằng tồn có thể hứa cho đơn mới: có thể còn lượng đã dành cho công việc khác hoặc công việc di chuyển đang mở. Chính sách kho cần nêu thời điểm được phép sử dụng, không mặc định kết quả kiểm đạt đã giải phóng mọi ràng buộc.

## 4. Quy trình chốt một phần và mở đúng phần chưa xác minh

```mermaid
flowchart TD
    A["Khóa lần nhận và phiên bản nguồn"] --> B["Đối chiếu đơn vị, danh tính và phạm vi kiểm"]
    B --> C["Tách quan sát, nhận giữ và kết quả kiểm"]
    C --> D{"Phần nào đủ căn cứ chốt?"}
    D --> E["Chốt phần đạt với người và bằng chứng"]
    D --> F["Giữ phần chưa rõ trong hồ sơ riêng"]
    F --> G["Giao chủ hồ sơ, thời hạn và bước xác minh"]
    G --> H["Thu nhận chứng cứ hoặc phần hàng bổ sung"]
    H --> I{"Đủ căn cứ và đúng thẩm quyền?"}
    I -->|Chưa| G
    I -->|Đủ| J["Chốt bổ sung hoặc quyết định trả, thay, hủy"]
    E --> K["Đối chiếu lượng và công việc công đoạn sau"]
    J --> K
    K --> L["Phát hành kết quả theo mốc chốt, giữ lịch sử"]
```

**Bước 1 — Chốt phạm vi nguồn.** Dùng dòng nguồn và tập mã đã được xác minh, không dựa vào bộ lọc màn hình tình cờ. Những vật thể ngoài danh sách hoặc chưa biết danh tính có hồ sơ nhận diện riêng trước khi nối với nhu cầu.

**Bước 2 — Đối chiếu mức kiểm.** Người quét bao đã niêm phong chỉ được xác nhận điều đã quan sát ở cấp bao theo chính sách. Nếu hợp đồng cho phép nhận bao theo niêm phong, cần giữ mức bảo lưu và công việc kiểm nội dung sau đó; không đánh dấu tất cả sản phẩm bên trong đã kiểm đủ.

**Bước 3 — Xác nhận phần đủ căn cứ.** Chốt theo từng dòng/lô/kiện được phép tách, có lượng và đơn vị rõ ràng. Nếu quy trình yêu cầu hai bên xác nhận, chữ ký phải gắn với đúng bản kết quả, không chỉ với tên một phiếu có thể sửa tiếp.

**Bước 4 — Tạo phần còn mở có thể xử lý.** Mỗi phần phải có mã hồ sơ, câu hỏi cần làm rõ, lượng hoặc tập mã bị ảnh hưởng, căn cứ đang có, vị trí/bên giữ đã xác nhận gần nhất, người chịu trách nhiệm tiếp theo và thời hạn kiểm tra. “Chờ” mà không có người nhận việc không phải một trạng thái vận hành hoàn chỉnh.

**Bước 5 — Quyết định công đoạn sau.** Phần đã đủ căn cứ chỉ được đi tiếp nếu những ràng buộc khác cũng đạt. Phần chờ phải có kiểm soát ngăn cấp dùng hoặc chuyển nhầm trong phạm vi có rủi ro. Không phải mọi chênh lệch đều đòi giữ toàn bộ chuyến; ngược lại, không tự tách đi nếu chính sách đòi kiểm toàn bộ quan hệ gom trước.

**Bước 6 — Phát hành kết quả theo mốc chốt.** Kết quả phải cho biết bản báo cáo được lập khi nào, sử dụng dữ liệu được chấp nhận đến khi nào và phản ánh mốc nghiệp vụ nào. Đây là cơ sở để giải thích vì sao hai báo cáo cùng ngày có số khác nhau.

## 5. Hồ sơ phần chờ phải trả lời được ai làm gì tiếp theo

Một hàng chờ tốt không chỉ ghi “thiếu hai”. Nó phải hướng được hành động xác minh mà không kết luận vượt bằng chứng.

| Trường hồ sơ | Ví dụ nội dung có thể thực hiện | Điều cần tránh |
|---|---|---|
| Câu hỏi | Hai cuốn L1 chưa được người giao xuất trình hay đã thất lạc sau bàn giao? | “Lỗi hàng” không chỉ ra điều phải chứng minh |
| Phạm vi | Dòng PO-N9/L1, hai cuốn; không phải cả lô 60 | Khóa cả chủ hàng khi chỉ một dòng bị ảnh hưởng |
| Căn cứ đã chấp nhận | Phiếu đếm R1: 58 cuốn L1 nhận giữ; nguồn đợi 60 | Sửa thực nhận thành 60 vì bên giao nói đủ |
| Bên giữ/vị trí | 58 cuốn đã nhận ở khu A; hai cuốn thiếu chưa xác định | Gán hai cuốn chưa thấy vào vị trí A để cân số |
| Chủ hồ sơ | Điều phối nhập N, phối hợp người giao, hạn phản hồi 11:00 | Chuyển việc qua lại không ai xác nhận nhận |
| Điều kiện chốt | Phiếu nhận bổ sung hoặc quyết định giảm nhu cầu hợp lệ | Hết thời hạn thì tự coi nhận đủ |
| Ảnh hưởng | Giữ mở phần thiếu nguồn; phần đạt khác được xử lý theo quyền | Tự khóa hoặc mở tất cả dòng liên quan |
| Cách chuyển cấp | Quá hạn chưa có bằng chứng thì quản lý ca nhận hồ sơ | Đổi nhãn “chờ” sang “đóng” chỉ để giảm tồn việc |

Một người có thể chủ trì hồ sơ, nhưng không mặc nhiên có mọi quyền phê duyệt. Người kiểm hàng, người chấp nhận khác biệt thương mại, người cho cấp dùng và người chốt tiền có thể khác nhau. Báo cáo phải ghi đúng ai đã kết luận phần nào.

Phần chờ cũng cần được bảo toàn khi đổi ca. Biên bản đổi ca nêu tập hồ sơ còn mở, lượng bị ảnh hưởng, vị trí đã kiểm và nhiệm vụ tiếp theo. Không coi nhân viên nghỉ ca là lý do chuyển toàn bộ hàng chờ sang đạt hoặc đổi người chịu trách nhiệm giữ hàng hồi tố.

## 6. Nhận bổ sung, hiệu chỉnh và dữ liệu đến muộn

### 6.1. Nhận bổ sung không phải kiểm lại chính hàng đã nhận

Hai nghiệp vụ này cùng có thể làm con số trên một báo cáo tăng nhưng bản chất khác nhau:

- **Nhận bổ sung thực tế:** thêm hàng được bàn giao vào kho, có mã lần nhận và căn cứ riêng; tăng lượng nhận giữ nếu được chấp nhận.
- **Kết luận kiểm cho hàng đang giữ:** chuyển lượng từ chờ sang đạt hoặc không đạt; không tăng lượng nhận vào.
- **Sửa phép đếm sai:** điều chỉnh kết luận cũ bằng hồ sơ có thẩm quyền; không bịa một chuyến nhận mới.
- **Nối được danh tính:** vật thể đang được giữ tạm được xác định thuộc dòng nào; phải giải quyết việc chuyển phân loại, không cộng lại vật thể vào tổng kho lần thứ hai.

Nếu người dùng bấm “bổ sung hai cuốn” cho hàng đã nằm trong 96 cuốn nhận ban đầu, hệ thống sẽ tạo tồn giả. Giao diện cần yêu cầu chọn loại nghiệp vụ và chỉ ra hồ sơ gốc bị ảnh hưởng, thay vì cho một ô nhập số tự do dùng cho mọi trường hợp.

### 6.2. Ba loại thời điểm phục vụ ba câu hỏi

1. **Thời điểm sự việc được nguồn khẳng định đã xảy ra:** ví dụ bàn giao bốn cuốn lúc 14:00.
2. **Thời điểm hệ thống tiếp nhận bản tin:** ví dụ thiết bị tải lên lúc 14:25 sau mất mạng.
3. **Thời điểm căn cứ được chấp nhận để có hiệu lực:** ví dụ đối chiếu và duyệt lúc 14:30.

Các tên trường trong hệ thống có thể khác; không đồng nhất thời điểm được kho dữ liệu ghi nhận với một vòng phê duyệt nội bộ chưa được định nghĩa. GS1 EPCIS là một nguồn để đối chiếu cách diễn đạt sự kiện và thời gian ghi nhận; chính sách chấp nhận chứng cứ của ví dụ là quy tắc riêng của doanh nghiệp giả định.

Báo cáo “những gì đã được biết tại 14:10” không được tự thêm bản tin chưa đến. Khi chứng cứ muộn được xác minh, có thể lập bản hồi cứu phản ánh bàn giao đã xảy ra lúc 14:00, nhưng phải lưu bản báo cáo đã phát hành trước và lý do điều chỉnh. Không âm thầm thay số cũ để làm như hệ thống đã biết từ đầu.

### 6.3. Gửi lại và sai thứ tự không được đổi lượng vô căn cứ

Dữ liệu gửi lại cùng mã sự kiện, cùng phạm vi và cùng kết quả đã được chấp nhận chỉ liên kết thêm dấu vết tiếp nhận; không tạo thêm lần nhập. Nếu cùng mã nhưng khác lượng hoặc khác kiện, phải mở xung đột thay vì chọn bản đến sau.

Một bản “chờ kiểm” cũ đến sau quyết định kiểm đạt không tự đưa hàng về chờ, cũng không được xóa lịch sử bản tin. Cần kiểm quan hệ với hồ sơ kiểm, hiệu lực và bằng chứng. Nếu đó là phát hiện mới hợp lệ hoặc quyết định rút kết quả trước, phải có một hồ sơ mới có thẩm quyền và phạm vi rõ; không chặn nó chỉ vì trạng thái hiện tại đã là đạt.

Mất kết nối không cho phép cả hai nhân viên cùng chốt một phần lượng. Khi một nhiệm vụ đang ngoại tuyến và chưa rõ đã thực nhận hay chưa, phải giữ phạm vi chưa được giải phóng, xác minh kết quả trước khi tạo nhiệm vụ nhận trùng. Phần thiếu còn lại được giao tiếp phải trừ đúng các kiện hoặc lượng đã được nhận có căn cứ.

## 7. Ví dụ hoàn chỉnh: chốt từng phần nhưng không mất phần còn mở

### 7.1. Đầu vào và chính sách đã chốt

Kho W9 trong ngày D có hai luồng **độc lập**, không cộng cuốn vở vào số kiện chuyển tiếp:

**Luồng lưu kho cho chủ hàng S:** đơn nguồn `PO-N9` cần 100 cuốn vở, gồm lô L1 60 cuốn và lô L2 40 cuốn. Đơn vị chốt là cuốn, không dùng thùng làm lượng hoàn thành. Chính sách cho phép nhận giữ có bảo lưu; chỉ hàng đạt mới được tính hoàn thành nhu cầu và cấp dùng sau khi vị trí/những điều kiện khác đạt. Hàng không đạt phải được chủ hàng quyết định trả và nhà cung cấp thay thế; không tự giảm nghĩa vụ nguồn.

**Luồng chuyển tiếp:** vận đơn `VD-T9` có ba kiện nguyên niêm phong T1, T2, T3. Kho chỉ xác nhận tập kiện nhận giữ, không mở nội dung để nhập tồn bán. T1 có COD 300.000 đồng, T2 200.000 đồng, T3 không COD. Phí dịch vụ được thanh toán riêng. Mỗi kiện có lần giao và POD đúng phạm vi; bảng kê nộp COD không được dùng làm chứng từ nhận kho.

Các quyết định chất lượng, chấp thuận nhận, trả và điều chỉnh đều do đúng vai trò được giao trong ví dụ. Mọi con số được chốt ở cùng đơn vị trong từng luồng.

### 7.2. Nhật ký lưu kho và phép đối chiếu

| Mốc nghiệp vụ và căn cứ | Nhận giữ vào/ra | Kết luận được chấp nhận | Phần còn mở |
|---|---:|---|---|
| 09:00, R1 hai bên xác nhận | Vào L1 58, L2 38; tổng 96 cuốn | Kho nhận giữ đúng 96; chưa chốt đủ nhu cầu 100 | Thiếu nhận L1 2, L2 2; tám cuốn trong 96 còn chờ kiểm |
| 10:00, kiểm Q1 | Không thêm hàng | L1 đạt 56/chờ 2; L2 đạt 32/chờ 6 | Nhu cầu 100 = 88 đạt + 8 chờ + 4 chưa nhận |
| 12:00, kiểm tiếp Q2 | Không thêm hàng | Hai L1 đạt; bốn trong sáu L2 đạt; hai L2 không đạt | 100 = 94 đạt + 2 không đạt chờ thay + 4 chưa nhận |
| 14:00, R2 ngoại tuyến, đến 14:25, được duyệt 14:30 | Vào L1 2, L2 2; bốn cuốn kiểm đạt | Tổng nhận giữ lũy kế 100; đạt 98, không đạt 2 | Nghĩa vụ còn hiệu lực: 100 = 98 được chấp nhận + 2 còn phải thay |
| 14:35 gửi lại cùng EV-R2 | Không thêm hàng | Liên kết bản gửi lại với R2, tổng vẫn 100 nhận vào | Không tạo bốn cuốn mới hoặc một phiếu nguồn mới |
| 15:00, TR1 bên giao nhận trả xác nhận | Ra hai L2 không đạt | Đang giữ 98; hai cuốn không đạt đã trả thực tế | Nhà cung cấp vẫn phải thay hai; đề nghị thay chưa phải hàng đã nhận |
| 16:00, R3 nhận hàng thay; kiểm và vị trí đạt | Vào hai L2 | Lũy kế nhận vào 102, trả ra 2, đang giữ 100 đạt | Nhu cầu 100 = 100 được chấp nhận + 0 còn phải xử lý |
| 17:00, X1 bàn giao ra 10 L1 cho đơn thực hiện khác | Ra 10 cuốn | Đang giữ 90 cuốn đạt; nghĩa vụ PO-N9 đã được thực hiện đủ | Không mở lại thiếu 10 cho PO-N9 vì đó là xuất sau nhận hợp lệ |

Tại 12:00, kho không được sửa dòng dự kiến từ 100 xuống 96 rồi chốt “khớp”. Tại 14:30, có đủ 100 cuốn đang giữ nhưng vẫn không được chốt nguồn đủ hàng đạt: hai cuốn không đạt chưa được thay. Tại 17:00, kho chỉ còn 90 cuốn không có nghĩa bên cung cấp đang thiếu 10; chúng đã được chấp nhận trước khi có một lần xuất riêng.

Các phép đối chiếu cuối luồng lưu kho:

```text
Lũy kế nhận vào: R1 96 + R2 4 + R3 2 = 102 cuốn.
Lũy kế bàn giao ra: TR1 2 + X1 10 = 12 cuốn.
Đang nhận giữ cuối: 102 - 12 = 90 cuốn.
Lượng chấp nhận thực hiện nguồn: 94 + 4 + 2 = 100 cuốn.
Nghĩa vụ nguồn: 100 = 100 đã chấp nhận + 0 còn mở.
```

Hai cuốn không đạt trong R1 không nằm trong 100 cuốn chấp nhận nguồn. Không vừa tính chúng là phần nguồn đã hoàn thành, vừa cộng hai cuốn hàng thay thành lượng được chấp nhận vượt 100. Bảng nhận vào vẫn giữ đầy đủ 102 vì đó là lịch sử vật lý có thật.

### 7.3. Nhật ký chuyển tiếp và tiền thu hộ

| Mốc | Bằng chứng | Kết quả đúng phạm vi |
|---|---|---|
| D 09:10 | Kho xác nhận T1, T2; T3 chưa được bên gửi bàn giao vào mạng | VD-T9 nhận giữ 2/3, T3 còn mở; chưa có kiện nào giao người nhận cuối |
| D 15:00 | Bên có quyền xác nhận T3 chưa xuất và duyệt hủy phần dịch vụ T3 | Lịch sử vẫn 3 dự kiến = 2 đã nhận + 1 hủy trước nhận; không tạo nhận/hoàn giả cho T3 |
| D 16:30 | Điểm tiếp theo chấp nhận T1, T2 theo BG-T9 | Kho W9 không còn giữ hai kiện; chưa suy ra khách đã nhận |
| D+1 | T1 có LG-T1/POD-T1, thu PT1 300.000; T2 có LG-T2/POD-T2, thu PT2 200.000 | Hai kết quả giao và hai khoản thu, tổng thực thu 500.000 |
| D+1, sau đồng bộ | Bảng thô có PT1 300.000, PT2 200.000, bản gửi lại PT1 300.000 | Tổng dòng thô 800.000 nhưng tổng khoản thu hợp lệ chỉ 500.000 |
| D+1, nộp tiền | Quỹ xác nhận nhận 490.000 | Chênh thiếu nộp 10.000 còn mở; không sửa POD hoặc lượng nhận kho để cân tiền |

T3 bị hủy không có nghĩa W9 trả một kiện từng giữ. T1/T2 đã rời W9 không có nghĩa COD đã nộp đủ. Tài liệu kết quả phải giữ riêng hồ sơ nhận kho, bàn giao tiếp, lần giao người nhận và bảng kê tiền.

### 7.4. Sản phẩm đầu ra cần phát hành

**Phiếu chốt lưu kho V1 tại 10:05:** nhận giữ 96, kiểm đạt 88, chờ kiểm 8, nguồn chưa nhận 4. Tập chờ kiểm và tập chưa nhận không được trộn thành “12 đang có ở khu chờ”.

**Phiếu nguồn V2 tại 14:35, dùng căn cứ được chấp nhận đến 14:30:** đang giữ 100, đạt 98, không đạt 2; nguồn còn phải thay 2. Phiếu kèm R2 và quan hệ với R1/Q1/Q2. Báo cáo đã phát hành tại 14:10, khi chưa nhận dữ liệu R2, vẫn được lưu; bản hồi cứu chỉ rõ đã bổ sung chứng cứ bàn giao lúc 14:00.

**Phiếu kết thúc nguồn tại 16:10:** nhu cầu 100 được đáp ứng bằng 100 cuốn đạt; các lần nhận 102 và trả 2 có lịch sử. Hồ sơ thiếu nguồn chỉ đóng khi kiểm đủ bằng chứng thay thế và quyết định chấp nhận, không đóng ngay lúc gửi yêu cầu thay.

**Bảng nhận giữ cuối ngày:** hàng lưu kho còn 90 cuốn; hai kiện chuyển tiếp đã bàn giao ra. Không có phép cộng “90 + 2 = 92 hàng” vì đối tượng và đơn vị không cùng nghĩa.

**Danh sách ngoại lệ tiền ngày D+1:** thiếu nộp 10.000 gắn PT1/PT2, người có nghĩa vụ bàn giao và bảng kê quỹ. Hồ sơ này không làm phiếu chốt nhận kho bị lùi về chưa nhận, cũng không chứng minh người gửi đã nhận được tiền.

### 7.5. Vì sao chọn cách chốt này?

1. **Tách nhận giữ và chấp nhận nguồn** giữ được trách nhiệm đối với 96 cuốn đầu dù kiểm chưa xong, nhưng không làm tám cuốn chờ kiểm tự trở thành hàng đạt.
2. **Theo dõi theo lô và đơn vị** ngăn hai cuốn L1 thừa bù cho hai cuốn L2 thiếu. Mỗi phép nhận bổ sung cần đúng dòng còn mở.
3. **Giữ lịch sử vào/ra** giải thích được vì sao nhận vào lũy kế 102 nhưng nguồn chỉ cần 100 và cuối ngày còn 90.
4. **Mốc chốt dữ liệu và bản hồi cứu riêng** giúp kiểm toán được điều hệ thống biết tại 14:10, thay vì làm báo cáo cũ âm thầm đổi số.
5. **Nhận kho, giao và tiền độc lập** tránh biến khoản thiếu nộp 10.000 thành thiếu hàng hoặc thu lần hai từ người nhận đã trả đủ.

Nhánh biên độc lập: nếu R3 đến với lô L1 thay vì L2 theo yêu cầu thay thế, không được chốt hai cuốn đó cho phần L2 còn mở chỉ vì tổng số cuốn đủ. Có thể nhận giữ tạm theo thỏa thuận nếu được phép, nhưng danh tính, quyền nhận và chấp nhận thay đổi phải có căn cứ riêng. Nhánh này không cộng thêm hàng vào diễn biến chuẩn phía trên.

## 8. Quy tắc nghiệm thu cho màn hình chốt và hàng chờ

| Mã | Điều kiện thử | Kết quả phải quan sát được |
|---|---|---|
| NT-01 | R1 nhận 96/100, trong đó tám cuốn chờ kiểm | Giữ riêng 96 nhận giữ, 88 đạt, tám chờ và bốn chưa nhận; không tạo vị trí cho bốn chưa thấy |
| NT-02 | Kiểm Q2 đổi kết luận của tám cuốn đang giữ | Không tạo thêm một lần nhận vào; tổng nhận giữ vẫn 96 |
| NT-03 | Hai cuốn không đạt chưa có bàn giao trả | Vẫn có trong lượng kho đang giữ, bị chặn đúng phạm vi; đề nghị trả không trừ lượng vật lý |
| NT-04 | R2 cùng mã/kết quả được tải lên hai lần | Chỉ cộng bốn cuốn một lần; bản gửi lại không tạo nhiệm vụ nhận bổ sung mới |
| NT-05 | Cùng mã R2 nhưng bản thứ hai đổi lượng bốn thành năm | Tạo xung đột cần xác minh, không mặc định bản đến cuối là đúng |
| NT-06 | R3 là hàng thay hai cuốn đã trả, đủ lô/đơn vị/căn cứ | Tăng nhận vào thêm hai và giảm phần nguồn còn mở đúng hai; không chấp nhận 102 cho nhu cầu 100 |
| NT-07 | Người chỉ được kiểm đếm cố chốt giảm nghĩa vụ nguồn | Không thực hiện; chuyển người có quyền với phạm vi chênh lệch rõ |
| NT-08 | Một lượng có hai lý do chặn, chỉ một lý do được giải quyết | Không giải phóng lượng đó nếu điều kiện chặn còn lại chưa đạt |
| NT-09 | Bản báo nhận R2 xảy ra 14:00 được duyệt lúc 14:30 | Báo cáo biết-tại-14:10 không bị thay âm thầm; bản hồi cứu có mốc và quan hệ hiệu chỉnh |
| NT-10 | T3 hủy trước khi nhận giữ | Không sinh sự kiện nhận vào hoặc bàn giao trả cho T3; lịch sử tập ba kiện vẫn tra được |
| NT-11 | Xuất X1 sau khi nguồn đã được đáp ứng đủ | Tồn giữ giảm 10, không tự mở lại nghĩa vụ thiếu 10 của PO-N9 |
| NT-12 | Bảng kê COD lặp PT1 và quỹ thiếu 10.000 | Tổng thực thu 500.000, chênh tiền riêng; không đổi số kiện nhận/giao hoặc tạo thu bù ở người nhận |

Người nghiệm thu cần kiểm cả **phần bị chặn** và **phần vẫn được phép xử lý**. Một hệ thống chặn toàn bộ chuyến trong mọi trường hợp có thể làm đình trệ phần hàng đã đủ căn cứ; một hệ thống luôn cho đi tiếp sẽ che khuất trách nhiệm với phần đang tranh chấp. Kết quả mong muốn phải theo chính sách của đúng quan hệ nguồn và đúng cấp đối tượng.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả nghiệp vụ | Cách sửa cụ thể |
|---|---|---|
| Chỉnh số dự kiến bằng thực nhận rồi bấm chốt đủ | Mất dấu phần bên giao còn phải bổ sung; báo cáo nguồn sạch giả | Giữ phiên bản dự kiến, chốt thực nhận và mở phần thiếu hoặc quyết định giảm có thẩm quyền |
| Tính mọi hàng đang giữ là hàng đã đạt và được dùng | Hàng chờ kiểm hoặc sai lô bị cấp cho đơn | Tách nhận giữ, chất lượng và quyền công đoạn sau; chặn theo lượng/kiện đúng phạm vi |
| Chốt cả vận đơn theo một kiện đại diện | Kiện chưa tới bị ghi đã nhận và mất chủ xử lý | Đối chiếu tập kiện, tổng hợp từ kết quả được chấp nhận của từng phần |
| Bổ sung nhận hai cuốn khi chỉ vừa kiểm xong hai cuốn cũ | Tồn tăng giả dù không có hàng mới | Chọn nghiệp vụ kết luận kiểm; liên kết lượng đang giữ, không tạo nhận vào |
| Cộng số lượng của mọi hồ sơ chặn | Một lượng có hai vấn đề bị tính thành hai lần tồn chờ | Báo cáo lượng theo tập không đếm kép; quản lý số hồ sơ theo lý do ở chỉ tiêu riêng |
| Xóa phiếu nhận cũ khi có chứng cứ muộn | Không tái dựng được số đã công bố và trách nhiệm mỗi mốc | Giữ phiên bản, hồ sơ hiệu chỉnh, mốc biết dữ liệu và ảnh hưởng dẫn xuất |
| Trừ hàng ngay khi lập đề nghị trả | Hệ thống nói không còn hàng trong khi kiện vẫn nằm ở kho | Chỉ giảm nhận giữ sau bàn giao ra có căn cứ; phần chờ trả vẫn có vị trí/người giữ |
| Bù thiếu nộp COD bằng giảm số hàng hoặc sửa POD | Che sai lệch tiền, phá lịch sử giao hàng và gây thu trùng | Mở hồ sơ đối soát riêng theo khoản thu/bảng kê; bảo toàn bằng chứng hàng đã giao |

## Bài thực hành

Các bài dưới đây độc lập với ví dụ PO-N9, không cộng số liệu giữa các bài. Người học phải nêu cả kết quả đã được chốt và phần chưa đủ căn cứ.

### Bài 1 — Nhận đủ vật lý nhưng chưa đủ nghĩa vụ

Nguồn `PO-A` yêu cầu 50 hộp cùng loại, đơn vị hộp. Kho nhận giữ đủ 50 lúc 09:00; 44 hộp được kiểm đạt, sáu chờ kiểm. Lúc 11:00, bốn trong sáu đạt, hai không đạt. Nguồn chỉ tính hoàn thành khi hàng đạt; hàng không đạt phải trả và thay. Chưa có bàn giao trả nào.

Yêu cầu: lập bảng tại 09:10 và 11:10 gồm đang giữ, đạt, chờ kiểm, không đạt và nghĩa vụ còn mở. Xác định có được chốt nguồn hoàn thành không; viết hai điều kiện để phần không đạt được kết thúc nhận giữ.


### Bài 2 — Số liệu đến muộn sau khi đã phát hành báo cáo

Nguồn `PO-B` đợi 12 kiện, mỗi kiện có mã riêng. Đến 10:00, kho đã chấp nhận B01–B10. Nhân viên ngoại tuyến nhận B11 lúc 10:05, tải lên 10:40, được duyệt 10:45. Hệ thống phát hành báo cáo lúc 10:15, mốc dữ liệu 10:15. B12 vẫn ở người gửi theo xác nhận đã có. Lúc 10:50 cùng sự kiện B11 được gửi lại; 10:55 có bản tin cùng mã nhưng đổi đối tượng thành B12.

Yêu cầu: lập kết quả báo cáo 10:15 và báo cáo 10:50; giải thích một bản hồi cứu sau 10:45 có thể phản ánh mốc 10:10 ra sao. Nêu cách xử lý bản gửi 10:50 và xung đột 10:55, người nhận hồ sơ và điều bị cấm tự kết luận.


### Bài 3 — Kiểm lại, nhận mới và tiền không cùng một phép cộng

Kho nhận 20 chiếc sản phẩm C, trong đó 18 đạt và hai chờ kiểm. Sau đó hai chiếc chờ được kiểm đạt, không có xe đến và không thêm hàng. Kho xuất thực tế năm chiếc có chứng từ. Một xe mới bàn giao thêm ba chiếc cho nguồn `PO-C2`, mọi điều kiện nhận/cấp dùng của ba chiếc đều đạt. Cuối ngày hai kiện chuyển tiếp D1 và D2 được giao người nhận ở công đoạn khác, COD lần lượt 250.000 và 150.000 đồng; bảng kê có D1 hai lần cùng mã khoản thu, quỹ xác nhận 390.000 đồng. Hai kiện này không phải bao đóng của 23 chiếc sản phẩm C.

Yêu cầu: tính lũy kế nhận sản phẩm C, lượng đang giữ và giải thích vì sao kết luận kiểm không phải nhận thêm. Tính thực thu COD, số dòng thô và chênh nộp; nêu ba hồ sơ không được gộp để chốt sạch cùng lúc.

### Bài 4 — Rút căn cứ chốt khi hàng bổ sung còn ngoại tuyến

Nguồn PO-D cần 40 bình đựng nước thông thường cùng loại và lô, đơn vị chiếc. R-D1 xác nhận kho nhận giữ 36 chiếc lúc 08:00. Đến 09:00, kiểm đạt 30 chiếc; sáu chiếc còn chờ kiểm. Trong 30 chiếc đạt, bốn chiếc bị chặn riêng vì chưa xác minh nhãn lô; chúng không nằm trong sáu chiếc chờ kiểm. Nguồn chỉ tính hoàn thành theo lượng đạt đúng lô. Chỉ lượng không còn chặn mới được cấp dùng; không có lượng dành cho công việc khác trong tình huống.

Lúc 09:20, người có thẩm quyền xác nhận nhãn lô của bốn chiếc; đến 09:30 đủ 30 chiếc được cấp dùng. Lúc 09:35, bằng chứng mới cho thấy quyết định 09:20 dùng nhầm ảnh. Quyết định nhãn bị rút đúng phạm vi lúc 09:40; kết luận chất lượng đạt vẫn giữ, nhưng đúng bốn chiếc đó phải xác minh lô lại. Lúc 09:45 có lệnh xuất tám chiếc thuộc 26 chiếc không bị chặn; chưa có bàn giao ra.

Nhân viên ngoại tuyến nhận bổ sung bốn chiếc đúng lô lúc 10:00 theo R-D2, kiểm và vị trí đều đạt. Bản tin tới 10:25, được chấp nhận 10:30. Báo cáo đã phát hành 10:10 với mốc dữ liệu 10:10. Lúc 10:35, EV-D2 gửi lại cùng phạm vi/kết quả. Đến 11:00, sáu chiếc chờ kiểm ban đầu được kết luận đạt; hồ sơ nhãn của bốn chiếc vẫn mở. Không có bàn giao ra nào trong cả tình huống.

Yêu cầu:

- Lập bảng tại các mốc dữ liệu 09:10, 09:30, 09:50, 10:10, 10:35 và 11:05: nhận vào lũy kế đã xác nhận, đang giữ theo sổ đã xác nhận, kiểm đạt, chờ kiểm, còn chặn nhãn, đủ điều kiện cấp dùng và nghĩa vụ nguồn còn mở.
- Nêu điều được khẳng định trong báo cáo 10:10 và bản hồi cứu sau 10:30. Giải thích lệnh xuất chưa thực hiện và bản gửi lại EV-D2.
- Lập hồ sơ phần chờ sau 11:05 và ba tiêu chí nghiệm thu để ngăn chốt đủ hoặc cấp dùng sai phạm vi.


<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:**

   | Mốc | Đang giữ | Đạt | Chờ kiểm | Không đạt | Nguồn còn mở |
   |---|---:|---:|---:|---:|---:|
   | 09:10 | 50 | 44 | 6 | 0 | 6 |
   | 11:10 | 50 | 48 | 0 | 2 | 2 |

   Tại 09:10, 50 đang giữ = 44 đạt + 6 chờ; nguồn còn mở sáu theo điều kiện chấp nhận, không phải thiếu vật lý sáu. Tại 11:10, 50 đang giữ = 48 đạt + 2 không đạt; nguồn còn phải thay hai. Chỉ một đề nghị trả không làm đang giữ giảm. Cần quyền quyết định trả và bằng chứng bên tiếp nhận thực tế đã nhận đúng hai hộp; hàng thay được chấp nhận là một bước khác.

2. **Bài 2:**

   | Báo cáo theo mốc dữ liệu | Kết quả có căn cứ hệ thống chấp nhận | Phần còn mở |
   |---|---|---|
   | 10:15 | B01–B10, tổng 10 kiện | B11 chưa có dữ liệu trong hệ thống; B12 còn ở người gửi |
   | 10:50 | B01–B11, tổng 11 kiện | B12 chưa nhận |

   Tại mốc biết dữ liệu 10:15 chỉ có căn cứ hệ thống chấp nhận cho mười kiện, không mặc định B11 chưa ở kho trong thực tế. Sau 10:45 có thể công bố 11 kiện đã nhận, B12 còn mở; bản hồi cứu cho mốc nghiệp vụ 10:10 có thể phản ánh B11 đã nhận lúc 10:05, tổng 11 kiện, kèm mốc được biết/chấp nhận muộn; không xóa bản 10:15. Gửi lại hợp lệ không cộng lần nữa. Bản cùng mã khác đối tượng phải giao điều phối nhập chủ trì, phối hợp nhân viên nhận và bên giao xác minh chứng cứ B11/B12; không đổi B11 thành B12 hay ghi nhận đủ 12 chỉ để hết phần thiếu.

3. **Bài 3:** nhận vào sản phẩm C là 20+3=23; đang giữ 23−5=18 chiếc. Hai chiếc kiểm đạt chỉ chuyển phân loại trong 20, không làm nhận vào thành 25. Tổng dòng tiền thô 250.000+150.000+250.000=650.000; thực thu hợp lệ 400.000, quỹ 390.000, thiếu nộp 10.000. Hồ sơ nhận/tồn sản phẩm C, kết quả giao D1/D2 và hồ sơ nộp COD là ba nhóm riêng; không cộng hai kiện vào 18 chiếc hoặc sửa lượng để giải quyết tiền. Có ba dòng tiền thô nhưng chỉ hai khoản thu khác nhau; chủ hồ sơ tiền phải nối bản lặp D1 với khoản thu gốc, không tạo một lần giao hay một khoản thu mới.

4. **Bài 4 — Lượng đủ nhưng căn cứ chưa đủ:**

   | Mốc dữ liệu | Nhận vào lũy kế đã xác nhận | Đang giữ theo sổ đã xác nhận | Kiểm đạt | Chờ kiểm | Chặn nhãn | Đủ điều kiện cấp dùng | Nguồn còn mở |
   |---|---:|---:|---:|---:|---:|---:|---:|
   | 09:10 | 36 | 36 | 30 | 6 | 4 | 26 | 14 |
   | 09:30 | 36 | 36 | 30 | 6 | 0 | 30 | 10 |
   | 09:50 | 36 | 36 | 30 | 6 | 4 | 26 | 14 |
   | 10:10 | 36 | 36 | 30 | 6 | 4 | 26 | 14 |
   | 10:35 | 40 | 40 | 34 | 6 | 4 | 30 | 10 |
   | 11:05 | 40 | 40 | 40 | 0 | 4 | 36 | 4 |

   Nguồn 40 chỉ được coi thực hiện bởi lượng đạt và đúng lô. Tại 09:10, phần mở 14 gồm bốn chưa nhận, sáu chờ kiểm và bốn chưa rõ lô; chúng là các tập riêng trong đề. Quyết định nhãn có hiệu lực làm bốn chiếc được tính đúng lô; khi căn cứ bị rút, chỉ phần đó trở lại chờ xác minh. Không rút kết luận chất lượng của cả 30 chiếc và không tạo một lần nhận mới cho bốn chiếc.

   Báo cáo 10:10 chỉ nêu 36 chiếc đã có căn cứ hệ thống chấp nhận, không khẳng định bốn chiếc R-D2 chưa ở kho ngoài thực tế. Sau 10:30 có thể lập bản hồi cứu ghi nhận bàn giao lúc 10:00, kèm mốc tiếp nhận 10:25/chấp nhận 10:30 và quan hệ với báo cáo cũ; không xóa bản 10:10. EV-D2 gửi lại không tăng tổng 40. Lệnh xuất tám chiếc chưa bàn giao không làm lượng đang giữ giảm; cột cấp dùng biểu diễn điều kiện của lượng, không phải xác nhận đã xuất.

   Sau 11:05, hồ sơ nhãn vẫn giữ mở đúng bốn chiếc R-D1, vị trí kiểm soát, ảnh gốc, quyết định 09:20/09:40, chủ hồ sơ nhận phối hợp người kiểm nhãn và hạn chuyển cấp. Chỉ người có quyền mới chốt đúng lô hoặc chấp thuận thay đổi nguồn; nhân viên đếm không được giảm nhu cầu xuống 36 để chốt sạch.

   Ba tiêu chí nghiệm thu: (a) gửi lại EV-D2 không làm nhận vào vượt 40; (b) rút căn cứ chỉ chặn đúng bốn chiếc, không nhân đôi lượng chờ hoặc khóa 36 chiếc khác; (c) không chốt nguồn hoàn thành vì đủ 40 vật thể, không giảm nhận giữ khi mới có lệnh xuất. Báo cáo trước và sau hiệu chỉnh phải truy được căn cứ và mốc biết dữ liệu.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kho có thể giữ đủ 100 cuốn nhưng nghĩa vụ nguồn vẫn còn mở hai cuốn?
2. Một lượng vừa chờ kiểm vừa chưa rõ chủ hàng được tính thế nào trong tổng giữ và báo cáo công việc?
3. Hai cuốn vừa kiểm đạt khác gì hai cuốn mới được nhà cung cấp bàn giao bổ sung?
4. Bản tin nhận hàng tới sau khi báo cáo đã phát hành có được âm thầm thay số báo cáo cũ không?
5. Vì sao bàn giao trả làm lượng đang giữ giảm nhưng phần nguồn còn phải cung cấp có thể giữ nguyên?
6. POD hợp lệ và bảng kê COD thiếu nộp có tự làm phiếu chốt nhận kho mất hiệu lực không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Nhận giữ và thực hiện nguồn dùng điều kiện khác nhau.** Hai cuốn không đạt vẫn có thể ở kho, nhưng chưa đáp ứng yêu cầu hàng đạt. Chỉ quyết định chấp nhận phù hợp hoặc hàng thay đã thực nhận và được chấp nhận mới giải quyết nghĩa vụ đó.
2. **Tổng hàng đếm một lần, hồ sơ có thể có nhiều lý do.** Tính lượng bị chặn bằng tập không đếm kép; số hồ sơ theo từng lý do là chỉ tiêu khác, cần ghi rõ có giao nhau để không tạo tồn chờ giả.
3. **Kiểm đạt đổi kết luận trên lượng cũ; bàn giao bổ sung là dòng vào mới.** Trường hợp đầu không tăng lũy kế nhận vào. Trường hợp sau chỉ tăng khi có bằng chứng nhận giữ và phải gắn đúng nguồn còn mở.
4. **Không.** Giữ báo cáo theo mốc dữ liệu đã công bố và lập bản điều chỉnh/hồi cứu có nguồn chứng cứ, mốc sự việc, tiếp nhận, chấp nhận. Nhờ vậy truy được sự việc đã xảy ra và điều hệ thống đã biết.
5. **Trả chỉ kết thúc nhận giữ của phần hàng trả.** Nếu nguồn vẫn đòi hàng đạt thay thế, nghĩa vụ chưa được đáp ứng. Xác nhận trả không chứng minh nguồn đã giảm nhu cầu hoặc hàng thay đã tới.
6. **Không tự động.** POD, phiếu nhận và bảng kê tiền có căn cứ riêng. Chênh nộp mở hồ sơ theo khoản thu/người nộp, không sửa lượng hoặc thu lại từ khách để cân tiền. Nếu có chứng cứ thật sự mâu thuẫn về hàng, mở hồ sơ xét lại đúng phạm vi riêng.

</details>

## Checklist nghiệm thu

- [ ] Mỗi con số chốt kèm đơn vị, chủ hàng, dòng/lô hoặc tập kiện và phiên bản nguồn đang áp dụng.
- [ ] Nhận giữ, kiểm đạt, quyền cấp dùng và hoàn thành nguồn được trình bày riêng với căn cứ tương ứng.
- [ ] Dòng vật lý chỉ gồm nhận vào/bàn giao ra có xác nhận; lệnh xuất, đề nghị trả và kết luận kiểm không bị cộng thành chuyển hàng.
- [ ] Lượng có nhiều lý do chặn chỉ xuất hiện một lần trong tổng và tra được mọi điều kiện còn mở.
- [ ] Phần chưa thấy không bị gán vị trí/bên giữ giả; hàng đang giữ tạm có nhận diện và đầu mối rõ.
- [ ] Nhận bổ sung, trả và hàng thay liên kết đúng nguồn, không vừa tính hàng loại vừa cộng hàng thay vượt nghĩa vụ.
- [ ] Hồ sơ chờ có câu hỏi xác minh, phạm vi, chủ xử lý, hạn chuyển cấp và điều kiện kết thúc kiểm được.
- [ ] Bản tin trùng không cộng lần hai; cùng mã khác lượng/đối tượng tạo xung đột có người xác minh.
- [ ] Báo cáo đã phát hành giữ đúng mốc dữ liệu; hồi cứu có quan hệ hiệu chỉnh, không sửa lịch sử im lặng.
- [ ] Nhận kho, bàn giao tiếp, POD và thu/nộp COD có hồ sơ riêng; chênh tiền không bị bù bằng sửa lượng.

## 9. Ghi nhớ khi chốt ca nhập

Một lần chốt đúng phải bảo toàn được ba thứ: **phạm vi được cam kết, dòng vào/ra thực tế và phần việc còn phải giải quyết**. Số nguồn, số nhận giữ, số đạt và số được cấp dùng có thể cùng khác nhau mà vẫn nhất quán, miễn mỗi số có đơn vị, căn cứ và mốc rõ.

Phần còn chờ không cần được giấu trong một số tổng “tạm nhập”. Nó cần trở thành hồ sơ có chủ thể, câu hỏi cần chứng minh và điều kiện kết thúc. Khi chứng cứ mới đến, hãy chốt bổ sung hoặc hiệu chỉnh có lịch sử, không viết lại quá khứ và không đẩy chênh lệch hàng sang dòng tiền thu hộ.

## Tài liệu tham khảo

- [Microsoft Learn — Product receipt against purchase orders](https://learn.microsoft.com/en-us/dynamics365/supply-chain/procurement/product-receipt-against-purchase-orders): tra cứu một cách tổ chức nhận hàng theo nguồn mua trong hệ thống cụ thể; không lấy trạng thái sản phẩm của phần mềm làm kết luận nhận đủ cho mọi mạng logistics.
- [Microsoft Learn — Inventory blocking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-blocking): đối chiếu việc chặn theo lượng đang cần kiểm; các quyền chốt và con số trong ví dụ của bài là giả định riêng.
- [GS1 — EPCIS and CBV Linked Data Model: ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tra cứu thông tin sự kiện theo đối tượng, thời điểm và bối cảnh nghiệp vụ khi giữ dấu vết nhận hàng/đồng bộ; không thay thế chính sách chấp nhận, trả hàng hoặc đối soát COD của doanh nghiệp.
