# Đối chiếu thông báo hàng đến với chứng từ và hàng thực nhận

> Thông báo hàng đến giúp kho chuẩn bị, chứng từ ghi lại điều một bên khai báo hoặc xác nhận, còn hàng thực nhận phải được chứng minh tại đúng lần bàn giao. Đối chiếu tốt giữ riêng ba lớp đó để trả lời kiện nào đã được chấp nhận, kiện nào còn thiếu, phần nào ngoài phạm vi và ai phải xử lý tiếp; không sửa số dự kiến cho bằng số vừa đếm rồi coi như đã khớp.

## Mục tiêu học tập

- Phân biệt căn cứ dự kiến từ ASN, phạm vi xác nhận của chứng từ và tập kiện thực sự được kho chấp nhận nhận giữ.
- Lập bảng đối chiếu theo mã kiện, đơn vị, mức kiểm, phiên bản nguồn và mốc chốt dữ liệu, thay vì chỉ so tổng số.
- Xử lý bản sửa tới muộn, kiện ngoài phạm vi và nhận bổ sung mà vẫn giải thích được báo cáo đã phát hành trước đó.
- Thiết kế hồ sơ thiếu, bảo lưu và bất đồng có người xử lý, quyền đi tiếp cùng bằng chứng kết thúc kiểm chứng được.
- Kiểm chứng kết quả nhận kho, giao từng phần và đối soát COD riêng khi nhật ký hoặc chứng từ bị gửi trùng, tới sai thứ tự hay đồng bộ sau mất mạng.

Bài học xem xét tiếp nhận kiện tại một kho trung chuyển. Kho cần biết hàng của ai, thuộc vận đơn nào, được gửi tới theo phiên bản nào và đã chuyển nhận giữ hay chưa. Với kho nhập sản phẩm để lưu tồn, cách đối chiếu vẫn cần đúng đối tượng và đơn vị, nhưng phải bổ sung kết quả kiểm dòng hàng; không được suy số món bên trong chỉ từ số kiện ngoài.

Mọi mã, thời điểm, số tiền và điều kiện nhận trong các ví dụ là dữ liệu giả định. Đây là thiết kế nghiệp vụ học tập, không phải quy trình bắt buộc của một hãng, mẫu pháp lý hay cấu hình chung của mọi hệ thống quản lý kho.

## 1. Ba nguồn thông tin phục vụ ba quyết định khác nhau

### 1.1. Thông báo hàng đến là căn cứ chuẩn bị

Thông báo trước hàng đến, thường gọi là ASN, cho kho biết một lô dự kiến sẽ tới. Tùy thỏa thuận, nội dung có thể gồm bên gửi, kho nhận, chuyến xe, giờ dự kiến, vận đơn, mã đơn vị logistics, cấu trúc bao–kiện và danh sách hàng. Nó giúp dự kiến nhân sự, cửa nhận, khu chờ và khối lượng kiểm.

ASN có thể được gửi trước khi hàng xuất, được sửa khi đổi chuyến hoặc được tiếp nhận chậm hơn sự việc. Vì vậy, một thông báo hợp lệ chưa phải bằng chứng xe đã đến, hàng đã được dỡ hay kho đã nhận đủ. Ngược lại, thiếu ASN có thể làm quy trình phải chờ xác minh, nhưng không được tự suy rằng vật thể đang ở cổng không tồn tại hoặc đã được kho chấp nhận.

### 1.2. Chứng từ phải được đọc theo phạm vi xác nhận

| Loại hồ sơ | Có thể cung cấp căn cứ cho điều gì? | Không được tự suy ra |
| --- | --- | --- |
| Danh sách đóng/gửi hàng của bên gửi | Bên gửi khai đã chuẩn bị hoặc đã xuất phần hàng nêu trên bản kê | Kho đích đã thấy và nhận từng kiện |
| Vận đơn | Phạm vi dịch vụ và các tham chiếu vận chuyển theo thỏa thuận | Một mã vận đơn tương ứng đúng một kiện hoặc mọi kiện đã tới |
| Bảng kê chuyến hoặc bàn giao chặng | Phần hàng bên giao đề nghị chuyển, hoặc kết quả được xác nhận nếu có đủ dữ kiện | Bản kê dự kiến đã có chữ ký đồng nghĩa mọi dòng con đều được kiểm |
| Biên bản kiểm nhận tại kho | Những đối tượng, mức kiểm, kết quả và bảo lưu đã được chấp nhận | Hàng chưa kiểm bên trong chắc chắn đúng hoặc bên nào gây hỏng |
| Hồ sơ nhận bổ sung | Phần hàng được nhận ở lần tiếp theo, liên kết lần còn thiếu | Toàn bộ phần đó đã được nhận từ lần đầu |

Tên chứng từ không đủ để xác định giá trị nghiệp vụ. Cần đọc người xác nhận, vai trò, phiên bản, danh sách đối tượng và câu chữ bảo lưu. Chữ ký cho “nhận một bao nguyên niêm phong” khác với xác nhận “đã mở và đếm đủ năm kiện trong bao”.

### 1.3. Hàng thực nhận là kết quả có bằng chứng

Một kiện đi qua cửa kho có thể mới được quan sát hoặc đang giữ tạm để xác minh. Trong bài này, **thực nhận được chấp nhận** là tập kiện mà người có quyền nhận đã xác nhận trong một hồ sơ bàn giao, kèm mức kiểm và điều kiện liên quan. Vị trí, nhận giữ và kết quả kiểm là những chiều riêng cần lưu đồng thời.

Khi kho có thỏa thuận nhận một phần, bốn kiện được chấp nhận có thể đi vào luồng tiếp theo trong khi kiện thứ năm vẫn thuộc một hồ sơ thiếu. Khi chưa có thỏa thuận đó, kết quả kiểm từng kiện vẫn được ghi, nhưng việc cho đi tiếp cần quyết định của đúng người; không biến khả năng kỹ thuật thành quyền nghiệp vụ.

## 2. Chốt khóa đối chiếu, đơn vị và phiên bản trước khi so số

### 2.1. Nối được đơn, vận đơn, kiện và lần thực hiện

- **Đơn hàng** thể hiện nhu cầu thương mại hoặc yêu cầu khách. Một đơn có thể xuất từ nhiều kho và tách thành nhiều vận đơn.
- **Vận đơn** gom một phạm vi dịch vụ. Nó có thể chứa nhiều kiện, được đưa tới kho qua nhiều đợt.
- **Kiện** là đơn vị vật lý được nhận diện và bàn giao. Có thể có nhãn thay thế hoặc mã đối tác, nhưng các nhãn đó không tự tạo thêm kiện.
- **Lần nhận tại kho** là một lượt bàn giao/kiểm nhận cụ thể. Không dùng mã của lượt này làm mã lần giao cho người nhận cuối.
- **Lần giao** là công việc giao nhận cuối với kết quả theo phạm vi kiện. Việc kho nhận kiện không được mở hoặc đóng giả một lần giao khách.

Khóa thực dụng của một dòng đối chiếu có thể là “bên cấp mã + mã kiện + lượt bàn giao + phiên bản phạm vi”. Khi mã ngoài chưa phân giải được duy nhất, cần lưu mã gốc và giữ kết quả chưa xác minh. Không chọn kiện có tên gần giống hoặc mã có nhiều ký tự trùng nhất.

### 2.2. Cùng một số phải đi cùng một đơn vị

“Nhận 10” là dữ liệu chưa đủ. Đó có thể là 10 kiện, 10 thùng thương mại, 10 chiếc, 10 kg hoặc 10 lượt đọc mã. Trước khi kết luận chênh lệch, cần cùng:

| Chiều đối chiếu | Câu hỏi cần chốt |
| --- | --- |
| Đối tượng | Đang so tập kiện, số vật chứa hay lượng của một dòng sản phẩm? |
| Đơn vị | Có quy đổi thùng–chiếc được chấp nhận không? Khối lượng là tịnh hay cả bì? |
| Phạm vi | Cả vận đơn, một chuyến, một lần giao kho hay một phần đã được duyệt tách? |
| Mức kiểm | Quét mã ngoài, quan sát bao bì, kiểm đếm bên trong hay kiểm theo lô/sê ri? |
| Phiên bản | Thông báo hoặc bản kê nào có hiệu lực cho lần xuất và lần nhận đang xét? |
| Thời điểm | Kết luận theo sự việc đã xảy ra hay theo những dữ kiện đã được hệ thống biết tới? |

Ví dụ: ba kiện nguyên niêm phong có bản kê 24 chiếc chỉ đủ xác nhận ba kiện đã nhận theo mức kiểm ngoài, nếu đó là mức kiểm được thỏa thuận. Không được ghi 24 chiếc đã kiểm thực tế khi kho chưa mở kiện. Nếu cùng kiện được quét hai lần, số lượt đọc tăng nhưng tập kiện không tăng.

### 2.3. Giữ được bản gốc khi thông báo thay đổi

Mỗi phiên bản ASN cần có mã thông báo, mã bản sửa, nguồn, lúc phát hành, lúc tiếp nhận, phạm vi thay đổi và căn cứ áp dụng. Phải xác định bản sửa **thay thế toàn bộ danh sách** hay **chỉ bổ sung/chỉnh một phần**. Không trộn hai cách diễn giải.

Một thông báo mới tới chưa được phép sửa lại lịch sử nhận đã xác nhận. Khi bản sửa loại một kiện đã được kho nhận trước đó, cần mở việc xử lý phần hàng đang giữ, quyền đi tiếp và yêu cầu trả/chuyển hướng theo thẩm quyền. Không xóa dòng nhận để làm ASN mới trông như khớp ngay từ đầu.

Đối với ASN gửi lại nguyên bản, hệ thống có thể ghi thêm lần tiếp nhận nhưng không sinh thêm lô dự kiến, công việc nhận hoặc số kiện. Khi cùng mã phiên bản có nội dung khác, đó là xung đột nguồn cần xác minh, không phải bản sau tự thắng.

## 3. Quy trình đối chiếu từ chuẩn bị đến phản hồi kết quả

```mermaid
flowchart TD
    A["Nhận thông báo và phiên bản nguồn"] --> B["Xác minh bên gửi, kho đích và phạm vi"]
    B --> C["Lập tập dự kiến cùng căn cứ chứng từ"]
    C --> D["Xe hoặc phần hàng được xuất trình tại kho"]
    D --> E["Quan sát, định danh và kiểm đúng mức được phép"]
    E --> F["So dự kiến, chứng từ và tập thực kiểm"]
    F --> G{"Đủ căn cứ chấp nhận?"}
    G -->|Có| H["Xác nhận từng kiện, mức kiểm và bảo lưu"]
    G -->|Chưa| I["Giữ kết luận chờ, giao người xác minh"]
    H --> J["Lập kết quả nhận và phần còn mở"]
    I --> J
    J --> K["Phản hồi bên giao theo đúng phiên bản"]
    K --> L["Nhận bổ sung hoặc điều chỉnh bằng hồ sơ riêng"]
    L --> F
```

**Trước khi xe tới:** kiểm thông báo có trỏ đúng kho và khách không; nhận diện danh sách kiện/vật chứa, đơn vị, mốc dự kiến và chỗ cần xác minh. Việc thiếu dữ liệu nên được trả theo dòng hoặc nhóm có liên quan để bên gửi sửa đúng phần, không yêu cầu gửi lại toàn bộ khi không cần thiết.

**Khi xuất trình hàng:** đối chiếu xe/chuyến và người bàn giao với hồ sơ; ghi mã kiện thực sự thấy, mức kiểm, tình trạng ngoài và chứng từ được đưa tới. Một kiện không đọc được nhãn cần có cách định danh thay thế được duyệt hoặc chuyển xác minh. Không gán tạm nó vào kiện đang thiếu chỉ để đủ tổng.

**Khi có kết quả kiểm:** so khớp ở cấp đủ chi tiết, nêu rõ phần thừa/thiếu/sai loại/sai chứng từ. Nếu so từng kiện, phải cho xem tập mã, không chỉ tổng. Nếu so dòng hàng, phải giữ mã hàng, đơn vị, lô/sê ri khi áp dụng và lượng được kiểm.

**Trước khi chấp nhận:** xác nhận người quyết định, điều kiện nhận tách, bảo lưu, nơi giữ và bước tiếp theo. Nếu giữ tạm ở khu xác minh theo thỏa thuận, cần ghi riêng thời điểm và người chịu nhận giữ tạm. “Chưa vào luồng thường” không có nghĩa là không ai phải bảo quản hàng.

**Khi trả kết quả:** bên giao phải nhận được thông tin về phiên bản dùng đối chiếu, từng kết quả và phần còn mở. Phản hồi kỹ thuật đã nhận dữ liệu chưa phải việc bên giao đồng ý với chênh lệch. Bất đồng còn lại cần chủ hồ sơ và thời hạn xử lý được chấp thuận.

## 4. Phân loại chênh lệch mà không đánh mất sự việc

### 4.1. So tập mã thay vì chỉ so tổng kiện

Gọi `E` là tập kiện dự kiến theo căn cứ đang áp dụng, `O` là tập định danh đã quan sát trong lần kiểm, `A` là tập được chấp nhận nhận trong lần đó. Với mỗi phép so phải ghi rõ phiên bản và mốc chốt.

- `E ∩ A`: kiện trong phạm vi dự kiến đã được chấp nhận.
- `E − A`: phần dự kiến chưa được chấp nhận; trong đó có thể có kiện chưa tới, đang kiểm hoặc đang chờ quyết định.
- `O − E`: mã quan sát ngoài phạm vi; chưa được tự kết luận tất cả là hàng nhận thừa.
- `O − A`: phần quan sát chưa được chấp nhận, cần phân loại người giữ và lý do.

Nếu dự kiến A/B/C nhưng thực thấy A/B/X, tổng ba bằng ba vẫn có C thiếu và X ngoài phạm vi. Nếu chấp nhận A/B, C chưa đến và X đang ở bên vận chuyển, không ghi kho đã nhận ba. Các tập phải là mã kiện đã phân giải, không phải nguyên chuỗi nhãn chưa nối với danh tính vật lý.

### 4.2. Bảng quyết định mẫu

| Tình huống | Kết quả phải giữ | Hướng xử lý trước khi đi tiếp |
| --- | --- | --- |
| Đúng kiện, đúng phạm vi, kiểm đạt | Chấp nhận nhận theo mức kiểm thực hiện | Ghi hồ sơ nhận và quyền đi tiếp theo chính sách |
| Có trong thông báo, chưa thấy hàng | Chưa nhận; thiếu hoặc chưa tới trong lượt hiện tại | Xác minh bên giao, kho xuất, khả năng còn trên xe và kế hoạch bổ sung |
| Có hàng, không có trong phạm vi | Quan sát ngoài phạm vi | Xác minh đúng chủ hàng/chuyến; chỉ nhận khi có chấp thuận riêng |
| Cùng mã xuất hiện trên hai vật thể | Xung đột danh tính | Không chọn tự động; tách quan sát và bảo toàn bằng chứng |
| Đúng kiện, chứng từ có phiên bản mâu thuẫn | Chờ căn cứ áp dụng | Xác minh nguồn/thẩm quyền; ghi rõ có hoặc chưa chuyển nhận giữ |
| Đúng kiện, vỏ ngoài bất thường | Kết quả ngoại quan và quyết định nhận riêng | Có thể nhận bảo lưu nếu được phép; không suy tình trạng nội dung hoặc nguyên nhân |
| Nhận vật chứa niêm phong, chưa kiểm con | Nhận cấp ngoài và mức kiểm | Chỉ suy xuống cấp con khi điều kiện thỏa thuận cho phép, có phạm vi rõ |
| Hàng tới trước ASN | Chưa có căn cứ dự kiến hoặc tiếp nhận theo ngoại lệ đã duyệt | Không tạo ASN giả; mở căn cứ nhận và đối chiếu bổ sung có dấu vết |
| Sự kiện nhận gửi lại hoặc tới muộn | Giữ dữ liệu nguồn cùng kết quả xử lý | Không tăng nhận kép, không làm lùi kết quả đã xác minh |

Bảng này là mô hình học tập, không thay thế quyền quyết định cụ thể của đơn vị. Trường hợp chưa rõ danh tính hàng, dấu hiệu không an toàn hoặc loại hàng ngoài năng lực được chuyển người chuyên trách theo quy trình, không tự mở/thử để tìm câu trả lời.

### 4.3. Đối chiếu cấu trúc bao–kiện có hiệu lực

ASN có thể mô tả bao `B01` chứa K1/K2/K3. Tới kho, mã bao đúng nhưng niêm phong khác hoặc có bằng chứng đã mở trước đó. Không dùng quan hệ ban đầu để tự xác nhận đủ ba kiện con. Cần biết quan hệ chứa ở mốc nào, niêm phong nào và bên nào đã xác nhận sau thay đổi.

Nếu thỏa thuận chỉ nhận bao nguyên niêm phong, phải ghi “nhận bao theo mức kiểm ngoài”, kèm phiên bản danh sách con tham chiếu. Nếu mở bao và kiểm thực tế sau đó, đó là một sự kiện mới với kết quả mới; không sửa câu xác nhận ban đầu thành đã đếm đủ con tại cùng thời điểm.

Một vật chứa có thể được tái sử dụng. Mã tài sản lồng/pallet không được coi là mã duy nhất của cùng một tải hàng ở mọi chuyến. Hồ sơ đối chiếu phải trỏ đúng đợt sử dụng hoặc tập thành phần đã xác nhận.

## 5. Nhật ký và trạng thái phải giữ được các mốc khác nhau

Một bản ghi đủ dùng cần nối mã thông báo/bản sửa, chứng từ, kiện hoặc dòng hàng, lần kiểm, bên giao/nhận, địa điểm, người và thiết bị thao tác. Lưu kết quả đối chiếu, quyết định áp dụng cùng lý do, không chỉ một ô “khớp/không khớp”.

| Mốc | Ý nghĩa trong hồ sơ | Ví dụ không được thay thế |
| --- | --- | --- |
| Phát hành thông báo | Nguồn công bố nội dung phiên bản | Giờ máy chủ kho tải tệp về |
| Sự việc | Hàng được xuất trình, kiểm hoặc được nhận giữ ngoài thực tế | Giờ thiết bị đồng bộ sau mất mạng |
| Tiếp nhận dữ liệu | Hệ thống biết bản tin lúc nào | Bằng chứng hàng đã ở kho từ trước |
| Xác minh/chấp nhận | Người có quyền cho dữ liệu đủ hiệu lực nghiệp vụ | Một bản quét chưa kiểm hoặc một tệp đã tải lên |
| Chốt báo cáo | Những dữ kiện được phép dùng ở mốc báo cáo | Tất cả thông tin chỉ có ở tương lai |

Báo cáo lúc 08:15 có thể nêu “bốn kiện đã chấp nhận”, kèm tập mã chưa nhận và tập ngoài phạm vi theo phiên bản đang biết. Khi 08:20 nhận được bản sửa có căn cứ hiệu lực trước đó, cần tạo lần đánh giá mới và giải thích sự thay đổi. Không sửa âm thầm báo cáo 08:15 rồi nói rằng hệ thống luôn biết đúng bản sửa.

Trạng thái nhận hàng có thể hoàn tất về số kiện trong khi bảo lưu bao bì hoặc tranh chấp chứng từ chưa đóng. Tương tự, kho đã nhận đủ không chứng minh vận đơn đã giao người nhận hay khoản COD đã thu/nộp. Cần giữ liên kết, nhưng không cho một trạng thái đóng mọi công việc khác.

## 6. Ví dụ hoàn chỉnh: bản sửa tới muộn, nhận bổ sung và kiện ngoài phạm vi

### 6.1. Dữ kiện cùng quy tắc đã chốt

Kho `KHO-D` nhận kiện chuyển tiếp từ bên vận chuyển `VC-T`. Đơn `DH-930` có vận đơn `VD-930A` gồm K1/K2/K3 và `VD-930B` gồm K4/K5/K6 theo kế hoạch đầu. Mỗi kiện có mã nội bộ đã xác minh; nhãn đối tác được ánh xạ tới đúng mã này. Nội dung hàng là sách và đồ nhựa thông thường, không thuộc hàng cần xử lý chuyên biệt.

| Kiện | Vận đơn | COD kế hoạch V1 | COD đang áp dụng sau V2 |
| --- | --- | ---: | ---: |
| K1 | VD-930A | 100.000 đồng | 100.000 đồng |
| K2 | VD-930A | 200.000 đồng | 200.000 đồng |
| K3 | VD-930A | 150.000 đồng | 150.000 đồng |
| K4 | VD-930B | 250.000 đồng | 250.000 đồng |
| K5 | VD-930B | 300.000 đồng | 300.000 đồng |
| K6 | VD-930B | 50.000 đồng | Không thuộc phạm vi tiếp tục; đã rút trước nhận kho |
| **Tổng** | Hai vận đơn | **1.050.000 đồng** | **1.000.000 đồng** |

Các căn cứ có trong tình huống:

- ASN `A-930/V1` phát hành 07:00, dự kiến K1–K6.
- Danh sách đóng/gửi `PK-930/1` do kho nguồn ký lúc 07:10 cũng liệt kê K1–K6. Tài liệu này giữ nguyên, không bị xóa khi có bản sửa.
- ASN `A-930/V2` phát hành 07:50, thay thế toàn bộ danh sách bằng K1–K5 vì khách đã được chấp thuận rút K6 trước nhận kho. Kho đích chưa tải được V2 cho đến 08:20.
- Bên vận chuyển vẫn đưa K6 theo xe vì chỉ dẫn rút chưa được áp dụng kịp ở khâu xếp. K5 bị để lại kho nguồn. Có thêm X1 của khách khác bị xếp nhầm chuyến.
- Chính sách cho nhận tách từng kiện đúng danh tính; nhận bảo lưu ngoại quan được quản lý ca duyệt. K6 và X1 không được kho đích chấp nhận giữ tạm; chúng nằm trên phương tiện, do VC-T giữ trong lúc chờ xử lý.
- K4 có góc vỏ bị móp. Kho chỉ kiểm mã và mặt ngoài, chưa mở nội dung. Quản lý ca cho nhận giữ với bảo lưu, chặn đi tiếp cho tới quyết định riêng.

Không có quy tắc nào trong tình huống cho phép dùng chữ ký của PK-930/1 để xác nhận kho đích đã nhận đủ sáu kiện. V2 thay căn cứ dự kiến cho lần đánh giá tiếp theo, nhưng không xóa lý do chuyến thực tế mang sai phần hàng.

### 6.2. Nhật ký kiểm và quyết định

| Thời điểm sự việc | Dữ kiện và bằng chứng | Kết quả nghiệp vụ được phép |
| --- | --- | --- |
| 08:00 | VC-T xuất trình K1/K2/K3/K4/K6/X1; máy quét có tám dòng vì K2 và K3 được đọc lại | Sáu mã khác nhau được quan sát; chưa có xác nhận nhận kho chỉ từ việc đọc mã |
| 08:08 | Đối chiếu theo V1 hiện biết: K5 không có; X1 ngoài phạm vi; K4 móp góc | Mở hồ sơ K5 thiếu, X1 ngoài phạm vi, K4 ngoại quan; chưa kết luận mất hàng hoặc hàng bên trong hỏng |
| 08:10 | Người nhận kho và VC-T ký nhận K1–K4, ghi riêng bảo lưu K4 | Kho nhận bốn kiện; VC-T vẫn giữ K6/X1; K5 chưa tới |
| 08:15 | Chốt báo cáo R1 theo V1 và bằng chứng đã biết | Dự kiến sáu; nhận bốn; chưa nhận K5/K6; X1 ngoài phạm vi; K6 tuy xuất trình nhưng chưa được chấp nhận |
| 08:20 | Kho tải V2; xác minh nguồn và hồ sơ rút K6 phát hành 07:50 | Căn cứ hiện áp dụng còn K1–K5; K6 trở thành ngoài phạm vi, không bị đổi thành “đã nhận rồi hủy” |
| 08:25 | Bên giao xác nhận K5 còn tại kho nguồn, lập kế hoạch bổ sung; K6/X1 theo xe rời kho đích | Hồ sơ K5 chuyển sang chờ bổ sung có chủ; không coi K6 đã được kho trả vì kho chưa nhận |
| 09:00 | Thiết bị tải lại bản quét 08:00, gồm cả K2/K3 lặp; có dòng “xe tới” gửi muộn | Bổ sung dấu vết truyền nhận; tổng nhận kho vẫn bốn, không lùi trạng thái hay tự nhận K6/X1 |
| 10:10 | Chuyến bổ sung xuất trình K5; kiểm đúng mã và mặt ngoài | Có quan sát mới; không sửa lượt 08:10 |
| 10:20 | Biên bản `NB-930/2` được hai bên xác nhận cho K5 | Kho nhận thêm một, tổng năm theo V2; hồ sơ thiếu K5 có kết quả bổ sung |
| 11:00 | Khách cho chuyển K4 vào luồng hoàn về nguồn sau khi xem hồ sơ ngoài | Mở yêu cầu hoàn đúng K4; chưa ghi đã hoàn cho tới khi nguồn có bằng chứng nhận hoàn |

Giả định tại 11:00 không có người xác nhận nội dung K4 bị hỏng. Hồ sơ chỉ ghi góc vỏ móp, ảnh và các bên nhận giữ; quyết định hoàn là lựa chọn vận hành của khách, không phải kết luận ai phải bồi thường.

### 6.3. Sản phẩm đầu ra: bảng đối chiếu theo mốc

| Phạm vi | Báo cáo R1 lúc 08:15, căn cứ V1 | Báo cáo R2 sau 08:20, căn cứ V2 | Sau nhận bổ sung 10:20 |
| --- | --- | --- | --- |
| Dự kiến | K1–K6: 6 kiện | K1–K5: 5 kiện | K1–K5: 5 kiện |
| Đã chấp nhận nhận | K1–K4: 4 kiện | K1–K4: 4 kiện | K1–K5: 5 kiện |
| Trong dự kiến chưa nhận | K5, K6 | K5 | Không còn |
| Quan sát ngoài phạm vi | X1 | K6, X1 | K6/X1 là quan sát đã xử lý theo lượt trước, không cộng vào lần nhận mới |
| Bảo lưu đang mở | K4 ngoại quan | K4 ngoại quan | K4 có quyết định hoàn; theo dõi thực hiện hoàn riêng |
| Người giữ được xác nhận | Kho giữ K1–K4 | Kho giữ K1–K4 | Kho giữ K1–K5 trước các bàn giao sau đó |

Tại 08:15, tổng sáu dự kiến không được sửa thành bốn. Tại 08:20, tổng năm không phải do kho tự giảm để che thiếu K5; nó xuất phát từ một bản sửa đã xác minh với lý do và thẩm quyền. Sau 10:20, việc nhận đủ năm không xóa bảo lưu K4 hoặc biến K4 thành đã giao khách.

Hồ sơ chênh lệch rút gọn:

| Mã hồ sơ | Câu hỏi cần giải quyết | Kết quả và căn cứ | Phần việc còn theo dõi |
| --- | --- | --- | --- |
| CL-K5 | K5 có được xuất/đưa tới kho đích trong lượt đầu không? | Bên giao xác nhận còn nguồn; NB-930/2 nhận 10:20 | Đóng thiếu sau xác nhận bổ sung và phản hồi được nhận; giữ lịch sử lượt đầu |
| CL-K6 | Vì sao có trên xe nhưng phạm vi V2 đã rút? | Chỉ dẫn xếp chưa áp dụng; chưa nhận kho, VC-T giữ | Xác nhận VC-T xử lý đúng yêu cầu rút, không ghi giả bàn giao trả từ kho |
| CL-X1 | X1 thuộc ai và có được nhận ở đây không? | Thuộc khách khác, không có căn cứ nhận tại KHO-D | VC-T xử lý chuyến sai; giữ phản hồi từ chối đúng phạm vi |
| BL-K4 | K4 đã quan sát bất thường gì, ai giữ và có được đi tiếp không? | Ảnh góc móp, kho nhận bảo lưu, khách duyệt hoàn | Theo dõi bàn giao hoàn và nhận tại nguồn; không tự kết luận tổn thất nội dung |

### 6.4. Liên hệ với giao cuối và COD

Sang ngày sau, K1/K2/K3/K5 lần lượt giao thành công, có POD gắn đúng kiện và lần giao. K3 từng có một lượt giao không thành công trước lượt giao thành công; kết quả cũ được giữ lại. K4 có bằng chứng nguồn đã nhận hoàn, không phát sinh COD thực thu của người nhận.

Bảng kê thô ghi K1 100.000, K2 200.000, K3 150.000, K3 gửi lại 150.000 và K5 300.000 đồng. Dòng K3 lặp tham chiếu cùng khoản thu và cùng kết quả, nên **900.000 đồng dòng thô − 150.000 đồng trùng = 750.000 đồng thực thu**. Quỹ chỉ xác nhận nhận 740.000 đồng, tạo chênh nộp 10.000 đồng có chủ xử lý. Khoản 250.000 đồng của K4 chưa thu không được gọi là thiếu nộp.

Nhận đủ tại kho, kết quả giao hỗn hợp và tiền còn chênh là ba kết luận cùng có thể đúng. Báo cáo vận đơn VD-930B phải cho biết K4 đã hoàn và K5 đã giao, không lấy K5 đại diện cho cả vận đơn. Đồng bộ lại POD hoặc bảng kê không tạo thêm lần giao, khoản thu hoặc kiện nhận kho.

### 6.5. Vì sao thiết kế này giữ được căn cứ?

1. **Phiên bản dự kiến tách khỏi thực tế:** V1, V2 và bản kê nguồn đều được giữ, nên giải thích được vì sao báo cáo R1 khác R2 mà không che lượt giao sai.
2. **Nhận giữ tách khỏi quan sát:** K6/X1 từng xuất hiện ở cổng nhưng chưa được kho nhận, nên không phát sinh một chuỗi nhận–trả giả.
3. **Bổ sung tách khỏi sửa lịch sử:** K5 được nhận ở lượt sau với biên bản riêng, không làm báo cáo lượt đầu thành đủ.
4. **Bảo lưu tách khỏi kết luận tổn thất:** K4 có điều kiện đi tiếp và hồ sơ ngoại quan, nhưng không gán trách nhiệm pháp lý từ ảnh vỏ móp.
5. **Dòng hàng tách khỏi dòng tiền:** COD dự kiến, thực thu, quỹ nhận và tiền chuyển chủ hàng là các mốc riêng; nhận kho không tự phát sinh tiền.

## 7. Quy tắc và tiêu chí nghiệm thu có thể kiểm bằng hồ sơ

| Mã | Dữ kiện kiểm thử | Kết quả phải quan sát được |
| --- | --- | --- |
| AC-01 | Gửi lại cùng ASN và cùng nội dung phiên bản | Một phạm vi dự kiến, nhiều dấu vết tiếp nhận nếu cần; không nhân lô hoặc công việc |
| AC-02 | Cùng mã phiên bản nhưng danh sách khác | Báo xung đột nguồn, không âm thầm chọn bản tới sau |
| AC-03 | Dự kiến A/B/C, thấy A/B/X | Chỉ ra C chưa nhận và X ngoài phạm vi dù tổng cùng bằng ba |
| AC-04 | Quét lại B ba lần trong cùng lượt | Tập B chỉ có một; lưu quan sát lặp mà không tăng số nhận |
| AC-05 | Nhận bảo lưu K4 nhưng chưa mở | Ghi rõ mức kiểm và chặn/cho đi tiếp theo quyết định; không xác nhận nội dung |
| AC-06 | ASN V2 tới sau bản nhận một phần | Đánh giá lại có phiên bản, giữ bản nhận và báo cáo trước đó |
| AC-07 | Bản sửa rút kiện đã nhận | Mở xử lý phần hàng đang giữ, không xóa lần nhận để khớp dự kiến |
| AC-08 | Bao nguyên niêm phong được nhận nhưng chưa kiểm con | Kết quả cấp ngoài không tự trở thành đếm thực tế cấp con ngoài thỏa thuận |
| AC-09 | Một kiện thiếu được bổ sung lần sau | Tổng lũy kế không trùng, có liên kết thiếu–bổ sung và thời điểm thật |
| AC-10 | Bản tin xe tới gửi muộn sau biên bản nhận | Bổ sung lịch sử, không hạ kết quả đã xác minh thành mới tới cổng |
| AC-11 | Nhận đủ kho nhưng một kiện hoàn, một kiện giao | Trạng thái vận đơn giữ kết quả hỗn hợp, không tự đóng giao toàn đơn |
| AC-12 | Bảng kê COD có khoản gửi lại và tiền nộp lệch | Loại trùng có căn cứ, giữ thực thu gốc, mở chênh nộp riêng |

Một tiêu chí chỉ đạt khi kiểm được cả đầu vào lẫn bằng chứng đầu ra. Dòng thông báo “thành công” của màn hình chưa đủ để chứng minh dữ liệu nguồn được giữ, phiên bản đúng hay quyền nhận giữ đã đổi. Không cần chạy một hệ thống thật để thiết kế tiêu chí, nhưng yêu cầu phải nêu được hồ sơ nào sẽ được dùng khi nghiệm thu.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi thực nhận bằng số ASN ngay khi xe tới | Thiếu hàng bị che, không truy được ai đã kiểm | Chốt tập quan sát và tập chấp nhận riêng theo lần bàn giao |
| So tổng bằng nhau là kết luận khớp | Nhầm kiện C thành X, sai chủ hàng hoặc tuyến | So tập mã đã phân giải; tách thiếu và ngoài phạm vi |
| Tự giảm số dự kiến cho bằng số nhận | Mất nghĩa vụ chưa hoàn tất và dấu vết thay đổi | Giữ phiên bản dự kiến; sửa chỉ khi có nguồn/thẩm quyền/lý do được xác minh |
| Chữ ký một bao được dùng để xác nhận đủ mọi kiện con | Bỏ qua mức kiểm và bất thường niêm phong | Ghi cấp kiểm, điều kiện suy xuống con và kiểm bổ sung riêng |
| Bản sửa hoặc quét tới sau luôn ghi đè trạng thái | Lùi hành trình, nhân lần nhận hoặc xóa kết quả đã xác nhận | Giữ các mốc sự việc/tiếp nhận/chấp nhận và đánh giá theo căn cứ |
| Hàng ngoài danh sách được gán vào kiện đang thiếu | Làm sai danh tính, POD và COD ở các chặng sau | Cách ly kết luận danh tính; xác minh chủ hàng và chấp thuận nhận riêng |
| Nhận bổ sung được sửa lùi vào biên bản lần đầu | Mất khả năng giải thích chênh lệch và báo cáo quá khứ | Tạo hồ sơ bổ sung, liên kết lần thiếu và tổng hợp không đếm kép |
| Nhận đủ kho bị coi là giao thành công/đối soát xong | Đóng sớm công việc giao, hoàn hoặc tiền | Giữ trạng thái theo đối tượng và nghĩa vụ; nối bằng chứng thay vì gộp trạng thái |

## Bài thực hành

### Bài 1 — Tổng bằng nhau nhưng sai phạm vi

ASN `ASN-11/V1` và bản kê nguồn đều có A/B/C, ba kiện. Trong lượt nhận `RN-11`, nhân viên quan sát A/B/X; B bị quét hai lần, tổng bốn dòng quét. Hai bên chỉ xác nhận nhận A/B. X chưa rõ chủ hàng, còn do bên vận chuyển giữ; không có quyết định nhận tạm.

Yêu cầu: lập tập dự kiến, quan sát và chấp nhận; ghi số kiện và chênh lệch; tạo hai câu hỏi xác minh kèm chủ xử lý; diễn đạt trạng thái vận đơn sao cho không đóng nhầm phần C.

### Bài 2 — Bản sửa rút một kiện đã được nhận

ASN `ASN-22/V1` gồm D/E/F, phát hành 07:00. Kho nhận D/E lúc 08:10 theo biên bản `RN-22/1`. Lúc 08:30, kho nhận V2 do bên gửi phát hành 08:20, đề nghị rút E, giữ D/F. Chỉ dẫn hoàn E chưa được người có quyền chấp thuận; E vẫn ở khu nhận kho. F đến 09:00 và được chấp nhận 09:10 bằng `RN-22/2`.

Yêu cầu: lập bảng tại 08:15, 08:35 và 09:15; phân biệt đề nghị thay đổi với quyền đã áp dụng; nêu điều không được xóa, người đang giữ E và điều kiện để kết thúc việc xử lý E.

### Bài 3 — Nhận đủ kho nhưng tiền chưa khớp

ASN còn hiệu lực gồm G/H/I; ba kiện đã được kho nhận đúng phạm vi trong hai lượt, có biên bản và không còn thiếu. Sau đó G giao thành công thu 180.000 đồng, H giao thành công thu 220.000 đồng, I nhận hoàn về nguồn và chưa từng thu COD. Bảng kê thô có G 180.000, H 220.000 và bản gửi lại của cùng khoản H 220.000. Quỹ xác nhận nhận 390.000 đồng. Các khoản không có phí khấu trừ và không có điều chỉnh được duyệt.

Yêu cầu: lập kết quả nhận kho, kết quả hàng của vận đơn và bảng COD dự kiến/đã thu/đã nộp còn mở. Chỉ rõ vì sao không sửa H thành thu 210.000 đồng, không gọi toàn bộ COD của I là thiếu nộp và không tạo thêm một lần nhận H.

### Bài 4 — Danh sách mới không xóa phần hàng đã nhận ngoại tuyến

Các dữ kiện sau thuộc một tình huống độc lập, không cộng vào ví dụ DH-930:

- ASN `ASN-44/V1` đã được duyệt gồm J/K/L. Chính sách cho nhận tách theo từng kiện; thay danh sách dự kiến không tự ra lệnh hoàn, xóa nhận hoặc cho xuất kiện đã giữ.
- Lúc 09:10, kho và bên giao ký `RN-44/1` nhận J/K. Thiết bị của người nhận mất mạng, nhưng biên bản có mã, thời điểm sự việc và xác nhận hai bên; tới 09:40 hệ thống mới nhận và xác minh đầy đủ hồ sơ đó.
- V2 phát hành 09:15, đề nghị thay toàn bộ bằng J/L/M. Kho nhận dữ liệu 09:20; người có quyền chấp thuận lúc 09:35 cho phạm vi dự kiến hiện hành. Chưa có quyết định xử lý phần K đã nhận.
- M được xuất trình lúc 09:30 nhưng hai bên chưa chấp nhận nhận cho tới 09:45 qua `RN-44/2`. Trước 09:45, M vẫn do bên vận chuyển giữ; bản quét của M bị gửi lại hai lần cùng mã sự kiện.
- L dự kiến tới 10:00 nhưng tại 09:50 chưa có quan sát hay bằng chứng nhận. J/K vẫn ở kho; chưa phát sinh xuất, giao cuối hoặc thu COD cho cả bốn kiện.

Yêu cầu: lập bảng kết quả tại 09:25, 09:40 và 09:50, tách phạm vi dự kiến được chấp thuận, số nhận được hệ thống xác minh, số nhận thuộc phạm vi hiện hành, phần chưa nhận và người giữ K/M. Chỉ rõ khác biệt giữa chưa biết và chưa xảy ra; đặt chủ công việc cho K và L; viết ba tiêu chí nghiệm thu cho V2, bản nhận ngoại tuyến và bản quét M gửi lại.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đối chiếu theo tập mã:** kết quả của RN-11 là:

   | Đại lượng | Tập mã | Số kiện |
   | --- | --- | ---: |
   | Dự kiến theo ASN-11/V1 | A/B/C | 3 |
   | Quan sát sau loại lượt đọc lặp | A/B/X | 3 |
   | Được hai bên chấp nhận nhận | A/B | 2 |
   | Trong dự kiến chưa nhận | C | 1 |
   | Quan sát ngoài dự kiến, chưa nhận giữ kho | X | 1 |

   Câu hỏi thứ nhất là C đã được kho nguồn xuất trên chuyến này hay vẫn ở nguồn; giao đầu mối bên giao phối hợp kho nguồn, có người nhận việc và hạn trả lời theo quy trình. Câu hỏi thứ hai là X thuộc chủ hàng/chuyến nào, ai được quyết định điểm nhận; đầu mối bên vận chuyển chịu tra cứu và phản hồi. Kho giữ A/B, bên vận chuyển giữ X; vị trí C chưa có căn cứ trong đề. Vận đơn chỉ được ghi nhận một phần A/B, C còn mở. Cùng tổng ba mã không tạo khớp danh tính, còn lần đọc B thứ hai chỉ là quan sát lặp.

2. **Bài 2 — Bảo toàn nhận giữ khi có đề nghị rút:** không đồng nhất nguồn phát hành V2 với việc kho đã được phép thực hiện mọi thay đổi.

   | Mốc báo cáo | Kết quả nhận được biết | Căn cứ thay đổi và phần còn mở | Người giữ E |
   | --- | --- | --- | --- |
   | 08:15 | D/E đã nhận theo RN-22/1; F chưa nhận | V1 gồm D/E/F | Kho |
   | 08:35 | Vẫn có kết quả nhận D/E; chưa nhận F | V2 đề nghị D/F; quyền áp dụng và chỉ dẫn xử lý E phải được xác minh, không âm thầm xóa E | Kho |
   | 09:15 | Có RN-22/2 nhận F lúc 09:10; tổng lịch sử đã nhận D/E/F | F được nhận bổ sung; hồ sơ rút/chuyển hướng E chưa có kết quả hoàn trong đề | Kho |

   Giữ nguyên hai biên bản, thời điểm và người xác nhận; không sửa RN-22/1 thành chỉ nhận D. Người có quyền phải chốt phạm vi V2 được áp dụng và hướng xử lý E. Nếu duyệt hoàn thì tạo nhiệm vụ riêng và theo dõi bằng chứng bên nhận tiếp theo chấp nhận đúng E; phê duyệt hoặc xuất lệnh chưa kết thúc nhận giữ của kho. Nếu chưa có quyết định, E còn ở kho với chủ hồ sơ và quyền đi tiếp được kiểm soát. Như vậy dữ liệu vẫn giải thích được cả E đã nhận và E đang bị đề nghị rút.

3. **Bài 3 — Hàng và tiền có kết luận riêng:** nhận kho đủ G/H/I trong hai lượt, không còn thiếu nhận. Kết quả hàng hiện tại là G/H đã giao và I đã được nguồn nhận hoàn; không gắn “giao thành công toàn bộ” cho vận đơn.

   | Chỉ tiêu COD | Kết quả có căn cứ |
   | --- | --- |
   | Kế hoạch của I và tổng kế hoạch đầy đủ | Chưa được cung cấp; cần tra đúng hồ sơ nguồn, không bịa số |
   | Tổng dòng bảng kê thô | 180.000 + 220.000 + 220.000 = 620.000 đồng |
   | Khoản lặp cùng H | 220.000 đồng, chỉ tính một khoản thu H |
   | Thực thu G/H hợp lệ | 400.000 đồng |
   | Quỹ xác nhận nhận | 390.000 đồng |
   | Chênh nộp còn mở | 10.000 đồng, giao đầu mối thu/nộp cùng bộ phận đối soát xác minh |
   | Tiền I đã thu | 0 đồng; COD kế hoạch chưa thu của I không phải tiền đã thu bị thiếu nộp |

   Không sửa H thành 210.000 để cân quỹ, vì bằng chứng thu là 220.000 và chênh lệch đang nằm ở mốc nộp. Không tạo thêm lần nhận H vì bảng kê tiền là bằng chứng khác loại với biên bản nhận kho. Cần giữ liên kết để tra soát, không cho một dòng truyền lại phát sinh hàng hoặc tiền mới; cũng chưa được suy ra người hưởng COD đã nhận 390.000 đồng.

4. **Bài 4 — Báo cáo theo dữ liệu đã được xác minh:** bảng dưới đây thể hiện kết luận hệ thống được phép công bố tại từng mốc, không phủ nhận sự việc 09:10 đã xảy ra ngoài hiện trường.

   | Mốc | Phạm vi dự kiến được chấp thuận | Nhận kho đã được hệ thống xác minh | Nhận thuộc phạm vi hiện hành | Phần trong dự kiến chưa có nhận được xác minh | K/M và việc cần làm |
   | --- | --- | --- | --- | --- | --- |
   | 09:25 | V1: J/K/L; V2 còn chờ duyệt | Chưa có RN-44/1 được tiếp nhận/xác minh | Chưa kết luận từ hồ sơ nhận | J/K/L chưa có nhận được xác minh ở mốc dữ liệu này; không gọi cả ba chắc chắn chưa tới | Nhận giữ J/K đã xảy ra ngoài hiện trường 09:10 nhưng hệ thống chưa có căn cứ xác minh; M chưa được chấp nhận, bên vận chuyển giữ |
   | 09:40 | V2: J/L/M, được chấp thuận 09:35 | J/K theo RN-44/1, sự việc 09:10; tổng 2 | J: 1; K nằm ngoài dự kiến hiện hành nhưng có nhận giữ thật | L/M: 2 | Kho giữ K, mở xử lý kiện đã nhận bị rút khỏi danh sách; M vẫn ở bên vận chuyển trước RN-44/2 |
   | 09:50 | V2: J/L/M | J/K/M; tổng lịch sử 3 kiện nhận | J/M: 2 | L: 1 | Kho giữ K và M; K chờ quyết định riêng, L chờ bên giao cung cấp/tiếp tục thực hiện theo kế hoạch |

   Không cộng số nhận thuộc V2 với K rồi tuyên bố V2 nhận đủ ba: danh tính L vẫn thiếu. Không xóa nhận K để làm danh sách mới khớp; cũng không ghi rằng 09:40 mới là giờ thực nhận J/K. Chủ hồ sơ K là đầu mối nhận kho phối hợp người có quyền duyệt thay đổi và bên giao; cần quyết định đi tiếp/hoàn cùng chứng từ bàn giao thật. Chủ công việc L là đầu mối bên giao, phối hợp điều phối nhận kho theo lịch tới 10:00; ở 09:50 chưa có dữ kiện quá lịch hoặc mất kiện.

   Ba tiêu chí nghiệm thu: (a) tiếp nhận V2 ở 09:20 vẫn hiển thị đang chờ chấp thuận, chỉ đổi căn cứ hiện hành sau duyệt 09:35 và giữ V1; (b) nhận RN-44/1 lúc 09:40 giữ giờ sự việc 09:10, J/K mỗi kiện một kết quả, đồng thời giữ báo cáo 09:25 và tạo đánh giá mới; (c) gửi lại cùng bản quét M không tạo thêm nhận, chỉ RN-44/2 đúng phạm vi mới đưa M vào tập chấp nhận lúc 09:45. Cả ba phải kiểm được bằng phiên bản, hồ sơ quyết định và mã kết quả, không chỉ thông báo “thành công”.

</details>

## Câu hỏi tự kiểm tra

1. ASN hợp lệ có chứng minh kho đích đã nhận đủ hàng không? Cần thêm loại căn cứ nào?
2. Vì sao so tổng ba kiện dự kiến với ba mã đã quan sát vẫn chưa đủ để xác nhận khớp?
3. Nhận một bao nguyên niêm phong khác gì với kiểm đủ mọi kiện con trong bao?
4. Khi một ASN mới loại kiện đã được nhận, vì sao không được xóa dòng nhận của kiện đó?
5. Phân biệt thời điểm sự việc, thời điểm tiếp nhận và mốc chốt báo cáo giúp xử lý dữ liệu ngoại tuyến thế nào?
6. Kho đã nhận đủ theo ASN nhưng vận đơn có một kiện hoàn và tiền nộp lệch. Có được dùng kết quả nhận đủ để đóng cả ba việc không?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Không.** ASN là căn cứ dự kiến; cần hồ sơ kiểm và chấp nhận nhận đúng đối tượng, đúng mức kiểm, có vai trò xác nhận và bảo lưu. Thông báo của bên gửi không tự xác nhận hành động của bên nhận.
2. **Vì bằng tổng chưa bằng danh tính.** Tập A/B/X có cùng số phần tử với A/B/C nhưng vẫn thiếu C và có X ngoài phạm vi. Phải phân giải mã và so các tập tương ứng, sau đó tách quan sát khỏi chấp nhận nhận giữ.
3. **Khác mức kiểm và phạm vi chứng minh.** Nhận bao theo điều kiện niêm phong chỉ xác nhận cấp ngoài trong phạm vi thỏa thuận; danh sách con là căn cứ tham chiếu, chưa phải đếm thực tế. Mở kiểm sau đó tạo kết quả mới chứ không mở rộng hồi tố chữ ký nhận bao.
4. **Vì thay phạm vi dự kiến không đảo sự việc nhận giữ.** Kho vẫn phải chỉ rõ ai giữ kiện và xử lý gì tiếp. Bản sửa có quyền áp dụng mới điều chỉnh căn cứ; hoàn/chuyển hướng còn cần quyết định và các bàn giao thật, không phải xóa lịch sử để khớp số.
5. **Chúng tách điều đã xảy ra với điều hệ thống đã biết ở từng lúc.** Hồ sơ đến muộn được xác minh có thể làm thay đổi kết luận hiện tại hoặc hồi cứu, nhưng phải giữ giờ sự việc gốc và báo cáo đã phát hành. Không dùng thứ tự tải lên để nhận kép hoặc viết lùi báo cáo như luôn có đủ thông tin.
6. **Không.** Nhận kho, kết quả giao/hoàn và đối soát tiền là ba nghĩa vụ có căn cứ riêng. Giữ trạng thái vận đơn hỗn hợp và hồ sơ chênh nộp đúng chủ xử lý; một kiện hoàn chưa thu không phải tiền đã thu nhưng thiếu nộp, còn nhận đủ không chứng minh đã chuyển tiền cho người hưởng.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng đơn, vận đơn, mã kiện đã phân giải và lần bàn giao; không lấy lượt đọc mã làm số kiện.
- [ ] Mỗi bảng đối chiếu ghi rõ ASN/bản kê, phiên bản, đơn vị và mốc chốt dữ liệu đang được dùng.
- [ ] Tách tập dự kiến, tập quan sát, tập chấp nhận; hiển thị rõ mã thiếu, ngoài phạm vi và chưa phân giải.
- [ ] Kết quả chấp nhận có người đủ quyền, thời điểm sự việc, mức kiểm và bảo lưu cụ thể của đúng phần hàng.
- [ ] Chữ ký vật chứa không được mở rộng thành kiểm con nếu điều kiện thỏa thuận và bằng chứng chưa cho phép.
- [ ] Bản sửa có nguồn, quyền áp dụng và hiệu lực được xác minh; không xóa nhận giữ hoặc báo cáo trước đó để khớp số.
- [ ] Nhận bổ sung liên kết hồ sơ thiếu và lượt nhận mới, tổng hợp lũy kế không đếm lại kiện cũ.
- [ ] Gửi trùng, cùng phiên bản khác nội dung và dữ liệu tới muộn có cách xử lý riêng, bảo toàn dấu vết nguồn.
- [ ] Mỗi kiện/hồ sơ còn mở có bên đang giữ, chủ xử lý, quyền đi tiếp và căn cứ cần có để kết thúc hoặc chuyển cấp.
- [ ] Nhận kho, POD/giao–hoàn và COD được kiểm riêng; tiền chưa thu, khoản trùng và chênh nộp không bị gộp hoặc bù bằng sửa bằng chứng.

## 8. Ghi nhớ khi duyệt kết quả đối chiếu

Một hồ sơ nhận kho đáng tin phải giữ được câu trả lời cho năm câu hỏi: **dự kiến theo bản nào, chứng từ nào xác nhận điều gì, đã quan sát/kiểm phần nào, ai chấp nhận nhận giữ và phần nào còn cần xử lý**. Khi có thông báo sửa, hàng bổ sung hoặc dữ liệu ngoại tuyến, hãy tạo quan hệ giữa các căn cứ thay vì làm chúng ghi đè lên nhau.

Đừng dùng tổng số để xóa sai khác ở danh tính, dùng chữ ký để mở rộng mức kiểm, hay dùng một trạng thái kho để đóng giao cuối và tiền thu hộ. Bảo toàn phạm vi và lịch sử giúp các bên giải quyết thiếu hàng, nhận nhầm và lệch COD mà không phải đoán lại sự việc từ một màn hình đã bị sửa.

## Tài liệu tham khảo

- [GS1 Logistic Label Guideline](https://www.gs1.org/docs/tl/GS1_Logistic_Label_Guideline.pdf): tham khảo quan hệ mã đơn vị logistics, Despatch Advice/ASN và phản hồi khi nhận. Việc chấp nhận theo mức kiểm nào cần được các bên thỏa thuận; không coi đọc mã là mặc định đã kiểm toàn bộ nội dung.
- [Microsoft Learn: Warehouse handling of inbound loads for purchase and inbound shipment orders](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/inbound-load-handling): đối chiếu cách tách dữ liệu lô dự kiến, đăng ký lượng đến và xử lý sai lệch trong một sản phẩm quản lý kho cụ thể; không áp cấu hình phần mềm này làm quy tắc chung của mạng kiện.
- [GS1 EPCIS Standard](https://ref.gs1.org/standards/epcis/2.0.1/): tra cứu mô hình sự kiện và các khái niệm thời điểm, địa điểm, giao dịch liên quan khi thiết kế dấu vết bàn giao. Các mã hồ sơ, trạng thái và quy tắc COD trong bài là thiết kế giả định, không phải bộ mã chuẩn EPCIS.
