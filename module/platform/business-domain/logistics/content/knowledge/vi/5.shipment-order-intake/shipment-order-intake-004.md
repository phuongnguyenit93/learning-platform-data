# Kiểm tra địa chỉ, số liên hệ, tọa độ và hướng dẫn tiếp cận

> Một địa chỉ đủ thành phần chưa chắc đã chỉ đúng cổng giao hàng, còn một số điện thoại đúng định dạng chưa chứng minh đã liên lạc được hoặc người nghe có quyền nhận kiện. Kiểm tra đầu vào phải tạo ra một điểm lấy/giao có thể thực hiện, nêu rõ phần đã xác minh, phần còn thiếu và người phải giải quyết trước khi điều phối.

## Mục tiêu học tập

- Phân biệt địa chỉ đủ cấu trúc, điểm đã được xác minh và điều kiện thực hiện được một công đoạn lấy/giao.
- Kiểm chứng vai trò, khả năng liên hệ và quyền chỉ dẫn mà không suy quyền từ số điện thoại đúng định dạng.
- Đối chiếu tọa độ, cổng vào, điểm bàn giao, phương tiện và khung tiếp nhận để chỉ ra mâu thuẫn cần xử lý.
- Thiết kế hồ sơ chỉ dẫn có phiên bản và phạm vi đến từng kiện/lần giao, kể cả khi thiết bị mất kết nối hoặc gửi dữ liệu cũ.
- Lập đầu ra nghiệm thu tách kết quả hàng, POD, khoản COD đã thu và chênh lệch tiền nộp.

Bài học tập trung vào nghiệp vụ tiếp nhận yêu cầu logistics. Không hướng dẫn xây dựng bản đồ hay lựa chọn nhà cung cấp định vị; công nghệ chỉ được xét theo ảnh hưởng đến nhận hàng, phân tuyến, bàn giao và giao cuối. Toàn bộ mã, địa danh, khoảng cách, thời gian, số tiền và chính sách tình huống là giả định. Không sử dụng các điểm minh họa để đi giao thực tế.

## 1. Bốn lớp dữ liệu cần được kiểm riêng rồi đối chiếu

Một bản ghi “địa chỉ giao” thường chứa bốn lớp khác nhau:

| Lớp | Câu hỏi nghiệp vụ | Bằng chứng có thể dùng | Không được suy ra chỉ từ lớp này |
|---|---|---|---|
| Địa chỉ bằng chữ | Cần đến cơ sở, tòa, tầng hoặc đơn vị nào? | Khai báo của người có quyền, kết quả xác nhận và dữ liệu địa chỉ đối chiếu | Có tuyến phù hợp, có người nhận hoặc hàng đã giao |
| Liên hệ | Liên lạc với ai, theo vai trò nào và bằng cách nào? | Số do khách cung cấp, lịch sử xác nhận, kênh liên hệ đã thống nhất | Người nghe được phép đổi địa chỉ hoặc ký nhận |
| Tọa độ | Điểm được đánh dấu đại diện cho vị trí gì? | Điểm do khách xác nhận, nguồn định vị, lần khảo sát hoặc đối chiếu hiện trường | Đây là cổng xe vào, điểm đỗ hợp lệ hoặc điểm bàn giao cuối |
| Hướng dẫn tiếp cận | Từ đường đến chỗ bàn giao phải làm gì? | Quy trình cơ sở, hướng dẫn được xác minh, điều kiện ra vào | Mọi phương tiện hoặc mọi loại hàng đều được vào |

Chỉ kiểm từng trường riêng lẻ sẽ bỏ qua mâu thuẫn giữa các lớp. Ví dụ: tên tòa nhà đúng, số người nhận đúng, nhưng điểm ghim ở cổng khách bộ hành trong khi xe giao phải vào cổng hậu cần phía sau. Khi đó, “đã xác thực địa chỉ” không đủ để phát lệnh cho xe tải.

Cần xác định cả **mục đích sử dụng**. Điểm lấy tại kho nguồn, điểm giao tại nhà khách, điểm nhận tại quầy và địa chỉ hoàn có thể khác nhau. Số người đặt hàng, người mở cổng kho và người nhận cuối cũng không mặc nhiên là một người.

Đơn hàng diễn tả nhu cầu; kiện là đơn vị vật lý; vận đơn gom phạm vi dịch vụ; lần giao là một lượt thực hiện cụ thể. Địa chỉ và liên hệ phải gắn được với vai trò cùng phạm vi đó. Sửa điểm giao của một kiện không tự thay điểm hoàn, không tự chuyển các kiện đã giao và không tạo một lần giao mới chỉ vì có bản tin cập nhật.

## 2. Thu thập và kiểm địa chỉ mà không làm mất lời khai gốc

### 2.1. Giữ riêng dữ liệu gốc, đề xuất chuẩn hóa và dữ liệu đã chấp nhận

Ba bản có mục đích khác nhau:

- **Dữ liệu gốc:** nguyên nội dung nguồn gửi, thời điểm, nguồn/kênh, mã yêu cầu và phiên bản. Giữ để giải thích khách đã cung cấp gì.
- **Đề xuất chuẩn hóa:** tách thành phần, sửa cách viết hoặc gợi ý địa chỉ có thể khớp. Đây là đề nghị, chưa phải chỉ dẫn giao mới.
- **Dữ liệu có hiệu lực:** bản đã được xác minh và chấp nhận theo quyền quyết định của dịch vụ; dùng cho phân tuyến hoặc lập lần giao.

Không thay câu “khu B, cổng số 2” bằng tên một điểm bản đồ gần nhất rồi bỏ bản gốc. Hai mô tả có thể nói về hai cổng của cùng cơ sở. Cũng không tự bỏ số nhà phụ, mã căn, tầng hoặc tên người/bộ phận vì công cụ chuẩn hóa không nhận diện được.

Định dạng thành phần phải theo quốc gia và ngữ cảnh giao. Không ép mọi địa chỉ vào một mẫu duy nhất hoặc mặc định mọi vùng có cùng hệ thống mã bưu chính. UPU cung cấp tài liệu về cấu trúc địa chỉ theo quốc gia để đối chiếu khi cần; đây không phải bằng chứng về quyền vào một cơ sở cụ thể. [UPU — Addressing Solutions](https://www.upu.int/en/Postal-Solutions/Programmes-Services/Addressing-Solutions)

### 2.2. Phân biệt đủ cấu trúc, xác định được vị trí và thực hiện được dịch vụ

Một quy trình kiểm địa chỉ có thể ghi kết quả theo từng câu hỏi:

| Câu hỏi kiểm | Ví dụ đạt | Ví dụ chưa đạt | Hành động phù hợp |
|---|---|---|---|
| Có đủ thành phần cần cho lần lấy/giao này? | Cơ sở, tòa, khu nhận, người/bộ phận nhận được xác định | Chỉ có tên khu công nghiệp | Yêu cầu bổ sung thành phần thiếu, không tự đoán |
| Các thành phần có cùng chỉ về một nơi? | Tên cơ sở và khu nhận được đối chiếu thống nhất | Tên đường của điểm khác với phần mô tả | Tạo hồ sơ mâu thuẫn, giữ cả hai dữ kiện |
| Độ chi tiết đáp ứng công đoạn? | Đã có đúng cổng nhận hàng cho bước điều phối xe | Chỉ định vị đến phường hoặc khu vực | Không coi kết quả vùng là điểm bàn giao |
| Nằm trong phạm vi dịch vụ và khả năng hiện tại? | Tuyến, loại xe, hàng và khung nhận phù hợp | Đúng địa chỉ nhưng cơ sở không nhận loại xe được điều | Chọn phương án được duyệt hoặc từ chối phần chưa đáp ứng |
| Có người chịu trách nhiệm xác minh phần còn mở? | Nhân viên tiếp nhận được giao hạn phản hồi | Treo nhãn “địa chỉ lỗi” không có chủ thể | Giao việc và mốc chuyển cấp cụ thể |

Không phải mọi thành phần chưa xác nhận đều buộc hủy đơn, cũng không phải công cụ báo tốt thì được bỏ qua kiểm vận hành. Cần quy định **cổng nào bị chặn**: có thể lưu nháp để giữ yêu cầu, nhưng chưa cho phân tuyến hoặc chưa cho bàn giao kiện. Các cổng khác nhau có mức dữ liệu cần thiết khác nhau.

Nếu dùng dịch vụ kiểm địa chỉ, phải đọc độ chi tiết và những thành phần còn thiếu/chưa được xác nhận, thay vì chỉ xem một nhãn chung. Tài liệu Google minh họa rằng xác nhận đến mức tòa nhà không đồng nghĩa biết vị trí cụ thể của căn hộ trong khu nhà. Đây là giới hạn của tín hiệu xác minh, không phải quy tắc bắt buộc phải dùng một sản phẩm nào. [Google — Understand a basic address validation response](https://developers.google.com/maps/documentation/address-validation/understand-response)

### 2.3. Hạn chế việc xác minh lại không cần thiết

Dữ liệu đã được xác nhận có thể tái sử dụng khi phạm vi, địa điểm, vai trò và điều kiện còn phù hợp. Tuy nhiên cần xét lại nếu có thay đổi đáng kể: đổi kho, đổi cổng, đóng đường, chuyển từ xe máy sang xe tải, hàng cần bốc dỡ riêng hoặc thay người được quyền nhận.

Việc đổi tên hành chính hay cách viết không tự chứng minh điểm vật lý đã đổi. Ngược lại, cùng chuỗi địa chỉ nhưng khách chuyển điểm bàn giao sang cổng khác có thể làm thay đổi tuyến tiếp cận. Kết quả xác minh phải ghi rõ nó xác nhận **điều gì**, không chỉ lưu ngày “đã kiểm”.

## 3. Kiểm số liên hệ theo vai trò, khả năng liên lạc và quyền chỉ dẫn

Một số liên hệ nên có tối thiểu các thuộc tính nghiệp vụ sau, tùy dịch vụ:

| Thuộc tính | Ý nghĩa cần làm rõ |
|---|---|
| Vai trò | Người gửi, người mở kho, người nhận, bộ phận bảo vệ hoặc người được chỉ định nhận thay |
| Phạm vi | Yêu cầu/kiện/địa điểm/lần giao nào được dùng số này |
| Số gốc và dạng chuẩn hóa | Giữ dữ liệu gốc; xác định ngữ cảnh quốc gia khi chuyển cách ghi |
| Kênh và thời gian liên hệ phù hợp | Gọi thoại, nhắn theo kênh được thỏa thuận, số máy lẻ hoặc khung làm việc |
| Kết quả kiểm | Thiếu, sai cấu trúc, chưa gọi được, đã liên hệ nhưng chưa xác nhận đủ hoặc đã xác nhận nội dung cụ thể |
| Nguồn và hiệu lực | Ai cung cấp, đã xác nhận khi nào, có bị thay thế hay thu hồi không |

Không xử lý điện thoại như số dùng để tính toán. Số 0 đầu, tiền tố quốc tế và máy lẻ không được tùy tiện cắt hoặc ghép. Một số có vẻ nội địa mà thiếu quốc gia cần được giải thích trong ngữ cảnh nguồn, không đoán rồi ghi đè.

Có ít nhất bốn kết quả khác nhau:

1. **Đúng cấu trúc:** hình thức nằm trong phạm vi kiểm được; chưa nói đến kết nối thực tế.
2. **Đã liên lạc được:** một người hoặc hệ thống đã trả lời; chưa chắc là người dự kiến.
3. **Đã xác minh vai trò:** xác định người trả lời liên quan thế nào đến điểm giao.
4. **Đã chấp nhận chỉ dẫn cụ thể:** chỉ dẫn đổi điểm/nhận thay có đúng thẩm quyền, phạm vi và thời gian hiệu lực.

Tài liệu libphonenumber nêu rõ không dùng thư viện này để kết luận số hiện đang được cấp cho người cụ thể hoặc có thể liên lạc. Tín hiệu đúng định dạng chỉ giải quyết một phần bài toán. [Google libphonenumber — FAQ](https://github.com/google/libphonenumber/blob/master/FAQ.md)

Một cuộc gọi không được bắt máy không đủ để kết luận địa chỉ sai. Cần lưu kết quả liên hệ, thời điểm và phương án kế tiếp theo dịch vụ; không tự tăng “số lần giao” vì gọi lại. Nếu nhân viên chưa đến điểm hoặc chưa thực hiện điều kiện xác định một lần giao, hồ sơ liên hệ vẫn chỉ là hồ sơ liên hệ.

Người ở đầu dây nói “cứ đưa cho bảo vệ” cũng chưa đủ để xác nhận bảo vệ có quyền nhận COD hoặc ký cho mọi kiện. Cần kiểm chỉ dẫn nhận thay, khả năng thu tiền, phạm vi kiện và bằng chứng cần lưu. Không thu thập hoặc đưa giấy tờ, số cá nhân, mã ra vào hay ghi âm vào bảng chia sẻ rộng nếu công việc không cần. Bản giao việc cho đối tác chỉ nên có thông tin cần cho đúng công đoạn.

## 4. Kiểm tọa độ theo nguồn, độ chi tiết và ý nghĩa điểm

### 4.1. Một cặp số chưa phải một điểm giao được chấp thuận

Nếu dùng vĩ độ/kinh độ WGS84 dạng độ thập phân, cần ghi rõ quy ước và thứ tự. Vĩ độ nằm trong khoảng −90 đến 90; kinh độ từ −180 đến 180. Chuỗi `106.69, 10.77` không hợp lệ nếu trường đầu là vĩ độ, nhưng việc vượt khoảng chỉ là một lỗi dễ phát hiện; nhiều cặp đảo thứ tự vẫn có thể nằm trong các khoảng hợp lệ và đưa xe đến vị trí sai.

Cặp số `10.77, 106.69` ở đây chỉ minh họa cách ghi, không xác định điểm lấy hoặc giao của bất kỳ đơn nào. Trong dữ liệu thực, không làm tròn hoặc sửa thứ tự dựa vào suy đoán rồi coi là đã xác nhận.

Phải biết điểm là:

- tâm khu vực, tâm tòa nhà hay một địa chỉ xấp xỉ;
- vị trí điện thoại vào thời điểm người dùng gửi;
- điểm khách tự ghim;
- cổng phương tiện vào;
- khu dỡ hàng hoặc bàn giao;
- điểm đỗ chờ, khác với nơi hàng được nhận.

Cùng cơ sở có thể cần nhiều điểm theo vai trò. Không bắt buộc nhét cổng vào và bàn giao trong nhà vào một tọa độ duy nhất. Nếu điểm bản đồ nằm giữa tòa nhà, người vận hành vẫn cần đường tiếp cận và cổng hợp lệ.

### 4.2. Đối chiếu tọa độ với địa chỉ và điều kiện vận hành

Không thể dùng một ngưỡng khoảng cách chung để quyết định mọi trường hợp. Chênh 150 m có thể là hai cổng của cùng nhà máy, nhưng cũng có thể là hai cơ sở khác nhau. Trên hai bờ sông hoặc đường có dải phân cách, khoảng cách thẳng ngắn vẫn không chứng minh cùng đường vào.

Kết quả đối chiếu nên nêu:

- nguồn, thời điểm và mức độ tin cậy được khai báo của điểm;
- vị trí chữ và điểm ghim có mâu thuẫn nào;
- người xác nhận điểm đại diện cho cổng/khu nào;
- phương tiện và điều kiện nhận hàng đã đối chiếu;
- còn cần xác minh trực tiếp hay có phương án thay thế được duyệt.

Một điểm mới do thiết bị gửi khi xe đang đứng ở quán ăn không được tự thay điểm giao có hiệu lực. Tương tự, việc xe đi gần điểm ghim hoặc một bản quét có tọa độ gần cơ sở không chứng minh kiện đã được bên nhận chấp nhận. Vị trí hỗ trợ giải thích sự kiện, không thay POD và hồ sơ bàn giao.

## 5. Biến hướng dẫn tiếp cận thành điều kiện công việc rõ ràng

“Hẻm nhỏ, gọi trước” chỉ là lời gợi ý chưa đủ để điều phối. Cần hỏi phần nào ảnh hưởng đến công việc:

| Nhóm điều kiện | Cần làm rõ | Hệ quả nếu thiếu |
|---|---|---|
| Điểm vào | Cổng nào dành cho xe giao; có khác cổng khách không | Chọn sai đường hoặc đến nơi nhưng không vào được |
| Loại phương tiện | Giới hạn theo quy định cơ sở; phương án chuyển tải nếu có | Xe được phân công không thực hiện được công đoạn |
| Thời gian | Khung tiếp nhận, giờ đóng cổng, lịch hẹn, có cần đăng ký trước không | Đến đúng địa chỉ nhưng ngoài khả năng nhận |
| Đăng ký và người phối hợp | Ai xác nhận lịch, ai mở cổng, kênh liên hệ khi đến | Nhân viên đứng chờ không biết ai phải xử lý |
| Bốc dỡ và điểm bàn giao | Tại cửa, khu dỡ hàng, quầy hay tầng cụ thể; ai phụ trách phần di chuyển | Tranh cãi về phần việc nằm ngoài dịch vụ |
| Hàng đặc thù | Yêu cầu bố trí người/thiết bị nhận, vùng tiếp nhận thích hợp | Không thể nghiệm thu dù xe và hàng đã đến |
| Phương án khi không vào được | Điểm chờ, liên hệ hỗ trợ, thẩm quyền đổi điểm hoặc hẹn lại | Tự để hàng, tự giao cho người không được chỉ định |

Chỉ dẫn không được trở thành quyền vượt quy định ra vào. Không hướng dẫn nhân viên lách cổng, sử dụng mã ra vào không được cấp hoặc để kiện ở chỗ không được chấp thuận. Nếu điều kiện cơ sở không phù hợp phạm vi dịch vụ, phải đưa ra phương án rõ để người có quyền chấp thuận: đổi loại xe, điểm bàn giao, thời gian hoặc sản phẩm dịch vụ.

Cũng cần phân biệt **không tiếp cận được**, **không liên lạc được**, **khách vắng mặt**, **người nhận từ chối** và **địa chỉ chưa xác minh**. Các nguyên nhân có hướng xử lý khác nhau; không gom hết thành “khách không nhận” để đẩy trách nhiệm cho người nhận.

## 6. Cổng xác minh, phiên bản và thay đổi giữa hành trình

Một luồng tiếp nhận có thể dùng mô hình sau. Đây là phương án nghiệp vụ minh họa, không phải trạng thái bắt buộc chung của mọi nhà vận chuyển.

```mermaid
flowchart TD
    A["Nhận địa chỉ, liên hệ và nguồn khai"] --> B["Tách mục đích lấy, giao hoặc hoàn"]
    B --> C["Kiểm thành phần và ngữ cảnh liên hệ"]
    C --> D["Đối chiếu điểm ghim với vị trí bằng chữ"]
    D --> E["Kiểm cổng, phương tiện và giờ tiếp nhận"]
    E --> F{"Đủ điều kiện cho công đoạn sắp làm?"}
    F -->|Chưa| G["Ghi thiếu hoặc mâu thuẫn và giao người xác minh"]
    G --> C
    F -->|Đủ| H["Chấp nhận phiên bản và phạm vi áp dụng"]
    H --> I["Điều phối đúng bản có hiệu lực"]
    I --> J["Thực hiện và thu bằng chứng bàn giao"]
    I --> K["Có thay đổi: kiểm quyền và tác động"]
    K --> H
    J --> L["Đối chiếu kết quả kiện, lần giao và COD riêng"]
```

Lưu được một yêu cầu không có nghĩa đã nhận hàng vật lý. Gợi ý địa chỉ đã được tạo không có nghĩa khách chấp thuận chuyển điểm. Bản hướng dẫn được tải xuống máy cũng không chứng minh nhân viên đã biết hoặc đã thực hiện thay đổi.

Khi thay đổi sau nhận giữ, hồ sơ cần ghi:

| Nội dung | Câu hỏi phải trả lời |
|---|---|
| Phạm vi | Đổi cho kiện/lần giao nào, có ảnh hưởng kiện khác không? |
| Người đề nghị và người duyệt | Có quyền thay đổi điểm/khung nhận theo dịch vụ không? |
| Bản cũ và bản mới | Điều gì thay đổi, từ lúc nào, có bản tin cũ đang chờ đồng bộ không? |
| Tình trạng thực tế | Kiện đang do ai giữ; đã lên chuyến hoặc đã giao chưa? |
| Tác động | Cần đổi tuyến, thu hồi nhiệm vụ, đổi phí/khung cam kết hoặc cách thu COD không? |
| Xác nhận thực thi | Bên đang giữ và người thực hiện đã nhận/chấp nhận bản nào? |
| Ngoại lệ | Nếu chưa nhận được bản mới, tạm giữ ở đâu và ai quyết định tiếp? |

Bản tin thay đổi gửi lại phải nối vào cùng yêu cầu sửa, không tạo vô hạn phiên bản mới hoặc nhiều nhiệm vụ giao. Bản cũ đến muộn không được ghi đè chỉ dẫn mới đã chấp nhận. Nếu hai nguồn có thẩm quyền khác nhau đưa chỉ dẫn xung đột, không tự chọn theo giờ máy chủ nhận; ghi phần mâu thuẫn và chuyển người có quyền giải quyết.

## 7. Ví dụ hoàn chỉnh: đúng tòa nhà nhưng sai cổng giao

### 7.1. Dữ kiện và chính sách giả định

Đơn `DH-4204` gồm hai kiện `K-A`, `K-B`, vận đơn `VD-4204`. Đích khai là “Cơ sở M, tòa M2, quầy tiếp nhận tầng 1”. Tổng COD 700.000 đồng, phân bổ A 250.000 đồng, B 450.000 đồng. Dịch vụ cho phép giao riêng theo kiện; không cho người giao tự thu toàn bộ COD khi chỉ giao A.

Cơ sở và điểm trong tình huống đều giả định:

- Điểm ghim `P-CONG-KHACH` ở cổng bộ hành; khu dỡ hàng là `P-CONG-HANG`, cách 220 m theo sơ đồ cơ sở.
- Số `LH-1` do người đặt cung cấp là đầu mối đặt hàng, không phải số bảo vệ. Không ghi số điện thoại thật trong bài.
- Cổng nhận hàng chỉ tiếp nhận xe đã đăng ký từ 09:00 đến 11:00 ngày D; người phối hợp là `LH-2` của bộ phận tiếp nhận.
- Chỉ dẫn “bảo vệ ký thay” chưa có chấp thuận. Trong ví dụ, chỉ `LH-2` được xác nhận nhận kiện và thanh toán COD tại quầy.
- Đổi sang điểm nhận khác phải được người gửi có quyền duyệt; chưa duyệt thì không tự thay địa chỉ giao.

### 7.2. Nhật ký xác minh và thực hiện

| Mốc | Dữ kiện/bằng chứng | Quyết định đúng phạm vi |
|---|---|---|
| D−1, 15:00 | Nguồn gửi bản V1 có địa chỉ, LH-1, điểm ghim cổng khách, ghi chú “giao giờ hành chính” | Lưu yêu cầu, đánh dấu cần xác minh giờ/cổng; chưa đủ điều kiện điều phối xe |
| D−1, 15:20 | LH-1 xác nhận cơ sở và giới thiệu LH-2; LH-2 xác nhận cổng hàng, khung 09:00–11:00 và thủ tục đăng ký | Lập đề xuất V2, giữ V1; xác minh được điều kiện tiếp cận, không tự bổ sung quyền bảo vệ nhận thay |
| D−1, 16:00 | Người có quyền của bên gửi chấp nhận V2 cho A và B; tuyến xác nhận có xe phù hợp, đăng ký được ghi nhận | V2 trở thành bản dùng cho điều phối; điểm ghim cổng khách vẫn giữ ở lịch sử nguồn |
| D, 09:10 | Điểm phát bàn giao hai kiện cho nhân viên, nhiệm vụ giao tham chiếu V2 | Mở lần giao `LG-01`, bên giữ A/B được xác nhận là nhân viên; chưa có kết quả giao |
| D, 09:40 | Nhân viên đến cổng hàng; LH-2 nhận A, nhưng khu nhận chưa bố trí chỗ cho B và xin giao B vào ngày sau | POD-A xác nhận chỉ A, thu 250.000 đồng; B chưa giao, vẫn do nhân viên giữ theo quy trình |
| D, 09:45 | LH-2 đề nghị giao B tại một điểm khác; chưa có phê duyệt của bên gửi | Lưu yêu cầu đổi điểm; không sửa đích B có hiệu lực, không giao cho người tại điểm mới |
| D, 10:10 | Nhân viên bàn giao B về điểm phát, hai bên xác nhận | Cập nhật bên giữ B; đóng kết quả lần LG-01 theo chi tiết, không đóng cả vận đơn thành công |
| D, 10:30 | Thiết bị hết mất mạng, gửi lại POD-A và bản quét đến cổng; một bản V1 cũ cũng đồng bộ lên | Chỉ một kết quả giao A và một khoản thu; V1 không thay V2, quét đến cổng không làm lùi A |
| D, 11:00 | Người gửi duyệt giao B ngày D+1 tại cùng cơ sở, vẫn cổng hàng, xác nhận khung mới với LH-2 | Chốt V3 chỉ cho B và lập nhiệm vụ tiếp theo; A giữ lịch sử LG-01/V2 |
| D+1, 09:30 | `LG-02` giao B đúng V3, POD-B hợp lệ, thu 450.000 đồng | B đã giao; tổng thực thu 700.000 đồng, hai khoản thu có phạm vi riêng |
| Sau đó | Bảng kê thực nộp xác nhận 690.000 đồng so với khoản thu 700.000 đồng | Mở chênh lệch nộp 10.000 đồng; không sửa địa chỉ, POD hay số khách đã trả để làm cân |

Khoảng cách 220 m không phải lý do tự động chọn cổng mới. Căn cứ là xác nhận của đầu mối phù hợp và điều kiện cơ sở. Tương tự, việc đã gọi được LH-2 không tự cho LH-2 quyền đổi mọi thỏa thuận; quyền nhận tại đích và quyền thay đổi đích cần được kiểm riêng.

### 7.3. Sản phẩm phân tích sau tình huống

**Hồ sơ chỉ dẫn có hiệu lực:**

| Phạm vi | Bản đã dùng | Điểm/tiếp cận | Kết quả xác nhận |
|---|---|---|---|
| K-A, LG-01 | V2 | Cổng hàng, quầy nhận, khung ngày D | Giao A, POD-A; đã thực thu 250.000 |
| K-B, LG-01 | V2 | Cùng chỉ dẫn, nhưng chưa được nhận thực tế | B chưa giao; yêu cầu đổi điểm chưa được duyệt không có hiệu lực |
| K-B, LG-02 | V3 | Cổng hàng, khung ngày D+1 đã chấp thuận | Giao B, POD-B; đã thực thu 450.000 |

**Hồ sơ vấn đề còn mở:** 10.000 đồng thiếu nộp theo bảng kê, người xử lý là đầu mối đối soát tiền được giao. Không gọi 10.000 đồng này là “COD chưa thu của B”, vì khách đã trả đủ và B có POD hợp lệ. Cũng không tự coi đây là phí đổi hẹn, vì ví dụ không có chứng từ cho loại phí đó.

Có bốn lý do thiết kế đáng chú ý:

1. **Giữ V1 để giải thích nguồn sai:** không chỉ giữ địa chỉ cuối, vì cần biết sai cổng đến từ khai báo hay điều phối.
2. **Tách điểm đến và điểm vào:** tòa M2 vẫn là đích; cổng hàng là đường tiếp cận, không phải một đơn hàng khác.
3. **Gắn chỉ dẫn với phạm vi và lần giao:** V3 cho B không được viết lại lý do A đã giao ở V2.
4. **Tách bằng chứng giao với dòng tiền:** nhờ đó có thể đóng kết quả hàng khi đủ căn cứ nhưng vẫn theo dõi khoản thiếu nộp.

**Nhánh biên độc lập:** nếu trước giờ giao, cơ sở bất ngờ đóng cổng hàng và không có lối được phép thay thế, phải ghi hạn chế tiếp cận, nơi nhân viên/kiện đang chờ, thông báo người điều phối và xin phương án. Không tự dùng cổng khách, không tự đổi thành “khách từ chối” và không tạo POD. Quy tắc có tính đây là một lần giao hợp lệ hay không phải theo dịch vụ đã chốt; không suy từ số cuộc gọi hoặc số lượt quét.

## 8. Quy tắc nghiệm thu có thể kiểm bằng hồ sơ

| Mã | Dữ kiện đầu vào | Kết quả cần quan sát |
|---|---|---|
| NT-01 | Địa chỉ chỉ đến khu vực, chưa có điểm bàn giao đủ cho công đoạn | Lưu thiếu cụ thể và chủ thể xác minh; không phát nhiệm vụ yêu cầu độ chi tiết cao hơn |
| NT-02 | Công cụ đề xuất thay một thành phần quan trọng | Giữ bản gốc, ghi đề xuất và bằng chứng chấp nhận; không âm thầm đổi đích |
| NT-03 | Số đúng cấu trúc nhưng chưa liên lạc được | Ghi đúng kết quả liên hệ, không gắn nhãn “đã xác minh người nhận” |
| NT-04 | Người nghe có liên quan nhưng chưa có quyền nhận thay | Không xác nhận quyền nhận hoặc đổi đích ngoài phạm vi đã kiểm |
| NT-05 | Tọa độ và địa chỉ chỉ hai điểm khác nhau | Mở mâu thuẫn, không chọn vị trí gần nhất làm mặc định |
| NT-06 | Cổng đúng nhưng xe/khung nhận không phù hợp | Chặn đúng công đoạn và trình phương án có người duyệt |
| NT-07 | V3 chấp nhận sau khi A đã giao, chỉ áp dụng B | Lịch sử A vẫn tham chiếu V2, B nhận đúng V3 cho lượt tiếp theo |
| NT-08 | Bản V1 hoặc thông báo cập nhật cũ đồng bộ muộn | Không ghi đè bản có hiệu lực và không tạo thêm lần giao |
| NT-09 | POD/thu tiền gửi lại cùng căn cứ | Chỉ một hiệu lực giao và thu, giữ bản nhận lại để truy vết |
| NT-10 | A giao, B chưa nhận | Trạng thái tổng thể hiện phần còn mở, bên giữ B và đầu mối xử lý |
| NT-11 | Người giao ở gần điểm ghim nhưng không có xác nhận bên nhận | Không tự ghi giao thành công từ vị trí hoặc lượt quét |
| NT-12 | Giao đủ, thực thu đủ, tiền nộp thiếu | Theo dõi ngoại lệ tiền riêng; không sửa bằng chứng hàng để làm cân |

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Ghi đè địa chỉ khách bằng kết quả tìm kiếm đầu tiên | Chuyển nhầm đích, mất căn cứ tranh chấp | Giữ bản gốc, đề xuất và bản được chấp thuận; xác minh phần khác biệt |
| Gắn “địa chỉ hợp lệ” với “dịch vụ nhận được” | Nhận đơn vào vùng/khung/loại xe không thực hiện được | Kiểm khả năng từng công đoạn sau kiểm vị trí |
| Coi số đúng định dạng là người nhận đã xác minh | Giao sai người hoặc cho đổi đích không đủ quyền | Tách định dạng, kết nối, vai trò và quyền chỉ dẫn |
| Dùng tâm tòa nhà như cổng dỡ hàng | Điều phối sai lối vào, trễ hẹn, phát sinh chờ | Lưu loại điểm và chỉ dẫn từ đường đến chỗ bàn giao |
| Đổi tọa độ theo vị trí điện thoại mới nhất | Đích giao trôi theo thiết bị | Giữ nguồn/thời điểm; chỉ đổi bản có hiệu lực sau xác minh đúng phạm vi |
| Gọi không được thì tính thêm một lượt giao thất bại | Sớm hết lượt, chuyển hoàn sai | Tách hồ sơ liên hệ với lượt thực hiện theo tiêu chí dịch vụ |
| Cập nhật địa chỉ cả đơn khi chỉ B được đổi | Giao lại hoặc sửa lịch sử của A đã hoàn tất | Gắn thay đổi với đúng kiện/lần giao và giữ bản cũ |
| Nộp tiền thiếu thì giảm COD trên đơn | Che mất chênh lệch thật | Giữ thực thu và chứng từ nộp riêng, mở ngoại lệ cho đúng bên phải xử lý |

## Bài thực hành

Các bài dưới đây độc lập với ví dụ và với nhau. Không cộng tiền, lượt hoặc trạng thái giữa các bài.

### Bài 1. Điểm ghim chưa đủ cho xe lấy hàng

Yêu cầu `YC-11` lấy hai kiện tại “Kho T, khu B”. Số `LH-T` đúng cấu trúc nhưng chưa liên lạc được. Điểm ghim đến tâm khuôn viên, chưa rõ cổng xe vào; yêu cầu chỉ ghi “lấy buổi sáng”. Trong dịch vụ giả định, lưu nháp được phép nhưng điều phối cần cổng, đầu mối ra vào và khung tiếp nhận được xác nhận.

Hãy lập bảng: dữ kiện đang có, phần còn thiếu, người cần xác minh và cổng công việc bị chặn. Không tự thêm một số điện thoại, cổng hoặc giờ hẹn.

### Bài 2. Hai kiện, hai phiên bản chỉ dẫn

Vận đơn `VD-12` có `K-12A`, `K-12B`, COD lần lượt 300.000 và 200.000 đồng. A đã giao theo V1 tại điểm D, thu 300.000 và có POD. B chưa giao, đang ở điểm phát. Người gửi duyệt V2 cho B đến điểm E vào ngày tiếp theo; đầu mối E đã xác nhận tiếp nhận. Thiết bị ngoại tuyến sau đó gửi lại V1 cho cả hai kiện và POD-A.

Hãy lập bảng chỉ dẫn có hiệu lực cho từng kiện, nêu phản ứng với hai bản gửi lại, trạng thái vận đơn và số tiền đã thu/còn phải thu. Bài này không cung cấp bằng chứng nộp tiền.

### Bài 3. Cổng đóng và quyền nhận chưa đủ

Kiện `K-13` cần giao tại quầy Q, COD 600.000 đồng, người nhận là bộ phận R theo chỉ dẫn đã chốt. Nhân viên đến cổng hàng đúng giờ nhưng cổng đóng do hạn chế tạm thời. Một người tại cổng khách đề nghị ký hộ và nhắn “cứ để hàng tại đây”; hồ sơ chưa có quyền nhận thay và chưa xác nhận khả năng thu COD. Nhân viên vẫn giữ kiện. Dịch vụ cho phép điều phối xin đổi hẹn; không cho tự bỏ kiện không người nhận có quyền.

Hãy soạn hồ sơ ngoại lệ và ba tiêu chí nghiệm thu cho quyết định tiếp theo. Chỉ rõ việc nào chưa được ghi thành công.

### Bài 4. Đổi cổng khi nhiệm vụ cũ chưa nhận được cập nhật

Vận đơn `VD-14` có A và B, COD tương ứng 200.000 và 400.000 đồng. Hai kiện ban đầu dùng chỉ dẫn V4, đến cùng cơ sở qua cổng C1. A đã giao lúc 09:40, có POD hợp lệ và đã thu 200.000 đồng. B chưa giao, vẫn tại điểm phát theo xác nhận kiểm giữ 09:50.

Lúc 10:00, người gửi có quyền duyệt V5 **chỉ cho B**: vẫn cùng quầy nhận nhưng vào cổng C2, xe nhỏ đã đăng ký, khung 10:30–11:00; đầu mối cơ sở đã xác nhận các điều kiện này. Nhân viên được phân công cho B đang ngoại tuyến, chưa xác nhận nhận bản V5. Theo chính sách giả định, điều phối phải tạm khóa nhiệm vụ cũ của B và chỉ giải phóng sau khi người thực hiện xác nhận phiên bản mới; việc phê duyệt không tự chứng minh đã thu hồi nhiệm vụ ngoại tuyến.

Lúc 10:20, hệ thống nhận lại V4 từ thiết bị cùng POD-A đã nhận trước đó; chưa có sự kiện xuất B khỏi điểm phát. Lúc 10:30, người thực hiện xác nhận V5, điều phối xác nhận nhiệm vụ V4 của B đã được thay thế và điểm phát chấp nhận bàn giao B vào nhiệm vụ mới. Đến 11:00 chưa có POD-B hay khoản thu của B; quỹ xác nhận chỉ nhận 190.000 đồng của khoản thu A. Không có chứng từ phí hay điều chỉnh được duyệt.

Hãy lập (a) bảng quyết định tại 10:20 và 10:30 theo từng kiện, phiên bản và cổng công việc; (b) bảng kết quả hàng/tiền tại 11:00; (c) ba tiêu chí nghiệm thu cho đồng bộ lại và thu hồi nhiệm vụ. Không suy việc giao B từ tín hiệu xác nhận đã nhận V5.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Cổng điều phối:** Có thể giữ yêu cầu nháp hai kiện, nhưng chưa có căn cứ điều phối. Thiếu ít nhất điểm/cổng tiếp cận, đầu mối có thể phối hợp và khung nhận cụ thể. Số đúng cấu trúc chưa chứng minh đã liên lạc được; điểm tâm khu không thay cổng. Đầu mối tiếp nhận cần làm rõ với bên gửi/kho; không ghi kho từ chối hay nhận giữ hai kiện khi chưa có bàn giao.

   | Dữ kiện đang có | Phần cần xác minh | Đầu mối xử lý | Cổng bị chặn |
   |---|---|---|---|
   | Kho T, khu B, điểm tâm khuôn viên | Cổng phương tiện và điểm bàn giao cụ thể | Tiếp nhận làm rõ với bên gửi/kho | Điều phối xe |
   | Số LH-T đúng cấu trúc | Khả năng liên lạc, vai trò và cách phối hợp ra vào | Tiếp nhận xác nhận đầu mối kho | Điều phối cần phối hợp ra vào |
   | Yêu cầu “buổi sáng”, hai kiện dự kiến | Khung tiếp nhận và điều kiện xe | Tiếp nhận cùng điều phối/kho | Phát nhiệm vụ có lịch thực hiện |

   Lưu nháp không bị chặn bởi chính sách đề bài; không được tự điền giờ hoặc ghi đã nhận giữ để vượt cổng.

2. **Bài 2 — Chỉ dẫn theo phạm vi:** A giữ lịch sử V1/POD-A và một khoản thu 300.000; B dùng V2 cho nhiệm vụ chưa thực hiện, vẫn chưa giao và còn COD dự kiến 200.000. Bản V1 cũ không đảo V2, POD-A gửi lại không thu thêm 300.000. Vận đơn giao một phần, chưa được ghi đã thu đủ 500.000 hay đã nộp tiền vì chưa có căn cứ đó.

   | Kiện | Bản áp dụng | Hàng và tiền được xác nhận | Phản ứng với bản gửi lại |
   |---|---|---|---|
   | K-12A | V1 trong lịch sử lần giao đã hoàn tất | Đã giao, thực thu 300.000 | POD-A không tạo thêm thu hoặc lần giao |
   | K-12B | V2 đến E cho lần tiếp theo | Chưa giao, còn phải thu theo kế hoạch 200.000 | V1 không đảo V2 hoặc tự tạo nhiệm vụ mới |

   Vận đơn giao một phần, thực thu 300.000; không có chứng cứ đã nộp hoặc đã chuyển chủ hàng. Bảng giữ V1 cho A vì thay đổi chỉ áp dụng B, không hồi tố toàn đơn.

3. **Bài 3 — Ngoại lệ tiếp cận:** Không ghi đã giao, đã thu 600.000 hoặc khách từ chối. Việc tính lượt giao theo quy tắc dịch vụ, không suy từ việc đến cổng. Hồ sơ tối thiểu nêu K-13, quầy Q/bộ phận R, cổng hàng bị đóng, người đang giữ, mốc quan sát và nguồn chỉ dẫn ký hộ chưa được chấp thuận. Giao điều phối xác minh phương án với bên có quyền và lưu mốc phản hồi/chuyển cấp theo dịch vụ. Ba tiêu chí rõ để nghiệm thu là: (a) không sinh POD/thu 600.000 từ cuộc nói chuyện hoặc vị trí tại cổng; (b) phương án đổi điểm/hẹn chỉ hiệu lực sau phê duyệt đúng phạm vi, không cấp quyền nhận thay mặc định; (c) nhiệm vụ kế tiếp phải tham chiếu đúng bản được chấp nhận và bên giữ xác nhận bàn giao. Đó là các bằng chứng còn thiếu, không phải kết luận người nhận từ chối.

4. **Bài 4 — Phê duyệt khác với thực thi:** bảng quyết định như sau.

   | Mốc/phạm vi | Phiên bản và tình trạng | Quyết định công việc |
   |---|---|---|
   | 10:20, A | Lịch sử V4/POD-A vẫn hợp lệ | Không mở lại A, không thu thêm 200.000 |
   | 10:20, B | V5 đã được duyệt, chưa có xác nhận nhận bản mới; V4 đến muộn không thay V5 | Giữ khóa nhiệm vụ cũ, xác minh thu hồi và người thực hiện; B vẫn có nhận giữ gần nhất tại điểm phát |
   | 10:30, B | Người thực hiện xác nhận V5, V4 được thay thế, điểm phát chấp nhận bàn giao vào nhiệm vụ mới | Cho thực hiện nhiệm vụ V5 qua C2 với điều kiện xe/khung nhận đã chốt; ghi bên giữ mới theo bằng chứng bàn giao, không ghi đã giao khách |

   | Phạm vi tại 11:00 | Kết quả hàng | Kết quả tiền |
   |---|---|---|
   | A | Đã giao theo POD-A | Thực thu 200.000, quỹ nhận 190.000, thiếu nộp 10.000 |
   | B | Đã có bàn giao cho nhiệm vụ mới, chưa có POD; không đủ căn cứ giao thành công | Chưa có khoản thực thu; 400.000 là COD kế hoạch còn chờ giao |
   | VD-14 | Giao một phần, B còn mở | Thực thu đã xác nhận 200.000, không phải 600.000; chưa có căn cứ chủ hàng nhận tiền |

   Ba tiêu chí nghiệm thu: (a) V4 gửi lại không làm mất V5 hoặc mở thêm nhiệm vụ B; (b) trước xác nhận nhận V5/thu hồi V4, hệ thống không giải phóng cổng xuất B theo chính sách đã nêu; (c) POD-A gửi lại không tăng thực thu, còn chênh 10.000 được giữ với đầu mối đối soát thay vì giảm COD. Xác nhận V5 là bằng chứng người thực hiện nhận chỉ dẫn, không phải bằng chứng khách nhận hàng. Khoản 400.000 của B chưa thu không được cộng vào thiếu nộp 10.000 của A.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao địa chỉ đủ thành phần vẫn có thể chưa đủ để điều phối xe?
2. “Đúng định dạng số”, “đã liên lạc” và “có quyền đổi điểm” khác nhau ở điều kiện xác nhận nào?
3. Một điểm ghim trong khuôn viên có thể đại diện cho những loại điểm nào, và cần giữ thông tin gì để không dùng sai mục đích?
4. Khi công cụ chuẩn hóa đề nghị sửa số nhà hoặc khu nhận, vì sao không được ghi đè bản nguồn ngay?
5. Một kiện đã giao theo V2, kiện khác được duyệt V3: vì sao không đổi lịch sử cả vận đơn sang V3?
6. Thiết bị báo đã đến gần điểm ghim và gửi lại POD cũ: được phép kết luận gì về giao nhận và COD?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. Đủ cấu trúc chỉ nói đến nội dung địa chỉ; điều phối còn cần đúng cổng/điểm bàn giao, xe phù hợp, khung tiếp nhận, đầu mối và khả năng dịch vụ. Thiếu một điều kiện liên quan có thể chặn công đoạn dù vẫn lưu được yêu cầu.
2. Kiểm định dạng xem cấu trúc trong ngữ cảnh quốc gia; liên lạc cần kết quả kết nối thực tế; quyền đổi điểm cần vai trò, phạm vi và sự chấp thuận của người có thẩm quyền. Kết quả trước không tự chứng minh kết quả sau.
3. Nó có thể là tâm khu, tâm tòa, vị trí thiết bị, cổng, khu dỡ hoặc điểm chờ. Phải lưu loại điểm, nguồn, thời điểm, độ chi tiết và phạm vi đã xác minh; nếu không, vị trí gần đúng dễ bị dùng như lối vào đã chấp thuận.
4. Đề xuất có thể khớp nhầm điểm hoặc làm mất chi tiết khách khai. Cần giữ nguồn, khác biệt, căn cứ xác minh và bản được chấp nhận để giải thích quyết định, không dùng sự thuận tiện của tìm kiếm làm quyền đổi đích.
5. V3 chỉ tác động phần hàng/lần thực hiện trong phạm vi được duyệt. Đổi lịch sử kiện đã giao làm mất căn cứ của POD và có thể tạo việc giao/thu lại; phải giữ bản cũ cho kết quả đã xảy ra.
6. Vị trí hỗ trợ xác minh việc tiếp cận, không chứng minh bên nhận đã nhận kiện; POD cũ gửi lại không là lần giao hay khoản thu mới. Chỉ chấp nhận kết quả đúng phạm vi và bằng chứng hợp lệ, giữ bản nhận lại để truy vết.

</details>

## Checklist nghiệm thu

- [ ] Mỗi địa chỉ ghi rõ dùng cho lấy, giao, nhận tại điểm hay hoàn; không tự dùng chung các vai trò.
- [ ] Giữ được nội dung nguồn, đề xuất chuẩn hóa và bản đã được chấp thuận, có người/mốc xác nhận.
- [ ] Phần thiếu hoặc mâu thuẫn có đầu mối xử lý và cổng công việc bị chặn cụ thể.
- [ ] Liên hệ có vai trò, phạm vi và kết quả xác minh; đúng cấu trúc không bị gắn nhầm thành đã liên lạc hoặc có quyền nhận thay.
- [ ] Tọa độ có quy ước/thứ tự, loại điểm và nguồn; được đối chiếu với địa chỉ thay vì tự chọn điểm gần nhất.
- [ ] Cổng, phương tiện, giờ tiếp nhận, đăng ký và phần bốc dỡ phù hợp công đoạn sắp giao việc.
- [ ] Thay đổi chỉ dẫn chỉ áp dụng đúng kiện/lần giao, giữ bản cũ và bằng chứng duyệt.
- [ ] Thu hồi hoặc thay thế nhiệm vụ có xác nhận từ bên thực hiện; bản đã tải xuống không bị coi là đã thi hành.
- [ ] Bản tin cũ/trùng không tạo thêm nhiệm vụ, POD, hiệu lực giao hoặc khoản COD; vị trí không thay bằng chứng bàn giao.
- [ ] Kết quả giao một phần và tiền thu/nộp được đối chiếu riêng; không sửa địa chỉ hoặc POD để che thiếu nộp.

## 9. Ghi nhớ khi thiết kế dữ liệu tiếp nhận

Một hồ sơ địa chỉ dùng được không chỉ trả lời “ở đâu”. Nó còn phải giải thích **đến bằng cách nào, liên hệ ai theo vai trò gì, điều kiện nào đã được chấp thuận và bản chỉ dẫn nào áp dụng cho phần hàng sắp làm**. Dữ liệu chưa chắc chắn cần được giữ ở trạng thái có chủ thể xử lý, không biến thành kết quả vận hành chỉ vì hệ thống đã nhận đủ trường.

Khi kiện đã vào mạng, sửa địa chỉ là một thay đổi cần quản lý phạm vi và tác động. Giữ được bản gốc, phiên bản có hiệu lực, người phê duyệt và bằng chứng thực hiện giúp xử lý mất mạng, cập nhật muộn, giao một phần và chênh lệch tiền mà không phải viết lại lịch sử.

## Tài liệu tham khảo

- [UPU — Addressing Solutions](https://www.upu.int/en/Postal-Solutions/Programmes-Services/Addressing-Solutions): tra cứu cấu trúc, thành phần và quy ước địa chỉ theo quốc gia; không thay xác minh cổng hoặc điều kiện vận hành của một cơ sở.
- [Google — Understand a basic address validation response](https://developers.google.com/maps/documentation/address-validation/understand-response): đối chiếu độ chi tiết, thành phần thiếu/chưa xác nhận và giới hạn kết luận từ phản hồi kiểm địa chỉ; bài học không yêu cầu dùng API cụ thể.
- [Google libphonenumber — FAQ](https://github.com/google/libphonenumber/blob/master/FAQ.md): tra cứu giới hạn của kiểm định dạng số điện thoại, đặc biệt sự khác biệt với việc số đang được cấp và liên lạc được.
