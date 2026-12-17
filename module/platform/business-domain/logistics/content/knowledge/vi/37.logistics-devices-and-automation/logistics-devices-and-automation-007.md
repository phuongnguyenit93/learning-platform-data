# Định vị phương tiện và giới hạn khi suy ra vị trí của từng kiện

> **Trọng tâm bài học:** Phân tích khi nào có thể dùng vị trí phương tiện làm tham chiếu cho từng kiện, dựa trên quét xếp/dỡ, bảng kê và bàn giao còn hiệu lực. **Nguyên tắc cốt lõi:** Điểm định vị xe không chứng minh kiện đang trên xe, đã được giao hay đã thu COD; mức khẳng định phải theo đúng phạm vi và thời điểm của bằng chứng.

## Mục tiêu học tập

Sau bài học, người học cần có khả năng:

- Phân biệt vị trí đo được của phương tiện với vị trí suy luận của kiện và nơi ghi nhận kiện gần nhất.
- Xác định điều kiện để liên kết một kiện với một chặng vận chuyển và phương tiện đang thực hiện chặng đó.
- Thiết kế quy tắc khi thiếu quét mã, đổi xe, giao một phần, mất kết nối, nhận sự kiện muộn hoặc có bằng chứng mâu thuẫn.
- Viết tiêu chí nghiệm thu không biến điểm định vị thành bằng chứng giao hàng, bằng chứng bàn giao hoặc bằng chứng thu hộ.
- Chọn cách hiển thị và cảnh báo để nhân viên không phải ra quyết định trên một mức chính xác mà dữ liệu thực tế không có.

## 1. Bối cảnh và phạm vi

Một điểm định vị của xe cho biết thiết bị được gắn với xe đã báo ở đâu tại một thời điểm. Điểm đó không tự chứng minh mọi kiện dự kiến đi trên xe đều đang ở cùng vị trí. Kiện có thể chưa được xếp lên, đã dỡ xuống, được đổi xe hoặc thuộc một bảng kê đã hết hiệu lực.

Trong nghiệp vụ logistics, sự khác biệt này quyết định cách trả lời câu hỏi “hàng của tôi ở đâu?”, cách điều phối trung chuyển và cách nghiệm thu tính năng theo dõi hành trình. Bài học tập trung vào việc sử dụng dữ liệu định vị của đội xe được phép theo dõi để hỗ trợ vận hành kho và giao nhận. Toàn bộ mã định danh, địa điểm và mốc thời gian trong ví dụ là giả lập; không dùng để theo dõi người hay phương tiện ngoài phạm vi được cấp quyền.

Không cần phân tích cách chế tạo thiết bị định vị hay thuật toán điều khiển phương tiện. Điều cần làm rõ là dữ liệu thiết bị cho phép và không cho phép kết luận điều gì về hàng hóa.

## 2. Phân biệt đúng đối tượng trước khi nối dữ liệu

### 2.1. Các đối tượng nghiệp vụ không thay thế nhau

| Đối tượng | Ý nghĩa trong bài | Không được suy ra tự động |
|---|---|---|
| Đơn hàng | Yêu cầu mua hoặc giao một tập hàng; có thể được chia thành nhiều kiện | Các kiện cùng đơn luôn ở cùng một xe hoặc được giao cùng lúc |
| Kiện hàng | Đơn vị vật lý có mã riêng để quét, xếp, dỡ và bàn giao | Vị trí kiện chỉ từ trạng thái của đơn hàng |
| Vận đơn | Hồ sơ vận chuyển dùng để quản lý dịch vụ, tuyến và nghĩa vụ giao nhận; quan hệ với kiện tùy mô hình doanh nghiệp | Một mã vận đơn luôn tương đương đúng một kiện |
| Lần giao | Một lần thực hiện giao cho người nhận, có kết quả và bằng chứng riêng | Xe đi qua điểm nhận đồng nghĩa đã có một lần giao hợp lệ |
| Chặng vận chuyển | Một đoạn vận hành giữa hai điểm bàn giao, có thời gian và phương tiện thực hiện | Xe được phân công ban đầu sẽ thực hiện toàn bộ chặng |
| Phương tiện | Xe hoặc đơn vị vận tải được quản lý trong đội xe được phép theo dõi | Mọi thiết bị từng gắn trên xe luôn đại diện cho xe đó |
| Thiết bị định vị | Nguồn gửi điểm vị trí của phương tiện theo liên kết thiết bị–xe có hiệu lực | Thiết bị trực tiếp đo vị trí từng kiện trên xe |
| Bảng kê chuyến/chặng | Danh sách hàng dự kiến hoặc đã xác nhận đi theo chuyến/chặng | Một dòng trong danh sách dự kiến là bằng chứng đã xếp hàng |

Trong ví dụ xuyên suốt, đơn `DH-27` có hai kiện `K-27A`, `K-27B`; vận đơn `VD-27` quản lý cả hai kiện. Đây là mô hình giả định cho bài học, không phải quy tắc áp dụng cho mọi hệ thống. Nếu doanh nghiệp dùng một vận đơn cho mỗi kiện, BA phải mô tả lại quan hệ tương ứng mà vẫn giữ định danh vật lý của kiện.

Một lần giao cũng phải nêu rõ áp dụng cho kiện nào. Kết quả “đã giao” của `K-27A` không được tự đóng lần giao của `K-27B`, và không được biến đơn hàng thành hoàn tất khi vẫn còn nghĩa vụ giao.

### 2.2. Chuỗi liên kết cần kiểm tra

```mermaid
flowchart TD
    A["Kiện hàng có mã riêng"] --> B["Dòng xếp hàng đã xác nhận trên bảng kê có phiên bản"]
    B --> C["Chặng vận chuyển đang có hiệu lực"]
    C --> D["Phương tiện thực tế thực hiện chặng"]
    D --> E["Thiết bị gắn đúng xe tại thời điểm đo"]
    E --> F["Điểm định vị có thời điểm và chất lượng sử dụng được"]
    F --> G{"Đủ liên kết và điểm nằm trong khoảng tải hợp lệ?"}
    G -->|Có| H["Hiển thị vị trí xe tham chiếu và tuổi dữ liệu"]
    G -->|Không| I["Chỉ nêu ghi nhận đã xác thực và mở đối soát nếu cần"]
```

Chỉ cần một mắt xích chưa chắc chắn, kết luận về vị trí kiện phải giảm mức khẳng định. Ví dụ, xe đã xuất bến nhưng `K-27B` chỉ có trong bảng kê dự kiến thì chưa đủ cơ sở để nói kiện đang trên xe.

Nếu có container, lồng hoặc túi gom hàng, chuỗi có thêm quan hệ kiện–đơn vị chứa–phương tiện. Quét mã một lồng chỉ có giá trị đối với các kiện nếu thành phần lồng đã được xác nhận, quan hệ còn hiệu lực và quy trình kiểm soát mở/đóng lồng được đáp ứng. Không được lan truyền vị trí cho danh sách thành phần đã cũ hoặc đang tranh chấp.

## 3. Ba câu trả lời khác nhau cho câu hỏi “kiện ở đâu?”

### 3.1. Vị trí phương tiện đo được

Ví dụ: “Xe `XE-18` báo vị trí tại đoạn đường giả lập L, lúc 08:24.”

Đây là thông tin về thiết bị và xe tại thời điểm đo. Dữ liệu cần kèm thời điểm ghi nhận, thời điểm hệ thống nhận và thông tin chất lượng nếu nguồn cung cấp có trả về. Dấu chấm di chuyển trên bản đồ không làm cho dữ liệu hàng hóa tự trở thành dữ liệu thời gian thực.

### 3.2. Vị trí kiện suy luận từ phương tiện

Ví dụ: “`K-27A` được xác nhận đi trên `XE-18`, chặng Kho Sen → Kho Trúc; vị trí xe gần nhất ghi nhận lúc 08:24.”

Kết luận gồm hai phần bằng chứng độc lập:

1. Bằng chứng kiện đang thuộc tải hàng của chặng và chưa có sự kiện kết thúc liên kết đó.
2. Điểm định vị sử dụng được của phương tiện thực hiện chặng.

Nên thể hiện rõ đây là vị trí suy luận. Ngay cả khi hai bằng chứng đều tốt, không nên nói “đã đo được kiện tại đây” nếu kiện không có nguồn đo vị trí riêng.

### 3.3. Nơi ghi nhận kiện gần nhất

Ví dụ: “Lần quét vật lý gần nhất: cửa xếp số 2, Kho Sen, lúc 08:05.”

Đây là sự kiện đã xảy ra, không phải khẳng định kiện vẫn còn ở đó. Sau khi xe rời kho, nhãn “đang ở Kho Sen” có thể sai; nhãn “lần quét gần nhất tại Kho Sen” vẫn phản ánh đúng lịch sử đã ghi nhận.

### 3.4. Mức khẳng định nên dùng

| Tình trạng bằng chứng | Cách diễn đạt phù hợp | Cách diễn đạt dễ gây hiểu nhầm |
|---|---|---|
| Có xác nhận xếp kiện, liên kết chặng hợp lệ, vị trí xe còn mới | Đang vận chuyển trên xe đã xác nhận; hiển thị vị trí xe tham chiếu | Vị trí chính xác của kiện |
| Có liên kết tải hàng nhưng điểm xe đã cũ | Vị trí xe cập nhật lần cuối lúc…; hiện chưa có điểm mới | Kiện đang tại dấu chấm này |
| Chỉ có phân công/bảng kê dự kiến | Dự kiến đi chuyến…; chưa đủ xác nhận xếp kiện | Kiện đang trên xe đã phân công |
| Có quét kiện ở kho nhưng chưa đủ bằng chứng xuất kho | Lần ghi nhận kiện gần nhất tại kho… | Kiện chắc chắn đang nằm trong kho |
| Có quét dỡ kiện sau thời điểm xếp | Đã ghi nhận dỡ tại điểm…; ngừng dùng vị trí xe cũ cho kiện | Kiện vẫn di chuyển theo xe cũ |
| Có bằng chứng mâu thuẫn | Cần đối soát vị trí/bàn giao; nêu sự kiện gần nhất đã xác thực | Chọn nguồn mới nhận nhất rồi khẳng định vị trí |

“Chưa xác định” là một kết quả hợp lệ. Nó tốt hơn một vị trí có vẻ cụ thể nhưng không được chứng minh.

## 4. Vị trí, trạng thái vận chuyển và trách nhiệm là ba trục riêng

Một thiết kế dễ sai là dùng một trường `status` để đồng thời biểu diễn nơi ở, tiến độ giao hàng và người chịu trách nhiệm. Khi định vị mất kết nối, cách thiết kế đó có thể vô tình đổi hàng “đang vận chuyển” thành “mất hàng”.

Nên mô tả tối thiểu ba trục nghiệp vụ:

| Trục | Ví dụ giá trị | Căn cứ chính |
|---|---|---|
| Tiến độ kiện | Đã tiếp nhận, đã xếp, đang trung chuyển, đã dỡ, đang giao, đã giao, chờ hoàn | Sự kiện nghiệp vụ hợp lệ theo quy trình |
| Chất lượng thông tin vị trí | Suy luận từ xe, chỉ có ghi nhận lịch sử, dữ liệu cũ, chưa đủ liên kết, mâu thuẫn | Liên kết tải hàng, điểm vị trí, tuổi dữ liệu và đối soát |
| Trách nhiệm quản lý hàng | Kho xuất, bộ phận vận tải, kho nhận, nhân viên giao | Biên bản/bằng chứng bàn giao theo quy định nội bộ |

Các trục có liên quan nhưng không đồng nhất. Mất tín hiệu xe chỉ làm thay đổi khả năng quan sát vị trí. Nó không tự hủy việc xếp hàng đã xác nhận, không tự chuyển trách nhiệm về kho xuất và không tự xác nhận có mất mát.

Tương tự, xe tới vùng kho nhận chỉ cho phép ghi nhận xe có dấu hiệu đã tới khu vực vận hành. Để đổi trách nhiệm giữ kiện từ vận tải sang kho nhận, vẫn phải có nghiệp vụ bàn giao tương ứng: nhận kiện, nhận đơn vị chứa đã kiểm soát hoặc xác nhận bảng kê theo cơ chế doanh nghiệp đã chấp thuận.

## 5. Điều kiện để suy luận kiện đang đi cùng xe

### 5.1. Các điều kiện tối thiểu

Một quy tắc suy luận có thể được mô tả như sau:

> Với một kiện và một thời điểm cần đánh giá, chỉ sử dụng vị trí xe làm tham chiếu khi có xác nhận kiện thuộc tải hàng của một chặng đang có hiệu lực, phương tiện thực hiện chặng và thiết bị báo vị trí được xác định đúng theo thời điểm, chưa có sự kiện dỡ/chuyển/giao làm kết thúc quan hệ đó, và không có bằng chứng xung đột chưa xử lý.

BA cần chốt rõ điều kiện “xác nhận thuộc tải hàng”. Ví dụ, mô hình giả định trong bài sử dụng quét xếp kiện được chấp nhận và chốt bảng kê khởi hành. Chỉ việc thêm mã vào bảng kê nháp không tạo liên kết tải hàng đã xác nhận.

Cũng cần phân biệt hai đánh giá:

- **Kiện có thể đang đi cùng xe nào?** Dựa trên quan hệ tải hàng và các sự kiện kết thúc quan hệ.
- **Có thể hiển thị vị trí tham chiếu mới đến mức nào?** Dựa trên tuổi và chất lượng điểm định vị.

Khi thiếu điểm mới, quan hệ tải hàng có thể vẫn hợp lệ, nhưng không được hiển thị điểm cũ như vị trí hiện tại.

### 5.2. Quan hệ có thời gian hiệu lực, không chỉ có mã xe hiện tại

Nếu xe đổi thiết bị lúc 09:00, điểm đo lúc 08:50 gửi lên lúc 09:10 vẫn phải được gắn theo liên kết thiết bị–xe có hiệu lực lúc 08:50. Không tra duy nhất trường “xe hiện tại của thiết bị” rồi gán lại toàn bộ lịch sử.

Tương tự, khi đổi xe giữa chặng, kiện cần có một đoạn liên kết với xe cũ và một đoạn với xe mới, được hỗ trợ bằng bằng chứng bàn giao. Việc điều phối sửa xe trên kế hoạch không được làm lịch sử của kiện nhảy sang xe mới trước khi thực tế chuyển hàng được xác nhận.

Với một kiện nguyên vẹn, tại một thời điểm không nên có hai liên kết tải hàng đang có hiệu lực cho hai xe khác nhau. Nếu phát sinh, hệ thống phải giữ dấu vết và đưa vào xử lý mâu thuẫn, không chọn tùy ý một xe để phục vụ màn hình khách hàng.

### 5.3. Điểm định vị phải phù hợp với khoảng liên kết

Ví dụ: kiện được xác nhận xếp lên xe lúc 08:05, điểm xe gần nhất có thời điểm đo 07:50. Không được dùng điểm 07:50 để nói kiện có mặt tại vị trí đó, vì khi đó kiện chưa có liên kết với tải hàng của xe.

Sau khi kiện được dỡ lúc 09:00, các điểm xe lúc 09:05 hoặc muộn hơn cũng không còn là vị trí tham chiếu của kiện. Chúng vẫn có ích cho điều phối xe, nhưng không có giá trị kéo kiện tiếp tục di chuyển theo xe.

Tại đúng thời điểm ranh giới, phải có quy ước thứ tự rõ ràng. Nếu thời gian sự kiện có độ phân giải thô hoặc các nguồn lệch đồng hồ, không nên giả vờ xác định được thứ tự chính xác. Có thể giữ trạng thái chờ đối soát và trình bày giới hạn thời gian thay vì tự quyết định.

## 6. Hợp đồng dữ liệu tối thiểu phục vụ đối soát

Không cần đưa mọi dữ liệu thiết bị vào hồ sơ kiện. Cần đủ dữ liệu để trả lời: nguồn nào đã nói điều gì, vào lúc nào, liên quan tới đối tượng nào và dựa trên phiên bản nào.

| Nhóm dữ liệu | Trường nghiệp vụ cần cân nhắc | Công dụng |
|---|---|---|
| Định danh sự kiện | Mã sự kiện, loại sự kiện, nguồn phát | Nhận biết bản gửi lại, truy vết nguồn |
| Đối tượng hàng hóa | Mã kiện, mã đơn, mã vận đơn; phạm vi kiện của lần giao nếu có | Không cập nhật nhầm cả đơn hoặc mọi kiện của vận đơn |
| Tải hàng | Mã chặng, bảng kê và phiên bản, xe, loại xác nhận xếp/dỡ | Xác định quan hệ kiện–chặng–xe thực tế |
| Thiết bị | Mã thiết bị, liên kết thiết bị–xe có khoảng hiệu lực | Không lẫn điểm do thay hoặc luân chuyển thiết bị |
| Thời gian | Thời điểm xảy ra/đo, thời điểm tiếp nhận, múi giờ, độ tin cậy đồng hồ khi có | Xử lý dữ liệu cũ, ngoại tuyến và sai thứ tự |
| Vị trí | Điểm/khu vực ghi nhận, chất lượng vị trí do nguồn cung cấp nếu có | Xác định mức hiển thị cho phép; không bịa độ chính xác |
| Bằng chứng bàn giao | Mã xác nhận, bên giao/nhận theo vai trò, danh sách kiện thực nhận, thiếu/thừa | Xác định kết thúc/bắt đầu trách nhiệm và liên kết tải hàng |
| Giao hàng và COD | Mã lần giao, kiện đã giao, bằng chứng giao, nghĩa vụ COD, khoản thu và bảng kê liên quan | Tách theo dõi xe khỏi hoàn tất nghĩa vụ giao và thu tiền |
| Hiệu chỉnh | Mã sự kiện bị thay thế/đính chính, lý do, người có quyền phê duyệt, thời điểm | Sửa kết luận mà vẫn giữ lịch sử ban đầu |

Không bắt buộc mọi nguồn đều có trường chất lượng hoặc đồng hồ đáng tin cậy. Khi thiếu, phải có quy tắc giảm mức tin cậy và xử lý ngoại lệ, không tự bổ sung một con số tưởng như được đo.

Ví dụ một bản ghi vị trí đã chuẩn hóa ở mức nghiệp vụ:

```json
{
  "eventId": "VT-018-024",
  "eventType": "VEHICLE_POSITION_REPORTED",
  "vehicleId": "XE-18",
  "deviceId": "TB-18",
  "observedAt": "2030-06-12T08:24:00+07:00",
  "receivedAt": "2030-06-12T08:28:00+07:00",
  "areaRef": "DOAN-L-GIA-LAP",
  "qualityStatus": "ACCEPTED_FOR_VEHICLE_REFERENCE"
}
```

Bản ghi này không có nghĩa là kiện đã được định vị. Khi tạo kết luận tham chiếu cho `K-27A`, hệ thống còn phải lưu căn cứ tải hàng, ví dụ xác nhận xếp `XL-27A-01`, chặng `CH-18-01`, phiên bản bảng kê `BK-18/v2` và quy tắc suy luận đã áp dụng. Việc bổ sung một trường `parcelId` vào bản ghi vị trí xe không làm cho nó trở thành phép đo trực tiếp trên kiện.

## 7. Dữ liệu cũ, ngoại tuyến và sai thứ tự

### 7.1. Phân biệt thời điểm xảy ra với thời điểm tiếp nhận

- **Thời điểm xảy ra/đo:** khi kiện được quét hoặc thiết bị ghi nhận vị trí, theo dữ liệu nguồn.
- **Thời điểm tiếp nhận:** khi hệ thống trung tâm nhận bản ghi.
- **Thời điểm đánh giá:** lúc hệ thống hoặc người dùng đang yêu cầu xem vị trí.

Ví dụ, điểm xe đo lúc 08:20 và nhận lúc 08:50 không phải vị trí mới lúc 08:50. Nếu đồng hồ nguồn hợp lệ, tuổi điểm khi nhận là 30 phút. Nhãn “vừa cập nhật” chỉ dựa trên thời điểm nhận sẽ khiến nhân viên tưởng xe đang ở vị trí của nửa giờ trước.

Thời điểm nguồn cũng không phải luôn đúng. Với sự kiện có dấu hiệu lệch đồng hồ hoặc thiếu múi giờ, cần tách “đã nhận bản ghi” khỏi “đã chấp nhận thứ tự nghiệp vụ”. Quy trình đối soát phải cho phép xác minh trước khi dùng sự kiện để thay đổi liên kết tải hàng.

### 7.2. Ngưỡng cũ là chính sách vận hành, không phải chân lý của thiết bị

Trong bài tập giả lập, doanh nghiệp quy ước điểm xe quá 10 phút được gắn nhãn “dữ liệu cũ”. Đây chỉ là tham số minh họa. Tuyến nội bộ ngắn, chặng liên kho dài, điều kiện phủ sóng và tần suất phát dữ liệu có thể cần các ngưỡng khác nhau.

Ngưỡng phải chốt cùng vận hành và được kiểm thử. Nó quyết định cách hiển thị hoặc tạo cảnh báo, không quyết định kiện đã mất hay chưa. Nếu sau 10 phút chưa có điểm mới, thông điệp phù hợp là “chưa có cập nhật mới”, không phải “xe dừng 10 phút” hoặc “kiện không di chuyển”.

### 7.3. Không dùng nguyên tắc “bản ghi nhận sau cùng thắng”

Giả sử hệ thống đã nhận xác nhận dỡ `K-27A` lúc 09:02, sau đó tới 09:10 mới nhận điểm xe đo lúc 08:50. Điểm đến muộn phải được đưa vào lịch sử hành trình xe tại thời điểm 08:50. Nó không được đưa kiện trở lại trạng thái đang trên xe.

Nếu một quét dỡ ngoại tuyến xảy ra lúc 09:00 nhưng tới 09:20 mới được nhận, từ 09:00 đến 09:20 hệ thống có thể đã hiển thị một suy luận không còn đúng ngoài thực tế. Sau khi tiếp nhận và xác thực, cần:

1. Kết thúc liên kết tải hàng theo thời điểm nghiệp vụ được chấp nhận.
2. Tính lại màn hình hiện tại và các khoảng lịch sử bị ảnh hưởng.
3. Giữ thời điểm tiếp nhận để giải thích vì sao lúc trước hệ thống chưa biết.
4. Đánh giá lại cảnh báo hoặc báo cáo bị ảnh hưởng, không âm thầm xóa dấu vết.

Điều này cho phép phân biệt “đã xảy ra trong vận hành” với “hệ thống đã biết tại thời điểm đó”.

### 7.4. Quét trùng và gửi lại vị trí

Mất kết nối có thể khiến nguồn gửi lại cùng một sự kiện nhiều lần. Cần quy tắc tiếp nhận không tạo tác động nghiệp vụ lặp: cùng một xác nhận xếp không làm kiện xuất kho hai lần; cùng một khoản thu không làm COD tăng gấp đôi.

Mã sự kiện ổn định theo nguồn là căn cứ ưu tiên để nhận biết bản gửi lại. Tuy nhiên, hai bản ghi có cùng kiện, cùng phút và cùng địa điểm chưa chắc là một: nhân viên có thể quét lại sau khi sửa nhầm chặng. Nếu không có định danh đáng tin cậy, phải chốt cách nhận diện nghi trùng và cơ chế xử lý, không tự xóa mọi sự kiện gần nhau.

Ghi nhận lại một điểm cũ cũng không được làm mới tuổi dữ liệu. Tuổi vẫn tính từ thời điểm đo được chấp nhận, không phải từ lần truyền lại cuối.

## 8. Quy tắc nghiệp vụ theo các điểm bàn giao

| Tình huống | Điều được phép kết luận | Điều không được tự kết luận | Hành động phù hợp |
|---|---|---|---|
| Kiện có trong bảng kê nháp, xe đã rời kho | Xe đã có hành trình; kiện được dự kiến đi chuyến | Kiện đã xếp hoặc đã rời kho | Đối chiếu quét xếp, chốt tải và ngoại lệ thiếu kiện |
| Kiện có xác nhận xếp hợp lệ, xe có điểm mới | Có thể dùng vị trí xe làm tham chiếu của kiện | Tọa độ chính xác của kiện hoặc thời gian giao chắc chắn | Hiển thị loại suy luận và thời điểm đo |
| Xe vào khu vực kho nhận | Xe có mặt/được ghi nhận gần khu vực theo nguồn dữ liệu | Mọi kiện đã dỡ đủ hoặc kho đã nhận trách nhiệm | Mở tác vụ nhận hàng nếu có quy tắc; chờ bằng chứng nhận |
| Xe rời kho sau khi chỉ dỡ một phần | Chỉ các kiện chưa kết thúc liên kết còn có thể đi cùng xe | Toàn bộ vận đơn tiếp tục đi hoặc toàn bộ đã nhận | Cập nhật theo từng kiện và bảng kê thiếu/thừa |
| Điều phối đổi xe trên kế hoạch | Phương tiện dự kiến đã thay đổi | Kiện thực tế đã chuyển xe | Chờ xác nhận chuyển và đối chiếu tải hàng |
| Đổi xe có bàn giao đủ kiện | Quan hệ xe cũ kết thúc, xe mới bắt đầu theo thời điểm hiệu lực | Lịch sử trước đó của kiện thuộc xe mới | Lưu hai đoạn liên kết và bằng chứng chuyển |
| Điểm xe cũ tiếp tục gửi sau bàn giao | Xe cũ tiếp tục có hành trình riêng | Kiện đã chuyển vẫn ở xe cũ | Giữ điểm cho xe, ngừng lan truyền sang kiện đã chuyển |
| Xe tới điểm nhận hàng của khách | Xe có thể đã tới khu vực giao | Khách đã nhận, lần giao thành công hoặc COD đã thu | Chờ kết quả lần giao và bằng chứng theo quy định |
| Có bằng chứng giao một kiện trong vận đơn nhiều kiện | Kiện được nêu trong bằng chứng có kết quả giao tương ứng | Cả vận đơn/đơn hàng đã giao đủ | Tổng hợp tiến độ theo nghĩa vụ còn lại |
| Xe mất kết nối | Chưa quan sát được vị trí mới | Mất hàng, giao thất bại hoặc cố ý vi phạm | Gắn nhãn dữ liệu cũ, kiểm tra theo quy trình vận hành |

Nếu dùng vùng địa lý để phát hiện xe vào/ra một địa điểm, cần chấp nhận việc điểm có thể dao động quanh ranh giới hoặc bị gửi muộn. Sự kiện vào vùng nên là tín hiệu hỗ trợ, không mặc nhiên thay thế quét nhận kiện. Quy tắc xác nhận xe đã tới cũng cần nêu rõ điều kiện và quyền xử lý ngoại lệ; không được suy diễn việc giao hàng từ một lần chạm ranh giới.

## 9. Sản phẩm mẫu: hai kiện cùng đơn nhưng không cùng hành trình

### 9.1. Dữ kiện giả lập

Tất cả thời điểm dưới đây thuộc ngày giả lập 12/06/2030, múi giờ `UTC+07:00`. Kho Sen, Kho Trúc và Khu Mây đều là địa điểm hư cấu. Xe thuộc đội xe doanh nghiệp có quyền theo dõi. Đồng hồ của các sự kiện trong bảng đã được xác nhận đủ tin cậy cho bài tập.

- `DH-27` có `K-27A` và `K-27B`, cùng được quản lý trong `VD-27`.
- Chặng `CH-18-01` đi từ Kho Sen tới Kho Trúc bằng `XE-18`.
- `BK-18/v1` là bảng kê dự kiến có cả hai kiện. `BK-18/v2` chốt tải thực tế chỉ có `K-27A`.
- Kiện `K-27B` không được xác nhận xếp lên `XE-18` và vẫn có lần quét gần nhất tại Kho Sen.
- Với bài tập này, điểm định vị xe quá 10 phút được đánh dấu cũ; không có bằng chứng nào cho phép suy ra giao hàng chỉ từ định vị.

| Mã sự kiện | Xảy ra/đo | Hệ thống nhận | Nội dung |
|---|---|---|---|
| `Q-K27B-01` | 08:03 | 08:03 | Quét `K-27B` tại khu chờ Kho Sen |
| `XL-27A-01` | 08:05 | 08:05 | Xác nhận xếp `K-27A` lên `XE-18`, chặng `CH-18-01` |
| `BK-CHOT-02` | 08:08 | 08:08 | Chốt `BK-18/v2`, tải thực tế chỉ có `K-27A` |
| `XB-18-01` | 08:10 | 08:10 | `XE-18` xuất bến |
| `VT-018-024` | 08:24 | 08:28 | Điểm xe tại đoạn L, đủ điều kiện dùng làm tham chiếu |
| `DO-27A-01` | 09:00 | 09:20 | Quét dỡ và xác nhận Kho Trúc nhận `K-27A`, thiết bị quét gửi muộn do ngoại tuyến |
| `VT-018-050` | 08:50 | 09:25 | Điểm xe cũ được truyền bù |
| `VT-018-110` | 09:10 | 09:12 | Điểm xe tại đoạn M sau khi rời Kho Trúc |
| `DO-27A-01` gửi lại | 09:00 | 09:22 | Cùng mã sự kiện quét dỡ, không phải một lần dỡ mới |

Bảng trình bày theo dữ kiện nghiệp vụ, không sắp theo thứ tự tiếp nhận. Khi mô phỏng hệ thống phải dùng cột thời điểm tiếp nhận để biết hệ thống đã có thông tin gì lúc được hỏi.

### 9.2. Câu hỏi cho người học

1. Lúc 08:30 có được hiển thị cả hai kiện trên `XE-18` không? Mỗi kiện nên có thông điệp nào?
2. Lúc 08:40, khi chưa có điểm xe mới, thông điệp vị trí của `K-27A` cần thay đổi thế nào?
3. Lúc 09:15 hệ thống có thể đang hiển thị gì cho `K-27A`? Tại sao hiển thị đó vẫn có giới hạn?
4. Sau khi nhận `DO-27A-01` lúc 09:20, điểm đo lúc 09:10 có còn đại diện cho vị trí kiện không?
5. Điểm xe đo 08:50 nhưng nhận 09:25 có làm kiện quay về trạng thái đang trung chuyển không?
6. Có thể kết luận `K-27B` đang nằm tại Kho Sen hay chỉ nêu được nơi ghi nhận gần nhất?

### 9.3. Tự đối chiếu

<details>
<summary>Kết quả đầy đủ cho sáu quyết định trong tình huống mẫu</summary>

**Lúc 08:30:** `K-27A` có đủ xác nhận tải hàng và điểm xe 08:24 có tuổi 6 phút. Có thể hiển thị “Đang trung chuyển trên xe đã xác nhận; vị trí xe tham chiếu lúc 08:24”. `K-27B` không đủ bằng chứng đã đi cùng xe. Nên hiển thị “Lần quét gần nhất tại Kho Sen lúc 08:03; chưa có xác nhận xếp chuyến này”. Không lan truyền vị trí theo mã đơn hoặc vận đơn chung.

**Lúc 08:40:** điểm 08:24 đã có tuổi 16 phút, vượt ngưỡng giả lập 10 phút. `K-27A` vẫn có liên kết tải hàng, nhưng màn hình phải gắn nhãn dữ liệu cũ và hiển thị thời điểm cập nhật. Không được làm dấu chấm tiếp tục di chuyển bằng một nội suy không được công bố là ước tính.

**Lúc 09:15:** hệ thống đã nhận điểm đo 09:10 nhưng chưa nhận xác nhận dỡ lúc 09:00. Theo thông tin đã biết, nó có thể còn suy luận `K-27A` đi cùng `XE-18`. Cách diễn đạt bắt buộc phải giữ bản chất suy luận, không biến thành sự thật đã đo trên kiện. Đây là lý do chậm đồng bộ quét dỡ phải được theo dõi riêng, thay vì chỉ cải thiện tần suất định vị xe.

**Sau 09:20:** xác nhận dỡ hợp lệ kết thúc liên kết tải hàng lúc 09:00. Điểm xe 09:10 không còn làm tham chiếu cho `K-27A`. Kết quả hiện tại là “Đã ghi nhận nhận tại Kho Trúc lúc 09:00, đồng bộ lúc 09:20”. Hệ thống giữ lịch sử vì sao màn hình lúc 09:15 chưa phản ánh được sự kiện đó.

**Lúc 09:25:** điểm đo 08:50 chỉ bổ sung lịch sử xe trong khoảng trước khi dỡ. Nó không đảo ngược xác nhận nhận kho lúc 09:00. Bản gửi lại `DO-27A-01` cũng không tạo thêm một lần nhận kho.

**Với `K-27B`:** dữ liệu chỉ bảo đảm đã có quét tại Kho Sen lúc 08:03. Nếu không có kiểm kê hoặc bằng chứng mới, không thể khẳng định kiện vẫn nằm ở đó tại mọi thời điểm sau này. Có thể mở đối soát vì chưa đủ xác nhận theo kế hoạch, nhưng không được tự kết luận mất hàng.

</details>

### 9.4. Bộ quy tắc bàn giao cho phát triển và kiểm thử

Sản phẩm đầu ra của ca này là bảng quyết định dưới đây, kết hợp kết quả hiển thị ở mục 9.3 và AC-01 đến AC-07. Quy tắc xét theo từng kiện, trên tập sự kiện đã được chấp nhận tại thời điểm đánh giá; các hàng về vị trí không tự đổi tiến độ hay trách nhiệm.

| Quy tắc | Điều kiện trên ca mẫu | Kết luận phải tạo | Điểm phân tích thiết kế và lý do |
|---|---|---|---|
| QT-01 — Phạm vi tải | `BK-18/v2` đã chốt chỉ có `K-27A`, kèm `XL-27A-01` | Chỉ `K-27A` có quan hệ tải với `XE-18`; `K-27B` chưa được xác nhận xếp | Dùng mã kiện và phiên bản thực chốt, không nối bằng `DH-27`/`VD-27`, vì cùng đơn không bảo đảm cùng tải |
| QT-02 — Mức mới | Xem 08:30 hoặc 08:40, điểm đo 08:24 nhận 08:28 | Tuổi tương ứng 6 hoặc 16 phút; lần sau gắn nhãn cũ theo ngưỡng trên 10 phút | Tính tuổi từ thời điểm đo, vì thời điểm nhận chỉ đo độ trễ truyền và không làm xe quay lại vị trí cũ |
| QT-03 — Dỡ gửi muộn | Đến 09:20 mới nhận `DO-27A-01` hợp lệ, hiệu lực 09:00 | Kết thúc tải lúc 09:00; hiện tại ghi nhận đã nhận Kho Trúc, không dùng điểm 09:10 cho kiện | Lưu cả thời điểm hiệu lực và tiếp nhận, vì cần sửa kết luận hiện tại mà vẫn giải thích được màn hình lúc 09:15 |
| QT-04 — Gửi lại/sai thứ tự | Dỡ gửi lại cùng mã cùng nội dung lúc 09:22; điểm đo 08:50 nhận 09:25 | Chỉ một tác động nhận kho; điểm 08:50 chỉ bổ sung lịch sử trước dỡ | Xử lý theo định danh sự kiện và thời gian nghiệp vụ, vì thứ tự nhận không đại diện thứ tự xếp/dỡ |

Ngoại lệ đã có trong ca là `K-27B` thiếu xác nhận xếp và quét dỡ của `K-27A` ngoại tuyến. Nếu cùng mã quét dỡ nhưng nội dung khác, phải giữ bản gốc, mở xung đột cho vai trò kiểm soát bàn giao và không ghi đè giờ dỡ tự động. Ca mẫu kết thúc ở việc Kho Trúc nhận `K-27A`; phần giao một phần/COD tiếp theo chỉ được áp dụng khi có xác nhận chặng giao mới như giả định riêng dưới đây.

## 10. Giao một phần và COD: định vị không đóng nghĩa vụ

Giả sử sau khi qua Kho Trúc, cả hai kiện được đưa vào một chặng giao mới tới Khu Mây, có xác nhận tải hàng riêng. Trong phần mở rộng giả lập này, doanh nghiệp đã quy định thu COD theo kiện:

| Kiện | COD cần thu khi giao thành công | Kết quả lần giao `LG-27-01` |
|---|---:|---|
| `K-27A` | 300.000 đồng | Có bằng chứng giao hợp lệ và bản ghi khoản thu 300.000 đồng |
| `K-27B` | 200.000 đồng | Chưa giao; giữ nghĩa vụ xử lý tiếp |

Xe có mặt tại Khu Mây không được làm phát sinh khoản thu 500.000 đồng. Kết quả đúng theo dữ kiện là:

- `K-27A` được cập nhật đã giao nếu bằng chứng đáp ứng quy tắc của doanh nghiệp.
- `K-27B` chưa giao, vẫn thuộc trách nhiệm và luồng xử lý tiếp theo đã xác định.
- COD đã ghi nhận thu là 300.000 đồng; 200.000 đồng là nghĩa vụ chưa phát sinh khoản thu do kiện chưa giao, không tự coi là tiền nhân viên đã thu nhưng chưa nộp.
- `VD-27`/`DH-27` chưa được kết luận giao hoàn tất; cần trạng thái tổng hợp thể hiện giao một phần.

Nếu bảng kê nộp COD ghi 280.000 đồng cho khoản thu của `K-27A`, chênh lệch giữa khoản đã ghi nhận thu và số nộp là `300.000 − 280.000 = 20.000 đồng`. Đây là ngoại lệ đối soát tiền. Không được lấy 500.000 đồng trừ 280.000 đồng rồi báo thiếu nộp 220.000 đồng, vì đã trộn tiền của kiện chưa giao với tiền đã thu.

Bằng chứng xe đi qua điểm giao có thể giúp kiểm tra hành trình trong phạm vi được phép, nhưng không chứng minh ai nhận hàng, nhận kiện nào hoặc đã trả bao nhiêu tiền. Hồ sơ xử lý chênh lệch phải đối chiếu mã lần giao, kiện thực giao, bằng chứng giao hàng, khoản thu và bảng kê nộp. Chỉ người có thẩm quyền mới được xác nhận điều chỉnh; không sửa tiền chỉ để khớp dấu chấm trên bản đồ.

Nếu doanh nghiệp thu COD gộp toàn vận đơn thay vì theo kiện, không được áp dụng trực tiếp phép phân bổ trên. BA phải chốt chính sách giao một phần, điều kiện thu và cách ghi nhận nghĩa vụ còn lại trước khi thiết kế cập nhật tự động.

## 11. Đổi xe và bằng chứng mâu thuẫn

### 11.1. Đổi xe có xác nhận

Trong một tình huống độc lập, kiện `K-44` được chuyển từ `XE-18` sang `XE-22` tại Điểm Tre hư cấu. Kế hoạch đổi xe được tạo lúc 10:00; xác nhận bàn giao thực tế có hiệu lực lúc 10:12.

- Từ 10:00 đến trước 10:12, sửa kế hoạch chưa đủ để chuyển vị trí tham chiếu của kiện sang `XE-22`.
- Từ khi bàn giao hợp lệ lúc 10:12, ngừng dùng điểm mới của `XE-18` cho kiện.
- Chỉ dùng điểm của `XE-22` trong khoảng liên kết mới; nếu chưa có điểm phù hợp sau bàn giao thì hiển thị đã chuyển xe nhưng chưa có vị trí tham chiếu mới.
- Giữ cả hai đoạn hành trình và mã bằng chứng bàn giao; không thay toàn bộ lịch sử bằng xe hiện tại.

Nếu chuyển 20 kiện theo bảng kê nhưng bên nhận chỉ xác nhận 19, không được đóng đồng loạt liên kết xe cũ cho cả 20 mà không xử lý kiện thiếu. Cần chỉ rõ 19 kiện nào đã nhận và kiện nào đang chờ đối soát, theo cơ chế bàn giao được chấp thuận.

### 11.2. Quét tại kho khác trong khi vẫn gắn xe

Giả sử `K-44` có một quét vật lý tại Kho Trúc nhưng vẫn đang có quan hệ tải hàng với xe ở chặng khác. Chưa thể kết luận ngay nguồn nào sai. Có thể là dữ liệu gửi muộn, quét nhầm mã, quan hệ tải chưa được kết thúc hoặc thông tin thiết bị không đúng.

Luồng xử lý phù hợp:

1. Giữ nguyên các bản ghi gốc và đánh dấu phạm vi mâu thuẫn.
2. Kiểm tra thứ tự thời gian, phiên bản bảng kê, sự kiện bàn giao và chất lượng nguồn liên quan.
3. Hạn chế khẳng định vị trí hiện tại của kiện trong thời gian chưa xác minh.
4. Cho vai trò được phân quyền xác nhận kết quả và tạo bản đính chính có lý do.
5. Tính lại kết luận bị ảnh hưởng; không xóa lịch sử để che mâu thuẫn.

Không nên đặt một thứ tự nguồn bất biến kiểu “mọi quét mã luôn đúng hơn mọi dữ liệu khác”. Quét vật lý cũng có thể nhầm. Cần xác định tính hợp lệ của sự kiện và phạm vi mà nó chứng minh: một quét nhận kho đã được xác thực có thể kết thúc liên kết tải, còn một quét chưa xác định đúng kho hoặc chưa gắn đúng kiện chỉ là dấu hiệu cần kiểm tra.

## 12. Thiết kế màn hình và cảnh báo để không tạo sự chính xác giả

### 12.1. Màn hình vận hành

Một thẻ theo dõi kiện nên tách các dòng:

```text
Kiện: K-27A
Tiến độ: Đang trung chuyển
Liên kết tải: XE-18 / CH-18-01 / BK-18 v2 đã xác nhận
Vị trí tham chiếu: Vị trí xe, ghi nhận lúc 08:24
Mức mới dữ liệu: 6 phút tại thời điểm xem 08:30
Quét kiện gần nhất: Xếp hàng tại Kho Sen lúc 08:05
Căn cứ: XL-27A-01, BK-CHOT-02, VT-018-024
```

Khi dữ liệu cũ, phần vị trí phải đổi cách trình bày nhưng không làm biến mất lịch sử quét. Khi đã dỡ, không tiếp tục hiển thị một dấu xe đang chạy ngay cạnh kiện mà thiếu chú thích rằng xe không còn mang kiện đó.

Với màn hình khách hàng, có thể chỉ cần trạng thái chặng, thời điểm cập nhật và thông điệp giới hạn. Không cần công khai tọa độ chi tiết, lịch trình đầy đủ, thông tin tài xế hoặc hàng hóa của khách khác. Không nên dùng một bản đồ chi tiết nếu chính sách dịch vụ chỉ cần trả lời kiện đang ở công đoạn nào.

### 12.2. Cảnh báo cần hướng đến việc có thể xử lý

| Cảnh báo | Điều kiện ví dụ cần chốt | Người xử lý theo vai trò | Việc không nên làm |
|---|---|---|---|
| Thiếu xác nhận xếp | Kiện dự kiến nhưng không có trong tải chốt của chuyến đã đi | Kho xuất/điều phối | Tự thêm kiện vào xe để hết cảnh báo |
| Chưa có điểm xe mới | Tuổi điểm vượt ngưỡng của chặng | Điều phối đội xe | Kết luận hàng mất hoặc nhân viên có lỗi |
| Chưa đủ nhận kho | Xe đã tới khu vực nhận nhưng quá cửa sổ xử lý vẫn thiếu xác nhận kiện | Kho nhận và vận tải | Tự nhận đủ toàn bộ bảng kê |
| Liên kết tải mâu thuẫn | Một kiện có hai liên kết xe cùng hiệu lực | Bộ phận kiểm soát bàn giao | Chọn xe có vị trí mới hơn |
| Đồng bộ quét muộn | Chênh giữa thời điểm xảy ra và tiếp nhận vượt ngưỡng | Quản lý vận hành/ứng dụng nguồn | Đổi thời điểm xảy ra thành thời điểm nhận |
| Lệch COD | Khoản đã thu không khớp số nộp theo cùng phạm vi đối soát | Đối soát COD | Dùng việc xe tới điểm giao để xác nhận tiền |

Cảnh báo cần có mã vụ việc hoặc cơ chế gom trùng, người chịu trách nhiệm, hạn xử lý và điều kiện đóng. Nếu một thiết bị mất kết nối làm 500 kiện cùng có dữ liệu cũ, nên có một sự cố nguồn liên quan tới 500 kiện, thay vì 500 vụ nghi mất hàng độc lập.

## 13. Tiêu chí nghiệm thu mẫu

Các tiêu chí dưới đây kiểm thử kết luận nghiệp vụ, không chỉ kiểm tra bản đồ có hiển thị điểm hay không. Ngưỡng 10 phút chỉ thuộc bộ dữ liệu giả lập của bài.

### AC-01 — Không lan vị trí từ đơn sang tất cả kiện

**Cho trước** `DH-27` gồm hai kiện, nhưng chỉ `K-27A` được xác nhận thuộc tải của `XE-18`.

**Khi** nhận điểm xe hợp lệ trong chặng.

**Thì** chỉ `K-27A` đủ điều kiện có vị trí tham chiếu từ xe; `K-27B` vẫn hiển thị nơi ghi nhận gần nhất và thiếu xác nhận xếp, không được tự chuyển sang đang trên xe.

### AC-02 — Bảng kê dự kiến không phải tải thực tế

**Cho trước** một kiện chỉ có trong bảng kê nháp và xe đã xuất bến.

**Khi** xem hành trình kiện.

**Thì** hệ thống không tạo xác nhận xếp, không chuyển trách nhiệm và không hiển thị vị trí xe như vị trí suy luận hợp lệ của kiện chỉ từ bản nháp.

### AC-03 — Dữ liệu cũ không được làm mới bằng thời điểm nhận

**Cho trước** điểm xe đo 08:24, nhận 08:28, ngưỡng cũ 10 phút.

**Khi** xem lúc 08:40 mà chưa có điểm mới.

**Thì** hiển thị thời điểm đo 08:24 và tuổi 16 phút, gắn nhãn dữ liệu cũ; bản gửi lại cùng điểm lúc 08:39 không làm tuổi giảm xuống 1 phút. Tiến độ vận chuyển và trách nhiệm không bị đổi chỉ vì điểm cũ.

### AC-04 — Điểm ngoài khoảng liên kết không đại diện cho kiện

**Cho trước** kiện được xếp hợp lệ 08:05 và dỡ hợp lệ 09:00.

**Khi** nhận điểm xe đo 07:50 hoặc 09:10.

**Thì** các điểm vẫn thuộc lịch sử xe nhưng không được dùng để khẳng định vị trí của kiện tại hai thời điểm đó.

### AC-05 — Quét dỡ ngoại tuyến được áp dụng theo thời điểm hiệu lực

**Cho trước** xác nhận dỡ xảy ra 09:00 nhưng nhận 09:20, đồng hồ và bằng chứng đã được chấp nhận.

**Khi** tiếp nhận xác nhận.

**Thì** quan hệ tải kết thúc lúc 09:00, màn hình hiện tại ngừng đi theo xe; hệ thống giữ cả thời điểm 09:00 và 09:20, đồng thời cho phép giải thích kết luận từng hiển thị trước khi đồng bộ.

### AC-06 — Sự kiện muộn không làm lùi nghiệp vụ đã hợp lệ

**Cho trước** đã có xác nhận nhận kho lúc 09:00.

**Khi** đến 09:25 mới nhận điểm xe đo 08:50.

**Thì** chỉ bổ sung lịch sử phù hợp; không đổi kiện từ đã nhận kho trở lại đang trên xe và không phát sinh bàn giao ngược.

### AC-07 — Quét trùng không nhân đôi tác động

**Cho trước** `DO-27A-01` đã được xử lý.

**Khi** nguồn gửi lại cùng mã và cùng nội dung.

**Thì** chỉ có một tác động nhận kho, một lần kết thúc liên kết và không tạo thêm chứng từ nhận. Nếu cùng mã nhưng nội dung khác, phải đưa vào xử lý xung đột thay vì âm thầm ghi đè.

### AC-08 — Đổi kế hoạch không thay thế bàn giao thực tế

**Cho trước** kế hoạch đổi sang `XE-22` được sửa lúc 10:00, bàn giao thực tế có hiệu lực lúc 10:12.

**Khi** xem lịch sử kiện.

**Thì** không gán điểm `XE-22` cho giai đoạn trước 10:12 chỉ vì kế hoạch mới; sau bàn giao không tiếp tục lan điểm xe cũ sang kiện. Nếu chưa có điểm phù hợp của xe mới, phải báo chưa có vị trí tham chiếu mới.

### AC-09 — Tới vùng giao không đồng nghĩa giao thành công

**Cho trước** xe vào khu vực điểm nhận nhưng chưa có kết quả lần giao hợp lệ.

**Khi** hệ thống tiếp nhận sự kiện vào vùng.

**Thì** không tự tạo bằng chứng giao hàng, không đóng lần giao, không ghi nhận COD và không kết thúc trách nhiệm giữ hàng.

### AC-10 — Giao một phần và lệch COD được đối soát đúng phạm vi

**Cho trước** `K-27A` đã giao và ghi nhận thu 300.000 đồng, `K-27B` chưa giao với nghĩa vụ 200.000 đồng, bảng kê nộp cho khoản đã thu là 280.000 đồng.

**Khi** tổng hợp kết quả.

**Thì** đơn/vận đơn thể hiện giao một phần; chênh tiền thu–nộp là 20.000 đồng, còn 200.000 đồng là nghĩa vụ chưa thu của kiện chưa giao. Vị trí xe không được dùng để điều chỉnh các số tiền này.

### AC-11 — Không chọn tùy ý khi hai xe cùng được liên kết

**Cho trước** hai quan hệ tải có hiệu lực chồng nhau cho cùng một kiện nguyên vẹn.

**Khi** cả hai xe đều có điểm mới.

**Thì** hiển thị tình trạng cần đối soát, không chọn xe có bản ghi đến sau để khẳng định vị trí; giữ các nguồn và phân công xử lý theo quyền.

### AC-12 — Quyền xem không bị mở rộng theo bản đồ

**Cho trước** người dùng chỉ được xem tiến độ các kiện của mình.

**Khi** mở theo dõi kiện.

**Thì** không thể xem danh sách kiện khác trên xe, lịch trình không liên quan hoặc dữ liệu cá nhân của người điều khiển xe. Mức chi tiết vị trí phải đúng chính sách công bố đã được phê duyệt.

## 14. Chỉ số vận hành cần theo dõi

Chỉ đo độ mới định vị là chưa đủ. Một hệ thống có điểm xe mỗi phút vẫn có thể định vị kiện sai nếu quan hệ tải hàng thiếu hoặc lỗi.

| Chỉ số | Cách hiểu và mẫu số cần chốt | Ý nghĩa vận hành |
|---|---|---|
| Tỷ lệ kiện có liên kết tải hợp lệ | Số kiện đủ xác nhận tải của chặng / số kiện thuộc phạm vi chặng cần theo dõi | Phát hiện khoảng trống quét xếp/bàn giao |
| Tỷ lệ có vị trí suy luận sử dụng được | Số kiện có liên kết hợp lệ và điểm xe đáp ứng chính sách / số kiện đang trong các chặng được giám sát | Đo khả năng quan sát hàng, không phải chỉ thiết bị |
| Độ trễ đồng bộ quét | Thời điểm tiếp nhận trừ thời điểm xảy ra, với sự kiện có đồng hồ hợp lệ | Nhận diện cửa sổ hệ thống chưa biết kiện đã dỡ/chuyển |
| Tuổi điểm xe | Thời điểm đánh giá trừ thời điểm đo hợp lệ | Phân biệt dữ liệu mới với dữ liệu truyền bù |
| Số quan hệ tải mâu thuẫn | Kiện có nhiều quan hệ đang hiệu lực hoặc thiếu kết thúc bàn giao theo quy tắc | Cải thiện kiểm soát xếp/dỡ và đổi xe |
| Tỷ lệ cảnh báo được xác minh | Cảnh báo đã có kết luận nghiệp vụ / cảnh báo cần xử lý trong cùng kỳ và phạm vi | Đánh giá chất lượng vận hành cảnh báo |
| Chênh lệch tải dự kiến–thực tế | Theo mã kiện, số kiện và thời điểm chốt, không chỉ tổng đếm | Phát hiện thiếu/thừa mà tổng số có thể che khuất |

Khi tổng hợp, phải tách kiện trong kho, kiện đang trung chuyển, kiện đang giao và kiện đã hoàn tất. Không dùng toàn bộ đơn hàng làm mẫu số cho một chỉ số chỉ áp dụng cho chặng có theo dõi xe. Cũng không dùng điểm truyền bù để báo rằng tại thời điểm quá khứ hệ thống đã có thông tin đó theo thời gian thực.

## 15. Giới hạn sử dụng và bảo vệ dữ liệu

Theo dõi đội xe phải nằm trong phạm vi được doanh nghiệp và các bên có thẩm quyền cho phép, phục vụ mục đích vận hành đã xác định. Bài toán suy luận vị trí kiện không tạo quyền theo dõi cá nhân ngoài công việc, theo dõi bí mật hay mở rộng sang phương tiện không được phép.

BA cần đưa vào phạm vi yêu cầu:

- Ai được xem vị trí xe chi tiết, ai chỉ xem tiến độ kiện và ai được xử lý mâu thuẫn bàn giao.
- Những nguồn dữ liệu nào được sử dụng; cách xác nhận quan hệ thiết bị–xe trước khi đưa vào vận hành.
- Mục đích sử dụng, mức chi tiết được công bố cho khách và thời gian lưu dữ liệu theo chính sách được phê duyệt.
- Nhật ký truy cập hoặc thay đổi phù hợp, đặc biệt với việc sửa bảng kê, sửa liên kết thiết bị và đính chính bằng chứng.
- Cách cung cấp dữ liệu cho đối tác chỉ trong phạm vi họ cần để thực hiện chặng hoặc nghĩa vụ liên quan.

Không đưa toàn bộ lịch trình xe hoặc dữ liệu các khách hàng khác vào một đường dẫn theo dõi kiện. Không sử dụng tín hiệu thiếu/cũ để tự động quy kết lỗi cho nhân viên. Việc xác minh sự cố cần dựa trên bằng chứng vận hành và quy trình đã được chấp thuận.

## 16. Những câu hỏi phải chốt trước khi phát triển

1. Quy tắc nào biến một dòng dự kiến thành một kiện đã xác nhận thuộc tải? Có chấp nhận xác nhận theo đơn vị chứa không, với điều kiện nào?
2. Sự kiện nào kết thúc quan hệ kiện–chặng–xe: dỡ, chuyển xe, giao, hoàn hay điều chỉnh đã duyệt?
3. Ai có quyền xác nhận thiếu/thừa và xử lý khi hai bên bàn giao không thống nhất danh sách kiện?
4. Quan hệ thiết bị–xe, xe–chặng và kiện–tải được quản lý theo thời gian và phiên bản thế nào?
5. Dữ liệu định vị cũ đến mức nào thì đổi cách hiển thị hoặc mở cảnh báo? Ngưỡng có khác theo loại chặng không?
6. Sự kiện gửi muộn, trùng hoặc sai đồng hồ được tiếp nhận, đối soát và đính chính ra sao?
7. Khi chỉ giao một phần, trạng thái tổng hợp, lần giao và nghĩa vụ COD còn lại được thể hiện thế nào?
8. Màn hình nào cần vị trí tham chiếu xe, màn hình nào chỉ cần nơi ghi nhận kiện gần nhất?
9. Người dùng được thấy mức chi tiết nào và có thể truy ra dữ liệu của người khác qua cùng xe hay không?
10. Báo cáo cần phản ánh thực tế đã được đối soát, hay những gì hệ thống đã biết vào một thời điểm? Nếu cần cả hai, phải tách rõ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng xe trên bảng kê nháp làm vị trí của kiện | Nhầm kế hoạch với xác nhận tải; kiện còn ở khu chờ bị báo đã trung chuyển | Sai: có tên trên `BK-18/v1` là đã lên xe. Đúng: đối chiếu quét xếp được chấp nhận và `BK-18/v2` đã chốt; thiếu một điều kiện thì hiển thị chưa đủ xác nhận |
| Cập nhật mọi kiện theo mã đơn hoặc vận đơn | Khóa nối quá rộng làm kiện đi chuyến khác cũng chạy theo cùng xe | Sai: cập nhật cả `DH-27` khi xe có điểm mới. Đúng: chỉ suy luận cho từng mã kiện có liên kết tải hợp lệ tại thời điểm đo; tổng hợp đơn sau |
| Gắn nhãn “vừa cập nhật” cho điểm truyền bù | Lấy giờ nhận thay giờ đo; nhân viên điều phối dựa trên vị trí đã cũ | Sai: điểm đo 08:24 nhận lại 08:39 có tuổi 1 phút lúc 08:40. Đúng: tuổi 16 phút, lưu riêng độ trễ và thời điểm nhận lại |
| Mất tín hiệu thì đổi kiện thành mất hàng hoặc chuyển trách nhiệm về kho | Trộn chất lượng quan sát với tiến độ và trách nhiệm; tạo sự cố/bồi thường không có căn cứ | Sai: quá ngưỡng cũ là mất kiện. Đúng: chỉ đổi nhãn chất lượng vị trí, giữ tiến độ/trách nhiệm theo bàn giao và mở kiểm tra nguồn nếu cần |
| Đổi xe kế hoạch làm toàn bộ lịch sử kiện chuyển sang xe mới | Chỉ lưu “xe hiện tại”, mất khoảng hiệu lực; bên xử lý tra nhầm nơi bàn giao | Sai: sửa xe 10:00 rồi áp dụng cả lịch sử. Đúng: giữ đoạn xe cũ và bắt đầu xe mới từ bàn giao được xác nhận lúc 10:12 |
| Xe vào vùng giao là tự “đã giao đủ”, tự ghi nhận COD toàn vận đơn | Lấy tín hiệu vị trí thay bằng chứng giao/tiền; đóng nhầm kiện chưa giao và làm sai đối soát | Sai: xe tới Khu Mây là thu 500.000 đồng. Đúng: chỉ ghi kết quả theo kiện của lần giao và khoản thu được chứng minh; chênh thu–nộp của `K-27A` là 20.000 đồng |
| Bản gửi lại tạo thêm chứng từ nhận hoặc ghi đè sự kiện cũ | Không kiểm soát định danh sự kiện và xung đột nội dung; tăng nhận kho/COD hoặc mất dấu đính chính | Sai: nhận `DO-27A-01` hai lần là hai lượt nhận. Đúng: cùng mã cùng nội dung có một tác động; cùng mã khác nội dung phải giữ bằng chứng và xử lý xung đột |

## Bài thực hành

Bốn bài dưới đây độc lập với nhau và với ca mẫu. Mã, địa điểm và thời điểm đều giả lập; mỗi bài diễn ra trong một ngày riêng, múi giờ `UTC+07:00`, chỉ dùng đội xe được phép theo dõi. Trừ chỗ nêu khác, liên kết thiết bị–xe đã hợp lệ, đồng hồ được chấp nhận và điểm quá 10 phút mới bị coi là cũ. Không suy ra giao hàng hay thu tiền từ vị trí.

### Bài 1 — Chọn phạm vi kiện được tham chiếu xe

**Đầu vào:** `DH-61` gồm `K-61A`, `K-61B`, cùng `VD-61`. Chặng `CH-61` bằng `XE-61` từ Kho Đào đến Kho Mai hư cấu. Bảng kê dự kiến có cả hai kiện; bản chốt `BK-61/v2` chỉ có `K-61A`, đã quét xếp hợp lệ 08:10 và chưa dỡ. `K-61B` chỉ có quét khu chờ Kho Đào 08:04. Điểm `XE-61` đo 08:24, nhận 08:26, tại Đoạn Lá hư cấu. Đánh giá lúc 08:30; tất cả sự kiện trên đã được nhận, chưa có lần giao hay bằng chứng thu tiền.

**Đầu ra:** Lập bảng hai hàng theo mã kiện với loại thông tin vị trí, thông điệp được hiển thị, tuổi điểm xe nếu được sử dụng và căn cứ. Nêu hai kết luận về giao hàng/COD mà hệ thống không được tạo từ dữ kiện này.

### Bài 2 — Sửa kết luận khi quét dỡ đồng bộ muộn

**Đầu vào:** `K-72` đã xác nhận tải `XE-72` lúc 09:00 trên chặng `CH-72` từ Kho Bàng đến Kho Sồi hư cấu. Sự kiện `NH-72` xác nhận dỡ và Kho Sồi nhận kiện xảy ra 10:00, đến 10:20 mới nhận do mất kết nối; bản gửi lại cùng mã/cùng nội dung nhận 10:22. Điểm xe đo 10:05 nhận 10:06; điểm đo 09:50 nhận 10:25. Không có sự kiện khác; các điểm và quét được chấp nhận khi nhận.

**Đầu ra:** Mô tả màn hình lúc 10:15 theo thông tin hệ thống đã biết và lúc 10:26 sau đối soát. Chốt giờ kết thúc liên kết tải, số tác động nhận kho và cách lưu điểm xe đến muộn. Viết ba quy tắc kiểm thử về thời điểm hiệu lực, gửi lại và không làm lùi trạng thái.

### Bài 3 — Thiết kế ranh giới đổi xe

**Đầu vào:** `K-83` đang thuộc tải `XE-83` trên chặng `CH-83` ở Điểm Dẻ hư cấu. Kế hoạch chuyển sang `XE-84` tạo và nhận lúc 12:00. Xác nhận chuyển kiện thực tế `BG-83` có hiệu lực và được chấp nhận đúng 12:12. Chính sách bài tập dùng khoảng bắt đầu có tính, kết thúc không tính: xe cũ có hiệu lực trước 12:12, xe mới từ 12:12. Điểm xe cũ đo 12:08 nhận 12:09 và đo 12:15 nhận 12:16. Xe mới có điểm đo 12:05 nhận 12:06 và điểm đo 12:14 nhận 12:19. Không có điểm/sự kiện khác.

**Đầu ra:** Viết bốn tiêu chí Given–When–Then cho lúc xem 12:10, 12:12, 12:18, 12:19. Mỗi tiêu chí phải nêu xe đang liên kết, điểm nào được/không được làm tham chiếu và thông điệp nếu không có điểm phù hợp. Giải thích vì sao không lấy điểm trước liên kết của xe mới dù đó là điểm mới nhất đã nhận.

### Bài 4 — Tổng hợp giao một phần, tiền và quyền xem

**Đầu vào:** `DH-94`/`VD-94` có `K-94A` và `K-94B`, đều được xác nhận tải trên chặng giao `CH-94` bằng `XE-94` tới Khu Cọ hư cấu. Doanh nghiệp thu COD theo kiện: A là 420.000 đồng, B là 180.000 đồng, chỉ thu khi kiện đó giao thành công. Lần giao `LG-94-01` có bằng chứng giao hợp lệ `POD-94A` cho A và khoản thu hợp lệ `TH-94A` 420.000 đồng; bản khoản thu này được gửi lại cùng mã/cùng nội dung một lần. B chưa giao, không có khoản thu; trách nhiệm giữ B vẫn thuộc bộ phận giao nhận. Bảng kê `NOP-94` xác nhận nộp 400.000 đồng cho đúng `TH-94A`. Xe đã vào khu giao, không có bằng chứng giao/tiền nào khác. Khách chỉ được xem tiến độ kiện của mình và thời điểm cập nhật, không được xem tuyến chi tiết hoặc kiện của khách khác.

**Đầu ra:** Lập bảng quyết định cho trạng thái từng kiện, đơn/vận đơn, tiền đã thu duy nhất, tiền đã nộp, chênh thu–nộp và nghĩa vụ chưa thu. Viết bốn tiêu chí nghiệm thu bao phủ giao một phần, gửi lại khoản thu, lệch tiền và quyền xem; liệt kê trường thông tin tối thiểu trên thẻ theo dõi khách hàng. Không tự tạo lần giao thất bại cho B khi dữ liệu chỉ nói chưa giao.

### Đáp án gợi ý cho bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 và lý do</summary>

**Bài 1**

| Kiện | Thông tin vị trí / thông điệp | Tuổi điểm sử dụng | Căn cứ |
|---|---|---|---|
| `K-61A` | Suy luận: đang vận chuyển trên xe đã xác nhận; vị trí xe tham chiếu tại Đoạn Lá, đo 08:24 | 6 phút tại 08:30, chưa cũ | Quét xếp 08:10, `BK-61/v2`, `CH-61`, chưa có kết thúc tải và điểm xe trong khoảng tải |
| `K-61B` | Lần ghi nhận gần nhất tại khu chờ Kho Đào 08:04; chưa đủ xác nhận xếp chuyến này | Không áp dụng điểm xe | Chỉ có quét kho và kế hoạch, không có trong tải chốt |

Không được tạo kết quả đã giao cho cả hai kiện hoặc khoản COD đã thu. Lý do: quan hệ cùng đơn/vận đơn không thay bằng chứng tải, lần giao hay khoản thu; ngay cả kiện A đủ điều kiện tham chiếu xe cũng chưa có bằng chứng giao.

**Bài 2**

- Lúc 10:15, hệ thống chưa biết `NH-72`, nên có thể còn hiển thị suy luận theo `XE-72`, điểm 10:05 có tuổi đúng 10 phút, chưa vượt ngưỡng cũ. Phải ghi rõ là vị trí xe tham chiếu, không phải phép đo kiện.
- Lúc 10:26, ghi nhận Kho Sồi đã nhận kiện lúc 10:00, đồng bộ lúc 10:20; không cho kiện chạy theo xe nữa. Liên kết tải kết thúc có hiệu lực 10:00, dù hệ thống biết muộn.
- Chỉ có **một** tác động nhận kho. Điểm 09:50 nhận 10:25 bổ sung lịch sử trước dỡ; điểm 10:05 nằm sau dỡ nên không còn đại diện cho kiện trong lịch sử đã đối soát. Giữ cả lịch sử kết luận từng hiển thị theo thông tin đã biết để giải thích màn hình 10:15.

Ba quy tắc kiểm thử: (1) Cho trước quét nhận 10:00 nhận muộn, khi chấp nhận lúc 10:20 thì kết thúc tải từ 10:00, không phải 10:20. (2) Cho trước `NH-72` đã xử lý, khi nhận lại cùng mã/cùng nội dung thì số tác động nhận kho vẫn bằng một. (3) Cho trước kiện đã nhận Kho Sồi, khi điểm 09:50 đến 10:25 thì chỉ cập nhật lịch sử, không mở lại tải. Các quy tắc này tách diễn biến thực tế khỏi thứ tự truyền tin.

**Bài 3**

| Tiêu chí | Given — Cho trước | When — Khi | Then — Thì |
|---|---|---|---|
| 3.1 | Mới có kế hoạch đổi xe 12:00 và điểm xe cũ 12:08 | Xem 12:10 | Kiện vẫn gắn `XE-83`, tham chiếu điểm 12:08 có tuổi 2 phút; không dùng `XE-84` chỉ vì kế hoạch |
| 3.2 | `BG-83` đã được chấp nhận tại ranh giới 12:12 | Xem 12:12 | Tải cũ kết thúc, tải `XE-84` bắt đầu; báo đã chuyển xe, chưa có vị trí tham chiếu phù hợp; không kéo dài điểm xe cũ |
| 3.3 | Đã chuyển xe, mới nhận điểm xe cũ 12:15; xe mới chỉ có điểm 12:05 đã nhận | Xem 12:18 | Liên kết vẫn là `XE-84` nhưng chưa có điểm phù hợp; loại điểm xe cũ sau chuyển và điểm xe mới trước chuyển |
| 3.4 | Đến 12:19 đã nhận điểm xe mới đo 12:14 | Xem 12:19 | Dùng `XE-84` và điểm 12:14 làm tham chiếu, tuổi 5 phút; không sử dụng giờ nhận 12:19 như giờ đo |

Điểm 12:05 của xe mới không chứng minh vị trí kiện vì kiện chỉ thuộc tải xe đó từ 12:12. Quy tắc khoảng hiệu lực ngăn dùng một điểm “gần nhất” nhưng nằm ngoài khoảng có quan hệ với kiện.

**Bài 4**

| Đầu ra | Giá trị phải ghi nhận | Vì sao |
|---|---|---|
| Tiến độ A | Đã giao theo `POD-94A`, phạm vi A trong `LG-94-01` | Có bằng chứng giao hợp lệ riêng cho A |
| Tiến độ B | Chưa giao; tiếp tục trách nhiệm giao nhận hiện hành, không tự kết luận giao thất bại | Chỉ có việc xe tới vùng, không có kết quả giao hợp lệ cho B |
| `DH-94`/`VD-94` | Giao một phần, còn nghĩa vụ với B | Không tổng hợp “hoàn tất” từ kết quả của A |
| COD đã thu duy nhất | 420.000 đồng, một khoản `TH-94A` | Bản gửi lại không phải khoản thu mới |
| Đã nộp | 400.000 đồng trong `NOP-94` | Bảng kê có cùng phạm vi khoản thu A |
| Chênh thu–nộp | 420.000 − 400.000 = 20.000 đồng, chờ đối soát | So cùng khoản đã thu, không đưa nghĩa vụ B vào tiền nhân viên đã thu |
| Nghĩa vụ chưa thu | 180.000 đồng của B, chưa phát sinh khoản thu | B chưa giao theo chính sách đã cho; không gọi đây là thiếu nộp |

Bốn tiêu chí nghiệm thu tương ứng:

1. **Given** chỉ A có POD hợp lệ, **When** tổng hợp `LG-94-01`, **Then** chỉ A đã giao, B vẫn chưa giao và đơn/vận đơn giao một phần; sự kiện xe vào vùng không thay đổi kết quả đó.
2. **Given** `TH-94A` đã ghi nhận 420.000 đồng, **When** nhận bản gửi lại cùng mã/cùng nội dung, **Then** tiền đã thu vẫn 420.000 đồng, không tạo khoản mới.
3. **Given** khoản thu A 420.000 đồng và nộp 400.000 đồng, **When** đối soát `NOP-94`, **Then** mở ngoại lệ 20.000 đồng gắn khoản thu/bảng kê, giữ riêng nghĩa vụ B 180.000 đồng; không tự sửa số tiền cho khớp.
4. **Given** tài khoản khách chỉ có quyền tiến độ kiện của mình, **When** xem thẻ theo dõi, **Then** chỉ thấy mã kiện được phép xem, tiến độ, loại thông tin vị trí được công bố và thời điểm cập nhật; không thấy tuyến chi tiết, hàng khách khác hoặc dữ liệu cá nhân người điều khiển xe.

Thẻ khách hàng tối thiểu gồm mã kiện trong phạm vi được phép, tiến độ từng kiện, thông điệp vị trí ở mức công đoạn được công bố, thời điểm ghi nhận và nhãn cũ/chưa đủ thông tin khi phù hợp. Không cần thêm bản đồ chi tiết để trả lời tiến độ. Các trường về thu–nộp nội bộ không tự xuất hiện trên thẻ khách chỉ có quyền xem tiến độ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cần mã kiện riêng nếu một vận đơn có nhiều kiện?
2. “Vị trí đo được của xe”, “vị trí kiện suy luận” và “nơi ghi nhận kiện gần nhất” khác nhau ở mức khẳng định nào?
3. Khi điểm xe hết độ mới nhưng liên kết tải chưa kết thúc, có phải đổi tiến độ kiện hoặc trách nhiệm giữ hàng không? Vì sao?
4. Hai xe cùng có điểm mới và hai liên kết tải đang chồng hiệu lực cho một kiện nguyên vẹn. Vì sao không chọn xe có điểm mới hơn?
5. Nếu khách được xem tiến độ kiện của mình, quyền đó có đủ để xem toàn bộ bảng kê và lịch trình xe đang chở kiện không?
6. Khi quét dỡ đến muộn, vì sao báo cáo “vận hành thực tế sau đối soát” có thể khác báo cáo “hệ thống đã biết tại thời điểm xem”?

### Đáp án gợi ý cho câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6 và lý do</summary>

1. Mỗi kiện là một đơn vị vật lý có thể xếp, dỡ, giao và chuyển trách nhiệm riêng. Mã vận đơn chỉ đủ nối hồ sơ dịch vụ; dùng nó thay mã kiện sẽ làm mất phạm vi của giao một phần và bằng chứng tải.
2. Vị trí xe là thông tin thiết bị gắn đúng xe báo tại thời điểm đo. Vị trí kiện suy luận còn cần quan hệ tải hợp lệ; lần ghi nhận gần nhất chỉ khẳng định sự kiện lịch sử, không khẳng định kiện vẫn ở đó. Tách ba loại giúp tránh hứa mức chính xác không có.
3. Không. Chỉ chất lượng thông tin vị trí chuyển sang cũ/chưa có cập nhật; tiến độ và trách nhiệm dựa vào sự kiện nghiệp vụ và bằng chứng bàn giao. Thiếu quan sát không chứng minh có mất hàng hoặc bàn giao ngược.
4. Điểm mới chỉ cho biết độ mới của dữ liệu từng xe, không giải quyết kiện thực sự nằm trên xe nào. Cần giữ hai bằng chứng, hạn chế khẳng định vị trí và giao người có quyền đối soát quan hệ tải trước khi tính lại.
5. Không. Tiến độ kiện không tạo quyền đọc dữ liệu hàng khác, tuyến chi tiết hay dữ liệu người điều khiển xe. Chỉ công bố mức chi tiết đã được phép và đúng phạm vi kiện của tài khoản.
6. Quét có thể đã xảy ra nhưng chưa tới hệ thống lúc xem. Báo cáo sau đối soát dùng thời điểm hiệu lực được chấp nhận; báo cáo thông tin đã biết còn phụ thuộc thời điểm tiếp nhận. Giữ cả hai mốc giúp giải thích sai khác mà không giả vờ hệ thống đã biết sự kiện sớm hơn.

</details>

## Checklist nghiệm thu

- [ ] Từng kết luận vị trí chỉ rõ mã kiện, chặng, phiên bản bảng kê chốt và căn cứ xác nhận tải; thử kiện chỉ có trong bảng kê nháp phải không được gán vị trí xe.
- [ ] Kiểm thử đơn/vận đơn nhiều kiện đi khác xe hoặc chỉ một kiện đã xếp; không lan truyền vị trí theo khóa đơn/vận đơn chung.
- [ ] Có kiểm tra khoảng hiệu lực thiết bị–xe và kiện–xe; điểm đo trước xếp hoặc từ lúc dỡ trở đi không dùng làm tham chiếu kiện đã dỡ.
- [ ] Màn hình tách tiến độ, chất lượng vị trí và trách nhiệm; mất kết nối chỉ làm dữ liệu cũ, không tự tạo mất hàng hay đổi bên giữ hàng.
- [ ] Tuổi dữ liệu tính theo thời điểm đo hợp lệ; thử đúng ngưỡng 10 phút và trên ngưỡng theo chính sách giả lập, kể cả khi điểm được gửi lại.
- [ ] Quét dỡ ngoại tuyến tính lại từ thời điểm hiệu lực khi được chấp nhận, đồng thời giữ giờ nhận và lịch sử kết luận hệ thống từng hiển thị.
- [ ] Gửi lại cùng mã/cùng nội dung chỉ có một tác động; cùng mã/khác nội dung tạo xung đột có người xử lý, không ghi đè âm thầm.
- [ ] Đổi xe kế hoạch không chuyển tải thực tế; sau bàn giao hợp lệ, điểm mới xe cũ và điểm trước bàn giao của xe mới đều không gắn cho kiện.
- [ ] Hai liên kết tải chồng hiệu lực hoặc quét kho mâu thuẫn làm giảm mức khẳng định, có căn cứ và vai trò đối soát thay vì chọn tùy ý một nguồn.
- [ ] Xe tới vùng nhận/giao không tự tạo xác nhận nhận kho, POD hay khoản thu; giao một phần chỉ cập nhật kiện có bằng chứng và chưa đóng nghĩa vụ còn lại.
- [ ] Đối soát COD so cùng khoản thu và bảng kê nộp; tiền chưa thu của kiện chưa giao được tách khỏi chênh thu–nộp và bản gửi lại không nhân đôi tiền.
- [ ] Kiểm thử quyền khách hàng và điều phối theo phạm vi đã duyệt; không lộ kiện khác, tuyến chi tiết hoặc dữ liệu cá nhân không cần thiết qua màn hình theo dõi kiện.

## Kết luận

Định vị xe là bằng chứng về hành trình phương tiện, không phải phép đo trực tiếp vị trí từng kiện. Muốn suy luận vị trí kiện phải có chuỗi liên kết tải hàng hợp lệ, thời gian hiệu lực rõ ràng và điểm xe đủ điều kiện sử dụng.

Thiết kế đúng không chỉ là vẽ một dấu chấm. Nó phải phân biệt đo được với suy luận, giữ nơi ghi nhận gần nhất, xử lý bằng chứng đến muộn, dừng lan truyền vị trí sau bàn giao và không dùng hành trình xe để tự xác nhận giao hàng hoặc thu COD. Khi dữ liệu không đủ, hệ thống cần nói rõ giới hạn và đưa ngoại lệ đến đúng người xử lý.

## Tài liệu tham khảo

1. [GS1 — EPCIS Standard](https://ref.gs1.org/standards/epcis/): Tra mô hình sự kiện truy xuất chuỗi cung ứng, thời điểm sự kiện, thời điểm ghi nhận và thông tin nơi quan sát; dùng để đối chiếu hợp đồng bằng chứng xếp/dỡ và dữ liệu cảm biến.
2. [GS1 — Core Business Vocabulary Standard](https://ref.gs1.org/standards/cbv/): Tra từ vựng các bước nghiệp vụ như vận chuyển, nhận hàng, xếp/dỡ và trạng thái liên quan; dùng để thống nhất nghĩa sự kiện giữa vận tải và kho, không đồng nhất xe đến với nhận kiện.
3. [W3C — Geolocation](https://www.w3.org/TR/geolocation/): Tra khái niệm vị trí gắn với thiết bị, dấu thời gian, độ chính xác và giới hạn công bố dữ liệu vị trí. Đây là nguồn tham khảo về ngữ nghĩa dữ liệu vị trí thiết bị, không phải quy chuẩn xác nhận tải, giao hàng hoặc COD.
