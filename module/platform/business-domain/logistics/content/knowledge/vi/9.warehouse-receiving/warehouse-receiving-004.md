# Kiểm đếm theo kiện, món, lô và số sê ri phù hợp

> Nhận đủ số kiện chưa chứng minh đủ hàng bên trong, còn tổng số món khớp chưa chứng minh đúng lô hoặc đúng từng cá thể. Kết quả kiểm đếm phải nói rõ đã kiểm đối tượng nào, ở cấp nào, bằng phương pháp nào và đủ căn cứ cho quyết định gì; một lượt quét không được tự biến thành một đơn vị hàng thực nhận.

## Mục tiêu học tập

- Phân biệt kết quả nhận giữ kiện, đếm món theo đơn vị, lượng theo lô và tập cá thể đủ căn cứ.
- Lập bảng dự kiến–quan sát–chấp nhận theo đúng chủ hàng, mã hàng, lô hoặc sê ri và mốc chốt dữ liệu.
- Xử lý quét lặp, mã trùng và quan hệ bao gói mà không tăng lượng hoặc xóa vật thể đang giữ.
- Phân biệt kiểm lại thay căn cứ với lần bàn giao bổ sung; bảo toàn lịch sử và phần chênh còn mở.
- Viết tiêu chí nghiệm thu nối kiểm nhận với giao nhận và COD nhưng không dùng kết quả của lớp này thay bằng chứng lớp khác.

Trong nghiệp vụ nhập kho, câu “đã nhận 30” gần như chưa dùng được nếu không biết 30 kiện, 30 hộp, 30 chiếc hay 30 đơn vị quy đổi. Cùng một khu tiếp nhận có thể xử lý hàng để lưu kho theo mã sản phẩm và kiện chuyển tiếp không được mở nội dung. Hai luồng đều cần kiểm đếm nhưng không có cùng đơn vị quản lý hoặc điều kiện nghiệm thu.

Bài học xây dựng cách chọn mức kiểm, tổ chức bằng chứng và đối chiếu kết quả khi có nhiều cấp bao gói, hàng theo lô hoặc theo số sê ri. Toàn bộ mã, thời điểm, lượng và chính sách của các tình huống là dữ liệu học tập giả định. Các mã hàng minh họa không phải mã GS1 đã được cấp; việc tham khảo chuẩn định danh không biến quy tắc dịch vụ trong bài thành quy định chung của ngành.

## 1. Bắt đầu bằng câu hỏi nghiệp vụ, không bắt đầu bằng máy quét

Trước mỗi lượt kiểm, cần chốt điều muốn chứng minh. Có ít nhất bốn câu hỏi khác nhau:

| Câu hỏi cần chứng minh | Đối tượng và đơn vị thích hợp | Bằng chứng có thể cần | Điều chưa được phép suy ra |
|---|---|---|---|
| Bên nhận đã nhận giữ những kiện nào? | Tập mã kiện; số kiện riêng biệt | Danh sách bàn giao có phạm vi, người giao/nhận, kết quả từng kiện | Đủ số món bên trong hoặc đủ điều kiện bán |
| Kho nhận bao nhiêu hàng của một mã? | Mã hàng, đơn vị tính, lượng | Kết quả đếm trong phạm vi được phép mở, quy cách quy đổi đã xác nhận | Đúng lô hoặc đúng sê ri nếu chưa kiểm |
| Phần hàng thuộc lô nào? | Mã hàng và lô cùng phạm vi cấp lô | Nhãn hàng, hồ sơ và kết quả đối chiếu theo lượng mỗi lô | Từng cá thể là duy nhất hoặc đã qua kiểm chất lượng |
| Những cá thể nào đã được tiếp nhận? | Khóa cá thể đủ phạm vi, thường gồm mã hàng và sê ri | Danh sách cá thể thực kiểm, kết quả loại trùng/xung đột | Tất cả đã được nhập vị trí hoặc giải phóng sử dụng |

Mức kiểm được chọn theo mục đích dịch vụ, thuộc tính cần quản lý, thỏa thuận của các bên và quyền thực hiện. Không mặc định hàng có sê ri thì nơi chuyển tiếp được mở kiện để quét từng món; cũng không mặc định mọi phiếu nhập lưu kho chỉ cần quét nhãn ngoài.

Người phân tích cần làm rõ ba quyết định trước khi thiết kế yêu cầu:

- **Phạm vi được phép quan sát:** kiểm vỏ ngoài, đọc nhãn, mở kiểm một phần hay kiểm toàn bộ nội dung.
- **Độ chi tiết phải quản lý sau nhận:** theo kiện, mã hàng, lô, cá thể hoặc nhiều cấp đồng thời.
- **Quyết định được hỗ trợ:** nhận giữ, chấp nhận lượng vào sổ, giữ chờ xác minh, nhập vị trí hay cho phép phân bổ hàng.

Nếu chưa đủ căn cứ, đầu ra đúng có thể là “đã nhận giữ hai kiện, nội dung chưa kiểm” chứ không phải cố chọn một lượng món để hoàn thành màn hình. Việc giới hạn kết luận là một phần của chất lượng dữ liệu, không phải bỏ sót công việc.

## 2. Phân biệt kiện, món, lô và số sê ri

### 2.1. Kiện là phạm vi vật lý được xử lý và bàn giao

Kiện là đơn vị vật lý mà quy trình đang tiếp nhận, chẳng hạn thùng hoặc túi được gắn mã riêng. Một kiện có thể chứa một hoặc nhiều mã hàng, nhiều lô, nhiều cá thể. Một vận đơn có thể bao gồm nhiều kiện; một lần bàn giao có thể nhận một phần của vận đơn hoặc nhiều vận đơn.

Không dùng số đơn hay số vận đơn để thay cho số kiện. Ba vận đơn không tự tương ứng ba kiện; ba dòng quét của cùng một kiện cũng không tự tương ứng ba kiện.

Khi các kiện được gom trong một bao hoặc trên pallet, cần giữ riêng:

- Mã đơn vị ngoài đang được nhận giữ.
- Quan hệ chứa có hiệu lực ở mốc bàn giao.
- Danh sách kiện con được khai báo.
- Mức kiểm thực hiện trên đơn vị ngoài và trên từng kiện con.

Nhận một pallet niêm phong có danh sách hai kiện không đồng nghĩa nhân viên đã tận mắt kiểm đủ hai kiện. Nếu dịch vụ cho phép suy kết quả từ quan hệ gom đã được xác nhận, kết quả đó phải được ghi là **kết luận theo mức bằng chứng đã thỏa thuận**, không trình bày như kiểm trực tiếp từng kiện.

### 2.2. “Món” phải được thay bằng đơn vị rõ ràng

Trong trao đổi hàng ngày, “món” có thể chỉ chiếc sản phẩm, hộp bán lẻ, bộ sản phẩm hoặc một phần trong bộ. Hồ sơ kiểm cần ghi đúng đơn vị, ví dụ `cuốn`, `chiếc`, `bộ`, `hộp bán lẻ`, và cấp bao gói tương ứng.

Quy cách “một thùng có 12 cuốn” là quan hệ quy đổi của một cấu hình cụ thể, không phải thuộc tính đúng cho mọi thùng của cùng khách. Khi có thùng đóng lẻ hoặc đóng lại, nhân số thùng với 12 chỉ cho lượng theo giả định, chưa cho lượng đã kiểm.

Ví dụ:

- Ba thùng theo thông báo, mỗi thùng dự kiến 12 cuốn: lượng dự kiến 36 cuốn.
- Thực tế có hai thùng nguyên theo cấu hình và một thùng đóng lẻ 7 cuốn được kiểm đủ: lượng có căn cứ 31 cuốn.
- Nếu thùng thứ ba chưa được mở và bên giao khai 7 cuốn: chỉ có 24 cuốn được kiểm theo cấu hình chấp thuận và 7 cuốn khai báo chưa xác minh, không gộp thành “31 cuốn đã đếm trực tiếp”.

Phải nêu rõ khi một lượng được suy theo quy cách bao gói thay vì đếm từng món. Quy tắc cho phép dùng cách suy đó và điều kiện niêm phong, nhãn, cấu hình phải được chốt trước.

### 2.3. Lô nhóm hàng có cùng thông tin truy vết, không định danh từng món

Mã lô chỉ có nghĩa trong đúng phạm vi mã hàng, bên cấp hoặc quy tắc của hệ thống đã được thống nhất. Hai mã hàng cùng có chuỗi `L01` không tự là cùng một lô hàng có thể cộng vào một dòng. Cần giữ lượng theo từng tổ hợp phù hợp, chẳng hạn `chủ hàng + mã hàng + lô + đơn vị tính` trong một kho quản lý hàng cho nhiều khách.

Một kiện có hai lô phải tách kết quả kiểm thành hai dòng lượng theo lô. Không chọn lô đầu tiên quét được để gán cho toàn kiện. Tổng lượng đúng nhưng lô sai vẫn có thể làm truy vết, xuất hàng hoặc xử lý thu hồi sai phạm vi.

Đếm được ba lô không cho biết có ba món. Ví dụ 10 cuốn lô A và 20 cuốn lô B là hai nhóm lô, tổng 30 cuốn; không báo “32 đơn vị” bằng cách cộng số lô vào số cuốn.

### 2.4. Sê ri xác định cá thể trong đúng phạm vi

Theo hướng dẫn của GS1, một cá thể hàng thương mại có thể được định danh bằng kết hợp GTIN và số sê ri. Không nên coi chuỗi sê ri đứng riêng luôn duy nhất trên mọi mã hàng hoặc mọi bên cấp. Khi dùng mã nội bộ, quy tắc duy nhất cần được xác định rõ trong hợp đồng dữ liệu của doanh nghiệp. [GS1: Serialisation và unique identification](https://support.gs1.org/support/solutions/articles/43000734238-how-does-serialisation-differ-from-unique-identification-in-the-gs1-system-/).

Trong ví dụ nội bộ, `ĐÈN-A / 000101` và `ĐÈN-B / 000101` có thể là hai cá thể khác nhau nếu doanh nghiệp đã quy định sê ri duy nhất theo mã hàng. Ngược lại, hai vật thể cùng mang `ĐÈN-A / 000101` không được tự nhận như hai cá thể hợp lệ. Phải giữ hai quan sát vật lý và hồ sơ xung đột định danh, không làm mất một vật thể khỏi lịch sử chỉ vì hai nhãn giống nhau.

Giữ số 0 đầu và nguyên chuỗi theo quy tắc đã chấp nhận. Không chuyển `000101` thành `101`, tự đổi hoa/thường hay bỏ ký tự chỉ vì muốn tra cứu thuận tiện. Chuỗi để tìm kiếm có thể được chuẩn hóa riêng nhưng không được thay mã nguồn và căn cứ ánh xạ.

## 3. Một kết quả kiểm đếm cần những chiều dữ liệu nào?

Có thể dùng phiếu nghiệp vụ thay vì bắt đầu bằng thiết kế bảng dữ liệu kỹ thuật. Mỗi dòng kết quả phải đủ để một người khác biết đang đếm cái gì và quyết định nào đã được đưa ra.

| Nhóm dữ liệu | Nội dung cần chốt | Câu hỏi kiểm tra |
|---|---|---|
| Phạm vi nhận | Kho, chủ hàng, hồ sơ nhận, lần bàn giao, bên giao/nhận | Dòng này thuộc đợt nào, không nhầm với đợt bổ sung? |
| Phạm vi dự kiến | Phiên bản thông báo/danh sách, dòng nguồn, kiện dự kiến | Mẫu số để đối chiếu là phiên bản nào? |
| Định danh hàng | Kiện, mã hàng, lô, sê ri khi áp dụng | Mã này thuộc vật thể, nhóm hàng hay hồ sơ? |
| Đơn vị và cấp bao gói | Đơn vị gốc, quy đổi được phép, cấu hình có hiệu lực | Có đang cộng thùng với chiếc không? |
| Kết quả quan sát | Lượng hoặc tập cá thể thực kiểm, mức kiểm, cách kiểm | Đếm trực tiếp hay suy theo bao gói, có mở niêm phong không? |
| Quyết định | Lượng/danh tính được chấp nhận, chờ hoặc từ chối | Ai có quyền kết luận và phần nào được đi tiếp? |
| Thời điểm | Sự việc, gửi/tiếp nhận dữ liệu, chấp nhận kết quả | Có thể tái dựng báo cáo tại mốc chốt không? |
| Bằng chứng và lịch sử | Người/thiết bị, biên bản, ảnh nếu phù hợp, lần kiểm lại và lý do | Có truy về quan sát gốc khi sửa không? |

Không phải bài nào cũng cần mọi trường sê ri hoặc lô. Các trường không áp dụng phải phân biệt được với trường **bắt buộc nhưng chưa có**. “Không quản lý sê ri” khác “sản phẩm bắt buộc kiểm sê ri nhưng nhân viên chưa đọc được nhãn”. Trường hợp thứ hai phải chặn cổng cần căn cứ đó hoặc vào hàng chờ xử lý theo thẩm quyền.

### 3.1. Giữ riêng ba lớp lượng

1. **Dự kiến:** bên gửi hoặc kế hoạch nói sẽ có bao nhiêu, thuộc phiên bản nào.
2. **Quan sát:** công đoạn thực sự nhìn, đếm hoặc đọc được gì.
3. **Chấp nhận:** phần nào đủ điều kiện được bên nhận ghi nhận theo quy tắc nghiệp vụ.

Sau đó có thể còn lượng đã nhập vị trí, lượng được giải phóng sử dụng và lượng đã phân bổ. Những lượng này không được gộp vào kết quả kiểm đếm chỉ để có một ô “đã nhập”. Một kiện có thể được nhận giữ thực tế nhưng nội dung đang giữ chờ; một món kiểm đủ có thể còn phải qua công đoạn khác trước khi sử dụng.

### 3.2. Kiểm toàn bộ và kiểm mẫu phải được gắn nhãn khác nhau

Nếu kiểm ba thùng trong lô mười thùng, kết quả trực tiếp chỉ bao phủ ba thùng. Không tự suy “100 món đạt” từ “30 món trong mẫu đạt” rồi ghi là đã kiểm toàn bộ. Nếu quy trình dùng lấy mẫu để quyết định chấp nhận cả phạm vi, cần một quyết định riêng có kế hoạch lấy mẫu, phạm vi áp dụng, người phê duyệt và căn cứ. Bài này không tự đặt tỉ lệ mẫu hoặc ngưỡng chất lượng thay cho quy trình chuyên trách.

Mỗi kết luận nên thể hiện hai thông tin độc lập: **phạm vi đã quan sát** và **phạm vi quyết định áp dụng**. Cách ghi này giúp tránh hiểu nhầm trong bàn giao ca hoặc khi đối tác chỉ nhìn trạng thái tổng.

## 4. Đối chiếu theo tập và theo lượng, không theo số dòng quét

### 4.1. Kiện và cá thể: dùng danh sách riêng biệt trong đúng phạm vi

Với nhận kiện, cần so tập mã dự kiến của đúng phiên bản với tập kiện được xác nhận thực nhận:

- Có trong dự kiến và đã nhận hợp lệ.
- Có trong dự kiến nhưng chưa nhận đủ căn cứ.
- Được đưa đến nhưng ngoài dự kiến.
- Có xung đột mã hoặc liên kết cần xác minh.

Một kiện được quét ở cửa xe rồi lại quét trên bàn kiểm không tạo hai kiện. Cùng mã đọc được trên hai vật thể khác nhau lại không đơn giản là bản tin gửi trùng. Phải phân biệt **trùng truyền dữ liệu**, **quét lặp cùng vật thể** và **xung đột mã trên nhiều vật thể**; ba tình huống cần cách xử lý khác nhau.

Với hàng theo sê ri, đếm tập cá thể hợp lệ trong đúng phạm vi mã hàng/bên cấp, rồi so với tập dự kiến và lịch sử nhận có liên quan. Một sê ri đã ở tồn của kho không được tự nhận thêm lần nữa như món mới chỉ vì thuộc phiếu mới. Hàng trả lại hoặc chuyển kho hợp lệ cần diễn biến nhập/xuất tương ứng của cùng cá thể, không tạo nhân bản cá thể để làm sổ cân.

### 4.2. Hàng không định danh từng món: nhóm theo khóa và đơn vị thích hợp

Với hàng quản lý theo lượng, phải cộng trong cùng tổ hợp có ý nghĩa. Ví dụ:

```text
Chủ hàng CH-A, mã SỔ-A, lô LA, đơn vị cuốn:
  I1 kiểm 12 cuốn + I2 kiểm 7 cuốn = 19 cuốn thực kiểm.

Chủ hàng CH-A, mã SỔ-A, lô LB, đơn vị cuốn:
  I3 kiểm 10 cuốn = 10 cuốn thực kiểm.

Tổng mã SỔ-A: 29 cuốn, nhưng vẫn giữ 19 LA và 10 LB.
```

Kết quả “29 cuốn” không thay được hai dòng theo lô khi quy trình bắt buộc truy vết lô. Cũng không lấy 29 cuốn cộng ba thùng để thành 32 món đã nhận.

Lượng chênh lệch nên giữ dấu và cơ sở tính. Nếu dự kiến 20 cuốn LA, thực kiểm 19 cuốn LA, có thể ghi `thực kiểm − dự kiến = −1 cuốn`. Nếu dùng cột “thiếu”, ghi `1 cuốn`. Không đặt tên cột “thiếu” rồi ghi `−1` mà không giải thích khiến bên khác tiếp tục đảo dấu.

### 4.3. Mở kiểm, gom và đóng lại làm thay đổi quan hệ chứa

Khi mở pallet hoặc thùng để kiểm, việc thay đổi cấu trúc phải có dấu vết thích hợp. Cần biết các cá thể hoặc lượng theo lô thuộc kiện nào tại mốc kiểm, phần nào được đóng lại vào kiện mới và mã ngoài nào còn hiệu lực. Chỉ sửa cột “số kiện” không đủ bảo toàn lượng.

Nếu một thùng 10 cuốn được tách thành hai thùng 4 và 6 cuốn:

- Lượng sản phẩm vẫn 10 cuốn, không trở thành 20 cuốn khi cộng nguồn và đầu ra.
- Số thùng vật lý ở cấu trúc mới là hai; thùng nguồn đã kết thúc vai trò chứa theo thao tác được chốt.
- Lịch sử nối nguồn–đầu ra và phạm vi lô vẫn phải truy được.
- Kết quả nhận ban đầu không được xóa; công đoạn đóng lại và bàn giao tiếp theo là các kết quả khác.

Mô hình EPCIS phân biệt dữ liệu của đối tượng cụ thể với lượng ở cấp nhóm; quan hệ gom cũng có thể ghi đối tượng con và lượng theo nhóm. Đây là nguồn tham khảo để làm rõ cấp dữ liệu, không phải lý do tự áp một schema kỹ thuật cho mọi kho. [GS1 ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent), [GS1 AggregationEvent](https://ref.gs1.org/epcis/AggregationEvent).

## 5. Luồng kiểm đếm có điểm dừng và người xử lý

```mermaid
flowchart TD
    A["Chốt mục đích nhận và phiên bản dự kiến"] --> B["Xác định đơn vị, cấp bao gói và mức kiểm"]
    B --> C["Kiểm phạm vi mở và quyền thực hiện"]
    C --> D["Đọc mã, đếm lượng và lưu quan sát nguồn"]
    D --> E["Phân biệt gửi trùng, quét lặp và xung đột mã"]
    E --> F["Đối chiếu theo kiện, mã hàng, lô hoặc cá thể"]
    F --> G{"Đủ căn cứ chấp nhận?"}
    G -->|Có| H["Chốt đúng lượng và danh tính được nhận"]
    G -->|Chưa| I["Giữ riêng phần chờ và giao người xác minh"]
    I --> J["Kiểm lại hoặc bổ sung bằng chứng có thẩm quyền"]
    J --> F
    H --> K["Nhập vị trí hoặc chuyển tiếp theo cổng riêng"]
    K --> L["Đối chiếu lịch sử và phần nghĩa vụ còn mở"]
```

Luồng có vòng kiểm lại, nhưng không có nghĩa được kiểm vô hạn hoặc giữ hàng không người phụ trách. Mỗi phần chờ cần lý do, bên đang giữ, vị trí, người giải quyết, thời hạn hoặc điều kiện chuyển cấp. Phần đã đủ căn cứ có được đi tiếp hay không phụ thuộc chính sách cho phép tách của hồ sơ; không tự mặc định phải giữ toàn bộ cũng không tự mặc định được tách.

Khi hai nhân viên kiểm khác nhau, lưu cả hai kết quả và phạm vi. Không lấy trung bình hai lần đếm món để quyết định nhận; phải xác minh khác biệt do đơn vị, phạm vi, cấu trúc chứa, thời điểm hay sai thao tác. Người có thẩm quyền chốt kết quả dùng, liên kết kết quả cũ và nêu lý do.

## 6. Ví dụ hoàn chỉnh: cùng cửa kho, ba mức kiểm khác nhau

### 6.1. Dữ kiện và quy tắc được chấp thuận

Kho `W1` trong ngày D tiếp nhận hai hồ sơ độc lập tại cửa `D2`:

- `NK-84`: hàng của chủ hàng `CH-A` để lưu kho. Cho phép mở kiểm ba thùng sổ và một thùng đèn; phải ghi lượng sổ theo lô, đèn theo sê ri. Lượng chấp nhận đủ căn cứ được vào sổ nhận, phần xung đột được giữ riêng. Chưa tự giải phóng bán hoặc kết luận chất lượng bên trong ngoài mức kiểm đã thực hiện.
- `NT-84`: nhận giữ hàng chuyển tiếp của đơn `DH-T`, vận đơn `VD-T`; không nhập sản phẩm bên trong vào tồn bán. Ban đầu nhận một pallet niêm phong có danh sách hai kiện. Quy tắc chỉ xác nhận nhận giữ pallet ở giai đoạn đó; sau khi người có quyền mở kiểm tại khu nhận, kho mới xác nhận trực tiếp từng kiện con.

Danh sách dự kiến của `NK-84` phiên bản V1:

| Kiện ngoài | Hàng dự kiến | Đơn vị quản lý | Lượng hoặc tập dự kiến |
|---|---|---|---|
| I1 | SỔ-A, lô LA | Cuốn | 12 |
| I2 | SỔ-A, lô LA | Cuốn | 8 |
| I3 | SỔ-A, lô LB | Cuốn | 10 |
| I4 | ĐÈN-A | Chiếc theo cá thể | `000101`, `000102`, `000103` |

Sổ dự kiến tổng 30 cuốn, gồm LA 20 và LB 10. Đèn dự kiến ba cá thể của cùng mã ĐÈN-A. Các chuỗi sê ri giữ nguyên số 0 đầu; mã ĐÈN-A là mã nội bộ giả định. Khi mở I4, người kiểm gắn mã quan sát tạm Q1–Q3 cho ba vật thể để không lẫn chúng. Theo phạm vi kiểm được phép, dấu định danh trực tiếp trên Q1 và Q3 cùng hồ sơ đóng gói gốc xác nhận lần lượt 000101 và 000103; Q2 chỉ có nhãn ngoài trùng 000101, chưa đủ căn cứ xác định cá thể. Các mã Q1–Q3 là tham chiếu quan sát, không phải sê ri mới.

`NT-84` có pallet `PL-T` niêm phong `N-T`, danh sách chứa K-A và K-B. Chính sách giao sau đó cho phép giao từng kiện. COD phân bổ đã được chủ hàng chấp thuận: K-A 300.000 đồng, K-B 250.000 đồng; phí dịch vụ thanh toán riêng, không nằm trong COD.

### 6.2. Nhật ký kiểm và kết quả theo từng mốc

| Mốc | Sự việc và bằng chứng | Kết quả được chấp nhận | Phần phải giữ rõ |
|---|---|---|---|
| 08:40 | Bên giao xuất trình I1–I4, hai bên xác nhận nhận giữ bốn thùng đúng hồ sơ | Nhận giữ 4 thùng | Chưa kết luận 30 cuốn và 3 cá thể đã kiểm đủ |
| 08:50 | Mở kiểm có thẩm quyền: I1 đủ 12 LA, I2 có 7 LA, I3 đủ 10 LB | Sổ thực kiểm 29 cuốn: LA 19, LB 10 | Thiếu 1 cuốn LA so V1; không lấy LB bù cho LA |
| 08:55 | I4 có Q1–Q3; nhãn lần lượt ĐÈN-A/000101, ĐÈN-A/000101, ĐÈN-A/000103; chỉ Q1/Q3 đủ căn cứ đối chiếu như mô tả | Hai cá thể khớp định danh dự kiến: 000101 và 000103 | Một vật thể mang mã trùng đang chờ; định danh 000102 chưa được đối chiếu |
| 09:00 | Nhận PL-T, niêm phong N-T phù hợp phạm vi kiểm đã chốt, thiết bị mất mạng | Nhận giữ 1 pallet; danh sách khai 2 kiện con | Không ghi đã đếm trực tiếp 2 kiện; không ghi số món bên trong |
| 09:20 | Mở PL-T theo phê duyệt, đọc và đối chiếu đúng K-A, K-B; kho xác nhận từng kiện | Đã kiểm và nhận giữ trực tiếp 2 kiện thuộc VD-T | Vẫn không có kết quả kiểm nội dung món bên trong |
| 09:30 | Hồ sơ NK-84 được duyệt nhận lượng đã đủ căn cứ, vật thể đèn mã trùng lưu khu H1 | Vào sổ nhận 29 cuốn và 2 cá thể đèn; phần chờ có chủ hồ sơ | Chưa giải quyết thiếu LA; không tự thêm 000102 vào sổ |
| 09:35 | Bản kiểm sổ lúc 08:50 được gửi lại cùng định danh; bản nhận PL-T lúc 09:00 đến sau bản 09:20 | Giữ một kết quả kiểm sổ; bổ sung lịch sử pallet | Không tăng 29 thành 58; không hạ 2 kiện đã kiểm về “chưa kiểm” |
| 10:10 | Bên giao cung cấp hồ sơ sửa nhãn cho vật thể mã trùng; kho chưa kiểm lại vật thể | Ghi đã có tài liệu mới, vẫn chờ xác minh | Không chấp nhận cá thể 000102 chỉ từ thư giải trình |
| 10:30 | Người được quyền đối chiếu vật thể, hồ sơ và nhãn hợp lệ, lập biên bản R1 xác nhận cá thể còn lại là 000102 | Bổ sung nhận cá thể 000102 theo R1 | Giữ lịch sử nhãn trùng và quyết định; không tạo vật thể thứ tư |

Tại 09:40, báo cáo đúng phải tách được:

| Phạm vi | Dự kiến | Thực tế đã quan sát | Chấp nhận vào lớp sổ tương ứng | Còn mở |
|---|---|---|---|---|
| Kiện ngoài NK-84 | 4 thùng | 4 thùng được nhận giữ | 4 thùng nhận giữ | Không dùng 4 để chứng minh đủ món |
| SỔ-A/LA | 20 cuốn | 19 cuốn | 19 cuốn | Thiếu 1 cuốn |
| SỔ-A/LB | 10 cuốn | 10 cuốn | 10 cuốn | Không có chênh lượng trong phạm vi kiểm |
| ĐÈN-A | 3 cá thể dự kiến | 3 vật thể; chỉ 2 khóa cá thể khớp | 2 cá thể vào sổ nhận, 1 vật thể giữ chờ | 000102 chưa đối chiếu; vật thể mã trùng chưa được chốt |
| PL-T | 1 pallet | 1 pallet và, sau mở, 2 kiện K-A/K-B | 2 kiện chuyển tiếp được nhận giữ trực tiếp | Nội dung món không thuộc mức kiểm |

Ba vật thể đèn không mâu thuẫn với hai cá thể được chấp nhận: chúng trả lời hai câu hỏi khác nhau. “Thiếu định danh 000102” và “một vật thể mang nhãn trùng” có thể là hai mặt của một sai lệch; không kết luận có một đèn mất cộng một đèn thừa khi chưa xác minh. Kết quả R1 lúc 10:30 giải quyết danh tính, không giải thích tự động ai gây sai nhãn hoặc có trách nhiệm bồi thường.

Sau R1, kho có ba cá thể ĐÈN-A được chấp nhận. Sổ vẫn là 29 cuốn vì không có bằng chứng nhận bổ sung cuốn LA còn thiếu. Không sửa V1 thành 29 để làm hết chênh; nếu có sửa nghĩa vụ thương mại phải lưu quyết định riêng và phân biệt với thực nhận.

### 6.3. Sản phẩm đầu ra và bốn lựa chọn thiết kế

Bộ hồ sơ nhận sau kiểm gồm:

1. Biên bản nhận giữ bốn thùng NK-84, nêu rõ thời điểm và bên giao/nhận.
2. Bảng kết quả theo mã/lô/đơn vị: LA 19, LB 10; liên kết I1–I3 và chênh thiếu một cuốn LA.
3. Danh sách cá thể ĐÈN-A: hai kết quả khớp ban đầu, một vật thể giữ chờ; R1 bổ sung định danh 000102, không xóa các quan sát ban đầu.
4. Hồ sơ NT-84: nhận pallet theo mức kiểm ngoài ở 09:00, kết quả mở kiểm hai kiện ở 09:20; không tạo lượng sản phẩm nội dung.
5. Danh sách ngoại lệ và người xử lý: cuốn LA thiếu vẫn mở, sai nhãn có kết luận R1 và công việc cập nhật liên quan theo quyết định.

Bốn lựa chọn quan trọng:

- **Tách sổ nhận giữ và lượng món:** nhờ vậy kho vẫn biết đang giữ bốn thùng ngay cả khi nội dung một thùng đang xác minh.
- **Giữ lô trong phép cộng:** thiếu LA không bị che bởi tổng mã sản phẩm hoặc một dòng hàng khác.
- **Lưu vật thể quan sát tách khóa cá thể:** hai nhãn giống nhau không khiến kho làm biến mất một đèn đang giữ hoặc tạo hai cá thể hợp lệ.
- **Nhận bổ sung thay cho sửa quá khứ:** kết luận R1 đến sau có hiệu lực được chỉ rõ, không làm báo cáo tại 09:40 giả vờ đã biết điều chưa được xác minh.

Một nhánh biên độc lập: nếu R1 không chứng minh được vật thể mang mã nào, tiếp tục giữ vật thể chờ, không tự cấp sê ri mới. Nếu bên giao đến nhận lại theo quyết định được duyệt, phải có bàn giao trả vật thể đó. “Không chấp nhận vào sổ cá thể” không có nghĩa kho chưa từng cầm giữ và được phép bỏ qua bước trả hàng.

### 6.4. Nối số kiểm nhận với giao nhận và COD mà không đánh đồng

K-A và K-B trong NT-84 đi tiếp theo dịch vụ đã chấp thuận. Ở lần giao LG-1, K-A được nhận có POD-A và thực thu 300.000 đồng; K-B chưa giao do người nhận vắng. LG-2 sau đó giao K-B có POD-B và thực thu 250.000 đồng. Hai lần giao không có nghĩa có hai vận đơn, còn một POD của K-A không hoàn thành K-B.

Bảng kê thô gồm PT-A 300.000, PT-B 250.000 và bản gửi lại PT-A 300.000. Tổng thô 850.000 đồng; sau loại bản gửi trùng cùng khoản thu, thực thu hợp lệ là 550.000 đồng. Quỹ xác nhận nhận 540.000 đồng, chênh nộp 10.000 đồng còn mở. Không dùng số món của NK-84, số pallet của NT-84 hoặc số lượt quét để tính COD. Không giảm số tiền thực thu hay đảo POD nhằm làm bảng kê khớp.

Bài toán này cho thấy kiểm đếm phải giữ được **đường nối định danh**, không phải chỉ một tổng cuối. Kết quả nhập kho, kết quả giao và tiền cần tham chiếu được với nhau nhưng mỗi lớp có điều kiện bằng chứng riêng.

## 7. Kiểm lại, dữ liệu đến muộn và sửa kết quả

### 7.1. Kiểm lại không tự tạo thêm hàng

Một lần kiểm lại cùng phần hàng là quan sát mới, không phải lần nhận mới. Khi LA được kiểm lần hai vẫn có 19 cuốn, tổng nhận không thành 38. Nếu lần kiểm thứ hai phát hiện 20 cuốn và được phê duyệt thay căn cứ, cần lưu quan sát thứ nhất, quan sát thứ hai, phạm vi không đổi và lý do chọn kết quả mới. Bút toán lượng dẫn xuất chỉ thay đúng chênh đã được duyệt, không cộng toàn bộ quan sát mới.

Ngược lại, bên giao thực sự đưa thêm một cuốn ở lần bàn giao bổ sung là sự việc mới. Cần định danh lần nhận bổ sung, phần thiếu được giải quyết, thời điểm và xác nhận. Cùng tổng tăng từ 19 lên 20 nhưng hai tình huống có căn cứ khác nhau; không dùng chung thao tác “sửa số”.

### 7.2. Bản ghi đến sau chưa chắc là kết quả mới nhất

Lưu riêng thời điểm kiểm và thời điểm hệ thống tiếp nhận. Khi dữ liệu ngoại tuyến của kiểm ngoài 09:00 đến sau kiểm con 09:20, lịch sử được bổ sung nhưng không xóa kết quả đã được chấp nhận về các kiện con.

Chưa đủ dữ kiện xác định hai bản có cùng một lần kiểm hay hai lần khác nhau thì đưa phần xung đột vào hồ sơ xác minh. Không chọn tự động một bản chỉ vì nó đến sau, có lượng lớn hơn hoặc có người dùng cấp cao hơn gửi.

### 7.3. Giải phóng hàng phải theo đúng phần đã chấp nhận

Nếu chính sách cho phép tách, có thể cho lượng đủ căn cứ đi tiếp và giữ riêng phần chờ. Lệnh đưa hàng vào vị trí hoặc chuyển tiếp phải xác định đúng lô/cá thể/kiện, không chỉ ghi “cho cả phiếu đi”. Khi chưa xác định vật thể mã trùng thuộc cá thể nào, không tự chọn một đèn bất kỳ để xuất dưới sê ri 000102.

Việc hàng đã được xuất sau một kết quả nhận sai cần đánh giá ảnh hưởng lên vị trí, phân bổ, giao và đối tác đã nhận thông tin. Sửa dữ liệu nguồn không tự thu hồi hàng đã rời kho hoặc thu hồi tiền đã chuyển. Hồ sơ phải giao người xử lý công việc sau sửa, giữ được phạm vi và kết quả thực tế.

## 8. Quy tắc và tiêu chí nghiệm thu nghiệp vụ

| Mã | Tình huống kiểm thử | Kết quả cần quan sát |
|---|---|---|
| AC-01 | Một kiện được quét lại ba lần trong cùng nhận giữ | Một kiện nhận; ba quan sát hoặc bản truyền được xử lý có dấu vết, không ba kiện |
| AC-02 | Hai vật thể khác nhau cùng mang một sê ri của cùng mã hàng | Giữ số vật thể quan sát và hồ sơ xung đột; không nhận hai cá thể hợp lệ |
| AC-03 | Hai mã hàng có cùng chuỗi sê ri theo quy tắc duy nhất theo mã | Không báo trùng chỉ từ chuỗi sê ri; đối chiếu khóa đủ phạm vi |
| AC-04 | Hai lô cùng mã có tổng lượng khớp nhưng phân bố sai | Hiện chênh từng lô; không đóng nhận đủ theo tổng mã |
| AC-05 | Nhận một pallet niêm phong chưa mở | Kết luận đúng mức kiểm; không tự khai đã đếm trực tiếp mọi kiện/món con |
| AC-06 | Đổi cấu hình từ một thùng 10 món thành hai thùng 4 và 6 | Bảo toàn 10 món; nguồn và đầu ra không được cùng tính vào tồn hiện tại |
| AC-07 | Kiểm mẫu ba thùng trong mười thùng | Lưu phạm vi mẫu riêng, không trình bày là kiểm toàn bộ |
| AC-08 | Gửi lại cùng kết quả 19 cuốn sau mất phản hồi | Tổng nhận vẫn 19 cuốn, giữ liên kết với bản gốc |
| AC-09 | Kiểm lại có phê duyệt thay căn cứ từ 19 lên 20 | Lưu hai quan sát và quyết định; lượng dẫn xuất thay đúng phần, không tăng thêm 20 |
| AC-10 | Nhận bổ sung một cuốn cho phần thiếu | Có lần bàn giao mới và liên kết phần thiếu; không viết lại thời điểm nhận ban đầu |
| AC-11 | Sê ri đã có trong kho xuất hiện trên phiếu nhận mới | Xác minh lịch sử và phạm vi; không tự tạo thêm tồn của cùng cá thể |
| AC-12 | Một kiện giao thành công, kiện khác còn mở; bảng kê COD có bản gửi trùng | Trạng thái từng kiện và tổng đúng phạm vi; tiền loại trùng theo khoản thu, không theo số lượt kiểm kho |

Những tiêu chí trên kiểm điều kiện hành vi và dấu vết, không chỉ kiểm màn hình có đủ cột. Mỗi lần nghiệm thu cần quan sát cả kết quả được áp dụng và phần công việc bị chặn hoặc còn mở.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Cộng số dòng quét thành số kiện nhận | Quét lại hoặc gửi lại tạo lượng nhận giả | Đếm tập kiện được chấp nhận trong đúng lần/phạm vi; giữ sự kiện nguồn để phân biệt trùng truyền và trùng mã |
| Một pallet có danh sách 20 kiện thì ghi đã kiểm 20 kiện | Che khuất mức bằng chứng thực tế và sai lệch trong đơn vị ngoài | Ghi riêng nhận pallet, nội dung khai, kết quả kiểm con và quy tắc suy được duyệt |
| Dùng “món” mà không có đơn vị/cấp bao gói | Cộng thùng, hộp và chiếc; quy đổi sai khi có hàng đóng lẻ | Chốt đơn vị gốc, cấu hình và cách kiểm; lượng suy theo bao gói không ghi như đếm trực tiếp |
| Khớp tổng mã hàng là bỏ qua lô | Sai tồn theo lô, truy vết hoặc xuất nhầm phần hàng | Đối chiếu từng tổ hợp mã/lô/đơn vị trước khi tổng hợp |
| Sê ri trùng thì xóa dòng trùng | Làm mất một vật thể đang giữ hoặc che nhận trùng cùng cá thể | Giữ quan sát vật lý, phân loại trùng truyền/quét lặp/xung đột nhãn và mở hồ sơ đúng trường hợp |
| Lần kiểm lại được cộng vào số đã nhận | Tồn tăng hai lần dù không có bàn giao mới | Tách quan sát, quyết định thay căn cứ và lần nhận bổ sung; chỉ thay phần dẫn xuất được phê duyệt |
| Sửa lượng dự kiến cho bằng lượng nhận | Mất phần thiếu và trách nhiệm tiếp tục xử lý | Giữ phiên bản dự kiến; sửa nghĩa vụ phải có quyết định riêng, không làm biến mất thực nhận lịch sử |
| Nhận kho đủ thì đóng cả POD và COD | Đơn còn giao dở hoặc tiền chưa nộp bị che | Giữ các cổng nhập, giao, thu, nộp riêng; nối định danh để đối chiếu nhưng không dùng trạng thái thay bằng chứng |

## Bài thực hành

Bốn bài dưới đây độc lập với ví dụ NK-84/NT-84 và với nhau. Các chính sách là giả định được cho đủ để tự giải, không cộng lượng hay tiền giữa các bài.

### Bài 1 — Đủ thùng, lệch lượng theo lô

Phiếu R-1 dự kiến bốn thùng SỔ-B: T1 và T2 thuộc lô A, mỗi thùng 10 cuốn; T3 và T4 thuộc lô B, mỗi thùng 8 cuốn. Kho được phép kiểm toàn bộ. Thực đếm T1=10 A, T2=9 A, T3=8 B, T4=9 B. Có một bản gửi lại T2 cùng định danh kết quả. Mọi cuốn quan sát được đều là SỔ-B, không có kết luận chất lượng khác. Chính sách cho nhận lượng khớp ở từng lô, giữ phần ngoài dự kiến riêng và mở hồ sơ chênh; không tự bù lô.

Yêu cầu: lập bảng dự kiến/thực kiểm/chấp nhận trong kế hoạch/phần chờ theo lô; nêu tổng thùng nhận giữ và giải thích vì sao tổng cuốn khớp chưa đóng được chênh. Chỉ rõ bản gửi lại T2 tác động thế nào.

### Bài 2 — Sê ri giống nhau nhưng không cùng một vấn đề

R-2 dự kiến mã M-A có sê ri `001`, `002`; mã M-B có sê ri `001`. Quy tắc nội bộ xác định cá thể bằng mã hàng+sê ri. Ba vật thể được nhìn và đọc nhãn: M-A/001, M-A/001, M-B/001. Vật thể thứ hai của M-A có nhãn còn đọc được nhưng chưa có căn cứ cho biết nhãn đúng hay sai. Hai vật thể M-A/001 thứ nhất và M-B/001 đã được đối chiếu đủ căn cứ bằng dấu nhận diện trực tiếp trong phạm vi được phép cùng hồ sơ gốc; vật thể M-A thứ hai mới có nhãn ngoài và còn xung đột. Kho nhận giữ cả ba vật thể trong phạm vi biên bản, chỉ cho cá thể đủ căn cứ vào sổ nhận; vật thể xung đột được giữ riêng.

Yêu cầu: tách số vật thể, số khóa cá thể đọc được, số cá thể đủ căn cứ và số định danh dự kiến chưa khớp. Nêu hồ sơ cần mở và những kết luận chưa được phép. Nếu người gửi chỉ gửi thư “vật thể trùng thực ra là 002” nhưng chưa có kiểm lại được duyệt, kết quả có đổi không?

### Bài 3 — Kiểm lại khác nhận bổ sung

R-3 dự kiến 25 chiếc N-A, không quản lý lô/sê ri. 08:00 nhận giữ một thùng. 08:20 nhân viên đếm 23 chiếc, được chấp nhận vào sổ nhận lúc 08:30. 09:00 kiểm lại cùng thùng, cùng phần hàng, đếm được 24; quyết định 09:15 xác minh lần đầu đếm sót một chiếc và chọn 24 làm kết quả. 10:00 người gửi bàn giao thêm một chiếc, kho xác nhận nhận bổ sung lúc 10:05. Bản kết quả 08:20 được tải lại lúc 10:10 cùng định danh cũ.

Yêu cầu: lập kết quả tại các mốc 08:40, 09:20 và 10:15; tách quan sát với lượng nhận có hiệu lực. Xác định chênh còn mở mỗi mốc và nêu cách lưu lịch sử không tăng hàng giả. Viết hai tiêu chí nghiệm thu cho việc gửi lại và nhận bổ sung.

### Bài 4 — Ba cấp kiểm và hồ sơ đến sai thứ tự

R-4 dự kiến nhận hai kiện: U1 chứa sáu cuốn SỔ-C lô P; U2 chứa hai đèn M-C có sê ri `01`, `02`. Khóa cá thể là mã hàng+sê ri; mọi mã giữ nguyên chuỗi. Kho được nhận giữ trước, chỉ ghi lượng/cá thể vào sổ sau khi mở kiểm được phép và có quyết định. Cho phép phần đủ căn cứ đi tiếp, vật thể xung đột giữ riêng; chưa có xuất kho trong dữ kiện này.

- 08:00: hai bên xác nhận kho nhận giữ U1 và U2, chưa mở kiểm.
- 08:20: mở kiểm được phép, U1 có năm cuốn đúng lô P; U2 có hai vật thể cùng nhãn M-C/01. Một vật thể được đối chiếu trực tiếp và đủ căn cứ là 01; vật thể còn lại chỉ có nhãn trùng. 08:30: duyệt nhận năm cuốn và một cá thể, vật thể xung đột tiếp tục giữ chờ.
- 09:00: người gửi gửi thư nói vật thể còn lại là 02; chưa có kiểm lại được duyệt.
- 09:20: kiểm trực tiếp theo thẩm quyền và hồ sơ gốc xác nhận vật thể còn lại là 02, quyết định có hiệu lực ngay. Không có hàng mới đi qua cửa ở mốc này.
- 09:40: người gửi giao một túi bổ sung U3 chứa một cuốn SỔ-C lô P; 09:45 kho xác nhận nhận giữ U3, kiểm và chấp nhận cuốn này cho đúng phần thiếu của R-4.
- 09:50: kết quả 08:20 và quyết định 09:20 được tải lại với đúng định danh cũ, nội dung không đổi. Các sự việc và quyết định trước đó đều đã có trong hệ thống trước các mốc báo cáo tương ứng.

Yêu cầu: lập bảng tại 09:10, 09:30 và 10:00 với số kiện/túi nhận giữ, lượng sổ vào sổ nhận, số cá thể đèn được chấp nhận và phần còn chờ. Tách rõ quan sát vật thể với danh tính; giải thích vì sao lần nhận U3 khác quyết định 09:20. Viết ba tiêu chí nghiệm thu cho thư giải trình, tải lại dữ liệu và nhận bổ sung; chỉ rõ hồ sơ nhận, vị trí hoặc phân bổ nào cần được tham chiếu nếu cho hàng đi tiếp.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đối chiếu từng lô, không bù chéo:**

| Lô | Dự kiến | Thực kiểm | Chấp nhận trong kế hoạch | Phần cần xử lý |
|---|---:|---:|---:|---|
| A | 20 cuốn | 19 cuốn | 19 cuốn | Thiếu 1 cuốn A |
| B | 16 cuốn | 17 cuốn | 16 cuốn | 1 cuốn B ngoài lượng dự kiến, giữ chờ quyết định |
| Tổng mã | 36 cuốn | 36 cuốn | 35 cuốn trong kế hoạch | Một thiếu A và một ngoài dự kiến B, không tự bù |

Kho nhận giữ bốn thùng và quan sát 36 cuốn. Tổng thực kiểm khớp 36 không chứng minh phân bố lô đúng. Cần xác minh thừa B và thiếu A, không kết luận đây chắc chắn là cùng một lỗi đóng gói. Bản gửi lại T2 không làm A tăng thêm 9; phải nối về kết quả gốc.

2. **Bài 2 — Phạm vi duy nhất và vật thể chờ xác minh:**

Có ba vật thể, hai khóa đọc được riêng biệt là M-A/001 và M-B/001. Hai cá thể đủ căn cứ khớp dự kiến; một vật thể mang M-A/001 chờ xác minh. M-A/002 là một định danh dự kiến chưa được đối chiếu, không đồng nghĩa đã chứng minh mất một vật thể riêng. Chuỗi `001` xuất hiện ở M-A và M-B không tự là xung đột vì khóa đã quy định gồm mã hàng. Thư giải trình là bằng chứng bổ sung để xử lý, chưa thay kết quả kiểm; chưa được tự ghi M-A/002 vào sổ hoặc tạo sê ri khác.

3. **Bài 3 — Thay căn cứ khác bàn giao thêm hàng:**

| Mốc báo cáo | Lượng nhận có hiệu lực | Chênh so 25 | Căn cứ |
|---|---:|---:|---|
| 08:40 | 23 chiếc | Còn thiếu 2 | Quyết định 08:30 theo kiểm 08:20 |
| 09:20 | 24 chiếc | Còn thiếu 1 | Quyết định 09:15 thay căn cứ, không có hàng bàn giao mới |
| 10:15 | 25 chiếc | Không còn thiếu lượng | 24 theo căn cứ được sửa + 1 nhận bổ sung |

Giữ kết quả 23 ban đầu, quan sát 24 và quyết định sửa, rồi lần bàn giao thêm một chiếc. Không cộng 23+24+1. Tiêu chí gửi lại: cùng định danh kiểm 08:20 đến lúc 10:10 không làm lượng trở về 23 hay tăng thêm 23. Tiêu chí nhận bổ sung: chỉ có thêm một chiếc khi hồ sơ 10:00/10:05 xác nhận bàn giao, đồng thời đóng đúng phần thiếu còn lại; gửi lại cùng hồ sơ bổ sung không nhận thêm lần nữa.

4. **Bài 4 — Giữ ba lớp lượng qua các mốc quyết định:**

| Mốc báo cáo | Đơn vị ngoài kho đã nhận giữ | SỔ-C/P vào sổ nhận | Cá thể M-C được chấp nhận | Phần còn chờ |
|---|---|---:|---|---|
| 09:10 | U1, U2: hai kiện | 5 cuốn | 01: một cá thể | Thiếu 1 cuốn P; một vật thể đèn xung đột, 02 chưa được đối chiếu |
| 09:30 | U1, U2: hai kiện | 5 cuốn | 01, 02: hai cá thể | Còn thiếu 1 cuốn P; xung đột đèn đã có quyết định, giữ lịch sử |
| 10:00 | U1, U2 và túi U3: ba đơn vị ngoài | 6 cuốn | 01, 02: hai cá thể | Hết chênh lượng/định danh trong dữ kiện; chưa tự kết luận đã nhập vị trí hoặc giải phóng sử dụng |

Kho đã quan sát hai vật thể đèn từ 08:20, nhưng đến 09:20 mới có đủ căn cứ nhận cả hai danh tính. Thư 09:00 không phải kiểm trực tiếp hoặc quyết định; nếu nhận ngay 02 từ thư thì sẽ vượt bằng chứng của mốc 09:10. Quyết định 09:20 giải quyết danh tính của vật thể kho đã giữ, không tạo thêm kiện hay đèn. U3 là lần bàn giao mới, thêm một cuốn và một đơn vị bao ngoài; không cộng hai kiện, một túi, sáu cuốn và hai đèn thành một tổng lượng chung.

Ba tiêu chí nghiệm thu có thể ghi: (a) khi chỉ tiếp nhận thư 09:00, số cá thể chấp nhận vẫn là một và hồ sơ xung đột còn mở; (b) gửi lại hai bản 09:50 không cộng thêm năm cuốn, không nhận lại đèn 02 và không hạ kết quả về mốc cũ; (c) nhận bổ sung U3 chỉ tăng một cuốn sau xác nhận 09:45, nối đúng phần thiếu và không viết lại kết quả nhận ban đầu thành sáu. Mọi lệnh đi tiếp phải tham chiếu dòng SỔ-C/P hoặc từng cá thể M-C, quyết định nhận phù hợp, lần bàn giao gốc/bổ sung và điều kiện vị trí/phân bổ tương ứng. Không dùng một cờ “R-4 đủ” để bỏ qua các cổng sau nhận.

</details>

## Câu hỏi tự kiểm tra

1. Nhận giữ một pallet có danh sách 20 kiện con khác gì với kiểm trực tiếp 20 kiện đó?
2. Vì sao hai chuỗi sê ri giống nhau có lúc hợp lệ, có lúc lại là xung đột định danh?
3. Nếu tổng lượng một mã khớp dự kiến nhưng phân bố hai lô sai, đã có thể chốt nhận đủ chưa? Vì sao?
4. Một lần đếm lại được duyệt làm lượng tăng từ 19 lên 20 khác lần nhận bổ sung một cuốn ở điểm nào?
5. Khi kết quả kiểm ngoài tải lên sau kết quả mở kiểm, cần căn cứ gì trước khi thay trạng thái hiện tại?
6. Kho đã kiểm đủ món có đủ căn cứ đóng kết quả giao người nhận và bảng kê COD không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nhận pallet xác nhận đơn vị ngoài và mức kiểm đã thỏa thuận; danh sách con có thể mới là khai báo. Kiểm trực tiếp đòi hỏi đúng quyền, phạm vi mở và bằng chứng đọc/đối chiếu từng kiện, vì cấp ngoài không tự chứng minh mọi cấp bên trong.
2. Phải xét khóa đủ phạm vi, chẳng hạn mã hàng+sê ri theo quy tắc đã chốt. Hai mã hàng khác nhau có cùng chuỗi có thể là hai cá thể hợp lệ; hai vật thể cùng mang một khóa phải giữ cả quan sát và hồ sơ xác minh, không tự xóa một vật thể hoặc tạo cá thể mới.
3. Chưa. Tổng mã chỉ kiểm được tổng lượng, còn quy trình quản lý lô cần đối chiếu từng tổ hợp mã/lô/đơn vị; thiếu lô A và thừa lô B vẫn là hai phần chênh chưa có căn cứ bù chéo.
4. Kiểm lại thay căn cứ là đánh giá lại cùng phần hàng đã giữ; hồ sơ phải giữ hai quan sát và quyết định chọn, chỉ điều chỉnh lượng dẫn xuất đúng chênh. Nhận bổ sung là hàng thực sự được bàn giao thêm, cần một lần nhận và xác nhận mới; không cộng toàn bộ lượng của hai quan sát.
5. Cần đối chiếu định danh sự kiện, thời điểm sự việc, phạm vi kiểm, quan hệ đơn vị ngoài–con và quyết định có thẩm quyền. Thứ tự tiếp nhận dữ liệu chỉ cho biết hệ thống biết lúc nào; bản kiểm ngoài cũ không xóa được kết quả kiểm con hợp lệ đã chốt.
6. Không. Kết quả nhập kho xác nhận phạm vi kiểm nhận; giao cần đúng kiện/lần giao và POD, còn COD cần khoản thu và xác nhận tiền nộp tương ứng. Trong case NT-84, thực thu 550.000 và quỹ nhận 540.000 vẫn còn chênh 10.000 dù kho đã nhận đủ hai kiện.

</details>

## Checklist nghiệm thu

- [ ] Mỗi lượng hoặc tập mã gắn đúng kho, chủ hàng, hồ sơ và lần bàn giao; phần bổ sung có định danh riêng.
- [ ] Dự kiến giữ nguyên phiên bản để đối chiếu, không sửa bằng thực nhận nhằm che chênh lệch.
- [ ] Đơn vị và cấp bao gói đủ rõ; không cộng số kiện với số cuốn, số lô hoặc số cá thể.
- [ ] Kết quả theo lô giữ đủ khóa mã hàng/lô/đơn vị và thể hiện thiếu, ngoài dự kiến riêng.
- [ ] Kiểm cá thể giữ nguyên chuỗi mã, phạm vi duy nhất, số vật thể quan sát và phần xung đột chưa giải quyết.
- [ ] Phân biệt kiểm trực tiếp, suy theo quy cách được phép và kiểm mẫu; phạm vi quyết định không giả làm phạm vi đã quan sát.
- [ ] Quét lặp/gửi lại không tăng lượng; hai vật thể cùng nhãn không bị loại như một bản truyền trùng.
- [ ] Kiểm lại và nhận bổ sung có căn cứ, thời điểm, người duyệt phù hợp; không nhận lại toàn bộ quan sát cũ.
- [ ] Phần giữ chờ có vị trí, người xử lý, hạn/chuyển cấp và điều kiện đi tiếp đúng phạm vi; sửa sai còn truy được lịch sử.
- [ ] Kết quả kiểm kho, giao từng kiện và thu/nộp COD được đối chiếu bằng định danh nhưng nghiệm thu bằng các bằng chứng riêng.

## 9. Điều cần nhớ

Điều cần nhớ: một con số kiểm đếm chỉ dùng được khi đi cùng đối tượng, đơn vị, phạm vi, mức kiểm và thời điểm. Giữ riêng hàng đang cầm giữ, lượng đã quan sát và phần được chấp nhận giúp kho xử lý được cả trường hợp nhận đủ lẫn sai lô, mã trùng, kiểm lại hoặc dữ liệu đến muộn. Khi nối sang giao nhận và COD, tiếp tục giữ cùng nguyên tắc: định danh giúp nối bằng chứng, không thay thế bằng chứng.

## Tài liệu tham khảo

- [GS1 Application Identifiers](https://ref.gs1.org/ai/): tra cứu ý nghĩa SSCC, GTIN, batch/lot và serial cùng các thuộc tính đếm; dùng để phân biệt cấp định danh, không suy số lượng thực nhận chỉ từ nhãn.
- [GS1: How does serialisation differ from unique identification?](https://support.gs1.org/support/solutions/articles/43000734238-how-does-serialisation-differ-from-unique-identification-in-the-gs1-system-/): đối chiếu quan hệ GTIN+sê ri với định danh cá thể và giới hạn của chuỗi sê ri đứng riêng.
- [GS1 EPCIS and CBV Linked Data Model — ObjectEvent](https://ref.gs1.org/epcis/ObjectEvent): tham khảo sự khác nhau giữa danh sách đối tượng cụ thể và lượng ở cấp nhóm khi ghi sự kiện; không thay quy tắc chấp nhận của kho.
- [GS1 EPCIS and CBV Linked Data Model — AggregationEvent](https://ref.gs1.org/epcis/AggregationEvent): tra cứu cách biểu đạt quan hệ đơn vị ngoài–đối tượng con/lượng con để giữ phạm vi gom và tránh đếm kép nhiều cấp.
