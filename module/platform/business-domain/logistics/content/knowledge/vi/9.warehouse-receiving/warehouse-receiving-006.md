# Kiểm tra chất lượng và cách ly hàng chưa được chấp nhận

> Hàng đã được kho nhận giữ vẫn có thể chưa đủ điều kiện cấp cho đơn xuất hoặc chuyển sang chặng tiếp theo. Kết quả kiểm phải chỉ rõ phần hàng nào đạt, phần nào đang bị giữ lại, ai có quyền quyết định và bằng chứng nào cho phép giải phóng; một vị trí mang tên “cách ly” không tự tạo ra các kiểm soát đó.

## Mục tiêu học tập

- Phân biệt nhận giữ vật lý, quan sát kiểm, quyết định chất lượng và quyền cấp dùng của cùng một phần hàng.
- Xác định phạm vi kiểm, phạm vi chặn và quan hệ nguồn của phần hàng được tách để không đếm trùng lượng.
- Thiết kế hồ sơ cách ly nối được lý do còn hiệu lực, vị trí được xác nhận, người xử lý và điều kiện giải phóng.
- Lập bảng đối chiếu lượng đã nhận, kết quả chất lượng, lượng còn giữ và lượng đã xuất tại một mốc chốt.
- Viết tiêu chí nghiệm thu cho giải phóng một phần, dữ liệu trùng hoặc đến muộn, sửa quyết định và nghĩa vụ giao nhận/COD còn mở.

Bài học xem xét kiểm tra chất lượng tại khâu nhập kho từ góc độ phân tích nghiệp vụ logistics. Các loại hàng trong ví dụ là vở giấy và hộp đựng bằng nhựa thông thường, không phải thực phẩm, thuốc hay hàng nguy hiểm. Mã, số lượng, thời điểm, yêu cầu kiểm và thời hạn xử lý là dữ liệu giả định của một dịch vụ học tập, không phải tiêu chuẩn pháp lý hoặc quy trình bắt buộc của mọi doanh nghiệp.

## 1. Tách nhận giữ, kiểm chất lượng và quyền sử dụng hàng

Tại cửa nhận, nhân viên có thể xác nhận đủ năm kiện đang hiện diện và nhận trách nhiệm giữ chúng. Bộ phận chất lượng sau đó mới xác định hai sản phẩm bị ố bìa hoặc một nhóm hàng thiếu căn cứ nhận diện lô. Nếu dùng một trường “nhập kho thành công” cho cả hai quyết định, bộ phận xuất có thể lấy nhầm phần chưa được chấp nhận, còn bộ phận chăm sóc khách lại tưởng kho chưa nhận hàng.

Cần đặt ít nhất bốn câu hỏi độc lập:

| Chiều nghiệp vụ | Câu hỏi | Bằng chứng hoặc quyết định cần có | Điều chưa được phép suy ra |
| --- | --- | --- | --- |
| Nhận giữ vật lý | Kho đã nhận phần hàng nào, từ ai, tại đâu? | Kết quả kiểm đếm và xác nhận bàn giao đúng phạm vi | Hàng đã đạt chất lượng hoặc được bán/cấp dùng |
| Kết quả kiểm | Đã kiểm gì, theo yêu cầu nào, kết quả ra sao? | Phiếu kiểm, phạm vi, người kiểm và dữ liệu quan sát | Một kết quả đạt đã được người có quyền chấp thuận |
| Quyết định chất lượng | Phần nào được chấp nhận, giữ lại hoặc không chấp nhận? | Quyết định đúng thẩm quyền, phiên bản và phần hàng | Hàng đã được di chuyển đến đúng vị trí hoặc giao ra ngoài |
| Quyền sử dụng/đi tiếp | Có được phân bổ, lấy, đóng gói hoặc xuất phần hàng này không? | Mọi điều kiện đang hiệu lực đã được đáp ứng và căn cứ giải phóng hợp lệ | Tiền đã thu hoặc mọi nghĩa vụ dịch vụ đã kết thúc |

Một phần hàng có thể đồng thời có kết luận: **đã nhận giữ, đang kiểm, không được cấp cho đơn xuất, đang nằm tại ô Q-02**. Đây không phải bốn trạng thái mâu thuẫn; chúng mô tả bốn mặt của cùng một thực tế.

Tài liệu Microsoft minh họa việc lưu yêu cầu, phạm vi và kết quả kiểm trong quality order, đồng thời mô tả cơ chế chặn hàng trong quá trình kiểm. Đó là ví dụ triển khai sản phẩm, không phải yêu cầu mọi kho phải dùng cùng tên trạng thái hoặc màn hình. Từ góc độ yêu cầu nghiệp vụ, điều cần giữ là khả năng truy được phạm vi kiểm và ngăn phần chưa được duyệt bị sử dụng. [Microsoft Learn: Quality orders](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/quality-orders).

### Nhập hàng lưu kho và nhận kiện chuyển tiếp khác nhau

- Với hàng lưu kho để hoàn tất đơn, kết quả có thể được quản lý đến dòng mã hàng, lô, số lượng hoặc cá thể. Quyền cấp hàng cho đơn xuất phải theo đúng phạm vi đã chấp nhận.
- Với kiện chuyển tiếp còn niêm phong, kho có thể chỉ được kiểm ngoại quan, nhãn, số kiện và hồ sơ. Không được ghi “toàn bộ sản phẩm bên trong đạt” nếu không có công đoạn và thẩm quyền tương ứng.
- Một cơ sở có thể làm cả hai loại. Mỗi lần nhận phải nêu mục đích xử lý, không lấy tên “kho” để quyết định mức kiểm.

## 2. Chọn đúng đối tượng và phạm vi của phiếu kiểm

Một đơn hàng có thể được đóng thành nhiều kiện, dùng nhiều vận đơn và tạo nhiều lần giao. Chất lượng phải bám vào phần hàng được kiểm, không bám duy nhất vào trạng thái tổng của đơn.

| Đối tượng | Có thể ghi nhận ở cấp này | Ví dụ sai phạm vi |
| --- | --- | --- |
| Đơn hàng | Tổng phần nhu cầu được thực hiện, phần còn thiếu hoặc chờ xử lý | Hai món đạt làm toàn bộ đơn được coi là đạt |
| Vận đơn | Phạm vi dịch vụ và tập kiện được nhận/chuyển | Một kiện bị giữ làm mọi kiện thuộc vận đơn bị kết luận hỏng |
| Kiện hoặc đơn vị chứa | Danh tính, niêm phong, vị trí, tình trạng vỏ và quan hệ chứa | Dấu móp thùng được ghi thành hỏng toàn bộ hàng bên trong |
| Dòng nội dung | Mã hàng, lô, lượng, đơn vị tính và kết quả kiểm thích hợp | Gộp hai lô cùng mã hàng vào một kết quả không truy ngược được |
| Cá thể hoặc phần đã tách | Kết quả cụ thể, lý do và quyết định áp dụng | Cùng một món xuất hiện trong cả lượng đạt và lượng cách ly |
| Lần giao | Phần việc giao thực tế và kết quả theo từng kiện/phần hàng | Một lần giao chưa hoàn tất bị gọi là một lô hàng không đạt |

Một phiếu kiểm phải có **tập đích đủ rõ**. “Kiểm VD-N86” chỉ là tham chiếu đầu mối; người đọc còn cần biết đang xét K2, dòng VỞ-A, lô VO-08, số lượng 20 quyển hay chỉ hai quyển được đánh dấu riêng.

Nếu đơn vị nhỏ không có số sê ri, doanh nghiệp vẫn phải có cách nhận diện phần đã tách: mã khay nội bộ, dòng chi tiết, lượng, đơn vị tính, vị trí và nguồn kiện. Không cần gán số sê ri giả cho từng cuốn vở, nhưng phải ngăn hai quyển đang chờ quyết định bị trộn lại vào khay 18 quyển đã chấp nhận.

### Phạm vi kiểm và phạm vi chặn có thể khác nhau

Một nhóm hàng 100 chiếc có thể được lấy một số chiếc để kiểm theo phương án đã phê duyệt, trong khi toàn bộ 100 chiếc bị chặn cấp dùng cho đến khi có quyết định. Ngược lại, một bất thường được xác định rõ ở hai cá thể có thể chỉ chặn hai cá thể, nếu chính sách cho phép nhận tách và bằng chứng đủ để tách biệt. Không lấy số món đã kiểm làm mặc định cho số món bị chặn hoặc được giải phóng.

Microsoft nêu rõ sự khác nhau giữa lượng phải kiểm và lượng bị chặn trong một số cấu hình quality order. Khi đặc tả, cần hỏi và ghi riêng hai phạm vi này, thay vì sao chép cấu hình mặc định của phần mềm thành quy tắc kinh doanh. [Microsoft Learn: Inventory blocking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-blocking).

Trong bài này, tình huống chính **kiểm toàn bộ 80 sản phẩm, không làm mất hoặc tiêu hao sản phẩm để thử**. Vì vậy không có phép suy kết quả từ mẫu và không có hao hụt kiểm nghiệm. Nếu công đoạn thực tế có lấy mẫu, tiêu hao hay trả mẫu, phải có phương án được phê duyệt và sổ lượng tương ứng; không dùng công thức của ví dụ để bỏ qua chúng.

## 3. Mô tả tiêu chí kiểm thành điều quan sát được

“Tình trạng tốt” là kết luận quá rộng để hai ca làm việc chấm như nhau. Một yêu cầu kiểm nên chỉ ra: đặc tính gì, kiểm bằng cách nào trong thẩm quyền, ở cấp nào, chuẩn đối chiếu nào và điều kiện ra quyết định nào.

Với hàng thông thường trong bài, các yêu cầu minh họa gồm:

| Nội dung kiểm | Dữ liệu cần ghi | Kết quả quan sát có thể dùng | Không được thay thế bằng |
| --- | --- | --- | --- |
| Nhận diện | Mã hàng/lô đã khai và đã quan sát, nguồn đối chiếu | Nhãn ghi PL-09, hồ sơ đang ghi PL-08 | Tự sửa PL-09 thành PL-08 vì “chắc khách ghi nhầm” |
| Số lượng | Lượng, đơn vị, phạm vi mở kiểm và người kiểm | Đếm đủ 20 quyển sau mở kiện có quyền | Số lượng trên bảng kê hoặc số lượt quét |
| Ngoại quan sản phẩm | Dấu hiệu, số món, vị trí quan sát, ảnh liên kết | Hai quyển có vết ố trên bìa trước | Kết luận nguyên nhân phát sinh hoặc mức bồi thường |
| Đặc tính thông thường theo yêu cầu | Tiêu chí được chủ hàng chấp thuận và kết quả từng tiêu chí | Hộp nhựa có đúng mẫu và nắp ghép theo yêu cầu kiểm của ví dụ | Nhãn “đã kiểm” không có chi tiết |
| Hồ sơ phục vụ quyết định | Mã hồ sơ, phiên bản, phạm vi và tính nhất quán | Thiếu xác nhận mã lô của đúng nhóm đang nhận | Đánh dấu “không đạt vật lý” chỉ vì thiếu tệp |
| Điều kiện đóng lại sau kiểm | Kết quả đóng, định danh vật chứa mới và liên kết nguồn | Hai khay tách riêng có mã, lượng và vị trí đúng | Giữ kết quả đạt khi hàng đã bị trộn lẫn không nhận diện được |

Cần tách **quan sát**, **đánh giá** và **phê duyệt**. Nhân viên ghi hai bìa có vết ố; người có quyền đánh giá theo tiêu chí của dịch vụ; quyết định cuối xác định hai quyển không được cấp cho đơn xuất. Người kiểm không tự sửa hợp đồng, bỏ qua yêu cầu của chủ hàng hoặc kết luận bên vận chuyển gây ra vết ố.

Khi chưa đủ căn cứ, kết quả đúng có thể là **chưa thể kết luận**. Trạng thái này phải tạo công việc có người xử lý và điều kiện hoàn tất. Nó không phải lối thoát để mọi hồ sơ nằm mãi trong hàng chờ.

Các dấu hiệu chưa rõ hoặc có thể không an toàn không được tự mở, thử hoặc tiếp tục luồng thông thường. Cần chuyển người chuyên trách theo quy trình đã được duyệt. Bài này chỉ mô tả thông tin, quyền quyết định và kiểm soát tiến trình, không hướng dẫn xử lý vật liệu nguy hiểm.

## 4. Cách ly phải có cả vị trí, hạn chế và người chịu trách nhiệm

Trong phạm vi bài học, “cách ly chất lượng” là tách và kiểm soát phần hàng chưa được chấp nhận. Nó có thể là khu/ô riêng hoặc cơ chế nhận diện vật lý phù hợp, đi cùng hạn chế nghiệp vụ. Không dùng thuật ngữ này để suy ra quy trình cách ly y tế hoặc yêu cầu pháp lý chuyên ngành.

Một hồ sơ giữ hàng cần trả lời đủ:

1. **Giữ phần nào?** Mã hàng, lô/cá thể nếu có, lượng, đơn vị và nguồn kiện.
2. **Giữ ở đâu và ai giữ?** Vị trí thực tế được xác nhận, bộ phận chịu nhận giữ, công việc di chuyển đang mở nếu chưa xong.
3. **Vì sao giữ?** Lý do, tiêu chí chưa đáp ứng hoặc chứng cứ mâu thuẫn, không chỉ “lỗi QC”.
4. **Đang chặn việc gì?** Phân bổ, lấy, đóng gói, xuất, chuyển tiếp hoặc một tập hành động được nêu rõ.
5. **Ai giải quyết?** Người/bộ phận xử lý, người được phê duyệt và mốc phải rà lại.
6. **Cần gì để giải phóng?** Chứng cứ bổ sung, kiểm lại, quyết định và xác nhận áp dụng cho đúng phần hàng.

### Không đánh đồng yêu cầu di chuyển với đã ở khu cách ly

Một lệnh đưa K3 sang Q-02 được tạo lúc 09:05 không chứng minh K3 đã nằm ở Q-02. Trong khi chờ di chuyển, hệ thống vẫn phải chặn phần hàng đúng phạm vi và chỉ rõ vị trí/bên giữ được xác nhận gần nhất. Khi nhân viên xác nhận đặt vào Q-02, phải lưu sự kiện đó riêng.

Chiều ngược lại cũng quan trọng: đặt một thùng tại Q-02 nhưng không gắn đúng mã và lượng có thể khiến lệnh xuất vẫn lấy được hàng. Người phân tích cần nghiệm thu cả hai: kho tìm được vật thể và mọi công đoạn bị cấm đều bị kiểm soát đúng phạm vi. Không bắt người dùng ghi hai lần cùng một dữ kiện chỉ để có hai màn hình giống nhau; cần các bằng chứng thực sự khác nhau.

### Một phần hàng có nhiều lý do chặn

K3 có thể vừa chờ xác nhận lô, vừa chờ kết quả kiểm ngoại quan. Khi xác nhận lô xong, không được giải phóng phần kiểm ngoại quan còn mở. Mỗi lý do có nguồn, hiệu lực và kết quả xử lý riêng; trạng thái tổng chỉ được cho phép đi tiếp khi mọi điều kiện bắt buộc đã đạt.

Nếu hai hồ sơ cùng chặn đúng 10 hộp, lượng bị giữ là **10 hộp có hai lý do**, không phải 20 hộp. Ngược lại, hồ sơ thứ hai nhắm vào 5 hộp khác thì phải thể hiện đúng tập hoặc phần lượng bổ sung. Với hàng không có số cá thể, việc giữ phần lượng phải đi cùng phân tách và định danh phần đủ rõ để không giải phóng nhầm.

## 5. Luồng kiểm, quyết định và giải phóng có điều kiện

Sơ đồ sau là luồng nghiệp vụ giả định. Quyền xuất chỉ được xác nhận sau các kiểm tra phù hợp; chuyển khu và ra quyết định không được gom thành một nút “xong”.

```mermaid
flowchart TD
    A["Nhận giữ đúng phần hàng"] --> B["Xác định yêu cầu và phạm vi kiểm"]
    B --> C["Chặn công đoạn chưa được phép"]
    C --> D["Thực hiện kiểm trong thẩm quyền"]
    D --> E["Lưu quan sát và bằng chứng"]
    E --> F{"Đủ căn cứ kết luận?"}
    F -->|Chưa| G["Giữ phần hàng và giao người bổ sung"]
    G --> D
    F -->|Đủ| H["Phê duyệt kết quả theo phạm vi"]
    H --> I{"Được chấp nhận?"}
    I -->|Không| J["Chọn xử lý tiếp và giữ trách nhiệm"]
    I -->|Có| K["Kiểm mọi điều kiện chặn còn hiệu lực"]
    K --> L["Giải phóng đúng phần đã được duyệt"]
    J --> M["Theo dõi bàn giao trả hoặc quyết định mới"]
    L --> N["Cấp dùng hoặc chuyển tiếp có bằng chứng"]
```

GS1 phân biệt bước kiểm đối tượng và bước giữ tách để xem xét thêm trong từ vựng CBV. Đây là điểm tham khảo để không đặt tên một lần quét sao cho nó đồng thời khẳng định mọi kết quả. Những cổng duyệt và quyền giải phóng ở trên là thiết kế của ví dụ, không được coi là quy tắc do GS1 ban hành. [GS1 CBV: inspecting và holding](https://ref.gs1.org/cbv/BizStep-inspecting).

### Những kết quả sau kiểm cần có nhánh riêng

- **Đạt và đủ căn cứ:** người có quyền chấp thuận, kiểm mọi hạn chế khác rồi cho phép đúng phần hàng đi tiếp.
- **Thiếu chứng cứ:** giữ quyền sử dụng bị chặn; giao người bổ sung đúng hồ sơ, không kết luận hàng đã hỏng.
- **Không phù hợp đã xác nhận:** giữ lịch sử quan sát và quyết định; chọn trả lại, kiểm lại hoặc xử lý khác theo phạm vi được duyệt. “Không chấp nhận” chưa phải “đã trả”.
- **Chấp nhận một phần:** phải có cách tách hàng/định danh và bảo toàn lượng; nếu không tách đáng tin cậy được, giữ phạm vi rộng hơn theo quyết định có căn cứ.
- **Sửa kết quả sai:** liên kết bản sửa với kết quả cũ, xác định phần đã được dùng hoặc chuyển đi; không xóa bản ghi và làm như công đoạn trước chưa từng xảy ra.

Mốc xử lý quá hạn là mốc chuyển cấp hoặc rà lại, không phải thời điểm tự động cho hàng đạt. Một yêu cầu kinh doanh “chờ quá hai giờ thì cho xuất” cần được xem như một chính sách rủi ro cụ thể do đúng người phê duyệt, không được tự suy từ trường thời hạn trên phiếu kiểm.

## 6. Bộ hồ sơ giúp ca sau tiếp tục mà không hỏi lại từ đầu

Không cần sao chép toàn bộ đơn vào mỗi phiếu. Cần liên kết được nguồn, kết quả và phần hàng hiện có. Một bộ hồ sơ tối thiểu có thể gồm:

| Nhóm dữ liệu | Nội dung cần thiết | Giá trị đối với vận hành |
| --- | --- | --- |
| Tham chiếu nguồn | Lần nhập, đơn nguồn, vận đơn, kiện, dòng hàng/lô | Tìm đúng hàng và không nhầm giữa các lần nhận |
| Quyền và phạm vi kiểm | Yêu cầu kiểm, phiên bản, số lượng phải kiểm, mức mở kiểm | Biết kết quả xác nhận được điều gì |
| Quan sát | Người kiểm, thời điểm, lượng đã kiểm, từng tiêu chí và chứng cứ | Đủ căn cứ đánh giá, không chỉ một dấu đạt |
| Quyết định | Người duyệt, thời điểm, phần được chấp nhận/không chấp nhận/chờ | Xác định hiệu lực cho đúng tập hàng |
| Cách ly | Mã hồ sơ, lý do còn mở, phần lượng, vị trí thực nhận, người giữ | Ngăn hàng lẫn vào luồng cấp dùng |
| Công việc tiếp theo | Bổ sung, kiểm lại, di chuyển, xin chỉ dẫn hoặc trả hàng | Hồ sơ không bị mất chủ khi chuyển ca |
| Giải phóng | Điều kiện đã đóng, phần được giải phóng, ai thực hiện, mốc hiệu lực | Không mở chặn chỉ vì có một tệp mới |
| Lịch sử và ảnh hưởng | Bản sửa, hồ sơ liên quan, lệnh xuất/phân bổ bị tác động | Xử lý sai sót mà vẫn truy được hậu quả |

Đặc biệt, **số lượng đã nhận** và **số lượng được chấp nhận** phải có nhãn khác nhau trên báo cáo. Nếu mẫu chỉ có một ô “số lượng nhập” thì cần định nghĩa rõ ô đó đang đo gì, nguồn nào tạo ra và bộ phận nào được sửa.

### Công thức đối chiếu cần ghi rõ phạm vi

Ở một mốc chốt, khi chưa có xuất/hoàn/tiêu hao và các nhóm kết quả loại trừ nhau:

```text
Lượng thực nhận = lượng đã chấp nhận + lượng chờ quyết định + lượng không chấp nhận.
```

Đây là phân bố **kết quả kiểm** cho phần hàng thực nhận, không phải công thức lượng đang nằm trong kho ở mọi thời điểm. Khi có xuất hoặc trả, phải thêm chiều luân chuyển:

```text
Lượng nhận lũy kế = lượng còn giữ + lượng đã bàn giao ra ngoài.
```

Trong ví dụ không có hao hụt hay tiêu hao. Nếu thực tế có, cần dòng chênh lệch được xác minh và xử lý riêng; không sửa số lượng nguồn cho công thức tự cân. Cùng một món không được cộng vào hai nhóm loại trừ nhau, dù nó xuất hiện trong nhiều hồ sơ kiểm hoặc nhiều lượt gửi dữ liệu.

## 7. Ví dụ hoàn chỉnh: nhận đủ hàng nhưng chỉ giải phóng phần có căn cứ

### 7.1. Dữ kiện và quy tắc đã chốt

Chủ hàng CH-86 thuê kho W-86 nhận hàng để lưu và hoàn tất đơn sau đó. Lần nhập NK-86 liên kết yêu cầu DH-N86, vận đơn vào VD-N86 và bảng kê BK-N86. Cả năm kiện được nhân viên kho và người giao xác nhận nhận giữ lúc 09:00 ngày D. Trong tình huống này, kho được phép mở kiểm toàn bộ sản phẩm, tách phần đạt và chưa đạt bằng đơn vị chứa nội bộ có định danh; không có sản phẩm bị tiêu hao.

| Kiện gốc | Mã hàng và nội dung đã khai | Lô đã khai | Lượng thực nhận lúc 09:00 |
| --- | --- | --- | ---: |
| K1 | VỞ-A, vở giấy | VO-08 | 20 quyển |
| K2 | VỞ-A, vở giấy | VO-08 | 20 quyển |
| K3 | HỘP-B, hộp nhựa thông thường | PL-08 | 10 chiếc |
| K4 | HỘP-B, hộp nhựa thông thường | PL-08 | 10 chiếc |
| K5 | VỞ-A, vở giấy | VO-08 | 20 quyển |

Tổng nhận là **60 quyển VỞ-A và 20 chiếc HỘP-B**. Chỉ trong bảng tổng hợp số món của bài, mỗi quyển/chiếc được tính là một sản phẩm để kiểm đối chiếu tổng 80. Không dùng tổng 80 để thay thế báo cáo theo mã hàng và đơn vị.

Quy tắc dịch vụ giả định Q-86-v1:

- Hàng phải qua kiểm đúng mã/lô, đếm đủ, quan sát ngoại quan và hồ sơ cần cho quyết định. Nhận giữ 09:00 chưa cho phép cấp đơn xuất.
- Hàng chờ/không được chấp nhận bị chặn phân bổ và lấy xuất. Nhân viên kiểm được ghi quan sát; người duyệt chất lượng QL-86 mới được chấp thuận kết quả.
- Kết quả hai quyển riêng được phép tách nếu giữ được nguồn K2, lượng và vị trí. Khay nội bộ không phải hai kiện được người gửi gửi thêm.
- Xác nhận thiếu/mâu thuẫn hồ sơ phải đến từ người được CH-86 chỉ định; tệp có mặt chưa tự đóng hồ sơ giữ.
- Một lý do được giải quyết không hủy các lý do khác. Người duyệt xác nhận điều kiện, nhân viên kho xác nhận chuyển vị trí; hai mốc được lưu riêng.
- Vết ố bìa được ghi theo tiêu chí đã chốt, không kết luận nguyên nhân hoặc bồi thường. Mọi khoản tiền thu từ người nhận ở đơn xuất sau này được theo dõi độc lập.

### 7.2. Nhật ký và kết quả ban đầu

| Mốc | Diễn biến có căn cứ | Kết quả được ghi | Kết luận chưa được phép |
| --- | --- | --- | --- |
| 09:00 | Nhận đủ K1–K5 theo BK-N86, hai bên xác nhận | W-86 đang nhận giữ đủ năm kiện | 80 sản phẩm đã đạt hoặc sẵn sàng lấy xuất |
| 09:20 | K1 kiểm đủ 20 quyển, đạt các tiêu chí | Có kết quả kiểm cho đúng 20 quyển | Tự giải phóng các kiện cùng mã hàng chưa kiểm |
| 09:35 | K2 đủ 20 quyển; 18 quyển đạt ngoại quan, hai quyển ố bìa, có ảnh và biên bản | Tách quan sát 18/2; mở QC-02 cho hai quyển | Cả 20 đạt hoặc cả lô VO-08 hỏng |
| 09:40 | K3 đủ 10 chiếc, ngoại quan đạt, nhãn thực tế PL-09 khác PL-08 trên BK-N86 | Chờ xác minh lô, mở QC-03 cho 10 chiếc | Sửa nhãn vật lý thành PL-08 hoặc kết luận hàng giả |
| 09:50 | K4 đủ 10 chiếc, kiểm đạt, nhận diện khớp | Có kết quả đạt cho K4 | K3 cũng đạt chỉ vì cùng mã HỘP-B |
| 10:00 | K5 đủ 20 quyển và ngoại quan đạt; chưa có hồ sơ đối chiếu mà Q-86-v1 yêu cầu | Mở QC-05 cho 20 quyển, chờ căn cứ | Ghi đã hỏng hoặc tự cho cấp dùng vì vỏ đẹp |
| 10:10 | QL-86 chấp thuận K1, 18 quyển riêng của K2 và K4 | Chấp nhận 48 sản phẩm theo đúng dòng | Giải phóng toàn vận đơn VD-N86 |
| 10:20 | Kho xác nhận khay K2-A:18 tại A-02; khay K2-H:2 tại Q-01; K3 ở Q-02; K5 ở Q-03 | Vị trí và phần bị giữ được đối chiếu | Khay phát sinh làm tổng nhập tăng thêm 20 quyển |

K2 được mở kiểm và chia thành hai phần quản lý nội bộ. Lịch sử ghi K2-A và K2-H cùng bắt nguồn từ K2, tổng 18+2=20. Không đồng thời báo một thùng K2 còn nguyên 20 quyển ở khu thường rồi lại cộng thêm hai khay. Nếu nhãn vật chứa cũ còn được dùng để tra cứu, nó dẫn đến lịch sử cấu trúc, không tạo một lượng đang giữ riêng biệt.

Tại mốc 10:20:

| Mã hàng | Đã nhận | Đã chấp nhận | Chờ quyết định | Không chấp nhận đã chốt |
| --- | ---: | ---: | ---: | ---: |
| VỞ-A, đơn vị quyển | 60 | 38 | 22 | 0 |
| HỘP-B, đơn vị chiếc | 20 | 10 | 10 | 0 |
| Tổng số sản phẩm quy ước | 80 | 48 | 32 | 0 |

Hai quyển ố vẫn ở nhóm chờ quyết định vì mới có quan sát và yêu cầu xử lý; QL-86 chưa chốt phương án. “Chưa đạt kiểm ban đầu” không được tự biến thành “đã loại bỏ khỏi kho”.

### 7.3. Bổ sung căn cứ, kiểm duyệt và giải phóng

Lúc 11:00, CH-86 gửi hồ sơ đúng thẩm quyền xác nhận K3 thực thuộc PL-09 và được chấp nhận theo phạm vi dịch vụ này. Người duyệt đối chiếu đúng 10 chiếc, ghi thay đổi căn cứ và giữ bản khai PL-08 ban đầu trong lịch sử. Không sửa ảnh nhãn, không đổi mọi kiện cùng mã hàng sang PL-09.

Lúc 11:15, hồ sơ cần cho K5 được tiếp nhận; người kiểm xác nhận nó bao phủ đúng 20 quyển và QL-86 phê duyệt. Lúc 11:30, QL-86 kết luận hai quyển trong QC-02 không được cấp cho đơn xuất và chờ chỉ dẫn trả. Kho vẫn chịu nhận giữ hai quyển tại Q-01. Không có bằng chứng chủ hàng đã nhận trả ở mốc này.

Sau xác nhận di chuyển/giải phóng lúc 11:40, bảng kết quả là:

| Phần hàng | Kết luận chất lượng | Quyền và vị trí áp dụng | Hồ sơ còn mở |
| --- | --- | --- | --- |
| K1, 20 quyển | Chấp nhận | Cấp dùng theo điều kiện kho tại A-01 | Không có chặn chất lượng trong tình huống |
| K2-A, 18 quyển | Chấp nhận | Cấp dùng tại A-02 | Giữ liên kết nguồn K2 |
| K2-H, hai quyển | Không chấp nhận cho cấp xuất | Q-01; vẫn giữ chặn lấy và phân bổ | Công việc xin chỉ dẫn/trả, có người phụ trách |
| K3, 10 chiếc PL-09 | Chấp nhận sau xác minh | A-03, không còn lý do chặn của QC-03 | Lịch sử PL-08/PL-09 vẫn truy được |
| K4, 10 chiếc PL-08 | Chấp nhận | A-04 | Không bị thay lô theo K3 |
| K5, 20 quyển | Chấp nhận sau bổ sung hồ sơ | A-05 | Hồ sơ chất lượng đã có căn cứ đóng |

Tổng kết quả: **78 sản phẩm được chấp nhận, hai không được chấp nhận, không còn phần chờ quyết định chất lượng**. Tổng nhận giữ chưa giảm: vẫn 80 sản phẩm. Hồ sơ kiểm của hai quyển có thể đã ra kết luận nhưng công việc trả còn mở; đó là hai loại hoàn tất khác nhau.

Nếu tại 11:10 có lệnh lấy K3, người vận hành chưa được dựa riêng vào tệp CH-86 vừa gửi để bỏ chặn. Phải đợi căn cứ đã được đối chiếu, phê duyệt đúng phạm vi và các điều kiện giải phóng được xác nhận theo Q-86-v1. Trường hợp có lý do chặn khác còn hiệu lực, việc QC-03 đạt cũng chưa đủ.

### 7.4. Ngoại tuyến, bản tin trùng và thứ tự đến khác thứ tự xảy ra

Thiết bị của người kiểm đã lưu kết quả ngoại quan K3 lúc 09:40 nhưng chỉ tải lên 12:00. Bản ghi này phản ánh việc kiểm lúc 09:40, không phải một quyết định mới rằng K3 phải quay về Q-02. Hệ thống lưu cả thời điểm sự việc và thời điểm nhận dữ liệu; đối chiếu quan hệ hồ sơ trước khi áp dụng hiệu lực.

Bản xác nhận giải phóng K3 được gửi lại với cùng định danh GIAI-PHONG-03. Kết quả mong muốn vẫn là 10 chiếc được giải phóng một lần, không phải 20. Nếu cùng mã bản tin mà nội dung lượng thành 12, đó là xung đột phải xác minh, không được chọn bản đến sau để tăng hàng.

Một yêu cầu tạo lúc 10:05 có câu “giữ cả VD-N86” đến muộn sau 11:40 cần được phân loại. Nếu đó là bản đề nghị ban đầu đã được thay bằng quyết định theo từng phần, không áp lại như lệnh mới. Nếu là quyết định chặn mới còn hiệu lực vì chứng cứ mới, cần xác minh quyền và phạm vi, đánh giá hàng đang ở đâu rồi mở kiểm soát phù hợp. Không được bỏ mọi lệnh chặn muộn, cũng không được cho mọi bản tin muộn đảo ngược quyết định đã chốt.

### 7.5. Đơn xuất sau đó, POD và COD không đi theo kết quả nhập

Ngày D+1, CH-86 yêu cầu xuất DH-G86 gồm tám quyển VỞ-A và hai chiếc HỘP-B từ phần đã chấp nhận. Nhân viên lấy đúng tám quyển tại phần hợp lệ và hai hộp đã được duyệt; không lấy hai quyển K2-H. Trong ví dụ không có đơn khác hoặc lượng giữ chỗ khác.

- Kiện xuất G1 chứa tám quyển, COD đã chấp thuận 160.000 đồng.
- Kiện xuất G2 chứa hai hộp, COD đã chấp thuận 100.000 đồng.
- Vận đơn ra VD-G86 tham chiếu G1 và G2. Các mã này khác các kiện nguồn K1–K5; cần giữ liên kết dòng hàng xuất về nguồn tồn đã dùng.
- G1 giao thành công trong lần LG-01, có POD đúng phạm vi và thu 160.000 đồng.
- G2 không giao được trong LG-02, chưa thu tiền; lần LG-03 giao thành công, có POD và thu 100.000 đồng. Bản tin LG-03 gửi lại không tạo lần giao hoặc khoản thu thứ hai.
- Thực thu COD là 260.000 đồng. Bảng kê quỹ xác nhận 250.000 đồng, nên còn chênh nộp 10.000 đồng cần xử lý. Việc 78 sản phẩm được chấp nhận nhập không làm khoản chênh này biến mất.

Sau xuất, phần đã được chấp nhận còn trong kho là **50 quyển VỞ-A và 18 chiếc HỘP-B**, tức 68 sản phẩm; hai quyển không chấp nhận vẫn nhận giữ chờ trả. Đối chiếu vật lý: **80 nhận = 68 phần đạt còn giữ + 2 phần không chấp nhận còn giữ + 10 đã xuất**. Không cộng POD thành lần nhập mới và không dùng COD để suy số sản phẩm còn tồn.

### 7.6. Vì sao chọn cách mô tả này?

1. **Tách nhận giữ khỏi chấp nhận:** kho không phủ nhận đã nhận 80 món chỉ vì 32 món ban đầu chưa có quyết định.
2. **Chốt đúng phần lượng:** 18/2 của K2 có định danh và vị trí riêng, nên hệ thống có thể cấp phần đạt mà không làm mất dấu phần giữ.
3. **Giữ hồ sơ gốc và bản sửa:** trường hợp PL-08/PL-09 giải thích được vì sao K3 được chấp nhận sau đó, không làm sai lịch sử khai báo.
4. **Giải phóng dựa trên toàn bộ điều kiện:** một tệp đến hoặc một bản quét trùng không tự mở chặn cho mọi kiện.
5. **Giữ độc lập hàng, công việc và tiền:** ra quyết định không chấp nhận chưa phải đã trả; nhập đạt chưa phải đã giao; đã giao chưa phải COD đã nộp đủ.

## 8. Quy tắc nghiệm thu có thể kiểm bằng hồ sơ

Các tiêu chí sau dành cho dịch vụ giả định, cần điều chỉnh theo quy trình thực tế trước khi áp dụng:

| Mã | Dữ kiện kiểm thử | Kết quả đạt |
| --- | --- | --- |
| QC-AC-01 | Nhận đủ năm kiện nhưng chưa có kết quả kiểm | Có đủ nhận giữ; không tự cho 80 sản phẩm cấp xuất |
| QC-AC-02 | K2 có 18 quyển chấp nhận và hai đang giữ, có nguồn/vị trí rõ | Tổng vẫn 20; chỉ 18 được phân bổ nếu điều kiện khác đều đạt |
| QC-AC-03 | Một phiếu kiểm 10 hộp nhưng hai lý do chặn cùng phạm vi | Tổng bị giữ là 10, đóng một lý do chưa giải phóng cả phần |
| QC-AC-04 | Người không có quyền duyệt cố giải phóng K3 | Không thay hiệu lực; có dấu vết yêu cầu và người xử lý tiếp |
| QC-AC-05 | Hồ sơ lô đến nhưng chưa đối chiếu đúng K3 | Giữ chặn, không suy hồ sơ đó áp dụng cho mọi hộp cùng mã |
| QC-AC-06 | Gửi lại GIAI-PHONG-03 nguyên nội dung | Chỉ một kết quả 10 chiếc được giải phóng, không phát sinh thêm lượng |
| QC-AC-07 | Bản kiểm 09:40 đến sau quyết định 11:40 | Giữ cả hai mốc và lịch sử; không tự quay lại kết quả cũ |
| QC-AC-08 | Có yêu cầu di chuyển sang Q-02 nhưng chưa xác nhận đặt | Chặn quyền sử dụng đúng phạm vi; không khai vị trí Q-02 là đã xác nhận |
| QC-AC-09 | Hai quyển được kết luận không chấp nhận, chưa có bàn giao trả | Vẫn nằm trong lượng nhận giữ; công việc trả có chủ và còn mở |
| QC-AC-10 | Phiếu chất lượng kết luận đạt nhưng một chặn khác còn hiệu lực | Lệnh lấy không vượt qua chặn còn hiệu lực |
| QC-AC-11 | Đơn xuất yêu cầu 10 món từ lượng đạt | Có liên kết nguồn, giảm đúng phần đã xuất, không động vào hai quyển đang giữ |
| QC-AC-12 | COD đã giao 260.000, quỹ nhận 250.000 | Hàng giao giữ nguyên; mở chênh nộp 10.000, không sửa kết quả nhập để cân tiền |

Ngoài thông báo thành công, người nghiệm thu phải đối chiếu file/hồ sơ kết quả, lịch sử, quyền công đoạn sau và khả năng tìm đúng vật thể. Một màn hình ghi “đã cách ly” nhưng đơn xuất vẫn lấy được phần bị giữ chưa đạt tiêu chí.

## Lỗi thường gặp và cách sửa

| Cách làm sai hoặc biểu hiện | Hệ quả trong kho | Cách sửa cụ thể |
| --- | --- | --- |
| “Đã nhận” được hiểu luôn là “đã đạt” | Hàng thiếu hồ sơ hoặc chưa kiểm được đưa vào đơn xuất | Tách nhận giữ, kết quả kiểm, quyết định và quyền sử dụng; ghi nhãn số lượng theo từng nghĩa |
| Toàn bộ vận đơn đổi thành hỏng khi một phần K2 có vết ố | Chặn không cần thiết phần khác, đồng thời mất vị trí hai quyển thật sự cần xử lý | Khoanh đúng dòng, lượng và phần đã tách; tổng hợp vận đơn bằng phân bố kết quả |
| Chuyển thùng sang Q-02 là xong cách ly | Dữ liệu vẫn cho cấp hàng, hoặc không biết ai đang giữ | Kiểm cả vị trí thực nhận, hạn chế nghiệp vụ, mã phần lượng và chủ hồ sơ |
| Đóng một phiếu kiểm làm mất mọi lý do chặn | Hàng được xuất khi hồ sơ nhận diện hoặc kiểm khác còn chưa giải quyết | Quản lý từng lý do theo phạm vi và kiểm mọi điều kiện còn hiệu lực trước giải phóng |
| Cộng các phiếu cùng giữ 10 chiếc thành 20 chiếc | Tồn bị chặn vượt thực nhận, làm sai khả năng đáp ứng | Đối chiếu hợp phạm vi phần hàng, không cộng số lượng hồ sơ mù quáng |
| Hai quyển không đạt bị trừ ngay khỏi tồn nhận giữ | Không tìm được hàng đang chờ trả và không có ai chịu trách nhiệm | Tách kết luận không chấp nhận với di chuyển/bàn giao trả thực tế; chỉ giảm nhận giữ khi có căn cứ luân chuyển |
| Bản kiểm đến muộn ghi đè quyết định đã được duyệt | Phần đã giải phóng quay lại chờ hoặc cùng lượng được mở chặn nhiều lần | Kiểm định danh, mốc sự việc, quan hệ quyết định và quyền trước áp dụng; giữ lịch sử sửa |
| Kết quả COD được dùng làm lý do sửa nhập kho | Chênh tiền bị che trong lượng hàng, không còn đầu mối thu/nộp | Nối được dòng hàng–kiện–lần giao–khoản thu nhưng đối chiếu hàng và tiền riêng |

## Bài thực hành

Bốn tình huống dưới đây độc lập với NK-86 và độc lập với nhau. Hãy dùng đúng dữ kiện của từng đề; không cộng lượng hoặc tiền giữa các bài.

### Bài 1 — Đã vào kho nhưng chưa được cấp dùng

Kho xác nhận nhận giữ ba kiện T1, T2, T3, mỗi kiện chứa 12 cốc nhựa thông thường. T1 đã kiểm đủ và được duyệt đạt. T2 đã kiểm đủ; bốn cốc có màu khác yêu cầu, được tách vào khay có mã, đang chờ người có quyền quyết định. T3 chưa được mở kiểm theo lịch, vẫn bị chặn cấp dùng. Chưa có xuất, trả hoặc tiêu hao.

Yêu cầu: lập bảng lượng thực nhận/đã chấp nhận/chờ quyết định; nêu vị trí và công việc cần theo dõi cho phần chưa được duyệt. Xác định giới hạn trên của lượng có thể cấp dùng tại mốc hiện tại, với giả định không có chặn khác. Không gọi bốn cốc khác màu là đã bị loại khỏi kho.

### Bài 2 — Hai hồ sơ giữ một phần hàng và dữ liệu đến muộn

Kiện H1 chứa 15 quyển sổ, đã nhận giữ và kiểm ngoại quan đủ. Cả 15 quyển có hai hồ sơ chặn cùng phạm vi: X1 chờ xác nhận lô, X2 chờ người có quyền chấp thuận tiêu chí ngoại quan. X1 được đóng hợp lệ lúc 10:00; X2 chưa có quyết định. Lúc 10:10, nhân viên tạo lệnh chuyển H1 từ Q-05 sang A-10 nhưng chưa thực hiện. Lúc 10:20, thiết bị gửi lại kết quả đóng X1 nguyên nội dung. Lúc 10:30, kết quả kiểm đã ghi 09:30 mới đến máy chủ.

Yêu cầu: xác định lượng còn bị chặn, quyền cấp dùng, vị trí được xác nhận và việc nào cần người xử lý. Nêu hai tiêu chí nghiệm thu cho bản tin gửi lại và bản ghi đến muộn. Không tự giả định lệnh chuyển vị trí đã được chấp nhận hoặc X2 đã đạt.

### Bài 3 — Không chấp nhận khác với đã trả, giao xong khác với tiền đã nộp

Lần nhập R1 nhận đủ 40 món hàng thông thường. Sau kiểm và phê duyệt, 36 món được chấp nhận, bốn món không chấp nhận đang nhận giữ chờ chỉ dẫn trả. Sau đó 10 món từ phần đạt được xuất, có chứng từ bàn giao ra ngoài; ba món trong số 10 chưa giao người nhận, bảy món đã có POD hợp lệ. COD thực thu của bảy món là 420.000 đồng; bảng kê quỹ xác nhận 400.000 đồng. Không có lần trả bốn món, không có tiêu hao hay luân chuyển khác.

Yêu cầu: lập đối chiếu lượng nhận–còn giữ–đã xuất, phân biệt số hàng còn ở kho với số chưa giao cuối, và tính chênh nộp COD. Ghi ba công việc còn mở cùng nhóm chịu trách nhiệm. Việc chưa giao ba món không được làm chúng tự xuất hiện lại trong lượng kho nhận giữ.

### Bài 4 — Rút căn cứ chấp thuận khi một phần hàng đã ra khỏi kho

Lần nhập M1 nhận đủ 24 quyển sổ thông thường; lúc 09:00 cả 24 được chấp thuận, không có chặn khác. Lúc 09:30, kho bàn giao ra ngoài sáu quyển theo X1, có chứng từ đúng phạm vi; 18 quyển còn tại A-07. Chưa có thông tin kết quả giao cuối hay COD.

Lúc 10:00, người có thẩm quyền xác minh căn cứ chấp thuận của **tám quyển đã được nhận diện cụ thể** chưa hợp lệ: năm quyển còn ở A-07 và ba quyển thuộc sáu đã xuất. Quyết định mới đưa đúng tám quyển vào trạng thái chờ xét lại, chặn cấp tiếp và giao công việc kiểm chứng/truy vết; 16 quyển khác vẫn được chấp nhận. Lịch sử quyết định 09:00 và X1 được giữ nguyên, không tạo nhận hoàn. Lệnh chuyển năm quyển sang Q-07 tạo lúc 10:15, nhưng đến 10:25 chưa thực hiện; 10:40 mới có xác nhận đặt đủ năm quyển tại Q-07.

Lúc 11:00, căn cứ mới được kiểm và phê duyệt cho bốn trong năm quyển tại Q-07 và hai trong ba quyển đã xuất. Một quyển tại kho và một quyển ngoài kho vẫn chờ xét lại. Theo chính sách giả định của đề, bốn quyển tại kho chỉ được cấp dùng sau xác nhận giải phóng 11:10; đến 11:20 có xác nhận chuyển đủ bốn quyển về A-08. Không có xuất, nhận hoàn hay tiêu hao nào khác.

Yêu cầu: lập bảng tại 10:25 và 11:30, tách vị trí/nhận giữ với kết quả chất lượng của lượng trong và ngoài kho; đối chiếu đủ 24 quyển. Nêu chủ xử lý phần chờ ở mỗi nơi và hai tiêu chí nghiệm thu cho quyết định giải phóng gửi lại hoặc lệnh chuyển cũ đến muộn. Không tự ghi sáu quyển đã xuất là sáu quyển đã giao cuối, cũng không biến việc rút chấp thuận thành một lần nhận hoàn.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Đã nhận không có nghĩa đã được chấp thuận:** bảng tại mốc đề bài là:

   | Phạm vi | Thực nhận | Đã chấp nhận | Chờ quyết định | Giới hạn trên có thể cấp dùng |
   | --- | ---: | ---: | ---: | ---: |
   | T1 | 12 | 12 | 0 | 12 |
   | T2 | 12 | 0 | 12 | 0 |
   | T3 | 12 | 0 | 12 | 0 |
   | Tổng, cốc | 36 | 12 | 24 | 12 |

   T2 mới có quan sát và tách bốn cốc khác màu; đề không cung cấp quyết định chấp nhận riêng tám cốc còn lại. Vì vậy không tự tăng lượng được cấp dùng lên 20. Cần giữ định danh, vị trí khay bốn cốc và phần tám cốc, giao người có quyền quyết định T2, cùng người/lịch kiểm T3. Đề chỉ xác nhận đang trong kho, chưa cho mã ô; phải xác minh ô thực giữ, không bịa Q-01 hoặc coi lệnh chuyển là vị trí đã đến. Muốn cấp tám cốc T2 phải có căn cứ chấp nhận theo phạm vi và điều kiện nhận tách. Chưa có quyết định loại hay bàn giao ra ngoài nên không trừ bốn cốc khỏi lượng kho nhận giữ.

2. **Bài 2 — Nhiều lý do chặn không nhân đôi hàng:** 15 quyển vẫn bị chặn bởi X2, quyền cấp dùng bằng 0. X1 đã đóng hợp lệ nhưng không đại diện cho X2; lượng bị giữ không phải 30 và chưa phải 0. Vị trí được xác nhận vẫn là Q-05, vì A-10 mới là đích lệnh chưa thực hiện. Người duyệt X2 xử lý căn cứ còn thiếu; điều phối kho giữ hoặc hủy lệnh chuyển chưa đủ điều kiện theo quy trình. Hai tiêu chí cho dữ liệu: (a) gửi lại kết quả đóng X1 nguyên nội dung chỉ để một lần hiệu lực, vẫn đúng 15 quyển chặn bởi X2; (b) bản kiểm xảy ra 09:30 đến lúc 10:30 lưu được cả hai mốc và đúng hồ sơ, không tự đóng X2 hay đưa hàng sang A-10. Có thể nghiệm thu thêm rằng lệnh lấy 15 quyển bị từ chối khi X2 còn mở. Kết quả quan sát không thay phê duyệt, và thứ tự dữ liệu đến không thay sự kiện di chuyển thực tế.

3. **Bài 3 — Chấp nhận, xuất và giao là các phạm vi khác nhau:**

   | Nhóm tại mốc cuối | Lượng | Giải thích |
   | --- | ---: | --- |
   | Phần đạt còn kho nhận giữ | 26 | 36 được chấp nhận trừ 10 đã bàn giao xuất |
   | Phần không chấp nhận còn kho nhận giữ | 4 | Chưa có bàn giao trả nên chưa giảm nhận giữ |
   | Đã xuất, có POD giao cuối | 7 | Đã ngoài kho, có bằng chứng giao đúng phạm vi |
   | Đã xuất, chưa giao cuối | 3 | Còn trong mạng giao, không tự quay lại kho |
   | Tổng nhận ban đầu | 40 | 26+4+7+3=40 |

   Kho còn 30 món; đối chiếu là **40 nhận = 30 còn giữ + 10 đã xuất**. COD thực thu 420.000 trừ quỹ xác nhận 400.000 tạo chênh nộp **20.000 đồng**. Ba công việc còn mở: kho/chủ hàng chốt chỉ dẫn và bàn giao trả bốn món; giao nhận tiếp tục xử lý ba món trên mạng; quỹ/đối soát cùng bên phải nộp xử lý 20.000 đồng. Bảy POD vẫn hợp lệ khi mở hồ sơ tiền. Chưa giao ba món không đồng nghĩa đã thu hoặc thất thoát COD của chúng.

4. **Bài 4 — Xét lại hiệu lực không xóa lịch sử luân chuyển:**

   | Mốc | Phần còn kho nhận giữ | Phần đã bàn giao ngoài kho | Đối chiếu kết quả chất lượng |
   | --- | --- | --- | --- |
   | 10:25 | 18: 13 chấp nhận; 5 chờ xét lại còn tại A-07, bị chặn dù lệnh ghi Q-07 | 6: 3 chấp nhận, 3 chờ xét lại; chưa có nhận hoàn | 16 chấp nhận + 8 chờ = 24 |
   | 11:30 | 18: 13 chấp nhận ban đầu; 4 được duyệt lại, giải phóng và xác nhận tại A-08; 1 chờ tại Q-07 | 6: 5 chấp nhận gồm 3 không bị xét lại và 2 duyệt lại; 1 chờ, không giả định vị trí mới | 22 chấp nhận + 2 chờ = 24 |

   Lượng nhận giữ kho luôn là 18 và lượng đã xuất là 6, nên **24 = 18 + 6** ở cả hai mốc. Lúc 11:00 mới phê duyệt căn cứ, chưa thay cho xác nhận giải phóng 11:10 hoặc di chuyển 11:20. Nhân viên kho/chất lượng giữ và xử lý một quyển còn Q-07; điều phối giao nhận cùng chủ hồ sơ chất lượng truy vết một quyển đang ngoài kho, xác định bên giữ/điểm tiếp theo và áp kiểm soát có thẩm quyền. Không suy đã thu hồi hay đã giao khách nếu thiếu bằng chứng. Hai tiêu chí: gửi lại cùng quyết định giải phóng bốn quyển không tăng lượng được giải phóng lên tám; lệnh chuyển năm quyển tạo 10:15 đến muộn sau 11:30 chỉ liên kết lịch sử, không đặt lại cả năm ở Q-07 hoặc làm bốn quyển đã giải phóng bị chặn lần nữa nếu không có quyết định mới hợp lệ. Mọi sửa hiệu lực phải truy được quyết định gốc, tám quyển bị tác động và X1, để công việc ở ngoài kho không bị mất chủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao xác nhận nhận giữ đủ kiện và quyết định chấp nhận chất lượng cần hai căn cứ riêng?
2. Một phương án lấy 10 món để kiểm trong lô 100 món có quyết định chặn toàn lô. Lượng phải kiểm và lượng bị chặn có bắt buộc bằng nhau không?
3. Khi một vận đơn có nhiều kiện và chỉ hai món của một kiện chưa được chấp nhận, cần thông tin gì để không chặn hoặc giải phóng nhầm phần khác?
4. Vì sao quyết định chất lượng đạt chưa đủ để một lệnh lấy hàng đi qua nếu còn lý do chặn khác hoặc chưa xác nhận điều kiện giải phóng?
5. Kết luận không chấp nhận đã chốt có thể đóng hồ sơ kiểm nhưng vẫn để công việc nào mở? Vì sao kho không tự giảm lượng nhận giữ?
6. Bản kiểm cũ đến sau, kết quả giao có POD và bảng kê COD thiếu nộp phải được xử lý ở những lớp nào, thay vì sửa một trạng thái chung?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Nhận giữ xác nhận vật thể, lượng, bên giữ và mốc bàn giao; chất lượng cần quan sát theo tiêu chí và quyết định đúng thẩm quyền cho phần đã kiểm. Hai bên đếm đủ kiện không chứng minh nội dung bên trong đã kiểm hoặc được cấp xuất. Tách căn cứ giúp vẫn theo dõi hàng kho đang giữ dù chưa thể chấp nhận.
2. Không. Trong giả định đề, lượng kiểm là 10 còn lượng chặn là 100. Phải ghi phương án, phạm vi và thẩm quyền suy kết quả cho lô; không tự coi 90 món chưa kiểm là được dùng hoặc chặn chỉ 10 vì đó là số được lấy kiểm. Đây là chính sách kiểm giả định, không mặc định của mọi kho hay phần mềm.
3. Cần kiện nguồn, mã hàng/lô hoặc cá thể, lượng và đơn vị, định danh phần đã tách, vị trí xác nhận, lý do chặn và quyết định áp dụng. Tổng phần đạt/chờ/không chấp nhận phải bảo toàn lượng, còn tổng vận đơn phản ánh phân bố chứ không nhân kết quả của hai món lên cả vận đơn.
4. Quyết định đạt trả lời một câu hỏi kiểm, không hủy các hạn chế độc lập như nhận diện hay hồ sơ còn thiếu. Quyền lấy chỉ mở khi mọi điều kiện bắt buộc đúng phạm vi đã đạt và có xác nhận áp dụng cần thiết; nếu bỏ cổng này, một phiếu đạt có thể giải phóng nhầm hàng vẫn đang tranh chấp.
5. Xin chỉ dẫn, di chuyển hoặc bàn giao trả có thể còn mở với chủ xử lý riêng. Kết luận không chấp nhận không phải hàng đã rời kho; phải giữ vị trí, bên giữ và lượng cho đến khi có bằng chứng luân chuyển thật. Nếu tự giảm lượng, hàng chờ trả sẽ biến mất khỏi báo cáo dù vẫn nằm trong kho.
6. Bản kiểm cũ lưu vào lịch sử với thời điểm phát sinh/tiếp nhận và kiểm quan hệ với quyết định đang hiệu lực; không tự ghi đè. POD xác nhận kết quả giao cho đúng kiện/lần giao. Tiền thực thu và bảng kê tạo đối chiếu/chênh nộp ở lớp tài chính riêng. Liên kết ba lớp để truy vết, nhưng thiếu tiền không tự làm hàng nhập không đạt hay phủ nhận POD hợp lệ.

</details>

## Checklist nghiệm thu

- [ ] Kết quả nhận giữ, quan sát kiểm, quyết định và quyền cấp dùng có căn cứ riêng cho đúng phần hàng.
- [ ] Mọi phiếu kiểm ghi phạm vi/đơn vị và phân biệt lượng phải kiểm với lượng bị chặn.
- [ ] Phần đạt và phần giữ có định danh/vị trí truy được về kiện, mã hàng và lô nguồn; không đếm kép vật chứa cũ.
- [ ] Quan sát chỉ xác nhận mức thực kiểm, không suy nguyên nhân hỏng, chất lượng phần chưa kiểm hoặc trách nhiệm bồi thường.
- [ ] Phần bị giữ có lý do còn hiệu lực, chủ xử lý, quyền bị chặn và mốc rà lại; vị trí xác nhận tách khỏi lệnh di chuyển.
- [ ] Đóng một lý do chặn không hủy hạn chế khác; điều kiện giải phóng và thẩm quyền được kiểm trước mỗi công đoạn sau.
- [ ] Chấp nhận một phần có đối chiếu lượng và bằng chứng tách; không đổi toàn vận đơn theo một kiện đại diện.
- [ ] Dữ liệu trùng, đến muộn và sửa sai giữ lịch sử/nguồn, không nhân lượng hoặc xóa việc truy vết hàng đã xuất.
- [ ] Đối chiếu lượng còn giữ/đã xuất/đã trả dựa trên bằng chứng thực tế; quyết định không chấp nhận chưa được tính là đã trả.
- [ ] POD và COD nối đúng kiện/lần giao nhưng đối soát riêng; công việc còn mở có người phụ trách và không sửa nhập để cân tiền.

## 9. Ghi nhớ khi đặc tả kiểm chất lượng tại nhập kho

Một quy trình dùng được phải trả lời được: kho đang giữ gì, đã kiểm đến đâu, ai đã chấp thuận phần nào, phần bị chặn đang ở đâu và điều kiện nào cho phép đi tiếp. Đừng chỉ đặc tả trạng thái cuối “đạt/không đạt” mà bỏ qua phần chờ, việc di chuyển, người xử lý và dấu vết sửa sai.

Khi xem một hồ sơ mới, hãy lần theo **đối tượng → phạm vi kiểm → quan sát → quyết định → quyền công đoạn sau → vị trí và nhận giữ → bằng chứng hoàn tất việc theo sau**. Nhận đúng hàng là căn cứ để kiểm, không phải kết quả kiểm; kiểm đạt là một điều kiện cho xuất, không phải bằng chứng đã xuất hoặc tiền đã được đối soát.

## Tài liệu tham khảo

- [Microsoft Learn: Quality orders](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/quality-orders): tham khảo cách một hệ thống quản lý chi tiết yêu cầu kiểm, lượng/phạm vi và kết quả gắn với nguồn tồn cụ thể; không dùng cấu hình sản phẩm làm chính sách mặc định cho kho trong bài.
- [Microsoft Learn: Inventory blocking](https://learn.microsoft.com/en-us/dynamics365/supply-chain/inventory/inventory-blocking): đối chiếu việc chặn sử dụng và sự khác nhau giữa lượng kiểm với lượng bị chặn; các cổng duyệt, quyền và ví dụ Q-86-v1 là thiết kế giả định riêng.
- [GS1 CBV: inspecting và holding](https://ref.gs1.org/cbv/BizStep-inspecting): tra cứu từ vựng phân biệt hoạt động kiểm với giữ tách để xem xét thêm; không suy kết luận chất lượng, trách nhiệm pháp lý hoặc chính sách COD chỉ từ mã bước nghiệp vụ.
