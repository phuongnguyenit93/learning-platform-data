# Phân biệt kiện, bao, lồng, pallet và container khi gom hàng

> Gom hàng giúp giảm số thao tác vận chuyển, nhưng không làm mất danh tính của các kiện bên trong. Khi phân tích nghiệp vụ, phải biết đang quản lý vật chứa hay phần hàng được gom, danh sách thành phần có hiệu lực vào lúc nào và bằng chứng nào cho phép suy kết quả từ cấp ngoài xuống cấp trong.

## Mục tiêu học tập

- Phân biệt kiện, vật chứa tái sử dụng, đơn vị tải và nhóm kế hoạch trong một giao dịch gom hàng cụ thể.
- Lập cây thành phần có hiệu lực và đếm đúng tập kiện lá mà không cộng trùng các cấp chứa.
- Xác định phạm vi bằng chứng khi nhận ngoài, mở kiểm, tách thành phần hoặc tháo gom.
- Thiết kế quy tắc xử lý sự kiện trùng, đến sai thứ tự và xung đột một kiện thuộc hai vật chứa.
- Đối chiếu kết quả gom, giao từng kiện và COD để viết tiêu chí nghiệm thu không vượt quá bằng chứng.

Một nhân viên quét một bao, người khác nhận một pallet, còn điều phối viên theo dõi một container. Cả ba có thể đang nhìn những cấp khác nhau của cùng một nhóm hàng. Nếu hệ thống đếm mỗi mã quét như một kiện hoặc đánh dấu tất cả hàng con đã giao khi container được nhận, số lượng và trạng thái sẽ sai dù từng thao tác quét riêng lẻ có vẻ hợp lệ.

Bài này tập trung vào yêu cầu nghiệp vụ của **gom, chuyển, nhận và tháo gom hàng**. Các mã, thời điểm, số tiền và chính sách trong ví dụ đều là dữ liệu giả định. Đây không phải hướng dẫn thiết kế xếp tải hay quy định chung bắt buộc đối với mọi hãng vận chuyển.

## 1. Năm tên gọi không phải năm cấp cố định

Trong bài, **kiện** là đơn vị hàng vật lý được dịch vụ nhận diện và xử lý riêng, chẳng hạn một thùng đã đóng gói và gắn mã. Các cách dùng từ trong doanh nghiệp có thể khác nhau; BA cần thống nhất nghĩa trong phạm vi mạng đang khảo sát trước khi đặt tên trường dữ liệu.

| Đối tượng | Vai trò thường gặp khi gom hàng | Thứ cần phân biệt | Ví dụ câu hỏi nghiệp vụ |
|---|---|---|---|
| Kiện | Đơn vị hàng được nhận, chia chọn, giao hoặc hoàn riêng | Kiện vật lý khác đơn hàng, vận đơn và lần giao | Kiện nào thiếu? Kiện nào đã được người nhận chấp nhận? |
| Bao | Gom một tập kiện để xử lý chung trên một đoạn luồng | Bao chứa hàng khác chiếc bao rỗng dùng lại | Bao này đang chứa những kiện nào, theo phiên đóng bao nào? |
| Lồng | Giữ và di chuyển nhóm hàng, thường là thiết bị dùng nhiều vòng | Tài sản lồng khác chuyến hàng đang nằm trong lồng | Đã nhận lồng rỗng hay nhận lồng có hàng? Ai đang giữ thiết bị? |
| Pallet | Nền đỡ cho một đơn vị tải được xử lý chung | Tấm pallet khác khối hàng đã được tạo trên pallet | Nhận một pallet gồm bao nhiêu kiện hoặc bao? Có tách tải giữa chặng không? |
| Container | Thiết bị chứa cho một chặng hoặc chuỗi chặng vận chuyển | Định danh thiết bị khác chuyến sử dụng, số niêm phong và vận đơn | Container nào, đợt sử dụng nào, chứa phần hàng nào? |

**Không bắt buộc tồn tại chuỗi kiện → bao → lồng → pallet → container.** Có thể gom kiện trực tiếp lên pallet; đặt bao cùng kiện rời trên một đơn vị tải nếu quy trình cho phép; hoặc chuyển một lồng từ kho sang kho mà không đi qua container. Bao, pallet và lồng không mặc nhiên là các cấp bắt buộc nối tiếp nhau.

Một “bao hàng” cũng có thể là chính kiện hàng của khách thay vì bao gom nhiều kiện. Khi đó vai trò trong giao dịch là kiện gửi, dù hình dạng bao bì vẫn là một chiếc bao. Hệ thống không nên quyết định cấp quản lý chỉ dựa vào vật liệu, kích thước hay từ khóa trên nhãn.

## 2. Tách vật chứa, đơn vị tải và nhóm kế hoạch

### 2.1. Vật chứa hoặc thiết bị có vòng đời riêng

Tấm pallet, lồng có bánh hoặc container có thể tiếp tục tồn tại sau khi phần hàng đã được dỡ hết. Doanh nghiệp còn phải theo dõi vị trí rỗng, bên đang giữ, điều kiện sử dụng, việc trả lại hoặc bảo dưỡng của thiết bị.

Nếu dùng mã tài sản `LONG-017` để nhận diện một chiếc lồng, mã đó không tự trả lời chiếc lồng đang chứa gì trong hôm nay. Một chiếc lồng có thể phục vụ nhiều chuyến khác nhau; không được nối toàn bộ lịch sử hàng từng đi qua lồng thành danh sách hàng hiện tại.

### 2.2. Đơn vị tải là tập hàng cụ thể được xử lý chung

Một tấm pallet có thể mang đơn vị tải `TAI-301` ở chuyến sáng, rồi mang đơn vị tải khác ở chuyến sau. Cần liên kết đơn vị tải với thiết bị mang nó, nhưng không gộp hai định danh thành một trường “mã pallet” không rõ nghĩa.

Trong hệ thống áp dụng GS1, SSCC định danh **đơn vị logistics** được hình thành cho lưu kho hoặc vận chuyển, ví dụ kiện hoặc khối hàng trên pallet. GRAI phục vụ định danh tài sản quay vòng như pallet, khay hoặc thiết bị chứa dùng lại. Hai loại định danh giải quyết hai câu hỏi khác nhau: **phần hàng nào đang được xử lý** và **thiết bị nào đang được sử dụng**. Không phải mọi mạng đều áp dụng GS1; khi dùng mã nội bộ, vẫn cần bảo toàn sự phân biệt nghiệp vụ này. [GS1 về đơn vị logistics](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-), [GS1 về GRAI](https://support.gs1.org/support/solutions/articles/43000734292-what-is-the-main-use-of-global-returnable-asset-identifier-grai-in-gs1-transport-logistics-).

Các mã minh họa `TAI-301`, `LONG-017` trong bài là mã nội bộ giả định, không phải ví dụ mã GS1 đã được cấp hoặc kiểm tra hợp lệ.

### 2.3. Nhóm logic không chứng minh quan hệ chứa vật lý

“Cùng tuyến phát”, “cùng chuyến xe”, “cùng khách hàng” hoặc “cùng đợt đối soát” là các nhóm logic. Chúng không chứng minh các kiện đang nằm chung trong một bao hay cùng một container.

| Quan hệ | Ý nghĩa | Không được suy ra |
|---|---|---|
| Kiện thuộc vận đơn | Thuộc phạm vi yêu cầu vận chuyển | Kiện luôn đi cùng các kiện khác của vận đơn |
| Kiện dự kiến lên chuyến | Có kế hoạch vận hành | Đã thực xếp hoặc đã rời kho |
| Kiện được xác nhận trong bao tại một mốc | Có liên kết gom hàng theo bằng chứng và hiệu lực đã ghi | Sẽ ở trong bao đó mãi mãi |
| Pallet được xác nhận lên container | Đơn vị tải đã được xếp vào thiết bị trong đợt sử dụng cụ thể | Người nhận cuối đã nhận từng kiện |
| Kiện thuộc bảng kê COD | Liên quan phạm vi đối soát tiền | Kiện cùng vật chứa với các kiện khác của bảng kê |

Một kiện có thể đồng thời thuộc một vận đơn, một tuyến và một đợt đối soát. Tuy nhiên, với cùng một quan hệ **chứa trực tiếp** và cùng thời điểm đã xác nhận, không được coi kiện vừa ở bao A vừa ở bao B. Quy tắc này không cấm kiện nằm trong bao A và bao A nằm trên pallet P; đó là hai cấp chứa khác nhau.

## 3. Danh sách thành phần phải có phạm vi và hiệu lực

Mã ngoài chỉ hữu ích nếu tìm được danh sách thành phần đúng. Tối thiểu, một hồ sơ gom cần trả lời:

- Đơn vị gom nào, loại nào, và có gắn với thiết bị dùng lại nào không?
- Các thành phần trực tiếp là kiện, bao hay đơn vị tải nào?
- Đây là danh sách dự kiến, đang soạn hay đã được xác nhận?
- Ai thực hiện, tại đâu, lúc nào và bằng chứng nào xác nhận?
- Phiên bản nào có hiệu lực cho lần xuất hoặc lần bàn giao đang xét?
- Đã tháo gom, tách một phần hoặc sửa sai bằng sự kiện nào?
- Có niêm phong hay không; nếu có, số niêm phong thuộc lần đóng nào?

Không cần ép mọi doanh nghiệp dùng cùng bộ trạng thái. Một mô hình học tập có thể dùng `DỰ_KIẾN → ĐANG_GOM → ĐÃ_CHỐT → ĐANG_CHUYỂN → ĐÃ_NHẬN → ĐÃ_THÁO`, kèm trạng thái ngoại lệ. Điều quan trọng là định nghĩa điều kiện của từng chuyển đổi, không phải chọn tên tiếng Anh đẹp hơn.

### Ví dụ một cấu hình chứa nhiều cấp

```mermaid
flowchart TD
    CT["Container CT-01 — đợt sử dụng U-91"] --> PL["Đơn vị tải TAI-301 trên pallet TS-P09"]
    CT --> RL["Nhóm tải TAI-302 trong lồng LONG-017"]
    PL --> B1["Bao BAO-101 — phiên V1"]
    PL --> B2["Bao BAO-102 — phiên V1"]
    PL --> K6["Kiện K06"]
    B1 --> K1["Kiện K01"]
    B1 --> K2["Kiện K02"]
    B1 --> K3["Kiện K03"]
    B2 --> K4["Kiện K04"]
    B2 --> K5["Kiện K05"]
    RL --> K7["Kiện K07"]
    RL --> K8["Kiện K08"]
```

Sơ đồ là một cấu hình giả định đã được quy trình khai thác cho phép, không khuyến nghị mọi loại bao hoặc lồng đều phù hợp để xếp như vậy. Mỗi cạnh thể hiện quan hệ chứa trực tiếp trong cùng ảnh chụp cấu hình. Khi tháo bao BAO-101, không được giữ nguyên sơ đồ này làm sự thật hiện tại.

Tại cấp ngoài có **hai nhóm tải trực tiếp**. Tại cấp lá có **tám kiện phân biệt**. Không cộng hai nhóm tải, hai bao và tám kiện thành “12 kiện”. Cũng không đếm K01 lần nữa khi duyệt đường qua cả bao và pallet.

## 4. Gom, chốt, tách và tháo gom là các sự kiện khác nhau

### 4.1. Thêm vào danh sách chưa phải xác nhận đã chứa

Nhân viên có thể chuẩn bị danh sách bao trước khi hàng tới đủ. Nếu hệ thống coi việc thêm tên kiện vào danh sách là bằng chứng kiện đã ở trong bao, nó sẽ cho phép xuất một bao thiếu mà không có cảnh báo.

Cần phân biệt ít nhất:

| Thao tác | Điều kiện hoặc đầu vào | Kết quả cần lưu |
|---|---|---|
| Lập kế hoạch gom | Tuyến, điểm đến, điều kiện tương thích | Tập kiện dự kiến; chưa xác nhận chứa |
| Xác nhận thêm thành phần | Kiện đúng phạm vi, thao tác thực tế theo quy trình | Liên kết thành phần cùng người/thời điểm xác nhận |
| Chốt đơn vị gom | Đối chiếu thành phần, hoàn tất điều kiện đóng | Phiên bản đã chốt, số lượng và ngoại lệ nếu có |
| Giao đơn vị gom | Có hồ sơ xuất và bên nhận tương ứng | Phạm vi giao, bằng chứng và kết quả chấp nhận |
| Tách một phần | Có quyền mở/tách và biết thành phần bị lấy ra | Kết thúc quan hệ cũ, quan hệ mới hoặc nơi giữ mới |
| Tháo gom hết | Xác nhận các thành phần được lấy ra | Kết thúc cấu hình tải; thiết bị có thể trở về rỗng |

### 4.2. Tách vật lý phải bảo toàn danh tính kiện

Giả sử BAO-101 chứa K01, K02, K03. Khi chuyển K03 sang BAO-103, cần giữ K03 là chính kiện cũ, lưu mốc kết thúc quan hệ với BAO-101 và mốc xác nhận quan hệ với BAO-103. Không sinh thêm “kiện K03 mới” chỉ vì đổi bao.

Nếu chỉ lập kế hoạch chuyển nhưng chưa thực hiện, BAO-103 không được trở thành vị trí đã xác nhận của K03. Nếu việc chuyển bị gián đoạn sau khi lấy kiện ra, phải biết điểm tạm giữ và người phụ trách; không buộc hệ thống lựa chọn giả rằng kiện đã ở một trong hai bao.

Khi phải đóng gói lại chính kiện do hư hại, cần quy tắc riêng về tiếp tục hoặc cấp lại định danh và liên kết dấu vết. Đổi vật chứa bên ngoài, in lại nhãn bị mờ và tạo đơn vị hàng vật lý mới không phải một nghiệp vụ duy nhất.

### 4.3. Sửa sai khác với thay đổi thực tế

Nếu nhân viên thêm nhầm K03 dù chưa hề đặt K03 vào bao, thao tác sửa là **đính chính bản ghi sai**, không phải bằng chứng đã tháo K03 ra ở thời điểm sửa. Lịch sử cần chỉ ra bản ghi nào bị thay thế, vì sao và ai phê duyệt.

Ngược lại, nếu K03 thực sự đã ở trong bao rồi được lấy ra, phải ghi sự kiện tách thực tế. Xóa hẳn dòng thành phần cũ sẽ làm các lần bàn giao trước không còn giải thích được.

## 5. Niêm phong và quét mã chứng minh đến đâu?

Niêm phong giúp kiểm soát việc mở theo quy trình, nhưng số niêm phong không tự xác nhận danh sách bên trong đúng ngay từ lúc đóng. Khi nhận một bao còn niêm phong, doanh nghiệp cần quy định rõ đây là nhận theo niêm phong và bảng kê, hay đã kiểm từng kiện.

| Bằng chứng quan sát | Kết luận có thể ghi trong phạm vi đã thỏa thuận | Kết luận vượt bằng chứng |
|---|---|---|
| Đọc được mã bao | Bao được nhận diện tại điểm đọc | Mọi kiện dự kiến đã có mặt và được kiểm đếm |
| Bên nhận xác nhận bao cùng niêm phong phù hợp | Đã nhận bao trong điều kiện được mô tả | Từng kiện bên trong nguyên vẹn hoặc đã giao khách |
| Mở bao, đối chiếu các mã kiện | Tập kiện thực thấy trong lần kiểm đó | Những kiện không thấy chắc chắn mất từ một bên cụ thể |
| Quét mã tài sản pallet rỗng | Nhận diện thiết bị tại điểm đọc | Đã nhận phần hàng của chuyến trước |
| Nhận container và ghi số niêm phong | Nhận thiết bị theo đợt sử dụng, tình trạng và hồ sơ tương ứng | Tất cả hàng con đã được nghiệm thu đủ và đúng |

Trong vận tải container, định danh thiết bị theo hệ thống ISO 6346/BIC có các thành phần phục vụ nhận diện container. Nó không thay thế định danh vận đơn hay danh sách hàng của một lần sử dụng. Số niêm phong cũng cần được theo dõi riêng với container. BA nên khảo sát đúng loại thiết bị của mạng đang làm, không giả định mọi vật chứa được gọi là “container” đều áp dụng cùng hệ thống đánh số. [BIC: Container Identification Number](https://www.bic-code.org/identification-number/).

Một sự kiện ở cấp cha có thể tạo thông tin **suy ra** cho hàng con khi đồng thời đáp ứng điều kiện đã thống nhất: quan hệ thành phần đúng phiên bản, còn hiệu lực, không có ngoại lệ và loại sự kiện được phép lan truyền. Dữ liệu cần giữ nguồn suy ra để người dùng không nhầm với lần quét kiểm trực tiếp từng kiện.

Ví dụ, nhận bao theo niêm phong có thể cập nhật “đến cơ sở theo bao” cho K01 theo chính sách của mạng. Không nên hiển thị cùng ý nghĩa với “nhân viên đã quét và kiểm K01 tại bàn mở bao”. Càng không được biến thành “đã giao K01 cho người nhận cuối”.

## 6. Quy tắc xử lý ngoại lệ khi gom hàng

### 6.1. Quét lặp và phát sinh mới

Thiết bị gửi lại cùng một sự kiện thêm K01 vào BAO-101 sau mất mạng không được làm số kiện tăng từ ba lên bốn. Cần định danh sự kiện hoặc thao tác để nhận biết bản gửi lại, thay vì chỉ dựa vào chuỗi mã kiện.

Tuy nhiên, hai lần đọc cùng mã không luôn là một sự kiện trùng: lần đầu có thể là nhận kiện, lần sau là tách khỏi bao. Phải xét loại thao tác, đối tượng, mốc xảy ra và liên kết giao dịch. Chặn mọi lần xuất hiện tiếp theo của mã kiện sẽ làm mất lịch sử thật.

### 6.2. Dữ liệu đến sai thứ tự

Sau khi BAO-101 đã được mở và K01 đã sang khu phát, một bản tin “đóng bao” cũ mới đến máy chủ. Không được gắn K01 trở lại bao theo thứ tự nhận bản tin. Cần xem thời điểm sự việc, phiên cấu hình, quan hệ nhân quả và các bằng chứng đã xác nhận.

Nếu bản tin cũ chứa thành phần mâu thuẫn, phải đưa vào xử lý đối chiếu thay vì âm thầm sửa toàn bộ lịch sử. Chưa đủ dữ kiện xác định thứ tự thì gắn tình trạng chờ xác minh và người xử lý.

### 6.3. Một kiện được thêm vào hai vật chứa

Hai thiết bị mất mạng cùng khai K02 vào hai bao khác nhau. Khi đồng bộ, hệ thống không được cộng K02 vào cả hai bao đã chốt, cũng không nên chọn bản tin nhận sau làm đúng một cách tùy tiện.

Quy tắc cần nêu rõ: chặn chốt cấu hình mâu thuẫn; giữ cả bằng chứng; kiểm tra lần xác nhận thực tế và thẩm quyền sửa; chỉ sau đối chiếu mới tạo cấu hình hiệu lực. Nếu người vận hành cần tiếp tục với phần hàng không tranh chấp, phạm vi được tiếp tục phải được tách và phê duyệt rõ.

### 6.4. Thiếu kiện hoặc sai niêm phong

Cần ghi riêng số lượng dự kiến, số lượng được xác nhận theo đơn vị gom và số lượng kiểm trực tiếp. Nhận một bao nhưng thiếu một kiện không được xóa bao để làm số lượng khớp. Nếu chưa đủ chứng cứ, chỉ kết luận có sai lệch ở bước đối chiếu, không tự quy kết bên gây mất hoặc số tiền phải bồi thường.

Niêm phong sai, mất hoặc có dấu hiệu bất thường phải đi nhánh xử lý của doanh nghiệp. BA định nghĩa ai được cho phép mở, phải ghi bằng chứng gì, hàng được giữ ở đâu và phần nào được phép đi tiếp; không tự đưa ra quy trình an ninh hay trách nhiệm pháp lý chung.

### 6.5. Vật chứa tái sử dụng còn liên kết cũ

Khi LONG-017 hoàn thành lượt hàng sáng, lần tải chiều phải có ngữ cảnh mới. Không được dùng việc quét LONG-017 lần nữa để cập nhật tất cả kiện của lượt sáng. Việc trả thiết bị rỗng và hoàn hàng của khách cũng là hai luồng khác nhau.

## 7. Ví dụ hoàn chỉnh: hai bao, một pallet, một lồng và một container

### 7.1. Dữ kiện và cấu hình nguồn

Kho A chuyển hàng đến cơ sở B để tiếp tục chia chọn và phát. Cấu hình đã chốt theo hồ sơ nguồn là sơ đồ ở mục 3:

| Đối tượng | Thành phần trực tiếp được ghi ở cấu hình chốt | Số kiện lá dự kiến |
|---|---|---:|
| BAO-101, phiên V1 | K01, K02, K03 | 3 |
| BAO-102, phiên V1 | K04, K05 | 2 |
| TAI-301, trên tài sản pallet TS-P09 | BAO-101, BAO-102, K06 | 6 |
| TAI-302, trong lồng LONG-017 | K07, K08 | 2 |
| Container CT-01, đợt U-91 | TAI-301, TAI-302 | 8 |

CT-01 ở đây là mã viết tắt nội bộ để đọc bài, không phải số container ISO 6346 hợp lệ. Tình huống giả định cách gom và phương tiện đã được bộ phận khai thác chấp thuận; bài chỉ phân tích danh tính, bằng chứng và điều kiện nghiệm thu.

K01 và K02 thuộc đơn DH-501, vận đơn VD-501. Chủ hàng cho phép giao từng kiện, phân bổ COD lần lượt **300.000 đồng** và **200.000 đồng**. K03–K08 thuộc các yêu cầu khác đã thanh toán, không thu COD trong tình huống. Ghép cùng container không làm các yêu cầu đó trở thành một vận đơn hay một khoản thu chung.

Chính sách của bài:

- Nhận đơn vị ngoài phải lưu phạm vi và hình thức kiểm; không coi là kiểm trực tiếp mọi kiện con.
- Chốt danh sách thành phần tạo một phiên bản tham chiếu được cho bàn giao.
- Tháo gom giữ lịch sử; chỉ kiện đã xác nhận mới được đi tiếp theo nhánh tương ứng.
- Giao khách chỉ được xác nhận theo đúng kiện, lần giao và POD hợp lệ.
- Thu COD, nộp tiền và đối soát là các mốc riêng.

### 7.2. Nhật ký và kết quả được phép ghi

| Mốc | Dữ kiện có bằng chứng | Kết quả nghiệp vụ | Không được làm |
|---|---|---|---|
| Ngày 1, xuất kho A | Hồ sơ xuất gắn CT-01/U-91, hai nhóm tải và các phiên danh sách | Lưu cấu hình nguồn cùng phạm vi bàn giao | Chỉ lưu “1 container = 8” mà bỏ danh tính kiện |
| Ngày 2, tiếp nhận tại B | B nhận CT-01/U-91 và ghi tình trạng ngoài, đối chiếu hồ sơ | Đã nhận thiết bị/đợt tải theo cách kiểm đã ghi | Đánh dấu tám kiện đã được kiểm trực tiếp |
| Dỡ tải | B xác nhận nhận TAI-301 và TAI-302 | Hai đơn vị tải đã được tiếp nhận | Cộng thêm hai vào số kiện thành mười |
| Mở và kiểm | BAO-101 thực thấy K01, K02, không thấy K03; BAO-102 có K04, K05; K06–K08 được kiểm đủ | Xác nhận bảy kiện thực thấy; mở sai lệch riêng cho K03 | Ghi K03 đã tới điểm phát chỉ vì nằm trên bảng kê nguồn |
| Tháo gom | K01, K02 sang khu phát theo xác nhận; cấu hình còn lại được xử lý theo từng thao tác | Đóng quan hệ đã tháo theo bằng chứng; giữ cấu hình lịch sử V1 | Xóa K03 khỏi bản gốc để che chênh lệch |
| Thiết bị gửi lại | Cùng sự kiện nhận BAO-101 được tải lên hai lần | Không nhân đôi bao hoặc bảy kiện kiểm thực tế | Coi hai bản tin là hai bao đã nhận |
| Bản tin đến muộn | Bản “chốt BAO-101/V1” ở nguồn đến sau thao tác tháo tại B | Gắn vào lịch sử và đối chiếu phiên, không đảo vị trí K01/K02 | Cho bao đã tháo trở lại trạng thái đang chứa các kiện đã đi tiếp |
| Lần giao LG-01 | Khách nhận K01, POD xác nhận K01; K02 chưa giao | K01 thành công, K02 còn mở; thu 300.000 đồng | Kết thúc VD-501 hoặc ghi thu đủ 500.000 đồng |
| Nộp tiền | Nhân viên nộp 290.000 đồng, quỹ xác nhận thực nhận | Khoản thu 300.000, thực nộp 290.000, lệch 10.000 chưa giải thích | Gọi 200.000 chưa thu của K02 là tiền bị mất |

Tại bước không thấy K03, hệ thống giữ **liên kết nguồn cuối cùng được ghi nhận** nhưng phải thể hiện đang có sai lệch chưa xác minh. Liên kết này không đồng nghĩa biết chắc K03 hiện nằm trong bao rỗng ở B. Không được tự bịa một sự kiện lấy K03 ra để làm cây chứa “sạch”. Hồ sơ sai lệch cần truy các bằng chứng nguồn, bàn giao và tiếp nhận để xác định thực tế.

### 7.3. Sản phẩm đầu ra của người phân tích

Một bảng kết quả sau các mốc trên có thể như sau:

| Phạm vi | Kết quả đã chứng minh | Phần việc còn mở | Chủ thể xử lý trong ví dụ |
|---|---|---|---|
| CT-01/U-91 | Được B tiếp nhận; tải đã được dỡ theo hồ sơ | Việc kết thúc đợt sử dụng/điều chuyển thiết bị theo quy trình | Điều phối thiết bị |
| TS-P09 và LONG-017 | Thiết bị có hồ sơ bàn giao và lịch sử sử dụng | Xác nhận rỗng, bên đang giữ và kế hoạch trả riêng | Quản lý thiết bị |
| K01, VD-501, LG-01 | Đã giao có POD, thực thu 300.000 đồng | Đối chiếu khoản thiếu nộp | Quỹ và bộ phận đối soát |
| K02, VD-501 | Đã kiểm tại B, chưa giao khách | Tổ chức lần giao phù hợp; còn phải thu 200.000 khi đủ điều kiện giao | Điều phối phát |
| K03 | Có trong cấu hình nguồn; không thấy ở lần mở kiểm tại B | Xác minh sai lệch, không khẳng định vị trí hoặc bên gây mất | Đầu mối tra soát A/B |
| K04–K08 | Đã kiểm thực tế tại B | Tiếp tục chia chọn và xử lý theo yêu cầu riêng | Bộ phận khai thác B |

Hồ sơ nghiệm thu không chỉ là bảng tổng hợp. Cần truy được mã sự kiện, bản danh sách liên quan, người xác nhận, kết quả kiểm trực tiếp hay suy ra và liên kết ngoại lệ. Nhờ vậy, khi tra soát sau này, người vận hành biết vì sao “nhận container” và “không thấy K03” không mâu thuẫn nhau.

### 7.4. Vì sao thiết kế như vậy?

1. **Tách định danh thiết bị khỏi đợt tải:** CT-01, TS-P09 và LONG-017 có thể dùng tiếp; hàng cũ không được kéo sang lượt sử dụng mới.
2. **Giữ cây thành phần có hiệu lực:** nhìn được tám kiện từ hai nhóm tải mà không cộng trùng cấp; truy được cấu hình nguồn ngay cả sau khi tháo.
3. **Phân mức bằng chứng:** nhận ngoài và kiểm trực tiếp là hai kết quả khác nhau; sai lệch K03 không bị che dưới trạng thái chung “đã nhận”.
4. **Tách kết quả giao và tiền:** thiếu nộp 10.000 là chênh lệch đối soát; 200.000 của K02 chưa giao chưa phải khoản đã thu bị thiếu.

Nhánh biên độc lập: nếu B nhận một bản tin sai khai K02 vừa thuộc BAO-101/V1 vừa thuộc BAO-109/V2 trong cùng khoảng hiệu lực, phải chặn xác nhận hai vị trí vật lý đồng thời và mở đối chiếu. Không cộng thêm K02 vào tổng kiện; cũng không sửa bản giao khách đã có POD của K01 để giải quyết một lỗi cấu hình chứa.

## 8. Bộ quy tắc và tiêu chí nghiệm thu mẫu

| Mã | Quy tắc | Tình huống nghiệm thu |
|---|---|---|
| GM-01 | Phân biệt vật chứa, thiết bị và đơn vị tải | Với pallet TS-P09 mang TAI-301, khi tải đã tháo thì lịch sử TAI-301 còn tra được, còn TS-P09 có thể ở trạng thái rỗng riêng |
| GM-02 | Chỉ dùng cấu hình đã chốt đúng phiên | Với bao có danh sách dự kiến chưa đủ, khi người dùng yêu cầu xuất thì hệ thống chặn hoặc đi ngoại lệ được duyệt, không tự xác nhận đủ |
| GM-03 | Không đếm trùng các cấp chứa | Với cây mẫu, khi xem số kiện lá thì kết quả là tám; khi xem nhóm tải trực tiếp của container thì kết quả là hai |
| GM-04 | Bản gửi lại không tạo tác động mới | Với cùng sự kiện nhận BAO-101 gửi hai lần, khi đồng bộ thì chỉ có một tác động nhận và lịch sử bản gửi được truy vết |
| GM-05 | Một sự kiện mới hợp lệ vẫn được giữ | Với K01 nhận rồi tách bao bằng hai sự kiện khác nhau, khi xử lý thì lưu cả hai, không loại lần tách vì trùng mã kiện |
| GM-06 | Tháo gom giữ lịch sử và phạm vi | Khi K01 rời bao có bằng chứng, cấu hình hiện tại phản ánh việc tháo; bản cấu hình đã dùng tại lần xuất trước vẫn truy được |
| GM-07 | Không lan truyền quá bằng chứng | Khi B chỉ nhận ngoài container, màn hình không hiển thị K03 đã được kiểm trực tiếp hoặc đã giao người nhận |
| GM-08 | Xử lý sai thứ tự theo sự việc | Khi bản chốt nguồn đến sau tháo gom tại đích, hệ thống không kéo K01 về bao cũ chỉ vì thời điểm nhận bản tin muộn hơn |
| GM-09 | Sai lệch có đầu mối xử lý | Khi thực kiểm bảy trong tám kiện, tạo hồ sơ thiếu K03 với bằng chứng và người xử lý; không sửa số dự kiến xuống bảy để đóng hồ sơ |
| GM-10 | COD không phát sinh từ việc gom | Khi ghép K01/K02 vào chung bao, không tạo khoản thu 500.000; chỉ ghi thu theo giao dịch hợp lệ của từng lần giao |

Các tiêu chí này là đầu ra phân tích có thể kiểm thử. Thực tế còn cần chốt quyền mở niêm phong, điều kiện đóng chuyến và phương án vận hành khi hệ thống không kết nối. Không áp dụng bảng mẫu thay cho thỏa thuận dịch vụ của doanh nghiệp.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Dùng cùng một trường “mã pallet” cho tài sản và tải | Quét pallet chiều làm dịch chuyển kiện của chuyến sáng | Tách định danh thiết bị, đợt tải và quan hệ sử dụng có hiệu lực |
| Ép mọi kiện đi qua đủ bao, lồng, pallet, container | Sinh đối tượng giả, buộc nhân viên nhập dữ liệu không tồn tại | Mô hình các loại đơn vị độc lập; chỉ tạo cạnh chứa khi có nghiệp vụ thật |
| Cộng số lượng ở mọi cấp | Nhận hai bao và năm kiện bị tính thành bảy kiện | Chọn đơn vị đo và cấp đếm rõ ràng; đếm tập kiện lá không lặp |
| Đồng nhất danh sách dự kiến với thực xếp | Kiện thiếu được báo đã rời kho | Tách trạng thái kế hoạch, xác nhận thực hiện và chốt cấu hình |
| Nhận bao là xác nhận mọi kiện nguyên vẹn | Tra soát thiếu/hỏng không có mức kiểm để đối chiếu | Lưu nhận theo niêm phong/bảng kê hay kiểm trực tiếp, cùng ngoại lệ |
| Xóa quan hệ cũ khi đổi bao | Không tái dựng được chuyến và lần bàn giao trước | Lưu sự kiện tách/thêm hoặc đính chính, không sửa mất dấu lịch sử |
| Dùng bản tin nhận sau cùng làm sự thật | Đồng bộ muộn làm kiện quay về bao đã tháo | Xét mốc sự việc, phiên cấu hình, bằng chứng và quan hệ sự kiện |
| Ghi một khoản COD cho cả bao | Thu trùng hoặc không biết tiền thuộc kiện/lần giao nào | Ghi tiền theo giao dịch giao nhận thích hợp; chỉ tổng hợp ở cấp bao để tra cứu |

## Bài thực hành

### Bài 1 — Đếm đúng đơn vị và chỉ ra phạm vi

Container nội bộ CT-20 có hai thành phần trực tiếp: pallet tải TAI-A và lồng tải TAI-B. TAI-A chứa bao B-A với K11, K12, K13 và kiện rời K14. TAI-B chứa K15, K16. Danh sách đều đã chốt, không có mã trùng.

Yêu cầu: lập bảng số thành phần trực tiếp ở từng cấp; xác định tổng kiện lá; chỉ ra vì sao quét hai tải không có nghĩa đã quét trực tiếp sáu kiện. Đề xuất hai cột bằng chứng cần có trên báo cáo nhận.

### Bài 2 — Chuyển kiện khi mất kết nối

Lúc 09:00, B-A/V1 đã được chốt chứa K21 và K22. Lúc 09:20, nhân viên có quyền tách K22 ra, xác nhận tại bàn tạm, rồi lúc 09:25 xác nhận đưa K22 vào B-B/V1. Thiết bị mất kết nối đến 10:00. Bản tách, bản thêm và bản chốt cũ được gửi tới máy chủ theo thứ tự: thêm lúc 09:25, chốt cũ lúc 09:00, tách lúc 09:20. Mỗi thao tác có mã sự kiện và thời điểm sự việc đáng tin cậy trong tình huống.

Yêu cầu: dựng lịch sử đúng; nêu vị trí đã xác nhận của K22 trong khoảng 09:20–09:25 và sau 09:25; chỉ ra điều phải kiểm trước khi áp bản thêm đến sớm, thay vì tạm xác nhận K22 ở hai bao. Viết một tiêu chí nghiệm thu cho bản gửi lại của thao tác tách.

### Bài 3 — Nhận ngoài, thiếu trong và tiền thu hộ

Điểm C nhận bao B-C còn niêm phong phù hợp, bảng kê chốt K31, K32, K33. Khi mở theo quyền được cấp, nhân viên chỉ thấy K31 và K32. K31/K32 thuộc cùng vận đơn được phép giao từng kiện; COD lần lượt 180.000 và 120.000 đồng. K31 sau đó giao thành công, POD và giao dịch thu xác nhận 180.000 đồng; K32 chưa giao. Quỹ nhận 170.000 đồng từ khoản thu K31, không có phí hoặc điều chỉnh nào được phê duyệt. Chưa đủ bằng chứng xác định nguyên nhân không thấy K33.

Yêu cầu: lập bảng kết quả bao, từng kiện và tiền; phân biệt số dự kiến, kiểm thực tế, đã giao, đã thu, đã nộp và chênh lệch; chỉ ra hai kết luận về K33 chưa được phép đưa ra. Đề xuất đầu ra tra soát mà không xóa dòng K33 khỏi bảng kê gốc.

### Bài 4 — Tái sử dụng lồng mà không kéo theo tải cũ

Lồng tài sản C-09 phục vụ hai lượt tại điểm D1 trong cùng ngày. G1 và G2 là mã lượt tải, không phải vật chứa trung gian; trong mô hình của bài, từng kiện liên kết chứa trực tiếp với C-09 kèm mã lượt. Các thao tác dưới đây đã được xác nhận bởi người có quyền; không có thao tác chuyển kiện nào khác:

| Thời điểm sự việc | Mã sự kiện | Dữ kiện |
|---|---|---|
| 08:00 | E41 | Chốt tải G1 gồm K41, K42 trong C-09 |
| 08:30 | E42 | D1 tiếp nhận C-09/G1 theo danh sách đã chốt; bản tin bị lưu trên thiết bị |
| 09:00 | E43 | D1 xác nhận lấy K41, K42 ra bàn D1-T, kết thúc G1 và xác nhận C-09 rỗng |
| 11:00 | E44 | Xác nhận K43 vào tải G2 mới của C-09; G2 chỉ có K43 |

Máy chủ đã ghi E41, E43 và E44. Lúc 11:05 máy chủ mới nhận E42; lúc 11:06 thiết bị gửi lại E44 với đúng mã và nội dung cũ. Điều phối có kế hoạch trả C-09 rỗng lúc 11:30, nhưng tại thời điểm chốt 11:10 chưa có bằng chứng lấy K43 ra hoặc bàn giao lồng rỗng. Các kiện đều không thu COD trong bài này.

Yêu cầu: lập bảng trạng thái tại 11:10 cho C-09, G1, G2 và ba kiện; nêu số kiện đang chứa trực tiếp trong C-09 và số kiện phân biệt của cả tình huống. Xác định tác động được phép của hai bản tin 11:05–11:06. Viết hai tiêu chí nghiệm thu: một cho bản gửi lại E44, một cho yêu cầu xác nhận trả lồng rỗng.

<details>
<summary>Đáp án gợi ý cho Bài 1–4</summary>

1. **Bài 1:** Bảng đếm cần phân biệt số thành phần trực tiếp và số kiện lá:

   | Đối tượng | Thành phần trực tiếp | Số trực tiếp | Số kiện lá phân biệt |
   |---|---|---:|---:|
   | CT-20 | TAI-A, TAI-B | 2 | 6 |
   | TAI-A | B-A, K14 | 2 | 4 |
   | B-A | K11, K12, K13 | 3 | 3 |
   | TAI-B | K15, K16 | 2 | 2 |

   Tập lá là K11–K16, tổng sáu kiện, không phải tổng tất cả các ô số. Hai cột bằng chứng nên là **đối tượng/cấp đã xác nhận** và **hình thức cùng nguồn kiểm**: nhận tải, suy ra theo danh sách hay kiểm kiện trực tiếp. Nhận hai tải không tạo ra sáu thao tác kiểm không hề thực hiện; mỗi kết luận phải giữ đúng mức bằng chứng.

2. Trình tự sự việc là chốt B-A/V1, tách K22 tới bàn tạm, rồi thêm vào B-B/V1. Trong khoảng giữa hai thao tác, vị trí được xác nhận là bàn tạm, không phải cả hai bao; sau 09:25 là B-B theo xác nhận. Bản thêm đến trước cần được đối chiếu/treo chờ điều kiện tiền nhiệm, kiểm xung đột và phiên cấu hình trước khi chốt hiệu lực. Với cùng mã sự kiện tách gửi lại, hệ thống chỉ kết thúc một quan hệ chứa, không tạo thêm lần tách hoặc làm giảm số kiện lần thứ hai.

3. **Bài 3:** Bảng kết quả không dùng một trạng thái “đã nhận” để thay mọi kết luận:

   | Phạm vi | Kết quả có bằng chứng | Điều cần giữ mở |
   |---|---|---|
   | B-C | Nhận ngoài theo niêm phong; dự kiến 3 kiện, thực kiểm 2 | Sai lệch K33 và đầu mối tra soát |
   | K31 | Đã kiểm, giao có POD, thu 180.000 đồng | Đối chiếu khoản tiền phải nộp |
   | K32 | Đã kiểm, chưa giao, chưa thu 120.000 đồng | Lần giao tiếp theo theo chính sách |
   | K33 | Có trên bảng kê nhưng không thấy khi mở | Chưa xác định vị trí hay nguyên nhân thiếu |
   | Tiền K31 | Đã thu 180.000, quỹ nhận 170.000 đồng | Thiếu nộp chưa giải thích 10.000 đồng |

   Không được khẳng định K33 đang tại C hoặc đã mất do một bên cụ thể. Khoản 120.000 chưa thu không phải tiền đã thu bị thiếu, vì K32 chưa giao. Hồ sơ tra soát giữ bảng kê ba kiện, biên bản mở/kiểm hai kiện, bằng chứng niêm phong, thời điểm và người xử lý; cập nhật kết quả khi có chứng cứ mới thay vì sửa xóa dữ liệu nguồn.

4. **Bài 4:** Trạng thái phải gắn đợt tải, không gắn toàn bộ hàng trong lịch sử vào mã tài sản:

   | Phạm vi tại 11:10 | Kết quả |
   |---|---|
   | C-09 | Đang mang G2 tại D1; chưa đủ điều kiện xác nhận trả rỗng |
   | G1 | Đã kết thúc lúc 09:00; danh sách K41, K42 còn trong lịch sử |
   | G2 | Đang có K43, một kiện được xác nhận |
   | K41, K42 | Đã được lấy ra tại bàn D1-T; không có bằng chứng di chuyển tiếp |
   | K43 | Thuộc G2 trong C-09; bản gửi lại không tạo kiện thứ hai |

   Theo mô hình đã chốt trong đề, C-09 đang chứa trực tiếp **một kiện K43**, thuộc lượt G2. Cả tình huống có ba kiện phân biệt: K41, K42, K43; G1/G2 không được tính là kiện. E42 chỉ bổ sung lịch sử tiếp nhận G1 lúc 08:30; không mở lại G1 hay kéo K41/K42 vào lồng hiện tại. E44 gửi lại chỉ bổ sung dấu vết tiếp nhận, không thêm thành phần hay tăng số kiện. Tiêu chí thứ nhất: **Given** E44 đã áp dụng, **When** gửi lại E44 cùng nội dung, **Then** G2 vẫn chỉ có K43 một lần. Tiêu chí thứ hai: **Given** G2 chưa được tháo và chưa có bằng chứng bàn giao rỗng, **When** yêu cầu xác nhận trả rỗng từ kế hoạch 11:30, **Then** không ghi trả rỗng thành công, phải chờ hoàn thành điều kiện hoặc xử lý ngoại lệ được phê duyệt. Kế hoạch không chứng minh thao tác đã xảy ra.

</details>

## 9. Những câu hỏi cần chốt với vận hành

- Cùng tên “bao” hoặc “pallet”, doanh nghiệp đang nói về thiết bị hay đơn vị tải trong giao dịch nào?
- Những cấp gom nào được dùng thật; trường hợp nào được phép trộn tuyến hoặc tách một phần?
- Ai có quyền xác nhận chứa, chốt danh sách, mở niêm phong, tháo gom và đính chính bản ghi sai?
- Tại mỗi bàn giao, bên nhận kiểm cấp ngoài, kiểm niêm phong hay kiểm trực tiếp từng kiện?
- Khi đọc mã cha, thông tin nào được phép suy ra cho hàng con, và nhãn hiển thị nguồn suy ra là gì?
- Có thể xác định danh sách thành phần tại một lần bàn giao trong quá khứ không?
- Tranh chấp một kiện thuộc hai bao, thiếu hàng hoặc dữ liệu đến muộn do ai nhận xử lý?
- Thiết bị rỗng được trả theo luồng nào, có tách khỏi hoàn hàng và đối soát COD không?

Các câu trả lời cần đi vào quy tắc chuyển trạng thái, trường dữ liệu, quyền thao tác và tiêu chí nghiệm thu. Không chỉ ghi vào một trang mô tả tổng quan rồi để phần mềm suy diễn trong lúc triển khai.

## Câu hỏi tự kiểm tra

1. Vì sao cùng là một chiếc bao nhưng trong giao dịch này nó là kiện gửi, còn trong giao dịch khác lại là đơn vị gom?
2. SSCC và GRAI giúp phân biệt hai đối tượng nghiệp vụ nào khi dùng pallet tái sử dụng?
3. Khi nhận container còn niêm phong phù hợp, dữ liệu nào cần có trước khi cho phép suy thông tin “đến cơ sở” xuống các kiện con?
4. Vì sao phải phân biệt đính chính dòng thành phần bị nhập sai với sự kiện tách kiện đã thực sự nằm trong bao?
5. Nếu một kiện có cùng lúc hai quan hệ chứa trực tiếp đã xác nhận ở hai bao khác nhau, có thể xử lý bằng cách lấy bản tin nhận sau làm đúng không?
6. Tại sao COD không được ghi nhận là đã thu chỉ vì hai kiện được gom cùng một bao hoặc container?

<details>
<summary>Đáp án gợi ý cho Câu hỏi 1–6</summary>

1. Cấp quản lý do vai trò trong dịch vụ quyết định, không do hình dạng bao bì. Bao chứa sản phẩm của khách có thể được nhận và giao riêng như một kiện; bao gom có danh sách nhiều kiện cần được bảo toàn danh tính. Nếu chỉ nhìn tên “bao”, hệ thống sẽ đếm và lan truyền trạng thái sai phạm vi.
2. SSCC nhận diện đơn vị logistics của phần hàng đang được xử lý; GRAI nhận diện tài sản quay vòng. Phân biệt chúng giúp theo dõi pallet rỗng và tải hàng của từng lượt riêng, không kéo hàng của lượt trước vào lượt sau. Khi không dùng GS1, mô hình mã nội bộ vẫn cần giữ ranh giới đó.
3. Cần biết đúng đợt sử dụng, danh sách thành phần và phiên có hiệu lực, phạm vi kiểm, ngoại lệ đang mở và quy tắc cho phép suy theo loại sự kiện. Phải giữ nguồn “suy từ container/bảng kê” thay vì gọi đó là kiểm trực tiếp; nhận ngoài không đủ chứng minh từng kiện nguyên vẹn hoặc đã giao khách.
4. Đính chính nói rằng bản ghi trước không phản ánh thực tế; tách kiện nói rằng hàng đã từng ở đó rồi mới rời đi. Nhầm hai nghiệp vụ sẽ làm lịch sử bàn giao và điểm nhận giữ không còn tái dựng đúng được. Cả hai đều cần bằng chứng và người xác nhận, nhưng hiệu lực nghiệp vụ khác nhau.
5. Không. Thứ tự máy chủ nhận không chứng minh thứ tự di chuyển hay sự đúng đắn của xác nhận. Phải giữ cả hai bằng chứng, chặn cấu hình mâu thuẫn, đối chiếu thời điểm sự việc, phiên và thẩm quyền; chỉ sau xác minh mới chốt quan hệ hiệu lực.
6. Gom chỉ xác nhận quan hệ tổ chức hàng, không xác nhận người nhận đã thanh toán. COD phải gắn giao dịch thu, kiện/lần giao và điều kiện dịch vụ phù hợp; nếu ghi theo bao sẽ dễ thu trùng hoặc không xác định được phần tiền thuộc kiện nào khi chỉ giao một phần.

</details>

## Checklist nghiệm thu

- [ ] Mỗi mã được gắn rõ loại đối tượng: kiện, vật chứa/tài sản, đơn vị tải hay nhóm kế hoạch.
- [ ] Tải hàng của từng lượt được liên kết với thiết bị dùng lại mà không trộn danh sách các lượt.
- [ ] Danh sách thành phần có phiên, hiệu lực và trạng thái kế hoạch/thực xác nhận phân biệt được.
- [ ] Báo cáo ghi rõ cấp đếm; tập kiện lá không bị cộng trùng với bao, tải hoặc container.
- [ ] Mỗi bàn giao truy được đối tượng, bên xác nhận, thời điểm và mức bằng chứng kiểm.
- [ ] Thông tin suy ra từ cấp cha được gắn nguồn và không được trình bày như quét kiểm trực tiếp.
- [ ] Tách, tháo và đính chính có lịch sử riêng; cấu hình của các lần bàn giao cũ còn truy được.
- [ ] Gửi lại cùng sự kiện không tăng số kiện; bản tin muộn không mở lại cấu hình đã kết thúc.
- [ ] Xung đột chứa, thiếu kiện hoặc sai niêm phong có hồ sơ ngoại lệ và đầu mối xử lý; không tự xóa sai lệch.
- [ ] Trả thiết bị rỗng, giao hàng/POD và thu–nộp–đối soát COD có điều kiện nghiệm thu độc lập.

## 10. Ghi nhớ

Kiện là đối tượng hàng cần được bảo toàn danh tính; bao, lồng, pallet và container là các cách tổ chức hoặc chứa hàng có thể mang thêm vòng đời thiết bị. Chúng không tạo thành một thang cấp cố định. Quan hệ gom phải có phạm vi, phiên bản, hiệu lực và bằng chứng; kết quả ở cấp ngoài không mặc nhiên chứng minh mọi kết quả ở cấp trong.

Một mô hình tốt cho phép trả lời đồng thời: **đang chứa gì, theo cấu hình nào, ai đã xác nhận ở cấp nào, phần nào có ngoại lệ và ai phải làm gì tiếp**. Giữ riêng quan hệ đơn–kiện–vận đơn–lần giao, giao nhận thiết bị, POD và COD để việc gom hàng giúp vận hành nhanh hơn mà không làm mất dấu vết.

## Tài liệu tham khảo

- [GS1 — What is a Logistics unit and how is it identified?](https://support.gs1.org/support/solutions/articles/43000734289-what-is-a-logistics-unit-and-how-is-it-identified-): đối chiếu khái niệm đơn vị logistics và việc dùng định danh để nối đơn vị vật lý với thông tin liên quan.
- [GS1 — The main use of GRAI in GS1 Transport & Logistics](https://support.gs1.org/support/solutions/articles/43000734292-what-is-the-main-use-of-global-returnable-asset-identifier-grai-in-gs1-transport-logistics-): tra cứu phạm vi định danh tài sản quay vòng, giúp tách thiết bị dùng lại khỏi tải hàng của từng lượt.
- [BIC — Container Identification Number](https://www.bic-code.org/identification-number/): tra cứu hệ thống nhận diện container; không dùng số thiết bị để thay vận đơn, danh sách thành phần hoặc số niêm phong.
