# Kiểm kê luân phiên và kiểm đếm lại khi có chênh lệch

> Một kết quả đếm là quan sát về đúng phần hàng tại một mốc thực tế, chưa phải quyết định sửa số tồn. Khi có chênh lệch, phải kiểm lại danh tính hàng, đơn vị, phạm vi và các lần bàn giao phát sinh trong khoảng đếm trước khi xác định lượng cần điều chỉnh; đếm nhiều lần không được biến cùng một sai lệch thành nhiều lần tăng hoặc giảm tồn.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định phạm vi kiểm theo vị trí, chủ hàng, mã, lô và đơn vị; phân biệt hàng chưa kiểm với kết quả đếm bằng không.
2. Tính lượng kỳ vọng tại cùng mốc với quan sát, xử lý biến động ngoại tuyến đến muộn và giữ nguyên các lần lấy hàng sau đếm.
3. Thiết kế hồ sơ nhiều vòng đếm, yêu cầu kiểm lại độc lập và cổng duyệt điều chỉnh có bằng chứng truy ngược được.
4. Viết tiêu chí nghiệm thu để cùng một chuyển động hoặc quyết định gửi lại không tạo ảnh hưởng tồn lần thứ hai.
5. Phân tách kết quả điều chỉnh lượng, điều tra nguyên nhân, khả năng cấp hàng và đối soát giao nhận/COD, không dùng bằng chứng của việc này để chốt thay việc khác.

Bài học tập trung vào yêu cầu nghiệp vụ của kho logistics: tổ chức kiểm kê từng phần khi kho vẫn có nhận, lấy và chuyển hàng; giữ được lịch sử các vòng đếm; xử lý số liệu đến muộn; và giải thích được kết quả cuối cho người giữ hàng, điều phối và chủ hàng. Các mã, số lượng, mốc giờ, ngưỡng và quy tắc phê duyệt trong bài là dữ liệu giả định của một kho học tập, không phải quy định chung của mọi hệ thống quản lý kho.

## 1. Kiểm kê luân phiên kiểm điều gì, không kiểm thay điều gì?

**Kiểm kê luân phiên** là kiểm định kỳ hoặc theo dấu hiệu rủi ro đối với một phần tồn kho đã xác định, thay vì luôn dừng toàn kho để đếm toàn bộ. Phần được chọn có thể là vị trí, nhóm sản phẩm hoặc tập đối tượng truy vết phù hợp cách tổ chức của kho. Điều quan trọng không phải tên phương pháp mà là kết luận nào được phép đưa ra sau lần kiểm đó.

Ví dụ, đếm số cuốn vở của chủ hàng A tại ô A-01 không đủ để kết luận mọi vị trí của A đều đúng. Quét ba pallet nguyên niêm phong chỉ xác nhận được ba pallet ở mức kiểm đã thực hiện; không tự chứng minh đủ số món, đúng lô và không trùng số sê ri bên trong.

| Công việc | Câu hỏi được giải quyết | Chưa được phép suy ra |
| --- | --- | --- |
| Đếm vật thể tại vị trí | Có những kiện, thùng hoặc pallet nào thực sự được quan sát? | Tất cả đều thuộc chủ hàng đang kiểm hoặc đều đã được kho chấp nhận |
| Kiểm lượng sản phẩm | Có bao nhiêu đơn vị theo đúng mã hàng, lô và đơn vị tính? | Mọi sản phẩm đều đạt chất lượng hoặc được phép xuất |
| Đối chiếu sổ và biến động | Số quan sát có khớp lượng kỳ vọng tại cùng mốc không? | Nguyên nhân cuối cùng, trách nhiệm bồi thường hoặc hành vi gian lận |
| Kiểm đếm lại | Chênh lệch có còn sau khi kiểm độc lập và chuẩn hóa phạm vi không? | Vòng mới được xóa kết quả vòng cũ |
| Phê duyệt điều chỉnh | Lượng và phạm vi nào được phép ghi thay đổi vào sổ? | Có thể tạo thêm một sự kiện giao hàng, POD hoặc khoản thu COD |

Trong tài liệu của một sản phẩm cụ thể, Microsoft mô tả việc tạo công việc kiểm kê, ghi kết quả và xử lý chênh lệch thành các bước riêng. Đây là ví dụ tham khảo về sự tách biệt giữa quan sát và xử lý sai lệch, không phải yêu cầu phải dùng đúng màn hình hoặc trạng thái của sản phẩm đó cho mọi kho. [Nguồn: Microsoft Learn về cycle counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/cycle-counting).

Một thiết kế tốt không làm người dùng nhầm ba việc: **đã đếm**, **đã giải thích chênh lệch**, và **đã ghi điều chỉnh**. Một phiếu có thể đã hoàn thành đếm nhưng vẫn chờ xác minh một nhãn; một hồ sơ đã giải thích được sai số có thể không cần điều chỉnh tồn; một điều chỉnh đã ghi còn phải xác nhận các lệnh lấy hàng bị ảnh hưởng được xử lý.

## 2. Chốt phạm vi và lịch kiểm trước khi phát lệnh

### 2.1. Đơn vị được kiểm phải đủ định danh

Một dòng kiểm không nên chỉ có “mã hàng và số lượng”. Tối thiểu cần biết kho, vị trí, chủ theo hồ sơ, mã sản phẩm hoặc mã kiện, đơn vị tính, lô hoặc sê ri nếu có, và điều kiện làm cho phần hàng thuộc phạm vi. Với kho nhiều chủ, cùng một mã sản phẩm trên bao bì không đủ để gộp lượng của các chủ thành một dòng.

Cũng cần phân biệt:

- **Đơn hàng** là nghĩa vụ thương mại hoặc yêu cầu thực hiện; không phải vật thể để đi đếm.
- **Kiện hàng** là đối tượng vật lý có định danh và có thể chứa một hoặc nhiều món.
- **Vận đơn** xác định phạm vi dịch vụ vận chuyển; một vận đơn có thể có nhiều kiện tại các nhánh khác nhau.
- **Lần giao** là lượt thực hiện công việc giao; số lần giao không phải số kiện hoặc số món còn trong kho.

Khi khu vực có cả hàng lưu kho và kiện chuyển tiếp, phải lập phạm vi riêng. Một kiện đang chờ bàn giao chặng tiếp theo không được tự cộng vào tồn sản phẩm để cấp cho đơn xuất. Một món đã được lấy ra khu chờ xuất vẫn có thể thuộc hàng kho đang giữ, nhưng không còn ở vị trí lấy ban đầu. Kiểm vị trí và kiểm toàn bộ hàng kho đang giữ là hai phép đối chiếu khác nhau.

### 2.2. Vì sao chọn vị trí này vào hôm nay?

Lịch kiểm có thể kết hợp các căn cứ sau, với tần suất do doanh nghiệp chốt:

| Căn cứ chọn | Rủi ro cần kiểm | Lưu ý khi lập yêu cầu |
| --- | --- | --- |
| Nhiều lần lấy hoặc bổ sung trong ca | Sai vị trí, thiếu ghi nhận, nhầm đơn vị | Đếm sát lúc vắng thao tác và lấy đủ lịch sử chuyển động |
| Vị trí sắp hết hàng | Sổ có lượng nhưng nhân viên báo không tìm thấy | Không mặc định tồn bằng không trước khi kiểm khu chờ, hàng đang di chuyển |
| Lô hoặc sê ri từng có sai lệch | Trộn lô, nhãn trùng, sai danh tính | Đếm đủ chiều truy vết, không chỉ tổng sản phẩm |
| Vị trí nhận nhiều chủ hoặc nhiều đơn vị tính | Gộp nhầm chủ, đếm thùng và món hai lần | Ghi rõ cách tách và quy đổi được chấp thuận |
| Tín hiệu bất thường | Quét lặp, giao việc nhưng không có nhận đích, kiện ở sai nơi | Kiểm cả hồ sơ đang mở; không coi tín hiệu là kết luận thiếu hàng |
| Kế hoạch phủ định kỳ | Có vị trí ít hoạt động chưa được kiểm quá lâu | Theo dõi phạm vi đã thực sự kiểm, không chỉ số phiếu đã tạo |

Không nên chỉ chọn những ô dễ đếm để đạt chỉ tiêu. Một vị trí bị bỏ qua do không tiếp cận được phải còn trong danh sách chưa kiểm, có người xử lý và lịch mới. “Không đếm được” khác “đã đếm và không có hàng”.

### 2.3. Trách nhiệm kiểm và trách nhiệm giữ hàng

Lệnh kiểm phải có chủ công việc, người đếm, người có quyền duyệt, bên quản lý vị trí và người được phép xử lý biến động trong thời gian kiểm. Nhận công việc kiểm không tự chuyển trách nhiệm giữ hàng sang người đếm.

Nếu một vị trí đang có lệnh kiểm còn hiệu lực, việc tạo phiếu thứ hai phải được ngăn hoặc chuyển thành phần bổ sung có quan hệ rõ ràng. Hai phiếu cùng điều chỉnh một lượng thiếu có thể làm giảm tồn hai lần dù mỗi phiếu riêng nhìn có vẻ hợp lệ. Việc chọn người kiểm lại cũng cần độc lập đủ để không chỉ lặp lại cách đếm đã tạo ra sai số ban đầu.

## 3. Đưa kết quả đếm và số sổ về cùng mốc

### 3.1. Không so một ảnh chụp với một dòng chảy

Số trên màn hình tại 10:00, kết quả đếm lúc 10:20 và số tồn hiện tại lúc 11:00 có thể đều khác nhau mà không có hàng thất thoát. Giữa các mốc có thể phát sinh lấy hàng, nhận bổ sung, di chuyển nội bộ, trả về hoặc sửa một giao dịch đã ghi sai.

Vì vậy, phải xác định:

1. **Mốc số gốc:** trạng thái sổ nào được dùng và được chụp lúc nào.
2. **Khoảng đếm thực tế:** người đếm bắt đầu, kết thúc và quan sát từng phần lúc nào.
3. **Biến động nằm trong khoảng đối chiếu:** những nghiệp vụ nào có hiệu lực trước hoặc trong khoảng đó.
4. **Mốc dữ liệu được biết:** đến lúc lập báo cáo, kho đã tiếp nhận và xác minh những chứng cứ nào.

Một bản tin tới muộn có thể bổ sung sự việc xảy ra trước lúc đếm. Nó không được tự biến thành một lần nhận hoặc xuất mới tại thời điểm đồng bộ. GS1 phân biệt thời điểm nguồn khẳng định sự việc xảy ra với thời điểm kho dữ liệu ghi nhận sự kiện; đây là căn cứ tham khảo khi đặt tên các mốc, không tự quyết định quy tắc nhận giữ hoặc điều chỉnh tồn của doanh nghiệp. [Nguồn: GS1 EPCIS 2.0, mục 7.4.1 về eventTime và recordTime](https://ref.gs1.org/standards/epcis/2.0.0/).

### 3.2. Hai cách kiểm soát biến động

**Cách A: chặn tạm thao tác trong phạm vi đủ hẹp.** Kho chốt rõ vị trí và loại thao tác bị chặn, thời điểm hiệu lực, bên xác nhận đã dừng và điều kiện mở lại. Lệnh “khóa đếm” đã gửi chưa đủ nếu người ngoài hiện trường vẫn đang lấy hàng bằng thiết bị ngoại tuyến. Cần đối chiếu công việc đã phát hành và bằng chứng dừng, hoặc chuyển sang cách ghi nhận biến động có kiểm soát.

Chặn thao tác không đồng nghĩa đóng cả kho, khóa quyền thoát hiểm hay bỏ mặc hàng ở khu không an toàn. Bài học chỉ xét kiểm soát nghiệp vụ của hàng thông thường; vị trí không thể tiếp cận an toàn phải chuyển người có trách nhiệm bố trí lại, không yêu cầu nhân viên trèo hoặc tự di chuyển tải ngoài quy trình.

**Cách B: cho phép biến động nhưng ghi đủ để đối chiếu.** Mỗi lần hàng đi hoặc đến phải nối được đối tượng, số lượng, đơn vị, nguồn, đích, người xác nhận và mốc hiệu lực. Nếu một phần vị trí đang đếm mà phát sinh bổ sung chưa kiểm soát được, không gán một mốc chung giả tạo cho toàn bộ. Có thể chia đợt, đánh dấu phần cần đếm lại hoặc dừng chốt đến khi giải quyết.

Không được mặc định phần mềm tạo phiếu kiểm sẽ tự chặn lấy hàng. Hành vi này phụ thuộc sản phẩm và cấu hình. Ví dụ, tài liệu cycle counting của Microsoft nêu việc có công việc kiểm mở không tự làm tồn tại vị trí bị chặn. Người phân tích phải xác minh điều doanh nghiệp thực sự cần, thay vì suy từ tên nút.

### 3.3. Công thức chỉ dùng sau khi phạm vi đã khớp

Với cùng một chiều định danh và đơn vị, gọi:

- `Q0`: lượng sổ tại mốc gốc `t0`.
- `IN`: lượng nhận vào phạm vi có hiệu lực sau `t0` đến mốc đếm.
- `OUT`: lượng ra khỏi phạm vi có hiệu lực trong cùng khoảng.
- `ADJ`: tổng điều chỉnh hợp lệ đã ghi trong khoảng, có dấu tăng hoặc giảm.
- `C`: lượng quan sát được tại mốc đếm, sau khi xác minh đúng phạm vi.

Khi các điều kiện đối chiếu đã đủ:

```text
Kỳ vọng tại mốc đếm E = Q0 + IN - OUT + ADJ
Chênh lệch còn lại D = C - E
D < 0: lượng quan sát ít hơn lượng kỳ vọng trong phạm vi
D > 0: lượng quan sát nhiều hơn lượng kỳ vọng trong phạm vi
```

Đây không phải công thức thay thế bằng chứng. Một phiếu chuyển nội bộ mới được lập nhưng hàng chưa rời nguồn không tự tính vào `OUT`. Hàng đã rời nguồn nhưng đích chưa chấp nhận có thể cần ở phạm vi “đang di chuyển”; không được cùng lúc còn nguyên ở nguồn và được cộng đủ vào đích.

Với hai vòng đếm có mốc khác nhau, chuẩn hóa từng vòng về căn cứ tương ứng rồi mới so. Không lấy trung bình hai số đếm, cũng không mặc định số sau luôn đúng hơn. Nếu nguồn, lô hoặc đơn vị chưa rõ thì phép trừ chưa đủ nghĩa để đề nghị điều chỉnh.

## 4. Đếm và kiểm lại mà không đánh mất bằng chứng

### 4.1. Đếm mù, đếm có cấu trúc và xác nhận hết phạm vi

Trong bài, kho giả định dùng **đếm mù**: người đếm không được nhìn lượng kỳ vọng để tránh vô thức sửa kết quả cho khớp. Họ vẫn phải được biết đúng vị trí, phạm vi, mã cần nhận diện, đơn vị và yêu cầu an toàn. Việc giấu số sổ không được biến thành giấu thông tin cần thiết để phân biệt chủ hàng hoặc lô.

Mỗi dòng cần ghi lượng quan sát gốc, cách đếm và quy đổi. Ví dụ: hai thùng nguyên đã có căn cứ mỗi thùng 10 chiếc, cộng sáu chiếc lẻ, tổng là 26 chiếc. Nếu “sáu chiếc” đã nằm trong hai thùng thì không cộng lần nữa. Nếu chỉ kiểm được hai thùng kín mà chưa đủ căn cứ về nội dung, ghi hai thùng ở mức kiểm đó, không tự xác nhận 20 chiếc.

Kết thúc một vị trí cần có hành động xác nhận đã kiểm đủ phạm vi được giao. Các kết quả cần tách rõ:

| Kết quả thao tác | Diễn giải đúng | Cách xử lý tiếp |
| --- | --- | --- |
| Đã kiểm, lượng bằng 0 | Không quan sát thấy hàng trong phạm vi đã kiểm đủ | Đối chiếu biến động và điều kiện đếm trước khi đề nghị giảm |
| Bỏ qua hoặc chưa tiếp cận | Chưa có quan sát đầy đủ | Giữ công việc mở, nêu nguyên nhân và lịch thực hiện lại |
| Có hàng ngoài phạm vi | Quan sát có vật thể nhưng chưa đủ căn cứ gộp vào dòng đang kiểm | Lập dòng ngoại lệ có định danh tạm và bên đang giữ |
| Mã chưa đọc được | Chưa xác định đủ danh tính | Xác minh nhãn và hồ sơ, không tự chọn mã gần giống |
| Một phần bị che hoặc chưa được phép mở | Mức kiểm chưa bao phủ hết nội dung | Ghi giới hạn, xin xử lý phù hợp và chưa chốt toàn bộ |

### 4.2. Khi nào cần đếm lại?

Trong chính sách minh họa, mọi chênh lệch về chủ hàng, lô hoặc sê ri đều phải được người kiểm soát xem xét dù tổng lượng bằng nhau. Sai lệch lượng khác không cũng phải kiểm lại khi chưa có biến động được chứng minh giải thích đầy đủ. Ngưỡng chỉ quyết định tuyến xử lý và cấp duyệt, không biến một kết quả quan sát sai thành đúng.

Lệnh kiểm lại phải chỉ ra điều còn nghi vấn: hai món ở kệ bên thuộc chủ nào; đã nhìn hết phía sau pallet chưa; thùng này là đơn vị chứa hay đơn vị sản phẩm; kiện nào bị quét hai lần; số sê ri có bị mất số 0 đầu hay không. Không chỉ yêu cầu “đếm lại cho khớp 52”.

Kết quả mỗi vòng được lưu riêng với người thực hiện, thời gian, phạm vi và liên kết ảnh hoặc biên bản nếu được phép thu thập. Vòng 2 không sửa trực tiếp trường kết quả vòng 1. Nếu người đếm phát hiện nhập nhầm, cần bản sửa có người xác nhận và lý do, vẫn truy lại được giá trị trước sửa.

### 4.3. Kiểm lại không phải một cuộc bỏ phiếu

Hai người cùng đếm 30 không bảo đảm 30 đúng nếu cả hai dùng sai đơn vị “hộp”. Ngược lại, người đầu đếm 20 và người sau đếm 18 có thể đều đúng tại mốc riêng nếu hai món đã được lấy hợp lệ giữa hai lần.

Người duyệt phải xem phương pháp và bằng chứng, không chỉ số người đồng ý. Nếu ba vòng vẫn không thống nhất, dừng việc chốt điều chỉnh, khoanh phạm vi cần kiểm soát và giao người có thẩm quyền xử lý. Không lặp vô hạn hoặc chọn số có lợi cho chỉ tiêu tồn kho.

```mermaid
flowchart TD
    A["Chọn phạm vi và căn cứ số sổ"] --> B["Xác nhận kiểm soát biến động"]
    B --> C["Đếm vòng đầu và lưu quan sát gốc"]
    C --> D["Chuẩn hóa mã, đơn vị và mốc sự việc"]
    D --> E["Đối chiếu các lần hàng đi hoặc đến"]
    E --> F{"Còn chênh lệch hoặc nghi vấn?"}
    F -->|Không| G["Chốt kết quả không cần điều chỉnh"]
    F -->|Có| H["Giao kiểm lại độc lập đúng câu hỏi"]
    H --> I["Lưu vòng mới và hồ sơ giải thích"]
    I --> J{"Đủ căn cứ quyết định?"}
    J -->|Chưa| K["Giữ phạm vi chờ có người xử lý"]
    K --> I
    J -->|Đủ| L["Duyệt căn cứ và lượng điều chỉnh còn lại"]
    L --> M["Ghi một lần và kiểm tồn sau biến động"]
    G --> N["Xử lý lệnh liên quan và mở lại thao tác"]
    M --> N
```

## 5. Hồ sơ sai lệch và cổng phê duyệt

Một hồ sơ nên giữ được bốn lớp thay vì một ô “số đếm cuối”:

| Lớp hồ sơ | Nội dung cần lưu | Ví dụ |
| --- | --- | --- |
| Nguồn đối chiếu | Phiên bản sổ, mốc chụp, chiều định danh, đơn vị | A/A-01/VO-A/L18/cuốn tại 09:50 |
| Quan sát | Các vòng đếm, người đếm, mốc, mức kiểm, giới hạn | Vòng 1: 47; vòng 2: 45; hai cuốn của B bị loại khỏi dòng A |
| Giải thích | Giao dịch đã đối chiếu, chứng cứ đến muộn, vấn đề còn mở | Chuyển 5 cuốn sang A-02 đã xác nhận nhưng đồng bộ muộn |
| Quyết định và thực hiện | Ai duyệt, lượng có dấu, lý do, tham chiếu ghi sổ, readback | Duyệt -2; đã ghi ADJ-08; kiểm lại số hiện tại 42 |

Không ép chọn “mất hàng” chỉ vì danh mục lý do không có “chưa xác định”. “Lệch vị trí do chuyển chưa ghi”, “đếm lẫn chủ”, “đơn vị quy đổi sai”, “lặp bản tin” và “thiếu chưa rõ nguyên nhân” dẫn đến cách sửa khác nhau. Điều tra nguyên nhân có thể còn mở trong khi một điều chỉnh lượng đã đủ căn cứ và được đúng cấp phê duyệt. Hai trạng thái đó cần được trình bày riêng.

Microsoft có tài liệu riêng về mã lý do và việc lưu lý do vào lịch sử kiểm. Có thể tham khảo cách giữ dấu vết này, nhưng doanh nghiệp vẫn phải tự chốt danh mục, quyền đổi mã và yêu cầu bằng chứng của mình. [Nguồn: Microsoft Learn về reason codes for inventory counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reason-codes-for-counting-journals).

Các cổng nghiệp vụ nên được mô tả bằng điều kiện quan sát được:

1. **Đủ phạm vi:** không có chủ hàng/lô/đơn vị chưa phân giải bị gộp vào lượng chốt.
2. **Đủ thời gian:** biết khoảng đếm, biến động được chấp nhận và mốc dữ liệu dùng để kết luận.
3. **Đủ kiểm lại:** vòng cần kiểm lại đã hoàn tất hoặc có quyết định hợp lệ về cách xác minh thay thế.
4. **Đủ thẩm quyền:** người duyệt có quyền cho đúng kho, chủ hàng và mức ảnh hưởng; không tự duyệt chỉ vì là người đếm.
5. **Chưa ghi trùng:** cùng lượng chênh lệch chưa được giải quyết bởi điều chỉnh khác hoặc sửa giao dịch nguồn.
6. **Đủ xử lý ảnh hưởng:** lệnh giữ, lấy, đóng kiện hoặc xuất đang phụ thuộc phần thiếu có phương án tiếp theo.

“Đã duyệt” không chứng minh “đã ghi sổ”. Nếu phản hồi ghi sổ bị mất, phải tra cứu kết quả của chính quyết định đó trước khi gửi lại; không tạo một quyết định giảm tồn mới để chắc chắn đã giảm. Ghi sổ thành công phải được đọc lại bằng lượng hiện tại, tham chiếu quyết định và dấu vết biến động, không chỉ thông báo màu xanh.

## 6. Ví dụ hoàn chỉnh: kiểm hai vị trí khi có chuyển hàng đến muộn

### 6.1. Dữ kiện và chính sách giả định

Kho W quản lý vở thông thường, không có yêu cầu bảo quản đặc thù. Chủ hàng A có mã `VO-A`, lô `L18`, đơn vị cơ sở “cuốn”. Chủ hàng B có hai cuốn vở riêng tại vùng bên cạnh; hình thức bao bì giống A nhưng thuộc hồ sơ khác.

Phiếu `CC-08` kiểm hai ô A-01 và A-02 cho A. Phạm vi chỉ là lượng vở A tại hai ô này, không gồm khu chờ xuất S-01, không gồm vở B. Tồn sổ gốc đã xác minh tại 09:50:

| Chủ/mã/lô | A-01 | A-02 | S-01 | Tổng thuộc A trong các phạm vi này |
| --- | ---: | ---: | ---: | ---: |
| A / VO-A / L18 | 60 | 20 | 0 | 80 |

Quy tắc của kho học tập:

- Chuyển nội bộ phải có nguồn, đích và xác nhận nhận đúng lượng; một lệnh chưa thực hiện không làm đổi lượng vật lý.
- A-01/A-02 ngừng di chuyển thực tế từ 10:12 đến khi người kiểm soát xác nhận mở lại lúc 10:28. Việc đã phát hành lệnh dừng được đối chiếu với những người đang thao tác.
- Mọi chênh khác không sau chuẩn hóa đều cần kiểm lại và quản lý kho duyệt; người đếm không tự ghi điều chỉnh.
- Lượng tại khu chờ xuất được quản lý riêng. Vở đã lấy ra S-01 không còn trong lượng đếm tại A-01, dù vẫn do kho giữ.
- Giữ các vòng đếm và báo cáo theo mốc dữ liệu. Không tự thay số sổ bằng số đếm cũ nếu sau đó đã có chuyển động hợp lệ.

### 6.2. Nhật ký và các vòng đếm

| Mốc thực tế | Sự việc và chứng cứ | Khi hệ thống có đủ dữ liệu | Ảnh hưởng đúng phạm vi |
| --- | --- | --- | --- |
| 09:55 | Chuyển `MV-05`: lấy 5 cuốn A từ A-01, bên nhận A-02 xác nhận đủ 5; thiết bị chưa đồng bộ | 10:30 mới nhận và xác minh | A-01 -5; A-02 +5; tổng A không đổi |
| 10:07 | Lấy `PK-08`: 8 cuốn từ A-01 sang S-01, xác nhận ở S-01 | Trước 10:12 | A-01 -8; S-01 +8; chưa phải giao khách |
| 10:10 | Nhận bổ sung `RC-06`: 6 cuốn A vào A-02, đã kiểm và chấp nhận | Trước 10:12 | A-02 +6; tổng A tăng 6 |
| 10:12 | Xác nhận dừng biến động thực tế ở hai ô; chụp số sổ đang biết | 10:12 | Sổ hiển thị A-01 = 52, A-02 = 26 vì chưa biết MV-05 |
| 10:15 | Vòng 1 ghi A-01 = 47, A-02 = 26 | 10:16 | Chỉ là quan sát cần đối chiếu, chưa ghi điều chỉnh |
| 10:25 | Vòng 2 độc lập: A-01 có 45 cuốn A; hai cuốn cạnh đó thuộc B; A-02 có 31 cuốn A | 10:27 | Vòng 1 lẫn chủ tại A-01 và bỏ sót năm cuốn phía sau tại A-02 |
| 10:28 | Người kiểm soát mở lại hai ô sau khi lưu kết quả, bảo toàn hồ sơ chênh chờ duyệt | 10:28 | Không tự giải phóng mọi lượng giữ cho đơn xuất |
| 10:30 | MV-05 được đồng bộ cùng bằng chứng hai đầu; gửi lại cùng bản tin thêm một lần | 10:30 | Chấp nhận đúng một lần; không chuyển thêm 5 cuốn lần nữa |
| 10:35 | Lấy `PK-03`: 3 cuốn A từ A-01 sang S-01, có xác nhận | 10:36 | Biến động sau mốc đếm; phải được giữ khi áp điều chỉnh |
| 10:40 | Quản lý xem căn cứ, duyệt lượng thiếu còn lại -2 tại A-01 | 10:40 | Điều chỉnh cùng một sai lệch đúng một lần |

Tại 10:27, nếu chỉ dùng số hệ thống đang biết, so vòng 2 với sổ sẽ thấy A-01 thiếu 7 và A-02 thừa 5. Không được vội giảm 7 và tăng 5. Hai chênh lệch có thể chứa cùng một biến động nội bộ chưa được hệ thống biết, nhưng việc “có vẻ bù nhau” cũng chưa đủ để tự ghép. Kho phải tìm được chính hồ sơ MV-05 và xác nhận đúng phần hàng, nguồn, đích, lượng và mốc.

Sau khi căn cứ MV-05 được xác minh, phép đối chiếu tại mốc đếm là:

| Phạm vi A/VO-A/L18 | Sổ 09:50 | Nhận vào đến lúc đếm | Ra khỏi đến lúc đếm | Kỳ vọng cùng mốc | Vòng 2 được chấp nhận | Chênh còn lại |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A-01 | 60 | 0 | 5 chuyển + 8 lấy | 47 | 45 | -2 |
| A-02 | 20 | 5 chuyển + 6 nhận | 0 | 31 | 31 | 0 |
| Hai ô | 80 | 6 nhận ngoài phạm vi hai ô | 8 sang S-01 | 78 | 76 | -2 |

Hai cuốn B không phải “thừa của A” và không được tăng tồn A. Vòng 1 của A-01 vẫn giữ số đã nhập 47, kèm giải thích rằng hai cuốn trong đó thuộc B. Vòng 1 A-02 vẫn giữ 26, kèm căn cứ vòng 2 đã quan sát thêm năm cuốn bị che. Không sửa hai số vòng 1 thành 45 và 31 để xóa lỗi thao tác khỏi lịch sử.

Chênh -2 còn lại chưa có chứng cứ xác định nguyên nhân. Hồ sơ ghi “thiếu hai cuốn chưa xác định nguyên nhân”, không tự kết luận nhân viên lấy hàng gây mất, nhà vận chuyển phải bồi thường hoặc khách đã nhận thừa. Quản lý có thể duyệt điều chỉnh lượng theo chính sách trong khi việc tìm nguyên nhân còn có người chịu trách nhiệm.

### 6.3. Sản phẩm đầu ra: quyết định và số sau ghi

Lúc 10:40, sổ hiện tại trước điều chỉnh đã chứa MV-05 và PK-03:

```text
A-01 trước điều chỉnh = 60 - 5 - 8 - 3 = 44 cuốn
Điều chỉnh ADJ-08 = -2 cuốn
A-01 sau điều chỉnh = 42 cuốn
A-02 = 20 + 5 + 6 = 31 cuốn
S-01 = 8 + 3 = 11 cuốn
Đối chiếu toàn ba phạm vi: 42 + 31 + 11 = 84 cuốn
Nguồn hình thành: 80 ban đầu + 6 nhận thêm - 2 thiếu được duyệt = 84 cuốn
```

Nếu đặt A-01 bằng số đếm 45 lúc 10:40, hệ thống sẽ làm sống lại ba cuốn đã được lấy hợp lệ lúc 10:35. Vì vậy quyết định phải mang căn cứ về **lượng sai lệch và biến động đã xét**, không chỉ một giá trị “tồn cuối = 45”. Cách triển khai có thể khác nhau giữa hệ thống; kết quả nghiệm thu phải bảo toàn PK-03, không làm tăng nguồn cấp cho đơn khác.

Phiếu quyết định mẫu:

| Trường | Giá trị phải có trong ví dụ |
| --- | --- |
| Quyết định | ADJ-08, liên kết CC-08, áp dụng đúng một lần |
| Phạm vi | Chủ A / VO-A / L18 / W / A-01 / cuốn |
| Quan sát được chọn | Vòng 2, mốc 10:25, 45 cuốn đúng chủ |
| Căn cứ kỳ vọng | Sổ 09:50 và MV-05, PK-08, RC-06 theo phạm vi |
| Lượng còn phải xử lý | -2; không phải -7 tại A-01 và +5 tại A-02 |
| Biến động sau đếm | PK-03 đã được giữ nguyên trong số hiện tại |
| Sau ghi | A-01 = 42; A-02 = 31; S-01 = 11 |
| Việc chưa đóng | Điều tra hai cuốn thiếu, rà soát cam kết nguồn hàng bị ảnh hưởng |
| Việc đã đóng | Sai phân loại chủ ở vòng 1; bỏ sót phía sau; bản gửi lại MV-05 không tạo biến động thứ hai |

**Vì sao thiết kế như vậy:**

1. **Tách vị trí khỏi toàn kho:** chuyển sang S-01 làm giảm ô lấy nhưng chưa làm kho hết nhận giữ; tránh vừa giảm ở vị trí vừa giảm toàn kho cho cùng sự việc.
2. **Giữ nhiều mốc thời gian:** MV-05 xảy ra trước đếm nhưng được biết sau; báo cáo 10:27 và báo cáo hồi cứu có căn cứ khác nhau, đều phải giải thích được.
3. **Giữ các vòng quan sát:** việc phát hiện lẫn chủ và bỏ sót được dùng để cải thiện kiểm, không bị che bởi số “đã sửa cho đúng”.
4. **Áp lượng chênh còn lại đúng một lần:** -2 xử lý phần sổ chưa phản ánh đúng, còn các nghiệp vụ chuyển/lấy vẫn giữ định danh riêng.
5. **Tách quyết định lượng và kết luận trách nhiệm:** có thể chốt sổ mà chưa kết tội một bên; hồ sơ nguyên nhân còn mở với bằng chứng và thời hạn.

**Nhánh biên độc lập:** nếu sau đó phát hiện bằng chứng MV-05 bị gắn nhầm lô, không tự áp lại toàn bộ phiếu kiểm. Phải mở việc xét lại quyết định, khoanh những dòng bị ảnh hưởng, đối chiếu lô thật và các lệnh đã dùng số sau ghi. Giữ ADJ-08 trong lịch sử; mọi sửa tiếp có liên kết và thẩm quyền, không xóa phiếu để “chạy lại từ đầu”. Nhánh này không cộng thêm lượng vào các tổng chính ở trên.

### 6.4. Không để chênh kiểm kê biến thành chênh POD hoặc COD giả

Sau thời điểm 10:40, 11 cuốn ở S-01 được đóng theo hồ sơ đã xác nhận và bàn giao cho vận chuyển: kiện K1 gồm năm cuốn, K2 gồm ba cuốn, K3 gồm ba cuốn. Ba kiện thuộc vận đơn VD-08 của đơn DH-08; K1/K2 được phân vào lần giao LG-01, K3 vào lần giao LG-02. Chính sách minh họa cho phép giao theo kiện, COD phân bổ lần lượt 250.000, 150.000 và 150.000 đồng.

Ngày D1, K1 và K3 được người nhận chấp nhận với POD đúng phạm vi; K2 chưa giao do người nhận vắng. Bảng kê nguồn có ba dòng: phiếu thu K1 250.000, bản gửi lại cùng phiếu K1 250.000, phiếu thu K3 150.000. Tổng thô là 650.000 nhưng thực thu hợp lệ chỉ **400.000 đồng**. Quỹ xác nhận nhận **390.000 đồng**, nên chênh nộp còn mở là **10.000 đồng**; 150.000 của K2 chưa thu không phải tiền đã thu bị thiếu nộp.

Thiếu hai cuốn ở CC-08 không được tự ghi thành thiếu một kiện trên VD-08. Ngược lại, POD một kiện không được dùng để chứng minh đã đếm đủ vị trí A-01 trước đó. Khoản thiếu hàng hai cuốn, kiện K2 chưa giao và chênh nộp 10.000 là ba câu hỏi với đối tượng, bằng chứng và người xử lý khác nhau.

## 7. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Bộ tiêu chí dưới đây dành cho tình huống và quy tắc giả định của bài. Khi áp dụng vào một kho thật, phải thay bằng phạm vi và quyền đã được doanh nghiệp chấp thuận.

| Mã | Điều kiện đầu vào | Kết quả phải quan sát được |
| --- | --- | --- |
| AC-01 | CC-08 chỉ kiểm A tại A-01/A-02 | Hai cuốn B và lượng S-01 không bị gộp vào quan sát A của hai ô |
| AC-02 | Một ô chưa tiếp cận được | Ghi chưa kiểm và người xử lý; không ghi số 0 như kết quả đếm |
| AC-03 | Người đếm nhập vòng 2 | Vòng 1, thời điểm và người nhập vẫn đọc lại được |
| AC-04 | Sổ chưa biết MV-05 | Báo cáo ghi căn cứ chưa đầy đủ, không tự điều chỉnh cặp -7/+5 |
| AC-05 | MV-05 được xác minh và gửi lại | Chỉ có một ảnh hưởng -5/+5 đúng lô; bản gửi lại giữ dấu vết tiếp nhận |
| AC-06 | Chuẩn hóa kết quả sau MV-05 | Kỳ vọng A-01/A-02 = 47/31; quan sát đúng = 45/31; chênh = -2/0 |
| AC-07 | PK-03 phát sinh sau mốc đếm | Ghi ADJ-08 không khôi phục ba cuốn vào A-01; số sau ghi là 42 |
| AC-08 | Người đếm không có quyền duyệt | Không thể tự đưa đề nghị thành điều chỉnh đã ghi |
| AC-09 | Mất phản hồi sau ghi ADJ-08 | Tra kết quả cùng quyết định, không giảm thêm hai cuốn bằng quyết định mới |
| AC-10 | Chốt phiếu lượng nhưng chưa rõ nguyên nhân | Hiển thị sổ đã xử lý và điều tra còn mở, không ép kết luận mất trộm/bồi thường |
| AC-11 | Sự kiện cũ đến sau khi đã mở lại vị trí | Không hạ trạng thái nhận giữ/giao đã có bằng chứng; xét đúng ảnh hưởng lịch sử |
| AC-12 | Bảng kê thu có bản K1 gửi lại | Thực thu 400.000, không phải 650.000; tiền nộp thiếu 10.000 theo phiếu quỹ |

Các chỉ số vận hành nên giữ riêng tỷ lệ vị trí đã kiểm đủ phạm vi, tỷ lệ kết quả khớp sau chuẩn hóa, tỷ lệ phải kiểm lại, số hồ sơ chưa rõ nguyên nhân và thời gian chờ phê duyệt. Một vị trí phải kiểm lại ba lần không được tính như ba vị trí đã hoàn tất. Cũng không dùng tỷ lệ “khớp sau điều chỉnh” để chứng minh kho vốn đã chính xác trước khi kiểm.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
| --- | --- | --- |
| Lấy số đếm so với số tồn hiện tại bất kể mốc | Xuất sau đếm bị hiểu thành thiếu hoặc bị khôi phục vào tồn | Gắn kết quả với mốc, đối chiếu biến động và đọc lại số sau ghi |
| Ghi đè vòng cũ bằng vòng mới | Không biết người đếm lẫn chủ hay hàng thực sự thay đổi | Lưu từng vòng và bản sửa có liên kết, không xóa quan sát gốc |
| Đếm lượt quét thay vì tập đối tượng | Nhãn được đọc hai lần thành hai kiện hoặc hai sê ri | Phân biệt lần đọc, danh tính vật thể và lượng được chấp nhận |
| Bù thừa thiếu giữa vị trí hoặc lô chỉ vì tổng bằng nhau | Che mất sai lô, sai chủ hoặc một chuyển động chưa có bằng chứng | Chỉ ghép khi chứng minh đúng giao dịch nguồn–đích; nếu chưa đủ thì giữ hồ sơ riêng |
| Coi bỏ qua là không có hàng | Tồn bị giảm khi ô thực tế chưa được kiểm | Tách chưa kiểm, bị cản trở, kiểm một phần và đếm bằng 0 |
| Chọn số khớp sổ hoặc trung bình các vòng | Sai phương pháp được hợp thức hóa | Kiểm phương pháp, đơn vị, biến động và quyền; không bỏ phiếu theo số đếm |
| Mỗi lần gửi lại tạo một điều chỉnh mới | Cùng hai cuốn bị giảm nhiều lần và làm thiếu nguồn xuất | Giữ định danh quyết định, tra kết quả đã ghi và kiểm một ảnh hưởng cho cùng sai lệch |
| Đóng mọi vấn đề khi sổ đã khớp | Mất người điều tra nguyên nhân, lệnh thiếu nguồn hoặc tiền chưa nộp | Chốt riêng điều chỉnh, nguyên nhân, nhận giữ, thực hiện đơn và đối soát tiền |

## Bài thực hành

### Bài 1 — Hộp nguyên và sản phẩm lẻ

Vị trí P-01 chỉ kiểm chủ A, mã BÚT, đơn vị cơ sở chiếc. Sổ ở mốc gốc là 48 chiếc, không có biến động trong khoảng được kiểm soát. Người đếm thấy bốn hộp đã xác minh mỗi hộp 10 chiếc và sáu chiếc lẻ của A; cạnh đó có hai chiếc của B được gắn hồ sơ riêng. Vòng 1 nhập 48 vì cộng cả hàng B. Vòng 2 kiểm độc lập xác nhận cùng quan sát vật lý.

Yêu cầu: lập bảng quy đổi, kết quả đúng cho A, chênh lệch với sổ, cách lưu hai vòng và phần cần được người có quyền quyết định. Nêu vì sao không điều chỉnh hai chiếc của B sang A.

### Bài 2 — Chuyển nội bộ được biết sau khi đếm

Chủ A có cùng mã/lô tại X là 40 chiếc, Y là 10 chiếc lúc 13:00. Lúc 13:10 có bằng chứng chuyển sáu chiếc X sang Y, nhưng hệ thống chỉ nhận bản tin lúc 14:00. Lúc 13:20 đã lấy bốn chiếc từ X sang khu chờ xuất và ghi nhận ngay. Từ 13:25 đến 13:40, X/Y dừng biến động thực tế. Hai vòng đều xác nhận X = 30, Y = 16. Lúc 13:50, sau khi mở lại, lấy thêm ba chiếc từ X và ghi ngay.

Yêu cầu: tính số hệ thống đang biết tại lúc đếm, số kỳ vọng sau khi xác minh chuyển sáu chiếc, lượng điều chỉnh còn lại và số hiện tại X/Y/khu chờ xuất lúc 14:05. Nêu cách xử lý nếu bản tin chuyển được gửi lại hai lần.

### Bài 3 — Đã duyệt nhưng chưa biết đã ghi, cùng kết quả giao một phần

Phiếu kiểm C-03 đã được duyệt điều chỉnh -1 tại ô R-01. Người vận hành gửi quyết định D-03 rồi mất phản hồi. Khi tra lại, nhật ký ghi sổ có đúng D-03 và tồn hiện tại đã giảm một, nhưng giao diện cũ vẫn hiện “chờ gửi”. Một giờ sau có lệnh lấy hai chiếc hợp lệ từ R-01, cũng đã ghi.

Độc lập với lượng kiểm, vận đơn V-03 có hai kiện KA/KB với COD 200.000/300.000, cho phép giao riêng từng kiện. KA có POD hợp lệ và một phiếu thu 200.000 gửi hai lần; KB chưa giao. Quỹ xác nhận nhận 195.000 của phiếu KA.

Yêu cầu: nêu quyết định đối với yêu cầu gửi lại D-03, dữ liệu cần làm mới, cách giữ lệnh lấy hai chiếc và ba kết quả riêng về hàng kiểm, giao kiện, tiền thu/nộp. Tính COD thực thu và chênh nộp; chỉ ra số chưa thu không được tính là thiếu quỹ.

### Bài 4 — Thiết kế nghiệm thu khi mở lại vị trí trước lúc duyệt

Kho học tập kiểm chủ A, mã `VO-X`, lô L22, đơn vị quyển tại P/Q. Lúc 15:00, P có 30, Q có 20; khu chờ xuất S có 0. Đây là dữ liệu riêng, không cộng vào ví dụ CC-08 hoặc các bài trước. Mỗi chuyển động dưới đây đều có đúng danh tính hàng và xác nhận hai đầu:

| Mốc thực tế | Sự việc | Mốc được biết |
| --- | --- | --- |
| 15:08 | MV-04 chuyển 4 từ P sang Q, thiết bị ngoại tuyến | 16:00; cùng bản tin gửi lại lúc 16:02 |
| 15:15 | PK-04 lấy 3 từ P sang S | Ghi nhận ngay |
| 15:20–15:35 | P/Q thực sự dừng biến động; hai vòng độc lập cùng xác nhận P = 21, Q = 24 | Hoàn tất hồ sơ lúc 15:35 |
| 15:35 | Mở lại P/Q, hồ sơ chênh còn chờ đối chiếu; không có thay đổi lượng khác ngoài các dòng này | Ghi nhận ngay |
| 15:45 | PK-05 lấy 5 từ Q sang S | Ghi nhận ngay |
| 16:10 | Người có thẩm quyền xét phần chênh còn lại để duyệt D-04; khi thực hiện thì mất phản hồi | Tra sổ thấy đúng D-04 đã ghi một lần |

Một yêu cầu lấy mới cần 22 quyển từ P, chưa có món nào của yêu cầu này rời vị trí. Chính sách bài tập chỉ cho phép xác nhận nguồn đã được kiểm chứng; muốn đổi nguồn sang Q cần điều phối phê duyệt, chưa có phê duyệt đó. Người đếm không có quyền duyệt điều chỉnh. Không có POD hoặc phiếu thu nào trong dữ liệu.

Yêu cầu: lập bảng kỳ vọng/quan sát/chênh tại lúc đếm và bảng P/Q/S sau khi ghi D-04; thiết kế tối thiểu năm tiêu chí nghiệm thu theo đầu vào, hành động, kết quả. Bộ tiêu chí phải xử lý bản tin muộn và trùng, mất phản hồi, quyền duyệt, bảo toàn PK-05, cùng phần thiếu nguồn cho yêu cầu 22 quyển. Nêu các hồ sơ được đóng, còn mở và lý do không suy ra một kết quả giao hàng hoặc COD.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1:** bảng quy đổi và tách phạm vi là:

   | Phần quan sát | Quy đổi | Lượng tính cho A |
   | --- | --- | ---: |
   | 4 hộp A đã xác minh | 4 × 10 chiếc | 40 |
   | 6 chiếc A nằm ngoài các hộp | 6 × 1 chiếc | 6 |
   | 2 chiếc B | Ngoài phạm vi, giữ hồ sơ B | 0 |
   | Tổng đúng chủ A | 40 + 6 | 46 |

   Chênh `46 - 48 = -2`; kết quả vòng 1 vẫn là 48 kèm giải thích lẫn chủ, vòng 2 ghi 46 đúng phạm vi. Đề nghị -2 cần được duyệt theo quyền, không tự suy nguyên nhân. Hai chiếc B vẫn thuộc dòng B; không có bằng chứng chuyển chủ và tổng ngoại quan không thay danh tính chủ.
2. **Bài 2:** trước khi biết bản chuyển, sổ tại mốc đếm là X = 36, Y = 10; so trực tiếp sẽ tạo vẻ thiếu sáu/thừa sáu. Đưa chuyển động có bằng chứng vào đúng mốc: X = `40 - 6 - 4 = 30`, Y = `10 + 6 = 16`, khớp quan sát nên điều chỉnh còn lại bằng 0. Sau lần lấy thêm, X = 27, Y = 16, khu chờ xuất = 7; tổng 50 không đổi. Bản gửi lại chỉ được nối vào cùng chuyển động sáu chiếc, không trừ/cộng thêm. Lúc 13:40 chưa biết đủ dữ liệu thì báo cáo phải nêu căn cứ còn chờ, không sửa hồi tố thông tin đã biết mà không có lịch sử.
3. **Bài 3:** không tạo D-04 giảm thêm một chiếc. Đọc lại kết quả D-03, đối chiếu nhật ký và cập nhật trạng thái hiển thị; nếu phải gửi lại thì dùng cùng quyết định và bảo đảm không tạo ảnh hưởng thứ hai. Lệnh lấy hai chiếc được giữ nguyên; không đặt tồn về số quan sát cũ. Chốt điều chỉnh C-03 riêng với việc tìm nguyên nhân. KA đã giao, KB chưa giao nên vận đơn còn phần mở; COD thực thu là 200.000, quỹ nhận 195.000, chênh nộp 5.000. 300.000 của KB chưa thu là nghĩa vụ còn chờ theo kết quả giao, không phải tiền đã thu bị thất thoát.
4. **Bài 4:** tại lúc đếm, trước khi biết MV-04, sổ đang biết là P = 27, Q = 20; chưa được dùng cặp chênh biểu kiến -6/+4 để ghi điều chỉnh. Sau khi xác minh MV-04 đúng mốc, kết quả là:

   | Phạm vi | Kỳ vọng cùng mốc đếm | Quan sát | Chênh còn lại |
   | --- | ---: | ---: | ---: |
   | P | 30 - 4 - 3 = 23 | 21 | -2 |
   | Q | 20 + 4 = 24 | 24 | 0 |

   D-04 chỉ xử lý -2 tại P. Sau khi đã biết đủ các giao dịch, bảng số hiện tại là:

   | Phạm vi | Trước D-04 | Ảnh hưởng D-04 | Sau D-04 |
   | --- | ---: | ---: | ---: |
   | P | 30 - 4 - 3 = 23 | -2 | 21 |
   | Q | 20 + 4 - 5 = 19 | 0 | 19 |
   | S | 3 + 5 = 8 | 0 | 8 |
   | Tổng | 50 | -2 | 48 |

   Tổng 48 = 50 ban đầu - 2. PK-05 chỉ làm Q giảm 5 và S tăng 5; không bị xóa bởi kết quả Q = 24 tại lúc đếm. Việc P sau ghi trùng với số quan sát không cho phép áp cách đặt lại số cũ cho mọi vị trí.

   Một bộ tiêu chí nghiệm thu đủ phạm vi có thể là:

   | Mã | Đầu vào và hành động | Kết quả phải đọc lại được |
   | --- | --- | --- |
   | BT4-01 | Chưa có MV-04, người dùng xem chênh sau đếm | Hiển thị căn cứ đang chờ; chưa ghi cặp -6/+4 như thiếu/thừa đã xác nhận |
   | BT4-02 | MV-04 được xác minh rồi bản giống hệt đến lúc 16:02 | Chỉ một ảnh hưởng P -4, Q +4; hai lần tiếp nhận nối cùng chuyển động |
   | BT4-03 | Người đếm yêu cầu tự duyệt D-04 | Bị từ chối theo quyền; quan sát gốc và đề nghị -2 vẫn còn, chưa thành điều chỉnh đã ghi |
   | BT4-04 | Người có quyền duyệt và thực hiện D-04 sau PK-05 | P/Q/S = 21/19/8; bảo toàn PK-04, PK-05 và mọi vòng đếm |
   | BT4-05 | Mất phản hồi D-04, tra thấy quyết định đã ghi | Cập nhật kết quả của D-04; không tạo mã mới giảm thêm 2 |
   | BT4-06 | Điều phối xét yêu cầu 22 quyển chỉ từ P | Chỉ xác nhận được 21; thiếu nguồn 1, giữ phần chờ xử lý; không tự đổi sang Q hoặc ghi cả 22 đã lấy |

   Có thể đóng việc đối chiếu MV-04 và thực hiện điều chỉnh sau khi đọc lại kết quả đúng; nguyên nhân thiếu hai quyển còn mở vì chưa có bằng chứng giải thích. Yêu cầu thiếu nguồn một quyển cần người điều phối xử lý hoặc xin đổi nguồn, không tự biến thành tồn đã mất thêm một quyển. Không có chứng cứ bàn giao cho khách hoặc thu tiền nên chưa có căn cứ kết luận giao thành công, thất bại hay phát sinh thiếu COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phiếu kiểm đã đếm xong vẫn có thể chưa được phép ghi điều chỉnh?
2. Trong đếm mù, thông tin nào cần ẩn và thông tin nào vẫn phải cho người đếm biết?
3. Hai vòng cho cùng số lượng có đủ để bỏ kiểm tra đơn vị và lô không? Vì sao?
4. Một ô bị chắn chưa tiếp cận được và một ô đã kiểm đủ nhưng không có hàng khác nhau ở đâu khi lập kết quả?
5. Tại sao tổng tồn toàn kho không đổi chưa chứng minh một chênh thiếu/thừa giữa hai ô đã được giải thích?
6. Sau khi đã ghi điều chỉnh lượng, những loại công việc nào có thể vẫn còn mở và vì sao không gộp chúng vào một trạng thái hoàn tất?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Đếm xong chưa đủ căn cứ ghi sổ:** còn phải khớp phạm vi, chuẩn hóa đơn vị và thời gian, kiểm biến động, hoàn thành kiểm lại cần thiết, được đúng cấp duyệt và xác nhận chưa xử lý trùng. Nếu thiếu một cổng, lượng quan sát chưa phải lượng điều chỉnh được phép áp.
2. **Ẩn lượng kỳ vọng, không ẩn danh tính cần kiểm:** người đếm vẫn cần vị trí, chủ hàng, mã/lô, đơn vị, giới hạn phạm vi và chỉ dẫn tiếp cận an toàn. Giấu các thông tin này có thể khiến họ đếm đúng tổng vật thể nhưng sai đối tượng.
3. **Không:** hai người có thể cùng dùng nhầm quy đổi hộp/chiếc hoặc cùng bỏ qua một lô ở phía sau. Sự đồng ý chỉ là một dấu hiệu; phương pháp, phạm vi và bằng chứng mới xác định kết quả có được chấp nhận hay không.
4. **Chưa tiếp cận là chưa có kết luận; số 0 là một kết luận quan sát có phạm vi:** ô bị chắn phải ghi giới hạn, người xử lý và việc kiểm còn mở. Gán 0 cho ô chưa kiểm sẽ tạo một căn cứ giảm tồn không có thật.
5. **Tổng bảo toàn có thể che sai chủ, sai lô hoặc sai vị trí:** chỉ ghép thiếu/thừa khi có chứng cứ nguồn–đích, danh tính, lượng, thời gian và xác nhận nhận tương ứng. Không có chuỗi đó, hai sai lệch có thể độc lập dù trị tuyệt đối bằng nhau.
6. **Điều tra nguyên nhân, trách nhiệm giữ hàng, phân bổ nguồn cho lệnh còn thiếu, giao kiện và đối soát tiền:** mỗi việc cần bằng chứng và người xử lý riêng. Chốt lượng chỉ xác nhận tác động tồn được duyệt, không tự xác nhận khách đã nhận hoặc tiền đã nộp đủ.

</details>

## Checklist nghiệm thu / rà soát

- [ ] Mỗi dòng kiểm chỉ rõ kho, vị trí, chủ hàng, mã/lô hoặc sê ri cần theo dõi và đơn vị cơ sở; hàng ngoài phạm vi không được gộp vào.
- [ ] Kết quả phân biệt đã kiểm bằng 0, chưa tiếp cận và kiểm một phần; các phạm vi chưa kiểm còn người phụ trách xử lý.
- [ ] Căn cứ sổ gốc, khoảng đếm thực tế và mốc dữ liệu được biết đều đọc lại được; yêu cầu dừng thao tác đã được xác nhận ở hiện trường.
- [ ] Bảng quy đổi tách hàng nguyên chứa và hàng lẻ, không đếm cùng món vừa trong thùng vừa ở số lẻ.
- [ ] Mỗi vòng giữ nguyên quan sát, người đếm, thời gian và giới hạn; vòng kiểm lại trả lời nghi vấn cụ thể mà không ghi đè vòng trước.
- [ ] Chuyển động đến muộn được xét đúng phạm vi và mốc hiệu lực sau khi xác minh bằng chứng; bản gửi lại không tạo thêm một lần chuyển hàng.
- [ ] Chênh còn lại được tính sau chuẩn hóa; người duyệt có quyền phù hợp và không lấy số khớp sổ hoặc trung bình các vòng làm căn cứ duy nhất.
- [ ] Khi mất phản hồi, có thể tra cùng định danh quyết định và chứng minh chỉ một lần ảnh hưởng tồn; không tạo điều chỉnh mới để thử lại.
- [ ] Số sau điều chỉnh giữ mọi lần nhận, lấy và chuyển hợp lệ sau đếm; đối chiếu cả nguồn, đích và khu đang chờ để tránh phục hồi hàng đã lấy.
- [ ] Lệnh giữ hoặc lấy bị thiếu nguồn được rà soát theo lượng có thể cấp thực tế; mở lại vị trí không tự giải phóng mọi cam kết.
- [ ] Điều chỉnh tồn, điều tra nguyên nhân, trạng thái từng kiện/lần giao và đối soát COD được chốt riêng; mỗi việc còn mở có bên chịu trách nhiệm.

## 8. Ghi nhớ khi chốt một lượt kiểm

Kiểm kê luân phiên có giá trị khi thu hẹp được một câu hỏi về tồn: đang xét phần hàng nào, quan sát lúc nào, sổ và biến động nào là căn cứ, vì sao cần kiểm lại và ai được phép kết luận. Chênh lệch không tự mang tên nguyên nhân; số sổ được sửa không tự chứng minh mọi nghĩa vụ giao nhận và tiền đã hoàn tất.

Trước khi đóng một hồ sơ, người phân tích phải lần ngược được từ số sau ghi về quyết định, từ quyết định về các vòng đếm, và từ mỗi vòng về đúng phạm vi vật lý cùng các sự việc liên quan. Nếu một bản tin muộn hoặc một lần lấy hàng sau đếm làm đứt chuỗi đó, hồ sơ chưa đủ để nghiệm thu dù tổng trên màn hình đã bằng số mong muốn.

## Tài liệu tham khảo

- [Microsoft Learn — Cycle counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/cycle-counting): tra cứu khái niệm công việc kiểm kê, xử lý kết quả chênh và hành vi cụ thể của giải pháp Warehouse management; không suy mọi kho tự chặn tồn khi mở phiếu kiểm.
- [Microsoft Learn — Reason codes for inventory counting](https://learn.microsoft.com/en-us/dynamics365/supply-chain/warehousing/reason-codes-for-counting-journals): tham khảo việc ghi mã lý do, phê duyệt và đọc lại lịch sử kiểm; danh mục và quyền trong bài là mô hình học tập riêng.
- [GS1 — EPCIS Standard, Release 2.0](https://ref.gs1.org/standards/epcis/2.0.0/): tra mục 7.4.1 về thời điểm sự việc, thời điểm ghi nhận và khai báo sửa sai, cùng mục 7.4.2 về ObjectEvent khi diễn đạt dấu vết hàng; không thay cho chính sách điều chỉnh tồn hoặc COD.
