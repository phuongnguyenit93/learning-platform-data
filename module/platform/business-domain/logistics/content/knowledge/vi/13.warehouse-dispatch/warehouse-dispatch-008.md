# Phân định thời điểm giảm tồn và thời điểm chuyển trách nhiệm giữ hàng

> **Trọng tâm:** Phân định mốc giảm tồn sổ tại kho xuất với mốc chuyển trách nhiệm giữ từng kiện, kể cả khi hai mốc không được cập nhật cùng lúc. **Nguyên tắc cốt lõi:** Mỗi thay đổi phải gắn đúng lượng, đúng bên nhận giữ và bằng chứng hợp lệ; một lần quét, nhãn “đã xuất” hay trạng thái COD không tự thay thế những căn cứ đó.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt giảm lượng tồn tại một kho với giảm tổng hàng doanh nghiệp sở hữu hoặc ghi nhận khách đã nhận hàng.
2. Xác định mốc chuyển trách nhiệm giữ hàng theo từng kiện và từng phần được chấp nhận.
3. Thiết kế quy tắc xử lý quét trùng, dữ liệu đến muộn, bàn giao thiếu và hoàn trả mà không cộng trừ tồn sai.
4. Viết tiêu chí nghiệm thu kiểm tra được bằng nhật ký quét mã, chứng từ bàn giao, bằng chứng giao hàng và bảng kê COD.
5. Đối soát tồn sổ, lượng khả dụng, lượng bên vận chuyển giữ và chênh tiền mà không dùng điều chỉnh hàng để bù chênh lệch tiền.

## 1. Một kiện rời ô chứa chưa chắc đã rời trách nhiệm của kho

Nhân viên lấy hàng khỏi kệ lúc 15:00, đóng kiện lúc 15:20, đưa ra cửa xuất lúc 15:35, chất lên xe lúc 15:50 và bàn giao cho đơn vị vận chuyển lúc 16:05. Nếu màn hình đều gọi những mốc này là “xuất kho”, các bộ phận có thể cùng nhìn một trạng thái nhưng hiểu năm sự việc khác nhau.

Sai lệch xuất hiện ngay khi một kiện đã chất lên xe nhưng bị tài xế từ chối nhận, máy quét gửi lại bản tin cũ hoặc chứng từ xuất được ghi nhận trước khi hàng thực sự rời kho. Hệ thống có thể báo hết tồn trong khi hàng vẫn ở cửa xuất; hoặc vẫn báo hàng ở kho dù bên vận chuyển đã nhận giữ.

Bài học này phân tích hai quyết định độc lập nhưng cần liên kết bằng bằng chứng:

- **Giảm tồn nào, bao nhiêu, tại mốc nào?** Đây là quy tắc cập nhật sổ lượng hàng theo phạm vi đã chọn.
- **Ai đang được ghi nhận chịu trách nhiệm giữ hàng?** Đây là quy tắc bàn giao giữa các bên, gắn với đối tượng và lượng hàng thực nhận.

Đối với BA logistics, đầu ra cần thiết không phải một nhãn “đã xuất” chung chung. Đầu ra là quy tắc đủ rõ để nhân viên kho, điều phối vận chuyển và người đối soát cùng xác định được một kiện ở đâu, ai đang giữ, sổ nào đã thay đổi và căn cứ nào cho phép thay đổi đó.

> Các quy tắc và số liệu trong tình huống dưới đây là giả định phục vụ phân tích nghiệp vụ. “Trách nhiệm giữ hàng” là trách nhiệm vận hành được các bên quy định trong quy trình và thỏa thuận. Không tự suy ra thời điểm chuyển quyền sở hữu, rủi ro pháp lý, ghi nhận doanh thu hoặc nghĩa vụ bồi thường từ một lần quét mã.

## 2. Tách đúng đối tượng trước khi chọn mốc

### 2.1. Đơn hàng, kiện hàng, vận đơn và lần giao

| Đối tượng | Câu hỏi mà đối tượng trả lời | Ý nghĩa khi giảm tồn hoặc chuyển trách nhiệm |
|---|---|---|
| Đơn hàng | Khách yêu cầu những mặt hàng và số lượng nào? | Là nguồn nhu cầu; không chứng minh toàn bộ lượng đã rời kho |
| Dòng hàng | SKU, lô, đơn vị tính và lượng phải thực hiện là gì? | Là căn cứ quy đổi từ kiện sang lượng được trừ ở sổ tồn |
| Kiện hàng | Đơn vị vật lý được đóng gói, dán mã và bàn giao là gì? | Là đối tượng kiểm đếm và xác nhận nhận giữ; cần biết thành phần |
| Vận đơn | Hồ sơ vận chuyển nào theo dõi các kiện và dịch vụ vận chuyển? | Có thể bao nhiều kiện; một trạng thái tổng hợp không thay thế kết quả từng kiện |
| Chuyến hoặc đợt bàn giao | Những kiện nào được đề nghị giao cho bên nào trong một lần? | Chứa bảng kê dự kiến, lượng thực nhận, từ chối và chứng cứ hai bên |
| Lần giao cho người nhận | Một lần tiếp cận khách có kết quả gì? | Có thể thất bại, thành công một phần hoặc thành công; không phải lần xuất kho mới |

Một đơn có ba kiện không đồng nghĩa ba kiện được nhận cùng lúc. Một vận đơn có hai lần giao không có nghĩa kho giảm tồn hai lần. Một kiện đổi nhãn sau khi đóng gói lại phải có liên kết từ mã cũ sang mã mới để tránh coi cả hai mã là hai lượng hàng độc lập.

### 2.2. Quyết định lượng theo thành phần đã chốt

Bảng kê bàn giao ghi “nhận 2 kiện” chưa đủ để giảm tồn theo SKU nếu mỗi kiện có thành phần khác nhau. Cần có phiên bản nội dung kiện đã chốt tại lúc bàn giao: mã kiện, SKU, lượng, đơn vị tính và thông tin lô hoặc số sê-ri nếu phạm vi vận hành yêu cầu.

Ví dụ, kiện `K-A` chứa 4 sản phẩm X, kiện `K-B` chứa 2 sản phẩm X và 1 sản phẩm Y. Chấp nhận cả hai làm lượng xuất là X = 6, Y = 1, không phải “2 sản phẩm”. Nếu mở `K-B` để bỏ bớt hàng, phải chốt lại phiên bản thành phần rồi mới xác nhận lượng thực giao.

Điểm phân tích quan trọng là đơn vị nào được phép nhận một phần:

- Nếu kiện niêm phong là đơn vị bàn giao nguyên kiện, bên vận chuyển nhận hoặc từ chối cả kiện. Không ghi “nhận nửa kiện” trong khi chưa có kiểm đếm và xử lý niêm phong.
- Nếu quy trình cho phép bàn giao theo dòng hàng, phải có lượng chấp nhận từng dòng, lượng còn lại và bằng chứng kiểm đếm tương ứng.
- Nếu cần tách kiện, mã kiện con và quan hệ với kiện gốc phải được xác lập trước khi tiếp tục. Không vừa ghi nhận nguyên kiện gốc vừa ghi nhận các kiện con như lượng tăng thêm.

## 3. “Tồn” phải có phạm vi, không chỉ có một con số

### 3.1. Sáu thông tin thường bị trộn lẫn

| Thông tin | Phạm vi và cách hiểu | Ví dụ tại cửa xuất |
|---|---|---|
| Hàng hiện diện vật lý tại kho | Hàng thực tế còn nằm trong ranh giới kiểm soát vật lý được quy định | Kiện ở khu chờ xuất vẫn có thể đang trong kho |
| Tồn sổ của kho | Lượng đã được hệ thống ghi nhận thuộc kho đó theo quy tắc ghi sổ | Có thể tạm khác kiểm đếm vì sự kiện chưa đồng bộ |
| Lượng khả dụng để cấp cho nhu cầu mới | Phần được phép phân bổ, sau các loại giữ chỗ và chặn liên quan | Hàng đã giữ cho đơn chưa xuất không được bán thêm |
| Lượng đang được một bên nhận giữ | Lượng có căn cứ giao nhận với bên kho, vận chuyển hoặc điểm trung chuyển | Kiện được nhà vận chuyển ký nhận có thể còn đứng tại cửa kho |
| Hàng của doanh nghiệp đang ở ngoài kho | Phạm vi hàng thuộc doanh nghiệp nhưng được bên khác giữ, theo chính sách liên quan | Hàng đang vận chuyển không mặc nhiên mất khỏi tổng hàng sở hữu |
| Lượng khách đã nhận | Lượng có kết quả giao phù hợp và bằng chứng giao hàng được chấp nhận | Bàn giao cho tài xế chưa chứng minh khách đã nhận |

Không dùng một phép trừ cho mọi cột. Việc chuyển 8 sản phẩm từ kho A sang bên vận chuyển có thể giảm tồn sổ tại kho A nhưng tăng lượng theo dõi đang vận chuyển. Tổng trong một phạm vi rộng hơn chưa nhất thiết giảm. Việc ghi nhận giao khách là một sự kiện sau đó và cần bằng chứng khác.

Trong các phần tiếp theo, **“giảm tồn kho” là giảm tồn sổ của kho xuất theo số lượng vật tư/hàng hóa, không phải bút toán doanh thu hay kết luận về quyền sở hữu**.

### 3.2. Một phép tính nhỏ để tránh trừ hai lần

Giả sử kho có 100 sản phẩm X, không có tồn chặn ban đầu. Đơn O cần 12 sản phẩm và đã được giữ chỗ đầy đủ:

| Mốc | Tồn sổ tại kho | Đã giữ cho đơn, còn ở kho | Khả dụng cho nhu cầu mới |
|---|---:|---:|---:|
| Trước giữ chỗ | 100 | 0 | 100 |
| Giữ chỗ 12 | 100 | 12 | 88 |
| Lấy và đóng gói đủ 12, vẫn trong kho | 100 | 12 | 88 |
| Bàn giao hợp lệ 8, đã ghi giảm tồn 8 | 92 | 4 | 88 |

Trong mô hình đơn giản này, lượng giữ chỗ được giải phóng tương ứng với lượng đã xuất. Không giữ nguyên số 12 rồi tiếp tục lấy 92 trừ 12, vì khi đó 8 sản phẩm đã xuất bị loại khỏi khả dụng lần thứ hai.

Khi có hàng chặn, phải quy định các nhóm có loại trừ nhau không. Một sản phẩm vừa gắn cờ “đang giữ cho đơn” vừa gắn cờ “cần kiểm tra” không có nghĩa được trừ hai lần. Công thức phải dựa trên các tập lượng không chồng lấn hoặc phép hợp đã loại trùng, không cộng cơ học mọi bộ đếm trên màn hình.

## 4. Hai mốc có thể trùng nhau nhưng không được coi là một

### 4.1. Mốc giảm tồn là một lựa chọn nghiệp vụ cần đặt tên

Có thể gặp các cách tổ chức sau. Đây là các mô hình phân tích, không phải quy tắc áp dụng bắt buộc cho mọi kho.

| Mô hình | Mốc ghi giảm tồn kho xuất | Điều phải kiểm soát |
|---|---|---|
| Ghi giảm khi bên vận chuyển chấp nhận bàn giao | Căn cứ lượng được chấp nhận trên giao nhận hợp lệ | Chứng cứ nhận giữ, lượng từ chối, sự kiện đến muộn |
| Ghi giảm khi hoàn tất xác nhận xuất nội bộ | Sau bước phê duyệt xuất mà quy trình chọn | Hàng đã ghi xuất nhưng còn ở cửa xuất phải có vị trí và người giữ rõ ràng |
| Chuyển sang khu/sổ chờ giao trước, sau đó ghi giảm khi rời kho | Có hai bước: di chuyển nội bộ và xuất ra ngoài | Không biến di chuyển nội bộ thành xuất lần một rồi lại trừ khi bàn giao |
| Ghi giảm theo xác nhận hàng vượt điểm kiểm soát được quy định | Theo sự kiện rời cổng hoặc điểm kiểm soát | Quét cổng phải phân biệt chiều đi, đúng kiện, đúng chuyến và có căn cứ bên nhận |

Một hệ thống có thể tách xác nhận chuyến hàng khỏi ghi sổ lượng. Ví dụ, tài liệu chính thức của Microsoft lưu ý rằng xác nhận shipment không tự đồng nghĩa với posting trong tình huống được mô tả. Vì vậy BA phải xác minh tác động thực tế của từng thao tác, không suy từ tên nút bấm. [Microsoft: Warehouse handling of outbound loads](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/outbound-load-handling).

Bất kể chọn mốc nào, bản đặc tả phải ghi đủ: sổ bị tác động, lượng và đơn vị tính, điều kiện trước, sự kiện kích hoạt, bằng chứng, bên được quyền xác nhận, quy tắc xử lý lỗi và quy tắc đảo hoặc điều chỉnh.

### 4.2. Mốc chuyển trách nhiệm giữ hàng là một quyết định khác

Không mặc định tài xế quét mã là đã nhận giữ. Lần quét có thể chỉ để đếm, kiểm tuyến, xác minh nhãn hoặc ghi nhận đề nghị bàn giao. Mốc chuyển trách nhiệm phải dựa trên ý nghĩa đã được thống nhất của hành vi đó.

Ví dụ về một quy tắc đủ rõ:

> Bên vận chuyển được ghi nhận nhận giữ từng kiện khi người có quyền nhận của bên đó xác nhận chấp nhận kiện trong đợt bàn giao đã định danh; mã kiện khớp bảng kê, điều kiện kiểm đếm/niêm phong đáp ứng quy trình và bằng chứng giao nhận được lưu. Những kiện bị từ chối hoặc chưa xác định kết quả vẫn do kho giữ, trừ khi có biên bản ngoại lệ được phê duyệt quy định khác.

Nếu xe đã nhận giữ nhưng vẫn chờ tại sân kho, hai thông tin có thể đồng thời đúng: vị trí vật lý là sân kho, bên nhận giữ là đơn vị vận chuyển. Nếu quy trình còn quy định kho chịu trách nhiệm cho đến lúc xe qua cổng, phải thể hiện đúng mốc đó thay vì dùng quy tắc minh họa trên. Cần phân biệt việc xác định người giữ trong hệ thống với việc giải quyết tranh chấp trách nhiệm sau sự cố.

### 4.3. Phát biểu quy tắc không đủ và quy tắc kiểm tra được

| Phát biểu mơ hồ | Vấn đề | Cách phát biểu có thể nghiệm thu |
|---|---|---|
| “Xuất là trừ tồn” | Không rõ xuất ở bước nào và sổ nào | “Khi kiện được chấp nhận trong bàn giao hợp lệ, giảm tồn kho xuất theo thành phần kiện đã chốt” |
| “Tài xế quét thì tài xế chịu” | Chưa rõ mục đích quét, quyền và xác nhận | “Chỉ thao tác chấp nhận nhận giữ của người được phân quyền, có đợt bàn giao và chứng cứ, mới đổi bên giữ” |
| “Đủ vận đơn thì hoàn tất” | Có thể bỏ sót kiện hoặc nhận một phần | “Đợt giao đóng khi từng kiện có kết quả nhận hoặc từ chối; trạng thái tổng hợp thể hiện phần chưa giao” |
| “Lỗi thì trả tồn” | Dễ cộng hàng chưa về | “Chỉ nhập lại theo lượng thực nhận về kho; trạng thái khả dụng còn phụ thuộc kiểm tra và phê duyệt” |

## 5. Mô hình trạng thái tách riêng ba trục

### 5.1. Ba trục tối thiểu

Không buộc mọi thông tin vào chuỗi duy nhất `MỚI → ĐÃ XUẤT → ĐÃ GIAO`. Nên xác định ít nhất ba trục dưới đây ở mức phù hợp với hệ thống:

1. **Tiến độ thực hiện kho:** đã giữ chỗ, đã lấy, đã đóng, chờ bàn giao, nhận một phần, hoàn tất phần xuất, có ngoại lệ.
2. **Người giữ và vị trí:** kho xuất, bên vận chuyển, kho trung chuyển, người nhận, chưa xác minh; kèm vị trí quan sát gần nhất.
3. **Ghi sổ lượng:** chưa ghi giảm, đã ghi giảm một phần, đã ghi giảm đủ, chờ đồng bộ, có điều chỉnh liên kết.

“Chưa xác minh” là khoảng trống bằng chứng phải xử lý, không phải một bên được nhận trách nhiệm thay cho kho hoặc nhà vận chuyển.

Quy trình sau minh họa mô hình **giảm tồn khi chấp nhận bàn giao**, với kiện nguyên vẹn là đơn vị nhận:

```mermaid
flowchart TD
    A["Kiện đã đóng và chốt thành phần"] --> B["Đưa đến khu chờ xuất"]
    B --> C["Tạo đề nghị bàn giao theo kiện"]
    C --> D{"Bên nhận chấp nhận?"}
    D -->|"Không"| E["Kho tiếp tục giữ kiện"]
    E --> F["Ghi lý do và xử lý ngoại lệ"]
    D -->|"Có"| G["Lưu chứng cứ nhận giữ hợp lệ"]
    G --> H["Ghi nhận bên vận chuyển giữ"]
    H --> I{"Lượng đã được ghi giảm?"}
    I -->|"Chưa"| J["Ghi giảm đúng lượng của kiện"]
    I -->|"Rồi"| K["Trả kết quả cũ, không trừ thêm"]
    J --> L["Đối chiếu nhận giữ và sổ lượng"]
    K --> L
    L --> M["Theo dõi vận chuyển và giao khách"]
    F --> N["Giữ lại, sửa kiện hoặc lập đợt mới"]
```

Sơ đồ thể hiện quyết định nghiệp vụ, không bắt buộc các hệ thống phải cập nhật đồng thời trong cùng một ứng dụng. Nếu bên nhận giữ đã được xác nhận nhưng ERP chưa ghi giảm, phải có trạng thái “chờ ghi sổ” và đối soát, không làm mất sự kiện đã xảy ra.

### 5.2. Bảng quyết định theo chính sách minh họa

| Sự kiện đã được xác minh | Giảm tồn kho xuất? | Đổi bên nhận giữ? | Việc còn phải theo dõi |
|---|---|---|---|
| Giữ chỗ cho đơn | Không | Không | Khả dụng và hạn giữ chỗ |
| Quét lấy hàng khỏi kệ | Không | Không ra ngoài kho | Lượng lấy đúng, vị trí mới |
| Hoàn tất đóng gói | Không | Không | Phiên bản thành phần và niêm phong |
| Chất kiện lên xe nhưng chưa chấp nhận | Không | Chưa theo chính sách này | Ai kiểm soát khu vực, xử lý kiện bị từ chối |
| Chấp nhận hợp lệ từng kiện | Có, đúng lượng chưa ghi giảm | Có | Bằng chứng, trạng thái ghi sổ và đối soát |
| Bản tin chấp nhận được gửi lại | Không lần hai | Không tạo lượt chuyển mới | Liên kết bản tin trùng với kết quả gốc |
| Xe qua cổng sau bàn giao hợp lệ | Không lần nữa | Không tự chuyển sang một bên mới | Vị trí, chuyến và giờ rời cổng |
| Giao khách thành công một phần | Không xuất kho lần nữa | Chuyển lượng được khách nhận theo quy trình giao | POD, hàng còn bên giao và COD hợp lệ |
| Khách từ chối, kiện đang quay đầu | Không tự nhập lại | Vẫn theo người đang giữ thực tế | Lộ trình hoàn và chứng cứ bàn giao tiếp theo |
| Kho nhận lại hàng hoàn | Ghi nhận nhập lại đúng phạm vi đã chọn | Kho nhận giữ lượng thực nhận | Kiểm tra, cách ly và khả dụng để cấp tiếp |

Bằng chứng giao hàng, thường gọi là POD, phục vụ xác nhận kết quả giao khách. Biên bản bàn giao từ kho cho nhà vận chuyển phục vụ một điểm chuyển giữ khác. Hai loại bằng chứng không thay thế nhau.

## 6. Dữ liệu tối thiểu để một mốc có thể kiểm chứng

### 6.1. Một sự kiện phải cho biết “ai nhận cái gì từ ai”

Nhật ký “quét thành công” thiếu ngữ cảnh không đủ để giải thích chênh lệch tồn. Với sự kiện nhận bàn giao, nên xác định các nhóm thông tin sau:

| Nhóm | Thông tin cần có | Lý do nghiệp vụ |
|---|---|---|
| Định danh | Mã sự kiện, mã đợt giao, mã kiện, phiên bản thành phần | Phân biệt sự kiện mới với gửi lại, biết đúng lượng |
| Quan hệ | Mã đơn, vận đơn, chuyến nếu có | Truy về nhu cầu và tuyến thực hiện nhưng không dùng làm lượng thay thế |
| Kết quả | Chấp nhận, từ chối hoặc chưa xác định; lượng và đơn vị tương ứng | Không suy “đã quét” thành “đã nhận” |
| Các bên | Bên giao, bên nhận, người thao tác, quyền thao tác | Xác định ai được xác nhận nhận giữ |
| Không gian | Kho, cửa xuất, vị trí hoặc điểm kiểm soát | Phân biệt lấy hàng, bàn giao và qua cổng |
| Thời gian | Thời điểm xảy ra, thời điểm hệ thống nhận, thời điểm ghi sổ | Giải thích dữ liệu offline và độ trễ cập nhật |
| Bằng chứng | Tham chiếu bảng kê, xác nhận nhận, niêm phong, ảnh hoặc biên bản theo quy trình | Căn cứ kiểm chứng và giải quyết ngoại lệ |
| Ghi sổ | Mã bút ghi lượng, lượng đã ghi, trạng thái thành công/chờ/lỗi | Chống trừ lặp và đối chiếu WMS với hệ thống nhận dữ liệu |
| Điều chỉnh | Sự kiện gốc bị sửa, nguyên nhân, người duyệt và lượng điều chỉnh | Không xóa dấu vết sai sót |

Không thu thập ảnh hoặc thông tin cá nhân chỉ vì “có thể cần”. Chọn đúng bằng chứng phục vụ quy trình và giới hạn quyền xem, thời gian lưu theo yêu cầu áp dụng của tổ chức.

### 6.2. Thời điểm xảy ra khác thời điểm nhận dữ liệu

GS1 EPCIS phân biệt thời gian sự kiện với thời gian sự kiện được ghi vào kho dữ liệu EPCIS; trường `recordTime` không phải thời gian xảy ra ngoài thực tế. Cách phân biệt này hữu ích khi phân tích máy quét mất kết nối và bản tin đến muộn. Xem mục 7.4.1 của [GS1 EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/).

Trong đặc tả nội bộ, nên đặt tên rõ:

- `occurredAt`: thời điểm được khai báo là hành vi bàn giao xảy ra, kèm múi giờ và nguồn đồng hồ.
- `receivedAt`: thời điểm hệ thống trung tâm tiếp nhận bản tin.
- `postedAt`: thời điểm sổ lượng được cập nhật thành công.

Đây là tên minh họa, không phải yêu cầu triển khai đúng tên trường EPCIS. Nếu nhân viên sửa tay giờ xảy ra hoặc đồng hồ thiết bị sai, cần lưu nguồn và kiểm tra ngoại lệ. Không tin tuyệt đối vào thời gian do thiết bị gửi chỉ để ép thứ tự lịch sử cho đẹp.

Một sự kiện nhận lúc 17:00 có thể xác nhận bàn giao lúc 16:10. Báo cáo cần nói rõ đang thể hiện thời điểm xảy ra hay thời điểm đã biết. Không âm thầm làm lại số liệu chốt ca đã phê duyệt mà không có phiên bản hoặc ghi chú điều chỉnh.

## 7. Chống trừ lặp và xử lý sai thứ tự theo ý nghĩa nghiệp vụ

### 7.1. Trùng bản tin khác với một lần bàn giao mới

Cần phân biệt ba trường hợp:

1. **Cùng sự kiện được gửi lại:** mất phản hồi khiến máy quét gửi lại cùng mã sự kiện. Hệ thống trả kết quả đã có; không sinh lần giảm tồn mới.
2. **Hai sự kiện khác mã nhưng cùng xác nhận một lần nhận:** nhân viên bấm hai lần hoặc hai thiết bị cùng quét. Cần kiểm tra định danh đợt bàn giao, kiện và hiệu lực nhận giữ để không ghi hai lần cho cùng lượng.
3. **Bàn giao mới có thật:** kiện đã được trả về hợp lệ, sau đó xuất lần nữa trong đợt khác. Không được chặn chỉ vì mã kiện từng xuất; phải kiểm tra chuỗi nhận trả và phần lượng đang còn đủ điều kiện.

Ví dụ khóa nghiệp vụ để rà soát là “đợt bàn giao + mã kiện + loại chấp nhận + phiên bản nội dung”. Thiết kế cụ thể phụ thuộc quy trình có cho nhận một phần, mở lại đợt và đổi nhãn hay không. Chỉ dùng mã vận đơn làm khóa là quá rộng; chỉ dùng mã kiện cho mọi thời gian lại có thể chặn nhầm lần xuất lại hợp lệ.

Bất biến cần giữ là: **cùng một lượng hàng trong cùng một lần xuất hợp lệ không được bị ghi giảm ròng nhiều lần chỉ vì có nhiều bản tin**. Việc lưu mọi lần quan sát quét mã không có nghĩa mọi quan sát đều tạo biến động tồn.

### 7.2. Sự kiện đến sau không được làm lùi trạng thái một cách máy móc

Nếu trung tâm đã nhận chấp nhận bàn giao, rồi nhận muộn sự kiện “đã đóng gói”, không được đổi người giữ trở lại kho. Sự kiện đóng gói vẫn được lưu như lịch sử trước bàn giao, nếu nội dung nhất quán. Nếu nó khai báo mở lại kiện sau bàn giao, đó là mâu thuẫn cần xác minh chứ không chỉ là thông báo cũ.

Nếu nhận thông báo nhà vận chuyển đã nhận kiện nhưng thiếu bảng kê hoặc không tìm thấy phiên bản nội dung, cần lưu thông tin vào hàng đợi ngoại lệ. Không tự động tạo kiện rỗng để hoàn tất, cũng không tự bác bỏ sự việc vật lý nếu có dấu hiệu đã giao thật. Người phụ trách phải xác minh chứng cứ và quyết định theo quyền đã định.

### 7.3. Mất kết nối không làm biến mất trách nhiệm vận hành

Nếu nghiệp vụ cho phép bàn giao offline, phải có cơ chế được chấp thuận để hai bên xác nhận tại hiện trường: danh sách kiện, người giao/nhận, thời điểm, dấu hiệu niêm phong và tài liệu tham chiếu. Trên máy quét cần phân biệt “đã ghi cục bộ” với “trung tâm đã nhận” và “sổ lượng đã ghi”.

Nếu nghiệp vụ không cho bàn giao offline, kho cần quy trình giữ hàng hoặc phê duyệt ngoại lệ; không để nhân viên tự tạo thói quen đưa xe đi rồi nhập bù không chứng cứ.

Điểm quan trọng là tránh cấp lại lượng đã giao nhưng chưa đồng bộ. Hàng vẫn được giữ chỗ hoặc khóa xuất tiếp cho đến khi xử lý xong. Đồng thời phải có người theo dõi các bản tin chờ gửi, không coi biểu tượng “đã quét” trên máy cầm tay là bằng chứng trung tâm đã ghi sổ.

## 8. Ví dụ hoàn chỉnh: ba kiện, hai kiện được nhận, một kiện bị giữ lại

### 8.1. Dữ kiện và chính sách áp dụng

Kho W có 100 sản phẩm X. Đơn O-240 cần 12 sản phẩm, giá thu hộ được duyệt là 100.000 đồng/sản phẩm, không có phí vận chuyển hoặc giảm giá trong ví dụ. Tổng kế hoạch COD ban đầu là 1.200.000 đồng.

Kho giữ chỗ 12 sản phẩm và đóng thành ba kiện:

| Kiện | Thành phần | COD kế hoạch phân bổ | Vận đơn |
|---|---:|---:|---|
| K1 | 4 sản phẩm X | 400.000 đồng | WB-240 |
| K2 | 4 sản phẩm X | 400.000 đồng | WB-240 |
| K3 | 4 sản phẩm X | 400.000 đồng | WB-240 |

Chính sách giả định:

- Giảm tồn W khi bên vận chuyển chấp nhận nhận giữ từng kiện, dựa trên chứng cứ hợp lệ.
- Cho phép bàn giao offline bằng xác nhận tại hiện trường theo mẫu đã duyệt; máy quét phải gửi lại cùng định danh sự kiện.
- Kiện bị từ chối không được giảm tồn. Nếu cần kiểm tra, vẫn bị giữ khỏi khả dụng cho nhu cầu mới.
- Việc rời cổng và giao khách chỉ cập nhật trục tương ứng, không lặp lại xuất kho.

### 8.2. Diễn biến thực tế và dữ liệu trung tâm nhìn thấy

| Mốc xảy ra | Sự việc thực tế | Trung tâm nhận dữ liệu | Kết luận nghiệp vụ |
|---|---|---|---|
| 16:10 | Bên vận chuyển nhận K1, chứng cứ hợp lệ | 16:10 | Xuất 4, bên vận chuyển giữ K1 |
| 16:12 | Bên vận chuyển nhận K2 bằng xác nhận offline hợp lệ | 16:45 | Vật lý đã giao 4; trung tâm còn chờ thông tin |
| 16:13 | Bên vận chuyển từ chối K3 do bao bì rách; K3 ở lại kho | 16:13 | Không xuất K3, kho tiếp tục giữ |
| 16:15 | Xe chở K1 và K2 ra cổng | 17:00 | Mốc di chuyển; không tạo xuất lần hai |
| 16:40 | Máy quét gửi lại sự kiện nhận K1 | 16:40 | Gửi lại, không trừ thêm 4 |
| 16:45 | Bản tin K2 đến, khớp chứng cứ và phiên bản thành phần | 16:45 | Ghi giảm bổ sung 4 và hết trạng thái chờ |

Tại 16:20, hàng thực tế trong W là 92 sản phẩm, nhưng sổ trung tâm mới giảm K1 nên còn 96. Đây là chênh lệch 4 có nguyên nhân chờ đồng bộ K2, chưa phải kết luận kho thất thoát 4. Cần đối chiếu chứng cứ offline và xử lý bản tin, không tạo phiếu xuất thủ công không liên kết rồi để bản tin K2 tiếp tục trừ thêm.

Nếu chứng cứ offline không đáp ứng chính sách, không được tự kết luận mốc 16:12 đã hợp lệ. Khi đó phải ghi ngoại lệ thiếu bằng chứng và xác minh. Số liệu trong bảng giả định chứng cứ đã đầy đủ để tập trung vào độ trễ truyền dữ liệu.

### 8.3. Số lượng đúng sau khi đồng bộ

Sau khi sự kiện K2 được ghi sổ thành công:

- Tồn sổ W: `100 − 4 − 4 = 92` sản phẩm.
- Bên vận chuyển đang giữ: 8 sản phẩm trong K1 và K2.
- K3: 4 sản phẩm vẫn ở W, chưa giảm tồn.
- Trong W còn 88 sản phẩm khả dụng và 4 sản phẩm K3 đang giữ cho đơn/chờ xử lý.
- Vận đơn WB-240 thể hiện bàn giao 2/3 kiện, không được gọi là đã bàn giao đủ 12 sản phẩm.
- COD mới chỉ là kế hoạch thu theo phần hàng có thể giao; chưa có khoản nào được coi là đã thu từ khách chỉ vì xe rời kho.

Bản tin qua cổng lúc 17:00 bổ sung lịch sử di chuyển, không biến tồn thành 84. Bản tin nhận K1 gửi lại cũng không biến tồn thành 88. Cả hai đều không phải lần xuất lượng mới.

### 8.4. Xử lý K3 không được làm tăng tồn giả

Điều phối quyết định hủy phần thực hiện K3 và chuyển 4 sản phẩm vào chờ kiểm tra bao bì. Đây là chuyển từ nhóm giữ cho đơn sang nhóm chặn chất lượng trong W, không phải nhập 4 từ ngoài kho. Tồn sổ W vẫn 92, khả dụng vẫn 88, lượng chặn là 4.

Sau khi kiểm tra đạt và cho phép cấp cho đơn khác, 4 được chuyển sang khả dụng. Khi đó tồn W vẫn 92 và khả dụng là 92. Không cộng tồn thành 96 vì hàng chưa từng được ghi xuất hoặc rời trách nhiệm kho.

Nếu quy trình chỉ thay bao bì để giao tiếp, có thể giữ nhu cầu còn lại và lập phiên bản kiện/đợt giao phù hợp. Dù chọn cách nào, phải bảo toàn quan hệ với K3 cũ và không tạo thêm 4 sản phẩm trên sổ.

### 8.5. Giao một phần và COD là bài toán nối tiếp, không phải xuất kho lần nữa

Giả sử sau đó K1 giao đủ 4 sản phẩm. K2 được phép mở để giao một phần theo quy trình đã thỏa thuận: khách nhận 2, từ chối 2. Có phê duyệt cập nhật khoản thu của phần K2 được nhận còn 200.000 đồng và bằng chứng giao ghi rõ lượng nhận, lượng từ chối; 2 sản phẩm còn lại được định danh để hoàn. Đây không phải quyền mặc định của tài xế với mọi kiện.

Kết quả:

| Chỉ tiêu | Giá trị | Bằng chứng chính |
|---|---:|---|
| Lượng đã xuất W trước đó | 8 sản phẩm | Bàn giao K1, K2 và ghi sổ xuất |
| Lượng khách thực nhận | 6 sản phẩm | POD của K1 và lần giao một phần K2 |
| Lượng đang hoàn | 2 sản phẩm | Kết quả từ chối và hồ sơ luồng hoàn |
| Khoản cần thu được duyệt cho phần đã giao | 600.000 đồng | Quy tắc giá và phê duyệt điều chỉnh theo phần giao |
| Tiền thực thu có chứng cứ | 600.000 đồng | Ghi nhận thu gắn với lần giao |
| Tiền nộp về theo bảng kê | 580.000 đồng | Bảng kê và bằng chứng nộp tiền |
| Chênh lệch cần đối soát | 20.000 đồng | So sánh thu thực tế với tiền nộp |

Không nhập lại 2 sản phẩm chỉ vì khách từ chối; lúc đó hàng chưa về W. Không nhập lại hàng do thiếu 20.000 đồng; đó là chênh lệch tiền. Không tự suy khách còn nợ 20.000 đồng nếu bằng chứng cho thấy đã thu đủ 600.000 đồng.

Khi W thực nhận 2 sản phẩm hoàn, sổ lượng tăng từ 92 lên 94 theo chính sách nhập hoàn; ban đầu có thể là 92 khả dụng và 2 chặn kiểm tra. Khi 2 đạt kiểm tra, khả dụng thành 94. Tổng cuối cùng là 94 tại W và 6 đã được khách nhận, khớp 100 ban đầu. Phần đơn chưa được thực hiện và nghĩa vụ thu còn lại phải đóng hoặc tiếp tục theo quyết định đơn hàng được duyệt, không suy ra chỉ từ trạng thái “vận đơn hoàn”.

### 8.6. Sản phẩm đầu ra: bảng nghiệm thu đầu-cuối

BA có thể bàn giao bảng dưới đây cùng dữ kiện ở 8.1 và chuỗi sự kiện ở 8.2. Mỗi dòng xác định điều kiện, kích hoạt và kết quả để đối chiếu sổ lượng với bằng chứng; không cần suy từ tên trạng thái tổng hợp.

| Mã | Given — Điều kiện | When — Sự kiện kiểm tra | Then — Kết quả phải quan sát được |
|---|---|---|---|
| AC-W1 | W có 100 X, giữ chỗ 12; K1/K2/K3 mỗi kiện 4, thành phần đã chốt | Người có quyền chấp nhận K1 với chứng cứ hợp lệ | Tồn sổ W = 96; giữ chỗ còn 8; khả dụng = 88; bên vận chuyển giữ K1; ghi sổ liên kết lần chấp nhận |
| AC-W2 | K2 được nhận offline hợp lệ; K3 bị từ chối và ở lại W | Kiểm tra lúc 16:20 trước khi K2 đồng bộ | Vật lý W = 92; sổ trung tâm = 96; 4 X của K2 có ngoại lệ chờ đồng bộ, không được cấp lại; K3 vẫn do W giữ |
| AC-W3 | K1 đã ghi giảm; sự kiện K2 đủ chứng cứ đến trung tâm | Nhận lại K1 lúc 16:40, nhận K2 lúc 16:45, rồi nhận bản tin qua cổng lúc 17:00 | Chỉ K2 tạo thêm xuất 4; sổ W = 92; khả dụng = 88; K1 gửi lại và bản tin qua cổng không làm giảm thêm; vận đơn chỉ bàn giao 2/3 kiện |
| AC-W4 | K3 chưa từng xuất, đang giữ cho đơn | Hủy phần K3, chuyển 4 X sang kiểm tra rồi duyệt đạt | Tồn sổ vẫn 92 ở cả hai bước; khả dụng ban đầu vẫn 88 rồi tăng thành 92; không sinh nhập hoàn cho K3 |
| AC-W5 | Đã xuất 8 X; khách nhận 6, từ chối 2; khoản thu được duyệt và thực thu đều 600.000 đồng | Nhận POD giao một phần và bảng kê nộp 580.000 đồng | Không xuất lại hoặc nhập lại hàng; 2 X còn trong luồng hoàn; mở chênh tiền 20.000 đồng gắn chứng cứ thu/nộp, không mặc định khách còn nợ |
| AC-W6 | Hai X hoàn vẫn do bên giao giữ, W chưa nhận; khả dụng W đang là 92 sau xử lý K3 | W kiểm đếm nhận đủ 2 X, rồi xác nhận kiểm tra đạt | Lúc thực nhận: tồn W = 94, khả dụng = 92, chặn kiểm tra = 2; sau duyệt đạt: khả dụng = 94; chuỗi bàn giao và phiếu nhập hoàn liên kết với lần xuất gốc |

### 8.7. Vì sao chọn thiết kế này?

1. **Tách mốc vật lý, nhận giữ và ghi sổ:** AC-W2 giữ lại chênh lệch có giải thích thay vì tạo phiếu xuất tay để ép khớp. Nhờ đó bản tin K2 đến muộn có thể hoàn tất đúng lần xuất gốc mà không trừ hai lần.
2. **Chấp nhận theo kiện, tính lượng theo phiên bản thành phần:** 2/3 kiện được nhận tương ứng 8 X, không phải toàn bộ 12 X của đơn. Thiết kế này chỉ ra rõ K3 còn tại W và ngăn trạng thái vận đơn che phần chưa bàn giao.
3. **Tách nhóm lượng tồn và nhóm số tiền:** K3 chuyển từ giữ chỗ sang chặn rồi khả dụng không làm đổi tồn sổ; chênh nộp COD 20.000 đồng cũng không làm đổi hàng. Mỗi ngoại lệ được giao đúng người xử lý thay vì bù trừ chéo.
4. **Chỉ nhập hoàn khi thực nhận:** AC-W6 làm rõ mốc W nhận giữ trở lại và mốc hàng đủ chất lượng để cấp mới là hai quyết định. Ngoại lệ nếu chỉ thực nhận 1/2 X: nhập 1, để thiếu 1 mở đối soát với bên giao; không dùng thông báo “hoàn 2” để đóng hồ sơ.

Nếu chứng cứ K2 thiếu chữ ký/xác nhận bắt buộc theo chính sách giả định, AC-W2 và AC-W3 không được dùng để tự phê duyệt nhận giữ. Phải mở ngoại lệ thiếu chứng cứ, chặn cấp lại lượng có dấu hiệu đã giao và giao người có quyền xác minh; bảng chỉ đạt khi các tiền điều kiện đã được chứng minh.

## 9. Các ngoại lệ cần chốt trước khi đưa quy trình vào sử dụng

### 9.1. Kiện đã nhận giữ nhưng ghi sổ thất bại

Nếu bên vận chuyển đã nhận hợp lệ mà cập nhật sổ bị lỗi, không đổi người giữ về kho để làm hai màn hình trông giống nhau. Giữ thông tin bàn giao thực tế, đánh dấu chờ ghi sổ, khóa xử lý lặp và giao người chịu trách nhiệm khôi phục.

Khi ghi lại, phải kiểm tra đã có kết quả thành công trước đó hay chưa. Trường hợp thao tác hết thời gian chờ không chứng minh chưa ghi sổ; có thể sổ đã trừ nhưng phản hồi bị mất. Đối soát bằng mã nghiệp vụ và kết quả thực tế trước khi thử lại.

### 9.2. Ghi giảm rồi phát hiện kiện vẫn trong kho

Trước hết xác định nguyên nhân:

- Giảm tồn là đúng theo chính sách ghi sớm, nhưng kiện đang ở khu chờ giao: không tự đảo. Phải theo dõi hàng đã xuất sổ còn trong khu vực và người đang giữ.
- Chứng nhận bàn giao sai, chưa có nhận giữ thực tế: điều chỉnh phải liên kết sự kiện sai và có quyền duyệt.
- Bên vận chuyển đã nhận rồi trả lại ngay: đây là giao nhận ngược có thật, cần lượng thực trả và thực nhận.
- Không xác định được hàng ở đâu: mở ngoại lệ kiểm kê/tìm kiếm; không chọn bên giữ bằng phỏng đoán.

Khi điều chỉnh xuất, vẫn cần quyết định lượng trở thành nhóm nào: chờ giao tiếp, giữ cho đơn, cách ly hay khả dụng. Đảo ghi sổ không tự chứng minh chất lượng và tính sẵn sàng của hàng.

### 9.3. Bàn giao một phần bảng kê hoặc thiếu kiện sau khi xe đi

Bảng kê dự kiến 30 kiện, bên nhận chỉ chấp nhận 29 không được ghi trọn 30 để “đóng chuyến”. Kiện thứ 30 cần kết quả từ chối hoặc chưa xác định kèm nơi xử lý. Nếu đã có chứng cứ nhận đủ 30 nhưng sau đó điểm trung chuyển báo 29, đây là một chênh lệch ở chặng sau cần điều tra bằng chuỗi bàn giao; không tự giảm lại số xuất tại kho gốc thành 29 để xóa mất dấu vết.

Muốn phân định trách nhiệm, phải đối chiếu đúng tập kiện giữa các điểm: kho giao, vận chuyển nhận, trung chuyển nhận. So sánh tổng lượng không có mã có thể che việc một kiện bị thiếu và một kiện lạ bị nhận thừa.

### 9.4. Hủy yêu cầu sau bàn giao

Hủy đơn hoặc yêu cầu chặn giao không làm kiện biến về kho. Hệ thống cần tách “đã yêu cầu chặn” khỏi “bên đang giữ đã xác nhận chặn” và “kho đã nhận hàng về”. Phần lượng bên vận chuyển giữ tiếp tục nằm trong chuỗi trách nhiệm hiện có cho đến bàn giao kế tiếp.

Không giải phóng tồn bán lại ngay khi khách bấm hủy nếu hàng đã xuất và chưa có lượng thực nhận lại đủ điều kiện. Ngược lại, với K3 chưa xuất, xử lý hủy là giải quyết giữ chỗ trong kho, không phải luồng nhập hoàn từ bên ngoài.

### 9.5. Điều chỉnh không được xóa lịch sử

Một bản ghi sai cần có bản ghi điều chỉnh liên kết, lượng ảnh hưởng, lý do, người có quyền và thời điểm phê duyệt. Nhật ký phải cho phép dựng lại trước sửa, sau sửa và tác động ròng. Không xóa sự kiện bàn giao hoặc thay lượng cũ mà không còn dấu vết, vì các bên có thể đã chốt bảng kê, chuyến hoặc báo cáo ca dựa trên dữ liệu đó.

## 10. Bộ quy tắc nghiệp vụ mẫu

Bộ quy tắc dưới đây tiếp tục sử dụng chính sách giảm tồn theo chấp nhận bàn giao của tình huống, không áp dụng thay cho việc xác minh chính sách thực tế của doanh nghiệp.

| Mã | Quy tắc | Dấu hiệu vi phạm |
|---|---|---|
| XT-01 | Chỉ ghi giảm lượng thuộc đúng kho, đúng kiện và đúng phiên bản thành phần được chấp nhận | Nhận 1 kiện nhưng trừ lượng cả vận đơn |
| XT-02 | Kiện chưa được chấp nhận hoặc bị từ chối không làm phát sinh xuất kho theo chính sách này | K3 ở lại nhưng vẫn bị trừ 4 |
| XT-03 | Mỗi lượng trong một lần xuất hợp lệ chỉ có một tác động giảm ròng tương ứng | Gửi lại bản tin làm giảm thêm tồn |
| XT-04 | Thay đổi người giữ phải có bên giao, bên nhận, đối tượng và căn cứ nhận giữ | Chỉ có mã tài xế và thời gian quét |
| XT-05 | Di chuyển kệ, khu đóng gói, chờ xuất không bị coi là bàn giao ra ngoài | Picking vừa trừ kho, bàn giao lại trừ tiếp |
| XT-06 | Thời gian nhận bản tin không được thay thế thời gian xảy ra một cách im lặng | Sự kiện offline bị coi là giao ở thời điểm upload |
| XT-07 | Sự kiện cũ đến muộn không được làm lùi người giữ hoặc mở lại lượng đã xuất | Đóng gói đến muộn làm kiện quay về trạng thái ở kho |
| XT-08 | Bàn giao thực tế và ghi sổ lỗi phải xuất hiện trong danh sách đối soát | Có chứng cứ nhận nhưng không ai xử lý chênh lệch |
| XT-09 | Mốc qua cổng và lần giao khách không lặp lại xuất kho của cùng lượng | Mỗi lần giao thất bại lại trừ tồn |
| XT-10 | Nhập hoàn dựa trên lượng kho thực nhận và quy tắc kiểm tra, không dựa trên thông báo đang hoàn | Hàng đang trên xe đã trở thành tồn khả dụng |
| XT-11 | COD kế hoạch, khoản phải thu được duyệt, tiền đã thu và tiền đã nộp là các số riêng | Xe rời kho được đánh dấu đã thu tiền |
| XT-12 | Điều chỉnh phải liên kết bản gốc, có lý do và quyền duyệt, không xóa dấu vết | Sửa trực tiếp lượng xuất để khớp báo cáo |

## 11. Tiêu chí nghiệm thu theo tình huống vận hành

Các tiêu chí phải kiểm cả số lượng, người giữ, bằng chứng và phần việc còn mở; chỉ kiểm một trạng thái màn hình là chưa đủ.

1. **Bàn giao đủ một kiện:** Với K1 chứa 4 X đã chốt và chưa xuất, khi người nhận đủ quyền chấp nhận hợp lệ, tồn W giảm đúng 4, giữ chỗ giảm tương ứng, người giữ chuyển sang bên nhận và kết quả truy được chứng cứ bàn giao.
2. **Từ chối tại cửa xuất:** Với K3 ở lại kho, khi ghi kết quả từ chối, tồn W không giảm, người giữ vẫn là kho và lý do từ chối hiển thị trong đợt giao.
3. **Bàn giao một phần vận đơn:** Với ba kiện dự kiến, khi chỉ K1 và K2 được chấp nhận, tổng lượng xuất là 8, không phải 12; K3 còn việc xử lý và vận đơn không thể hiện bàn giao đủ.
4. **Gửi lại cùng sự kiện:** Khi nhận lại mã sự kiện K1 sau ghi sổ thành công, kết quả trả về gắn với lần xử lý gốc, tồn không giảm thêm và không sinh đợt chuyển giữ mới.
5. **Hai mã sự kiện cho cùng lần nhận:** Khi thiết bị khác gửi xác nhận cùng kiện, cùng đợt và cùng phạm vi nhận đã hoàn tất, hệ thống phát hiện trùng nghiệp vụ hoặc đưa ngoại lệ, không tự động xuất lượng lần hai.
6. **Offline được phép:** Khi K2 đã có chứng cứ offline hợp lệ nhưng chưa gửi lên, lượng không được cấp lại cho đơn khác. Sau đồng bộ, ghi giảm đúng một lần và lưu cả giờ xảy ra lẫn giờ nhận bản tin.
7. **Sự kiện cũ đến muộn:** Khi đã ghi nhận K2 được bên vận chuyển nhận, bản tin đóng gói trước đó không làm người giữ trở lại kho hoặc cộng lại tồn.
8. **Ghi sổ chưa có phản hồi:** Khi thao tác xác nhận hết thời gian chờ, người xử lý xem được trạng thái chờ xác minh. Thử lại sau khi xác minh không tạo thêm tác động nếu sổ đã ghi thành công.
9. **Thông báo qua cổng đến muộn:** Khi nhận lịch sử xe ra cổng sau khi hai kiện đã xuất, chỉ thông tin di chuyển được bổ sung, tồn vẫn 92.
10. **Đơn hủy sau khi xuất:** Khi khách hủy phần đã bàn giao, hệ thống mở yêu cầu chặn/hoàn phù hợp nhưng không tăng tồn W và không chuyển người giữ về kho chỉ dựa trên yêu cầu hủy.
11. **Hoàn thực nhận thiếu:** Với 2 sản phẩm được thông báo hoàn nhưng kho mới nhận 1, chỉ lượng 1 được nhận vào phạm vi nhập hoàn; phần thiếu tiếp tục đối soát theo người bàn giao, không ghi đủ 2 để đóng hồ sơ.
12. **Lệch tiền COD:** Với tiền thực thu 600.000 đồng và đã nộp 580.000 đồng, hệ thống mở chênh lệch 20.000 đồng, không tự điều chỉnh lượng tồn hoặc đổi kết quả giao hàng.
13. **Sai phiên bản kiện:** Khi bản tin bàn giao tham chiếu thành phần kiện không còn hiệu lực và không có quan hệ thay thế hợp lệ, không tự ghi giảm theo phiên bản mới nhất; cần xác minh đúng lượng đã giao.
14. **Xuất lại sau nhập trả hợp lệ:** Khi một kiện đã xuất, được kho thực nhận lại và sau đó có đợt xuất mới hợp lệ, hệ thống cho phép ghi lần xuất mới theo chuỗi lượng; không chặn vĩnh viễn chỉ vì mã kiện đã từng xuất.

## 12. Đối soát cuối ca: không cố ép mọi số bằng nhau bằng tay

### 12.1. Đối soát theo ba lớp

**Lớp 1: bằng chứng hiện trường với sự kiện bàn giao.** So sánh bảng kê dự kiến, từng kiện chấp nhận/từ chối, chứng cứ và bên nhận. Tìm kiện có chứng cứ nhưng chưa có dữ liệu, kiện có dữ liệu nhưng thiếu chứng cứ hoặc không rõ kết quả.

**Lớp 2: sự kiện bàn giao với sổ lượng.** Tìm nhận giữ hợp lệ chưa giảm tồn, giảm tồn không có căn cứ, lượng sai đơn vị, lượng trùng, điều chỉnh chưa khớp. Sổ lượng cần trả được mã ghi sổ hoặc lý do chưa ghi, không chỉ trả “đã gửi”.

**Lớp 3: giữa các bên giữ liên tiếp.** Đối chiếu tập kiện đã nhận tại chặng sau với tập kiện đã giao ở chặng trước. Chênh lệch ở chặng nào được mở tại chặng đó để điều tra; không tự sửa lượng kho gốc cho mọi chênh lệch phát sinh về sau.

### 12.2. Bảng ngoại lệ cần có người xử lý

| Ngoại lệ | Ví dụ | Việc cần làm trước khi đóng |
|---|---|---|
| Đã nhận giữ, chưa ghi sổ | K2 đã nhận offline | Xác minh chứng cứ, đồng bộ, kiểm tác động đúng một lần |
| Đã ghi sổ, chưa đủ chứng cứ nhận giữ | Có phiếu xuất nhưng chưa rõ người nhận | Xác minh thực địa và chính sách, quyết định điều chỉnh có phê duyệt |
| Chênh số kiện hoặc thành phần | Bảng kê 3, thực nhận 2 | Kết quả từng kiện, lượng còn ở đâu, ai xử lý |
| Sai trình tự hoặc thời gian bất thường | Đóng gói sau giờ được khai báo bàn giao | Đối chiếu đồng hồ, nguồn và chứng cứ, không tự sắp lại để bỏ mâu thuẫn |
| Hàng hoàn chưa về đủ | Thông báo 2, thực nhận 1 | Nhập thực nhận, giữ hồ sơ thiếu 1, xác minh bên giao |
| COD nộp thiếu | Thu 600.000, nộp 580.000 | Đối soát tiền và chứng từ, không điều chỉnh hàng để bù tiền |

Mỗi ngoại lệ cần mã tham chiếu, người phụ trách, thời hạn xử lý phù hợp với vận hành, căn cứ và kết quả đóng. Không dùng việc “đã qua ca” làm lý do tự chấp nhận hàng hoặc tiền còn thiếu.

### 12.3. Chỉ số vận hành nên tách biệt

Có thể theo dõi tỷ lệ lượng nhận giữ hợp lệ đã ghi sổ, số kiện chờ đồng bộ quá ngưỡng, số kiện không xác định bên giữ, lượng đã ghi xuất nhưng chưa có chứng cứ theo chính sách và số điều chỉnh do trùng nghiệp vụ. Chỉ số giao đủ, tiền thu đủ và tiền nộp đủ là các chỉ số khác.

Một kiện giao khách trễ không nhất thiết là lỗi ghi giảm tồn; một sổ tồn đã khớp không chứng minh COD đã được nộp đủ. Báo cáo hữu ích là báo cáo chỉ rõ khoảng trống nằm ở hàng, chứng cứ, dữ liệu hay tiền để người phù hợp xử lý.

## Lỗi thường gặp và cách sửa

| Lỗi / cách làm sai | Hệ quả trong vận hành | Cách sửa cụ thể |
|---|---|---|
| Trừ tồn ngay khi quét lấy hàng rồi trừ lần nữa lúc bàn giao | Hàng chỉ di chuyển nội bộ nhưng sổ bị giảm hai lần; người đối soát nghi mất hàng | Gắn mỗi loại sự kiện với sổ tác động; quét lấy chỉ đổi vị trí/tiến độ, chấp nhận hợp lệ mới xuất theo chính sách minh họa |
| Chuyển người giữ chỉ vì kiện đã lên xe | Kiện bị từ chối vẫn bị gán cho bên vận chuyển; không ai xử lý phần còn lại | Lưu chấp nhận/từ chối từng kiện và bằng chứng của người nhận đủ quyền; kiện bị từ chối phải tiếp tục do kho giữ |
| Dùng trạng thái vận đơn để trừ toàn bộ đơn hàng | Nhận 2/3 kiện nhưng giảm cả 3; che mất lượng chưa giao | Tính lượng từ thành phần của đúng tập kiện được chấp nhận, rồi tổng hợp trạng thái vận đơn là một phần |
| Ghi phiếu xuất bù không liên kết khi máy quét offline | Bản tin gốc đến sau lại trừ thêm cùng lượng | Mở ngoại lệ chờ đồng bộ theo đợt/kiện, giữ chứng cứ và kiểm kết quả ghi sổ gốc trước mọi thử lại/điều chỉnh |
| Cho bản tin cũ đến muộn ghi đè trạng thái hiện tại | Kiện đã được bên vận chuyển giữ lại xuất hiện ở kho, có thể bị cấp bán thêm | So chuỗi sự kiện và mốc xảy ra; lưu lịch sử cũ, chỉ mở ngoại lệ khi có mâu thuẫn thực chất, không lùi người giữ tự động |
| Nhập hoàn khi nhận thông báo khách từ chối hoặc yêu cầu hủy | Tăng tồn chưa về kho, hứa giao hàng không có thật | Giữ luồng chặn/hoàn mở; chỉ nhập lượng kho kiểm đếm thực nhận, và chỉ mở khả dụng sau điều kiện kiểm tra |
| Lấy thiếu tiền nộp COD để giảm lượng giao hoặc tăng tồn | Làm sai cả lịch sử hàng lẫn đối soát tiền; có thể đòi khách trả lần hai | Giữ POD và lượng giao đã xác minh; so riêng khoản được duyệt, thực thu, đã nộp và chứng từ để mở chênh tiền |

## Bài thực hành

### Bài 1. Đã chất lên xe có phải đã chuyển giữ?

Kho có 60 sản phẩm Y, giữ chỗ 10, đóng thành hai kiện A và B, mỗi kiện 5. Chính sách giảm tồn khi bên vận chuyển chấp nhận nhận giữ. Nhân viên đã đưa cả hai lên xe. Tài xế chỉ chấp nhận A, từ chối B vì nhãn không đọc được; B được đưa về khu chờ trong kho. Sau đó máy quét gửi sự kiện A hai lần.

**Đầu ra:** Lập bảng tồn sổ, giữ chỗ còn lại, khả dụng và bên giữ từng kiện sau khi xử lý bản tin. Liệt kê bằng chứng cần kiểm tra và giải thích có cần nhập lại B hay không. Giả định không có nhóm chặn khác; B tiếp tục giữ cho đơn.

### Bài 2. Sổ trung tâm và hiện trường lệch nhau

Kho có 80 sản phẩm Z, giữ chỗ 15 trong ba kiện, mỗi kiện 5. Hai kiện được bên vận chuyển nhận hợp lệ lúc 10:00; một trong hai sự kiện nhận bị lưu offline và đến 10:40 mới gửi lên. Kiện thứ ba chưa bàn giao. Lúc 10:20, sổ trung tâm mới giảm 5. Lúc 10:50, bản tin lấy hàng trước đó đến muộn.

**Đầu ra:** Lập bảng so sánh vật lý và sổ trung tâm lúc 10:20 với sau 10:50; tính giữ chỗ và khả dụng cuối cùng, giả định không có nhóm chặn khác. Nêu ngoại lệ cần theo dõi và quyết định có cho bản tin lấy hàng đến muộn ghi đè người giữ hay không, kèm lý do.

### Bài 3. Khách từ chối và tiền nộp thiếu

Kho đã xuất hợp lệ 6 sản phẩm T trong một đợt trước đó. Khách nhận 4, từ chối 2 theo quy trình giao một phần được phép. Khoản thu cho phần giao được duyệt là 400.000 đồng; người giao ghi nhận đã thu đủ, nhưng bảng kê nộp chỉ có 390.000 đồng. Hai sản phẩm từ chối đang trên đường về, chưa ai tại kho nhận.

**Đầu ra:** Lập bảng phân biệt lượng tồn kho được tăng ngay, lượng đang hoàn và khoản chênh tiền; nêu bằng chứng để chuyển giữ về kho. Mô tả biến động tồn sổ, khả dụng và lượng chặn khi kho nhận 2 nhưng chỉ 1 đạt kiểm tra. Không cần tính tổng tồn tuyệt đối vì đề chỉ cho lượng xuất của đợt này.

### Bài 4. Thiết kế kiểm soát khi phản hồi ghi sổ bị mất

Kho R có 120 sản phẩm M, giữ chỗ 18 trong ba kiện P1/P2/P3, mỗi kiện 6. Không có hàng chặn khác. Chính sách: chỉ giảm tồn khi bên vận chuyển chấp nhận nguyên kiện có chứng cứ; cho nhận offline hợp lệ; thử lại không được xuất trùng; kiện chưa nhận vẫn giữ cho đơn. Các mốc sau cùng ngày, cùng múi giờ:

| Xảy ra | Dữ kiện đã được xác minh | Trung tâm / sổ lượng |
|---|---|---|
| 09:00 | P1 được nhận hợp lệ, thành phần phiên bản 1 | E-R1 ghi giảm 6 thành công |
| 09:01 | Thiết bị thứ hai gửi E-R1B, khác mã nhưng cùng P1, cùng đợt và cùng phiên bản đã nhận | Chưa xử lý E-R1B |
| 09:02 | P2 được nhận offline hợp lệ, thành phần phiên bản 1 | E-R2 đến lúc 09:20; sổ đã giảm 6 và có mã J-R2 nhưng phản hồi tới màn hình bị mất |
| 09:03 | P3 bị từ chối tại cửa xuất vì bảng kê tham chiếu phiên bản 0, trong khi kiện đang có phiên bản 1; P3 vẫn trong R | Có kết quả từ chối; chưa ghi giảm P3 |
| 08:45 | Quan sát lấy P1 từ kệ, trước bàn giao | Đến trung tâm lúc 09:25 |

P1 và P2 đã rời kho, không có giao khách hoặc hoàn hàng trong khoảng này. Người xử lý xem được kết quả J-R2 trong sổ. **Đầu ra:** (a) bảng quyết định cho từng bản tin, nêu ghi giảm mới/không, người giữ và ngoại lệ; (b) tính vật lý, tồn sổ, giữ chỗ và khả dụng cuối lúc 09:30; (c) viết ít nhất 5 tiêu chí Given–When–Then bao phủ nhận đầu, trùng nghiệp vụ, mất phản hồi, sai phiên bản và sự kiện cũ; (d) nêu tối thiểu 3 thông tin bắt buộc để đóng ngoại lệ mất phản hồi. Không tự chấp nhận P3 hoặc đổi phiên bản chứng cứ.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

Các đáp án dùng đúng chính sách giả định của từng đề. “Khả dụng” là lượng không còn giữ cho đơn hoặc chặn trong phạm vi bài, không phải kết luận về quyền sở hữu.

### Đáp án bài 1.

| Chỉ tiêu sau xử lý | Kết quả |
|---|---|
| Tồn sổ / giữ chỗ / khả dụng | 55 / 5 / 50 sản phẩm Y |
| Người giữ A / B | Bên vận chuyển / kho |
| Bản tin A gửi lại / yêu cầu nhập B | Không giảm thêm / không tạo nhập |

Tồn sổ còn 55, giữ cho phần B là 5 và khả dụng là 50 nếu không có loại chặn khác. Bên vận chuyển giữ A; kho giữ B. Sự kiện A gửi lại không trừ thêm. Kiểm tra kết quả chấp nhận A, từ chối B, thành phần kiện và chứng cứ bàn giao. B chưa bị xuất theo chính sách nên không tạo nhập hoàn cho B. Nếu gắn thêm cờ lỗi nhãn, không trừ chồng 5 lần nữa khỏi khả dụng.

### Đáp án bài 2.

| Mốc kiểm tra | Vật lý trong kho | Sổ trung tâm | Giữ chỗ trên sổ | Khả dụng |
|---|---:|---:|---:|---:|
| 10:20, còn chờ đồng bộ một kiện | 70 | 75 | 10, gồm 5 đã nhận offline chưa ghi sổ | 65 |
| Sau 10:50, đã đồng bộ và nhận lịch sử cũ | 70 | 70 | 5 | 65 |

Vật lý còn 70 sản phẩm; sổ trung tâm tạm là 75. Khoảng chênh 5 cần được theo dõi là bàn giao hợp lệ chờ đồng bộ/ghi sổ theo dữ kiện, không tự kết luận mất hàng. Sau đồng bộ, tồn sổ là 70, còn giữ chỗ 5 và khả dụng 65. Bản tin lấy hàng đến muộn chỉ bổ sung lịch sử phù hợp, không đổi hai kiện đã bàn giao về người giữ là kho và không xuất thêm lượng.

### Đáp án bài 3.

| Mốc / nội dung | Kết quả |
|---|---|
| Hàng đang về, chưa nhận | Tồn sổ chưa tăng; 2 sản phẩm trong luồng hoàn |
| Tiền thu / nộp / chênh | 400.000 / 390.000 / 10.000 đồng |
| Kho thực nhận 2, chỉ 1 đạt | Tồn sổ tăng 2; khả dụng tăng 1; chặn kiểm tra tăng 1 |

Chưa tăng tồn kho vì chưa thực nhận 2 sản phẩm. Hai sản phẩm đang trong luồng hoàn, bên giữ tiếp tục xác định theo bàn giao thực tế. Chênh tiền là 10.000 đồng giữa thực thu và nộp; cần đối chiếu chứng cứ thu và nộp, không sửa lượng hàng để bù. Khi kho nhận đủ 2, ghi nhận lượng nhập hoàn 2 theo phạm vi sổ đã chọn và đổi người giữ theo chứng cứ nhận. Nếu chỉ 1 đạt kiểm tra, khả dụng tăng 1; sản phẩm còn lại nằm trong nhóm chặn phù hợp, không biến mất khỏi hàng đang giữ ở kho.

### Đáp án bài 4.

| Bản tin / sự việc | Xử lý ghi sổ và người giữ | Giải thích / phần việc mở |
|---|---|---|
| E-R1 nhận P1 | Giữ lần giảm 6 đã có; bên vận chuyển giữ P1 | Đủ căn cứ và đã ghi thành công, không có lý do đảo |
| E-R1B | Không giảm mới, không tạo bàn giao mới | Khác mã sự kiện nhưng trùng cùng phạm vi nhận P1; liên kết với kết quả gốc hoặc ghi ngoại lệ trùng nghiệp vụ |
| E-R2 / mất phản hồi | Giữ lần giảm 6 theo J-R2; bên vận chuyển giữ P2 | Tra kết quả J-R2 để xác nhận thành công rồi trả kết quả đó cho màn hình; không tạo phiếu xuất bổ sung |
| Từ chối P3 | Không xuất; R giữ P3 và giữ chỗ 6 | Xác minh bảng kê/phiên bản trước đợt nhận hợp lệ mới; không tự dùng phiên bản mới nhất để hợp thức hóa lần từ chối |
| Quan sát lấy P1 đến lúc 09:25 | Lưu lịch sử, không đổi tồn hoặc người giữ | Mốc xảy ra trước nhận bàn giao nên không làm lùi P1 về kho |

Cuối 09:30: vật lý và tồn sổ R đều là `120 − 6 − 6 = 108`; còn giữ cho P3 là 6; khả dụng `108 − 6 = 102`. Bên vận chuyển giữ 12 trong P1/P2. Chênh lệch phản hồi là khoảng trống xác nhận trên màn hình, không phải bằng chứng sổ chưa giảm.

Năm tiêu chí mẫu:

1. **Given** P1 chưa xuất, đúng thành phần và người nhận đủ quyền; **When** chấp nhận hợp lệ lần đầu; **Then** giảm 6 một lần, chuyển người giữ và lưu tham chiếu chứng cứ. Điều này xác định mốc được phép thay đổi hai trục.
2. **Given** P1 đã xuất bởi E-R1; **When** nhận E-R1B cùng phạm vi bàn giao; **Then** không giảm thêm, truy được kết quả gốc. So khóa nghiệp vụ ngăn hai mã sự kiện làm xuất hai lần.
3. **Given** E-R2 có J-R2 thành công nhưng màn hình chưa có phản hồi; **When** người xử lý tra cứu và thử xác nhận lại; **Then** trả kết quả J-R2, tồn không giảm thêm. Hết thời gian chờ không đồng nghĩa thất bại.
4. **Given** P3 bị từ chối và phiên bản bảng kê không khớp; **When** đóng đợt hiện tại; **Then** P3 chưa được xuất, vẫn có người xử lý sai phiên bản và vận đơn không thể hiện đã nhận đủ. Đóng đợt không được ép chấp nhận.
5. **Given** P1 đã được bên vận chuyển nhận; **When** quan sát lấy hàng 08:45 đến lúc 09:25; **Then** chỉ bổ sung lịch sử trước bàn giao, giữ nguyên người giữ hiện tại và sổ. Thứ tự nhận dữ liệu không thay thế thứ tự sự việc đã xác minh.

Để đóng ngoại lệ mất phản hồi, tối thiểu lưu: (1) E-R2 cùng đợt/kiện/phiên bản và chứng cứ nhận giữ; (2) J-R2, lượng 6, kho R, kết quả thành công và thời điểm ghi; (3) người xác minh, thời điểm, liên kết kết quả đã trả lại màn hình và xác nhận không sinh lần giảm mới. Các thông tin này nối được sự việc thật, tác động sổ và kết quả xử lý; một ảnh màn hình “đã gửi” chưa đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao kiện còn ở sân kho nhưng bên vận chuyển đã nhận giữ không nhất thiết là mâu thuẫn dữ liệu?
2. Một trạng thái “đã xuất” có tự chứng minh chuyển quyền sở hữu hoặc khách đã nhận hàng không? Cần phân biệt những phạm vi nào?
3. Khi báo cáo ca có cả thời điểm xảy ra, thời điểm nhận bản tin và thời điểm ghi sổ, mỗi mốc trả lời câu hỏi nào?
4. Vì sao không nên chặn mọi lần xuất về sau chỉ dựa trên việc mã kiện đã từng được xuất?
5. Khác biệt giữa khoản COD phải thu được duyệt, tiền thực thu và tiền nộp về giúp tránh quyết định sai nào đối với khách và hàng?
6. Vì sao cùng một yêu cầu hủy đơn lại có cách xử lý tồn khác nhau với hàng đang giữ chỗ trong kho và hàng đã bàn giao ra ngoài?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Vị trí và người nhận giữ là hai trục khác nhau.** Nếu chính sách cho chuyển giữ khi ký nhận tại cửa xuất, bên vận chuyển có thể đã nhận hợp lệ nhưng xe vẫn chờ trong sân. Chỉ là mâu thuẫn nếu dữ liệu trái với mốc nhận giữ đã quy định hoặc thiếu chứng cứ.
2. **Không.** “Đã xuất” phải nêu sổ lượng/kho bị tác động; quyền sở hữu hoặc rủi ro theo thỏa thuận không tự suy từ thao tác kho. Khách đã nhận còn cần kết quả lần giao và POD phù hợp, không thể lấy chứng cứ nhận của tài xế thay thế.
3. **Thời điểm xảy ra** mô tả hành vi thực tế được khai báo và kiểm chứng; **thời điểm nhận** cho biết trung tâm biết dữ liệu lúc nào; **thời điểm ghi sổ** xác định khi tác động lượng đã thành công. Tách ba mốc giải thích chờ đồng bộ và báo cáo chốt ca mà không phải sửa lịch sử âm thầm.
4. **Một mã kiện có thể tham gia nhiều chu kỳ hợp lệ.** Sau xuất, nhận trả thực tế và điều kiện xuất mới được đáp ứng, đợt xuất tiếp có tác động mới. Kiểm soát trùng phải xét đợt và phạm vi lượng/phiên bản cùng chuỗi nhận trả, không coi mọi lịch sử cùng mã là bản tin lặp.
5. **Khoản được duyệt** là mức cần thu theo phần giao hợp lệ; **thực thu** cần chứng cứ khách đã trả; **đã nộp** cần bằng chứng chuyển tiền về. Thiếu ở bước nộp không tự biến thành khách còn nợ, và không cho phép đổi lượng xuất/nhập để bù chênh tiền.
6. **Hủy yêu cầu không làm hàng dịch chuyển.** Hàng chưa xuất chỉ cần giải quyết giữ chỗ và điều kiện chất lượng trong kho; hàng đã bàn giao phải chặn giao/hoàn và đợi kho thực nhận trước nhập lại. Nếu giải phóng bán ngay phần ngoài kho, hệ thống có thể hứa hàng chưa có để cấp.

</details>

## Checklist nghiệm thu

Trước khi nghiệm thu đặc tả xuất kho, kiểm tra từng tiêu chí bằng quy tắc và bằng chứng cụ thể. Chỉ đánh dấu khi có thể chỉ ra điều kiện đạt, dữ liệu kiểm chứng và kết quả mong đợi:

- [ ] Nêu rõ sổ tồn và kho xuất bị tác động, phân biệt với hiện diện vật lý, hàng đang vận chuyển và phạm vi sở hữu; công thức lượng không trừ chồng các nhóm.
- [ ] Quy định nhận nguyên kiện hay lượng từng dòng; mỗi kết quả nhận truy được thành phần/đơn vị tính và phiên bản có hiệu lực lúc bàn giao.
- [ ] Phân biệt quan sát quét, đề nghị giao và chấp nhận nhận giữ; nêu chính xác sự kiện nào được phép giảm tồn và sự kiện nào chỉ đổi vị trí.
- [ ] Chỉ ra bằng chứng tối thiểu, quyền xác nhận của hai bên và người duyệt ngoại lệ tại mốc chuyển giữ; không suy từ việc chất lên xe.
- [ ] Có quy tắc offline, lưu riêng các mốc thời gian, chặn cấp lại lượng có chứng cứ đã giao và chỉ định người theo dõi chờ đồng bộ.
- [ ] Nghiệm thu cả gửi lại cùng mã lẫn khác mã nhưng trùng nghiệp vụ; thử lại khi mất phản hồi không tạo thêm tác động giảm ròng.
- [ ] Sự kiện cũ đến muộn chỉ bổ sung lịch sử phù hợp; mâu thuẫn thật được mở ngoại lệ thay vì tự lùi người giữ hoặc âm thầm sửa ca đã chốt.
- [ ] Xác định lượng và người giữ cho phần từ chối/hủy/hoàn; chỉ nhập hoàn theo thực nhận, chỉ mở khả dụng sau kiểm tra đạt theo chính sách.
- [ ] Tách POD, COD được duyệt, thực thu và đã nộp; chênh tiền mở hồ sơ đối soát riêng, không tự điều chỉnh lượng hoặc đòi lại khách đã trả đủ.
- [ ] Mọi điều chỉnh liên kết bản gốc, lý do, người duyệt và tác động ròng; đối soát cuối ca có người phụ trách và bằng chứng đóng từng chênh lệch.

**Nguyên tắc cốt lõi:** giảm tồn là thay đổi một sổ lượng theo chính sách đã xác định; chuyển trách nhiệm giữ hàng là một kết quả giao nhận có căn cứ. Liên kết hai việc đến đúng kiện và đúng lượng, nhưng không suy việc này chỉ từ nhãn trạng thái của việc kia.

## Tài liệu tham khảo

1. [GS1 EPCIS Standard 2.0](https://ref.gs1.org/standards/epcis/)
   - Tra cứu mục 7.4.1 về thời điểm sự kiện và thời điểm lưu vào kho dữ liệu, cùng cấu trúc sự kiện để phân tích lịch sử hàng qua các bên. Chuẩn dữ liệu không tự quyết định mốc giảm tồn hoặc trách nhiệm trong thỏa thuận nội bộ.
2. [GS1 Core Business Vocabulary (CBV) Standard 2.0](https://ref.gs1.org/standards/cbv/)
   - Tra cứu từ vựng dùng cùng EPCIS để phân biệt bước nghiệp vụ và trạng thái của hàng khi mô tả các sự kiện logistics; hữu ích để không gộp mọi quan sát thành một nhãn “xuất”.
3. [Microsoft Learn — Warehouse handling of outbound loads for sales, transfer, and outbound shipment orders](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/outbound-load-handling)
   - Tra cứu các mục “Outbound load shipment confirmation” và “Load packing slip posting” để thấy ví dụ chính thức về xác nhận chuyến và ghi sổ là các bước khác nhau; không áp nguyên cấu hình sản phẩm này cho mọi doanh nghiệp.
