# Các bên tham gia trong chặng xuất, chặng quốc tế và chặng nhập

> **Trọng tâm bài học:** Xác định bên giữ hàng, bên điều phối và bên có quyền xác nhận tại từng lần bàn giao giữa chặng xuất, chặng quốc tế và chặng nhập. **Nguyên tắc cốt lõi:** Chỉ chuyển trạng thái đúng đối tượng khi có bằng chứng và nguồn xác nhận hợp lệ; hàng đã nhận, hồ sơ đủ điều kiện, giao thành công và COD đã đối soát là những kết quả riêng biệt.

## Mục tiêu học tập

- Phân biệt vai trò người bán, người gửi, nhà vận tải, kho nhập, bên xử lý hồ sơ, đơn vị giao cuối và tài chính trên một tuyến nhiều chặng.
- Ánh xạ một đơn hàng tới từng kiện, vận đơn theo chặng, lần bàn giao và lần giao mà không cập nhật nhầm phạm vi.
- Thiết kế bản ghi bàn giao có bên giao/nhận, quyền xác nhận, thời gian, phạm vi kiện, bằng chứng và người xử lý chênh lệch.
- Kiểm chứng quy tắc chuyển trạng thái khi giao một phần, quét trùng, tin đến sai thứ tự hoặc thiết bị mất kết nối.
- Tính chênh lệch COD theo khoản thu và viết tiêu chí nghiệm thu tách biệt kết quả giao, thu tiền và bàn giao tiền.

Một lô hàng xuyên biên giới có thể đi qua nhiều doanh nghiệp, nhiều hệ thống và nhiều lần bàn giao trước khi đến người nhận. Cùng một kiện, người bán nhìn thấy việc thực hiện đơn hàng; kho nhìn thấy đơn vị cần xuất; đơn vị vận tải nhìn thấy đối tượng chuyên chở; đơn vị khai báo nhìn thấy hồ sơ phải xử lý; người giao hàng nhìn thấy một lần giao và số tiền cần thu. Nếu gom tất cả thành một tác nhân “đơn vị logistics”, mô hình nghiệp vụ sẽ bỏ sót người chịu trách nhiệm khi hàng thiếu, chứng từ chưa hợp lệ hoặc tiền thu hộ chưa khớp.

Bài học này giúp phân tích ai tham gia ở từng chặng, mỗi bên được làm gì, cần trao đổi dữ liệu nào và bằng chứng nào xác nhận việc chuyển giao. Trọng tâm là vận hành logistics, không nhắc lại kỹ thuật BA tổng quát.

> Toàn bộ tên bên, tuyến, mã và quy tắc vận hành trong ví dụ là giả lập cho đào tạo. Hàng mẫu chỉ gồm áo vải thông thường và sổ giấy trắng, không nguy hiểm, không có thành phần sinh học và không thuộc hàng hạn chế trong tình huống. Nội dung không xác lập quy định pháp luật, thời hạn thông quan hay nghĩa vụ thuế của bất kỳ quốc gia nào. Khi triển khai thật, phạm vi đại diện, thủ tục và quyền thực hiện phải được các bên có thẩm quyền xác nhận; mọi khai báo và sửa đổi phải dựa trên dữ kiện, chứng từ hợp lệ.

## 1. Nhìn tuyến theo chặng nhưng quản lý trách nhiệm theo điểm bàn giao

Ba chặng là cách chia hành trình để phân tích, không nhất thiết tương ứng với ba nhà cung cấp:

- **Chặng xuất:** từ điểm lấy hàng hoặc kho xuất đến điểm bàn giao cho vận tải quốc tế, kèm việc chuẩn bị và xử lý hồ sơ xuất theo phạm vi đã thỏa thuận.
- **Chặng quốc tế:** chuyên chở giữa điểm đi và điểm đến của tuyến, có thể có điểm trung chuyển và nhà vận tải thực hiện từng đoạn.
- **Chặng nhập:** từ tiếp nhận tại điểm đến, xử lý hồ sơ nhập và tiếp nhận vào mạng phân phối đến giao cho người nhận, xử lý tiền thu hộ hoặc hoàn theo điều kiện được phê duyệt.

Ranh giới vật lý và ranh giới thủ tục có thể không trùng nhau. Hàng tới kho nhập không đồng nghĩa đã được phép xuất kho để giao. Một quyết định xử lý hồ sơ cũng không chứng minh kho đã nhận đủ hàng.

```mermaid
flowchart LR
    A[Người gửi / kho xuất] -->|Bảng kê và giao kiện| B[Đơn vị vận hành chặng xuất]
    B -->|Bàn giao có đối chiếu| C[Nhà vận tải quốc tế]
    C -->|Tiếp nhận tại điểm đến| D[Kho / đơn vị vận hành chặng nhập]
    D -->|Đủ điều kiện đưa đi giao| E[Đơn vị giao cuối]
    E -->|Giao và thu hộ nếu có| F[Người nhận]
    G[Đơn vị điều phối] -. Theo dõi và xử lý lệch .-> B
    G -. Theo dõi và xử lý lệch .-> C
    G -. Theo dõi và xử lý lệch .-> D
    H[Bên được ủy quyền xử lý hồ sơ] -. Hồ sơ và kết quả theo từng chặng .-> B
    H -. Hồ sơ và kết quả theo từng chặng .-> D
```

Sơ đồ chỉ thể hiện quan hệ nghiệp vụ. Không suy ra rằng đơn vị điều phối đang giữ hàng, bên xử lý hồ sơ được toàn quyền quyết định, hoặc một thông điệp điện tử có thể thay thế mọi bằng chứng giao nhận.

### Ba câu hỏi phải tách riêng

1. **Ai đang giữ hàng?** Xác định bên lưu giữ và vị trí vật lý được xác nhận gần nhất.
2. **Ai có trách nhiệm giải quyết bước tiếp theo?** Có thể là điều phối viên dù hàng ở kho của đối tác.
3. **Ai có quyền xác nhận hoặc phê duyệt?** Người nhập liệu, bên kiểm đếm và bên phê duyệt không mặc nhiên là một.

Một phiếu bàn giao thiếu một kiện có thể đã được ký để ghi nhận thực tế thiếu. Chữ ký ấy không có nghĩa bên nhận đã nhận đủ, cũng không tự kết luận bên giao phải bồi thường. Hệ thống phải lưu cả phần nhận, phần thiếu, ý kiến hai bên và việc cần xác minh.

## 2. Phân biệt đối tượng trước khi gán bên tham gia

| Đối tượng | Ý nghĩa vận hành | Quan hệ cần lưu |
|---|---|---|
| Đơn hàng | Yêu cầu kinh doanh của khách, gồm các mặt hàng và điều kiện thực hiện | Mã đơn, người đặt, người bán, dòng hàng, địa chỉ và điều kiện giao/thu tiền đã chốt |
| Kiện hàng | Đơn vị vật lý được đóng gói và nhận diện để quét, kiểm đếm, bàn giao | Mã kiện, nội dung theo dòng hàng, số lượng, khối lượng, đơn hàng nguồn, lịch sử đóng/tách/gộp |
| Vận đơn | Đối tượng quản lý việc chuyên chở trên một phạm vi được xác định | Mã vận đơn, đơn vị phát hành, chặng áp dụng, danh sách kiện và quan hệ với vận đơn trước/sau |
| Lô gom hoặc bảng kê chuyến | Tập hợp hàng dùng để điều phối và đối chiếu trong một chuyến/đợt | Mã chuyến, phiên bản bảng kê, kiện dự kiến, kiện thực nhận và chênh lệch |
| Lần bàn giao | Sự kiện chuyển giao giữa các bên tại một điểm cụ thể | Bên giao/nhận, kiện, giờ thực tế, số lượng, tình trạng và bằng chứng |
| Lần giao | Một lần thực hiện giao tới người nhận, thành công hoặc không thành công | Mã lần giao, người thực hiện, thời điểm, kết quả, lý do và POD nếu thành công |
| Giao dịch COD | Khoản thu hộ gắn với nghĩa vụ thu của phần hàng được giao theo chính sách | Số phải thu, tiền thực thu, loại tiền, biên nhận, bàn giao tiền và đối soát |

Một đơn có thể tách thành hai kiện, hai kiện đi chung một vận đơn chặng quốc tế, rồi được giao bằng hai vận đơn chặng cuối. Mỗi kiện có thể có nhiều lần giao. Không dùng số vận đơn làm mã duy nhất cho tất cả các đối tượng này.

Khi đổi mã ở biên giới, cần giữ quan hệ xuyên suốt:

```text
Đơn O-XB-071
  ├─ Kiện P-071-A ─┐
  └─ Kiện P-071-B ─┴─ Vận đơn quốc tế W-INT-071
                         ├─ Vận đơn chặng cuối W-LM-071-A → P-071-A
                         └─ Vận đơn chặng cuối W-LM-071-B → P-071-B
```

Đơn vị chặng cuối có thể chỉ biết `W-LM-071-A`; đơn vị quốc tế có thể chỉ báo `W-INT-071`. BA phải yêu cầu cơ chế ánh xạ để phản hồi được về đúng kiện, không cập nhật đồng loạt cả đơn chỉ vì một vận đơn con có kết quả.

## 3. Các bên và giới hạn trách nhiệm

### Nhóm tạo nhu cầu và cung cấp dữ kiện hàng hóa

| Bên tham gia | Đóng góp chính | Điều cần làm rõ khi phân tích |
|---|---|---|
| Người bán / chủ đơn kinh doanh | Xác nhận mặt hàng, số lượng, giá trị và điều kiện bán; xử lý yêu cầu của khách trong phạm vi của mình | Ai chốt dữ liệu nguồn, ai duyệt thay đổi và thay đổi nào cần thông báo cho vận hành? |
| Người gửi hàng | Bàn giao hàng thực tế và thông tin tại đầu xuất | Có trùng người bán không? Người gửi được xác nhận thiếu, đổi kiện hay chỉ thực hiện đóng gói? |
| Người nhận hàng | Tiếp nhận hàng, xác nhận kết quả giao và thanh toán khoản được yêu cầu hợp lệ nếu có | Có được nhận một phần không? Ai được nhận thay và bằng chứng nào chứng minh việc nhận? |
| Bên đứng tên hoặc chịu trách nhiệm hồ sơ theo phạm vi đã xác nhận | Cung cấp, xác nhận hoặc ủy quyền xử lý thông tin xuất/nhập | Tách vai trò hồ sơ khỏi địa chỉ giao hàng; không tự coi người nhận cuối là bên làm mọi thủ tục nhập |

Không suy quyền thay đổi giá trị, mô tả hàng hoặc người đứng tên hồ sơ chỉ từ việc một người có quyền tạo nhãn vận chuyển. Nếu thông tin không khớp, cần ghi nhận ngoại lệ và chuyển đúng bên xác minh, không sửa cho “qua luồng”.

### Nhóm thực hiện vận hành

| Bên tham gia | Đầu việc thường gặp | Bằng chứng đầu ra cần thiết |
|---|---|---|
| Kho xuất / đơn vị đóng gói | Lấy hàng, đóng kiện, gắn mã, cân đo, lập danh sách bàn giao | Phiếu đóng gói, quan hệ dòng hàng–kiện, kết quả cân đo và nhật ký xuất |
| Đơn vị lấy hàng / vận hành chặng xuất | Nhận kiện từ người gửi, vận chuyển đến điểm xuất, đối chiếu bảng kê | Quét nhận theo kiện, giờ và địa điểm, tình trạng, biên bản nhận thiếu/thừa |
| Đơn vị điều phối / giao nhận trung gian | Đặt chặng, nối các bên, theo dõi ngoại lệ và thông tin khách hàng | Lệnh vận chuyển, xác nhận nhận việc, mã tham chiếu từng đối tác, lịch sử phân công |
| Nhà vận tải quốc tế và bên thực hiện đoạn trung chuyển | Tiếp nhận và chuyên chở theo phạm vi đã nhận | Bằng chứng nhận, bảng kê xếp/dỡ, sự kiện khởi hành/đến, ngoại lệ trong vận chuyển |
| Kho hoặc đơn vị khai thác tại điểm đến | Dỡ nhận, kiểm đếm, lưu giữ và bàn giao tiếp theo điều kiện áp dụng | Biên bản thực nhận, vị trí lưu giữ, kiện chưa khớp, xác nhận xuất kho |
| Đơn vị phân phối / giao chặng cuối | Chia tuyến, nhận kiện, thực hiện các lần giao, thu hộ nếu được giao nhiệm vụ | Nhật ký phân công, sự kiện giao, POD, biên nhận tiền, hoàn hoặc giao lại |

Tên doanh nghiệp không đủ để xác định chức năng. Một doanh nghiệp có thể vừa điều phối, vừa vận tải; nhưng mỗi lần xác nhận vẫn phải chỉ rõ đang hành động ở vai trò nào và trên chặng nào. Ngược lại, một chặng có thể do nhiều doanh nghiệp thực hiện nối tiếp.

### Nhóm hồ sơ, kiểm soát và thanh toán

- **Bên được ủy quyền xử lý hồ sơ:** kiểm tra tính đầy đủ theo quy trình, chuẩn bị hoặc gửi hồ sơ trong phạm vi được phép, nhận phản hồi và đề nghị bổ sung. Việc đơn vị này báo “đã gửi” không tương đương cơ quan xử lý đã chấp thuận.
- **Cơ quan hoặc đơn vị có thẩm quyền xử lý tại cửa khẩu:** tạo kết quả tiếp nhận, yêu cầu bổ sung, kiểm tra hoặc cho phép tiếp tục theo phạm vi thực tế. BA mô hình hóa đầu vào và kết quả cần tiếp nhận, không gán cho doanh nghiệp quyền tự phát sinh quyết định của cơ quan này.
- **Bộ phận chăm sóc khách hàng:** tiếp nhận phản ánh và truyền đạt thông tin đã được kiểm chứng. Không được tự xác nhận đã giao khi chưa có bằng chứng từ vận hành.
- **Bộ phận tài chính / bên nhận tiền thu hộ:** nhận bảng kê, đối chiếu thu, bàn giao và chuyển trả theo thỏa thuận. Không suy “đã chuyển COD” từ trạng thái giao hàng thành công.
- **Bên tiếp nhận khiếu nại hoặc xử lý tổn thất:** tập hợp hồ sơ và ra quyết định trong phạm vi được giao. Có thể thuộc đơn vị điều phối, nhưng không nên dùng quyền xử lý khiếu nại để viết lại nhật ký quét gốc.

## 4. Phân tích từng chặng từ đầu vào đến bàn giao

### 4.1. Chặng xuất: từ dữ kiện người gửi đến hàng được nhà vận tải nhận

Các bên thường tham gia là người bán, người gửi, kho xuất, đơn vị lấy hàng, đơn vị điều phối, bên xử lý hồ sơ và bên tiếp nhận hàng tại điểm xuất.

Luồng phân tích nên đi theo hiện vật:

1. **Chốt nội dung giao:** đối chiếu yêu cầu với hàng thực, số kiện và phiên bản dữ liệu được chấp nhận. Nếu thay đổi cách đóng kiện, lưu lại quan hệ mã cũ–mới và lý do.
2. **Nhận hàng từ người gửi:** quét từng kiện; ghi nhận hàng thiếu hoặc hư hỏng ngay tại lần nhận. Bảng kê dự kiến hai kiện không được tự biến thành xác nhận đã nhận hai kiện.
3. **Chuẩn bị hồ sơ:** bên cung cấp dữ liệu xác nhận nguồn; bên xử lý hồ sơ thực hiện đúng ủy quyền. Hệ thống lưu kết quả kiểm tra và phản hồi, không chỉ một ô “đã làm thủ tục”.
4. **Đưa hàng tới điểm xuất:** ghi nhận bên đang giữ, vị trí và các hạn chế xử lý còn hiệu lực.
5. **Bàn giao sang chặng quốc tế:** đối chiếu kiện thực nhận với bảng kê; xác định phần được nhận, phần còn lại và bên đang phụ trách ngoại lệ.

Ví dụ, kho xuất quét đủ hai kiện nhưng nhà vận tải chỉ nhận một. Kết luận hợp lệ là có chênh lệch giữa hai mốc nhận hàng, cần kiểm tra bằng chứng ở điểm bàn giao. Không kết luận rằng kiện thứ hai “đã xuất quốc tế” chỉ từ trạng thái xuất kho.

**Câu hỏi cần chốt:** Ai có quyền đóng bảng kê? Ai được bổ sung kiện sau khi đóng? Phiên bản bảng kê nào đã được bên nhận xác nhận? Khi hồ sơ chưa đủ điều kiện, hàng được giữ tại đâu và ai được phép điều chuyển?

### 4.2. Chặng quốc tế: không để mã lô gom che mất từng kiện

Các bên chính gồm đơn vị điều phối, bên nhận hàng để chuyên chở, nhà vận tải thực hiện, đơn vị khai thác ở điểm đi/đến và có thể có bên trung chuyển.

Phải phân biệt bốn thông tin:

- **Đã đặt chỗ hoặc nhận kế hoạch:** mới là cam kết hoặc dự kiến vận chuyển.
- **Đã nhận hàng:** có xác nhận tiếp nhận của bên thực hiện.
- **Đã khởi hành:** có sự kiện thực tế cho phạm vi hàng được xác nhận đi.
- **Đã đến:** hàng hoặc phương tiện đã tới mốc nào, ở mức lô hay từng kiện, do nguồn nào báo.

Thông điệp “chuyến đã đến” không đủ chứng minh mọi kiện trên bảng kê dự kiến đã được dỡ và tiếp nhận tại kho nhập. Hệ thống có thể ghi mốc chuyến đến, nhưng chỉ nâng trạng thái từng kiện khi quy tắc ánh xạ và bằng chứng cho phép.

Nếu có trung chuyển, mỗi lần đổi bên giữ hàng là một điểm cần phân tích, dù khách hàng chỉ nhìn thấy một chặng quốc tế. Với hàng thiếu, cần truy ra kiện được xác nhận lần cuối ở đâu, không chỉ truy mã chuyến cuối cùng.

**Câu hỏi cần chốt:** Sự kiện đối tác trả về ở mức nào? Danh sách kiện của sự kiện có đầy đủ không? Ai xác nhận dỡ nhận? Nếu chia lô hoặc đổi mã chuyên chở, ai phát hành ánh xạ và khi nào nó có hiệu lực?

### 4.3. Chặng nhập: tách tiếp nhận vật lý, kết quả hồ sơ và giao cuối

Các bên gồm kho nhập, bên chịu trách nhiệm thông tin nhập, bên được ủy quyền xử lý hồ sơ, cơ quan xử lý, đơn vị phân phối, người giao, người nhận và bộ phận tài chính.

Một kiện có thể đã được kho nhập nhận nhưng vẫn chưa đủ điều kiện xuất đi giao. Thiết kế nên kiểm tra đồng thời:

```text
Được đưa đi giao
= Có xác nhận kho đang giữ đúng kiện
  VÀ Có đủ kết quả xử lý hồ sơ theo quy trình của tuyến
  VÀ Không có lệnh giữ còn hiệu lực
  VÀ Có phân công hợp lệ cho đơn vị giao
```

Đây là quy tắc vận hành của hệ thống giả lập, không thay thế điều kiện thực tế tại một quốc gia. Khi có yêu cầu bổ sung, bên xử lý hồ sơ chuyển yêu cầu tới đúng bên cung cấp dữ kiện. Kho tiếp tục bảo quản và cập nhật vị trí; điều phối theo dõi; bộ phận giao không được tự coi việc im lặng là được phép giao.

Ở giao cuối, một lần giao không thành công không làm phát sinh POD thành công hoặc tiền phải nộp như đã thu. Nếu người nhận được phép nhận từng kiện, trạng thái phải phản ánh phần đã giao và phần còn lại. Hàng chưa giao chỉ được hoàn theo phương án đã được duyệt và điều kiện áp dụng, không tự coi “từ chối nhận” là hoàn tất hoàn hàng.

## 5. Một bản ghi bàn giao phải trả lời được điều gì?

Bàn giao là điểm chuyển trách nhiệm vận hành cần kiểm chứng, không chỉ là một nút bấm đổi trạng thái.

| Nhóm dữ liệu | Nội dung cần lưu | Vì sao cần |
|---|---|---|
| Nhận diện | Mã lần bàn giao, chặng, bên giao, bên nhận, người thao tác và vai trò | Phân biệt doanh nghiệp, người thao tác và phạm vi hành động |
| Phạm vi hàng | Danh sách kiện dự kiến, thực nhận, không nhận, nhận có ngoại lệ | Không đánh đồng số dòng bảng kê với lượng hàng thực |
| Thời gian | Giờ sự kiện thực tế, giờ hệ thống ghi nhận, múi giờ hoặc độ lệch UTC | Đối chiếu cập nhật muộn, thiết bị mất kết nối và các chặng khác múi giờ |
| Tình trạng | Nguyên vẹn, bất thường quan sát được, mã lý do theo danh mục | Tách hiện tượng được ghi nhận khỏi kết luận nguyên nhân |
| Bằng chứng | Tham chiếu quét, kiểm đếm, biên bản, chữ ký/xác nhận hợp lệ và ảnh nếu cần | Cho phép kiểm tra mà không phải hỏi lại toàn bộ các bên |
| Hồ sơ | Phiên bản chứng từ, kết quả liên quan, bên cung cấp/xác nhận | Tránh dùng nhầm phiên bản hoặc suy trạng thái từ hồ sơ chưa được chấp nhận |
| Ngoại lệ | Chênh lệch, bên xử lý, bước cần làm, mốc hẹn theo thỏa thuận | Có người tiếp tục công việc thay vì chỉ gắn nhãn “lỗi” |

Bằng chứng có thể ở nhiều hệ thống. Cần lưu mã tham chiếu ổn định và quyền truy cập phù hợp; không buộc mọi đối tác nhìn thấy thông tin người nhận, giá bán hoặc tài chính ngoài phần họ cần thực hiện. Việc một đối tác gửi đúng mã kiện không tự chứng minh họ được quyền xác nhận bàn giao.

### Ví dụ cấu trúc sự kiện

```json
{
  "event_id": "EV-IMP-071-01",
  "event_type": "CUSTODY_RECEIVED",
  "occurred_at": "2027-04-13T09:40:00+07:00",
  "received_at": "2027-04-13T09:43:00+07:00",
  "source_party_id": "PARTY-IMPORT-DOCK",
  "actor_role": "IMPORT_RECEIVING_CLERK",
  "handover_id": "HO-071-IMPORT-01",
  "from_party_id": "PARTY-INTL-CARRIER",
  "to_party_id": "PARTY-IMPORT-DOCK",
  "leg_id": "LEG-071-IMPORT",
  "expected_parcel_ids": ["P-071-A", "P-071-B"],
  "received_parcel_ids": ["P-071-A"],
  "missing_parcel_ids": ["P-071-B"],
  "manifest_ref": "MF-071-V2",
  "evidence_refs": ["COUNT-071-01", "HANDOVER-071-01"],
  "exception_ref": "EX-071-SHORT-01"
}
```

Bản ghi này chỉ xác nhận kho nhập đã nhận `P-071-A` và ghi nhận thiếu `P-071-B` so với bảng kê. Nó không khẳng định nguyên nhân thiếu, không xác nhận quyền đưa đi giao và không tự tạo quyết định bồi thường.

## 6. Gắn quyền xác nhận với loại trạng thái

Một trường `status` duy nhất thường không diễn tả đủ luồng xuyên biên giới. Nên phân biệt ít nhất các góc nhìn sau, dù giao diện khách hàng có thể tổng hợp thành ít nhãn dễ hiểu hơn:

| Góc nhìn | Ví dụ giá trị nghiệp vụ | Nguồn xác nhận cần ưu tiên |
|---|---|---|
| Vị trí và bên giữ hàng | Đã nhận tại kho xuất, đã bàn giao vận tải, đã nhận tại kho nhập | Bản ghi tiếp nhận/bàn giao của bên có quyền ghi nhận tại điểm đó |
| Hồ sơ và điều kiện xử lý | Chờ bổ sung, đang xử lý, đã có kết quả cho phép bước tiếp theo | Kết quả có tham chiếu từ nguồn có thẩm quyền, qua kênh được xác thực |
| Giao hàng | Chưa phân công, đang giao, giao không thành công, đã giao | Lần giao và bằng chứng giao hàng tương ứng |
| COD | Chưa đến hạn thu, đã thu, đã bàn giao tiền, lệch đối soát, đã chuyển trả | Biên nhận thu và bảng kê, chứng từ bàn giao/chuyển tiền |
| Ngoại lệ | Thiếu kiện đang xác minh, sai nhãn chờ sửa hợp lệ, hư hỏng đang xử lý | Hồ sơ ngoại lệ và kết quả xử lý được phê duyệt |

### Quy tắc chuyển trạng thái cần viết rõ

**Theo đúng phạm vi đối tượng.** Nhận một kiện không có nghĩa nhận cả vận đơn nhiều kiện. Đơn chỉ được tổng hợp “giao đủ” khi tất cả phần hàng cần giao đã có kết quả hợp lệ theo quy tắc đơn đó. Với đơn cho phép giao từng kiện, có thể hiển thị “đã giao 1/2 kiện”, thay vì gán cả đơn là “đã giao”.

**Theo đúng nguồn và quyền.** Bên điều phối có thể tạo yêu cầu xác minh, nhưng không được thay bên nhận phát sinh xác nhận đã nhận hàng. Nhân viên giao có thể ghi tiền đã thu, nhưng không được tự xác nhận tài chính đã nhận tiền.

**Không đếm quét trùng thành nhiều lần bàn giao.** Trong cùng hệ nguồn, `event_id` được dùng để nhận diện sự kiện gửi lại. Nếu đối tác cấp mã mới cho cùng một hành động, cần quy tắc phát hiện khả nghi theo kiện, loại hành động, lần bàn giao và nguồn; giữ dấu vết để kiểm tra. Không xóa mù các sự kiện chỉ vì chúng có cùng mã kiện, bởi một kiện có thể được quét hợp lệ ở nhiều điểm.

**Không dùng thứ tự nhận tin làm thứ tự hành trình.** Sự kiện “đang giao” đến sau POD vì thiết bị gửi muộn không tự kéo kiện từ “đã giao” về “đang giao”. Phải đối chiếu giờ xảy ra, quan hệ với lần giao, quyền nguồn và chuỗi nghiệp vụ. Đồng thời, không chỉ tin giờ thiết bị: nếu thời gian bất thường hoặc hai nguồn mâu thuẫn, đưa vào xác minh thay vì tự chọn bản ghi đến cuối.

**Mất kết nối không phải thất bại nghiệp vụ.** Thiết bị có thể lưu bản ghi giao hàng chờ gửi. Trước khi đồng bộ, trung tâm chưa được tuyên bố đã nhận và kiểm tra POD đó. Khi kết nối lại, kiểm tra bằng chứng và quy tắc chống trùng rồi cập nhật, giữ cả giờ xảy ra lẫn giờ nhận tin.

**Sửa sai bằng sự kiện có dấu vết.** Nếu nhân viên quét nhầm hoặc gán nhầm kiện, yêu cầu sửa phải nêu sự kiện gốc, lý do, người phê duyệt và phạm vi ảnh hưởng. Không ghi đè lịch sử để tạo một hành trình có vẻ liền mạch nhưng không còn kiểm chứng được.

## 7. Sản phẩm mẫu: hai kiện, một đơn, nhiều bên xác nhận

### Dữ kiện của tuyến giả lập

Đơn `O-XB-071` từ vùng giả lập An tới vùng giả lập Bình có hai kiện. Tuyến sử dụng cùng đồng hồ `UTC+07:00` trong bảng dưới để người học không phải tự quy đổi. Đây không phải lịch trình hoặc chính sách của một tuyến có thật.

| Kiện | Hàng trong kiện | COD phân bổ đã được người bán và đơn vị thu hộ chấp thuận |
|---|---|---:|
| P-071-A | Áo vải thông thường | 300.000 VND |
| P-071-B | Sổ giấy trắng | 180.000 VND |
| Tổng | Hai kiện của cùng một đơn | 480.000 VND |

VND chỉ là đơn vị tiền dùng để tính trong bài; không suy ra tuyến thật chấp nhận COD xuyên biên giới bằng đồng tiền này. Không có thuế, phí bổ sung hoặc quy đổi tỷ giá trong tình huống. Người nhận được phép nhận từng kiện và chỉ trả COD phân bổ của kiện nhận; không cho phép mở kiện để nhận một phần hàng bên trong.

Các bên được phân công:

- **Sáng Mai:** người bán, xác nhận nội dung hàng và phân bổ COD.
- **Kho Mây:** đóng gói, bàn giao tại đầu xuất.
- **Điều phối Cầu Nối:** nối các chặng và làm đầu mối theo dõi ngoại lệ cho người bán.
- **Vận tải Đường Xa:** nhận và chuyên chở chặng quốc tế.
- **Hồ sơ Minh Chứng:** xử lý hồ sơ trong phạm vi ủy quyền, lấy dữ kiện từ bên cung cấp hợp lệ.
- **Kho Bến Bình:** kiểm đếm và lưu giữ tại đầu nhập.
- **Giao Nhịp Cuối:** giao tới người nhận và thu hộ theo phân công.
- **Tài chính Cầu Nối:** đối chiếu tiền thực nhận từ đơn vị thu hộ.

Các điều kiện hồ sơ cần thiết cho việc giao cuối của hai kiện đã được kiểm tra có tham chiếu hợp lệ trước khi xuất kho giao. Bài không yêu cầu người học tự suy ra hay thực hiện thủ tục pháp lý.

### Diễn biến

| Thời điểm thực tế | Sự kiện và nguồn | Cách hiểu đúng |
|---|---|---|
| 12/04/2027, 08:00 | Kho Mây bàn giao đủ A và B; bên vận hành chặng xuất xác nhận theo từng kiện | Có bằng chứng rời kho và chuyển bên giữ; chưa đồng nghĩa chặng quốc tế đã khởi hành |
| 12/04, 13:00 | Đường Xa xác nhận nhận đủ hai kiện theo bảng kê MF-071-V2 | Đường Xa trở thành bên giữ ở điểm nhận này |
| 13/04, 09:40 | Bến Bình kiểm đếm được A, thiếu B; hai bên ghi nhận chênh lệch HO-071-IMPORT-01 | A được nhận vào kho; B chưa có xác nhận nhận tại kho nhập |
| 13/04, 12:30 | B được tìm thấy tại khu dỡ nhận, bàn giao bổ sung có quét và biên bản liên kết ngoại lệ cũ | Sau khi đối chiếu được xác nhận, chênh lệch bàn giao đóng; không sửa bản ghi 09:40 thành “đã nhận đủ” |
| 13/04, 14:10 | Lần giao DA-A-01 của kiện A không thành công vì người nhận chưa có mặt | Lưu kết quả của lần giao thứ nhất; COD thực thu bằng 0 ở lần này |
| 13/04, 15:10 | Lần giao DA-A-02 thành công, POD hợp lệ; người giao thu 300.000 VND và lập biên nhận RC-A-02; thiết bị đang mất mạng | Tại thiết bị có dữ liệu chờ đồng bộ; trung tâm chưa nhận được ngay |
| 13/04, 15:40 | Trung tâm nhận và kiểm tra sự kiện 15:10, POD và biên nhận | A được xác nhận đã giao; ghi nhận đã thu 300.000 VND một lần |
| 13/04, 15:45 | Đối tác gửi lại chính sự kiện đã nhận lúc 15:40 với cùng event_id | Trả kết quả đã xử lý; không phát sinh lần giao hoặc khoản thu thứ hai |
| 13/04, 15:50 | Tin “đang giao” của DA-A-02, xảy ra lúc 14:30, mới được gửi tới | Lưu mốc lịch sử; không hạ trạng thái A từ đã giao về đang giao |
| 13/04, cuối ngày | B chưa đi giao, được kiểm kê tại Bến Bình; tiền bàn giao có chứng từ cho RC-A-02 chỉ là 290.000 VND | B vẫn còn cần giao; COD A lệch thiếu 10.000 VND ở bước bàn giao tiền |

### Phân công khi có chênh lệch

Lúc 09:40, Bến Bình lập ngoại lệ thiếu kiện và xác nhận thực nhận A. Đường Xa đối chiếu việc dỡ nhận, bảng kê và điểm giữ gần nhất của B. Cầu Nối đôn đốc và thông báo tình trạng đã xác minh. Hồ sơ Minh Chứng chỉ tham gia nếu có vấn đề hồ sơ liên quan, không bị gán làm người tìm kiện chỉ vì đang phụ trách thủ tục.

Lúc 12:30, hai bên có bằng chứng bàn giao bổ sung B. Người được phân quyền đóng ngoại lệ sau khi kiểm tra đủ liên kết. Sự kiện thiếu ban đầu vẫn cần giữ lại để đo chất lượng bàn giao và giải thích vì sao trạng thái cập nhật muộn.

Cuối ngày, Giao Nhịp Cuối cung cấp biên nhận thu 300.000 VND và chứng từ bàn giao thực tế 290.000 VND. Tài chính Cầu Nối mở chênh lệch 10.000 VND và yêu cầu đối chiếu theo quy trình. Không sửa tiền thực thu xuống 290.000 VND để làm khớp, không đánh dấu đã đối soát đủ và không quy 180.000 VND của kiện B chưa giao thành tiền thất thoát.

### Trạng thái đúng tại cuối ngày 13/04

```text
P-071-A:
  giao hàng       = đã giao, bằng chứng gắn với DA-A-02
  COD đã thu      = 300.000 VND
  COD đã bàn giao = 290.000 VND
  chênh lệch      = 10.000 VND đang xác minh

P-071-B:
  bên đang giữ    = Kho Bến Bình
  giao hàng       = chưa đi giao
  COD chưa thu    = 180.000 VND cho lần giao tương lai

O-XB-071:
  kết quả giao    = đã giao 1/2 kiện, còn 1 kiện
  COD phân bổ    = 480.000 VND
  không được kết luận giao đủ hoặc đối soát hoàn tất
```

Kết quả giao của A không phải đợi tiền đối soát xong mới được ghi nhận. Ngược lại, việc có POD của A không cho phép tài chính đánh dấu đã nhận đủ tiền hoặc toàn bộ đơn đã hoàn tất.

### Bộ quy tắc đầu-cuối và tiêu chí chấp nhận

Bảng dưới là sản phẩm phân tích áp dụng riêng cho tuyến giả lập An–Bình, không phải quy định chung cho các tuyến xuyên biên giới. Mỗi dòng nối dữ kiện, bên chịu trách nhiệm, bằng chứng và tác động được phép lên trạng thái.

| Mã | Đầu vào và điều kiện | Bên xác nhận / xử lý | Đầu ra được chấp nhận |
|---|---|---|---|
| XB-01 | Kho Mây giao A, B; bên vận hành chặng xuất kiểm đếm đủ theo phiên bản bảng kê được chấp nhận | Bên nhận chặng xuất xác nhận thực nhận; Kho Mây xác nhận phần đã giao | Tạo lần bàn giao đầu xuất theo hai mã kiện; lưu nguồn và bằng chứng; chưa ghi quốc tế đã khởi hành |
| XB-02 | Đường Xa nhận đủ A, B theo MF-071-V2 | Đường Xa xác nhận tiếp nhận | Gắn bên giữ cho từng kiện ở mốc nhận của Đường Xa; liên kết W-INT-071 với A, B, không mất ánh xạ về O-XB-071 |
| XB-03 | HO-071-IMPORT-01 lúc 09:40 dự kiến A, B nhưng thực nhận A | Bến Bình xác nhận số nhận; Đường Xa đối chiếu phần giao; Cầu Nối theo dõi ngoại lệ | Chỉ A có mốc nhận kho nhập; B chờ xác minh; EX-071-SHORT-01 mở, không tự kết luận nguyên nhân hay bồi thường |
| XB-04 | Có bàn giao bổ sung B lúc 12:30, bằng chứng hợp lệ và liên kết ngoại lệ cũ | Bến Bình và bên giao xác nhận phần bổ sung; người có quyền kiểm tra và đóng ngoại lệ | Thêm mốc nhận B và kết quả xử lý ngoại lệ; giữ nguyên bản ghi thiếu ban đầu |
| XB-05 | A hoặc B được kho xác nhận đang giữ, kết quả hồ sơ đủ theo tuyến, không bị giữ, có phân công giao | Kho xác nhận xuất và đơn vị giao xác nhận nhận theo phạm vi của mình | Tạo bàn giao sang giao cuối đúng kiện; không phát lệnh giao chỉ từ thông báo chuyến đến |
| XB-06 | DA-A-01 không thành công; DA-A-02 có POD và RC-A-02 thu 300.000 VND, được trung tâm kiểm tra lúc 15:40 | Giao Nhịp Cuối cung cấp bằng chứng; trung tâm kiểm tra nguồn, quyền và liên kết | DA-A-01 giữ kết quả thất bại, không tạo thu; A đã giao theo DA-A-02, thu một lần 300.000 VND; O-XB-071 là 1/2 kiện |
| XB-07 | Gửi lại cùng event_id; sau đó tin đang giao 14:30 của DA-A-02 đến lúc 15:50 | Hệ thống tiếp nhận theo quy tắc đã thống nhất với Giao Nhịp Cuối | Nhận lại có dấu vết nhưng không thêm lần giao/khoản thu; tin muộn bổ sung lịch sử, không hạ trạng thái A |
| XB-08 | RC-A-02 là 300.000 VND; tiền bàn giao có chứng từ là 290.000 VND | Tài chính Cầu Nối đối chiếu; Giao Nhịp Cuối cung cấp chứng từ và giải trình | Mở thiếu bàn giao 10.000 VND thuộc khoản thu A; B còn tại kho, 180.000 VND chưa thu; chưa xác nhận đối soát đủ hoặc chuyển trả đủ |

Ba tiêu chí Given–When–Then dùng trực tiếp cho nghiệm thu:

1. **Giao một phần:** Given hai kiện đã được phân bổ COD như bảng và được phép nhận từng kiện, B chưa giao; When trung tâm chấp nhận POD của DA-A-02 cùng RC-A-02; Then chỉ A đã giao, đơn hiển thị 1/2 kiện, ghi thu 300.000 VND, không tạo POD hay khoản thu cho B.
2. **Thiết bị gửi lại:** Given sự kiện DA-A-02 đã được chấp nhận từ một hệ nguồn; When chính hệ nguồn gửi lại cùng event_id và cùng nội dung; Then trả kết quả đã xử lý, số lần giao vẫn là hai lần DA-A-01 và DA-A-02, số lần thành công vẫn là một, tổng thu vẫn 300.000 VND và lưu dấu vết gửi lại. Nếu cùng khóa nhưng khác nội dung, giữ bản đã chấp nhận và chuyển xung đột sang xác minh, không tự ghi đè.
3. **Lệch bàn giao tiền:** Given biên nhận RC-A-02 là 300.000 VND và tiền bàn giao có chứng từ là 290.000 VND, không có điều chỉnh được duyệt; When tài chính đối chiếu; Then ghi thiếu bàn giao 10.000 VND và người xử lý, không giảm số đã thu, không đảo POD và không đưa 180.000 VND của B vào chênh lệch.

### Vì sao thiết kế như vậy?

- **Chọn kiện làm phạm vi xác nhận vật lý:** bảng kê và vận đơn có thể chứa nhiều kiện. Xác nhận theo A, B giúp kho nhập không nhận đủ trên hệ thống khi mới thấy A, đồng thời vẫn tổng hợp được tiến độ của đơn.
- **Tách người điều phối khỏi người xác nhận thực tế:** Cầu Nối có thể thúc đẩy xử lý nhưng không thay Bến Bình xác nhận giữ hàng hoặc thay tài chính xác nhận nhận tiền. Phân quyền theo vai trò và chặng giúp truy trách nhiệm mà không cấp quyền quá rộng.
- **Giữ bản ghi gốc và bổ sung sự kiện:** bàn giao bổ sung B không làm mất lần thiếu 09:40; tin muộn không làm mất POD. Cách này giữ được chuỗi chứng cứ để xác minh, đo lỗi bàn giao và giải thích thông tin chậm.
- **Tách trạng thái giao và sổ đối soát COD:** A đã giao là thực tế có POD; 10.000 VND thiếu bàn giao là việc tài chính chưa giải quyết. Gộp hai việc vào một trạng thái sẽ che mất một trong hai trách nhiệm.

Nhánh biên quan trọng là **cùng khóa sự kiện nhưng nội dung thay đổi**: không áp dụng như một bản gửi lại vô hại. Đơn vị nguồn phải cung cấp đề nghị điều chỉnh có tham chiếu; người có quyền kiểm tra ảnh hưởng đến kiện, lần giao và khoản thu trước khi chấp nhận sự kiện điều chỉnh. Không dùng quy tắc chống trùng để âm thầm bỏ mất xung đột bằng chứng.

## 8. Từ bản đồ các bên đến yêu cầu nghiệm thu

Một bản đồ chỉ ghi tên bên chưa đủ dùng để thiết kế hoặc kiểm thử. Mỗi điểm nối cần chuyển thành quy tắc và kết quả quan sát được.

| Tình huống kiểm tra | Điều kiện đầu vào | Kết quả cần nghiệm thu |
|---|---|---|
| Nhận thiếu tại đầu nhập | Bảng kê dự kiến A, B; Bến Bình chỉ xác nhận A | A có mốc nhận kho nhập; B chưa có mốc đó; ngoại lệ gắn với lần bàn giao và có bên phụ trách |
| Chỉ có tin chuyến đến | Đường Xa báo chuyến đến, chưa có kiểm đếm theo kiện | Có thể cập nhật mốc chuyến; không tự xác nhận kho nhập đã nhận đủ A và B |
| Đã nhận hàng nhưng chưa đủ điều kiện giao | Kiện có xác nhận nhập kho; điều kiện hồ sơ chưa được xác nhận đầy đủ | Không tạo lệnh xuất giao; hiển thị phần còn thiếu và bên cần xử lý |
| Giao một phần đơn | A có POD hợp lệ; B còn tại kho; chính sách cho phép nhận từng kiện | Chỉ A đã giao; đơn thể hiện 1/2 kiện; số phải thu của A là 300.000 VND |
| Quét hoặc gửi sự kiện trùng | Gửi lại cùng sự kiện giao A đã xử lý | Không tăng số lần giao thành công, số kiện đã giao hay COD đã thu |
| Cập nhật sai thứ tự | Tin đang giao xảy ra trước POD nhưng tới hệ thống sau POD | Giữ POD hợp lệ và trạng thái đã giao; vẫn lưu lịch sử tin đến muộn |
| Thiết bị mất kết nối | Dữ liệu giao nằm trên thiết bị, sau đó được gửi lại | Phân biệt chờ đồng bộ với đã xác nhận trung tâm; khi nhận đủ thì xử lý một lần, giữ hai mốc thời gian |
| Lệch tiền thu hộ | Biên nhận thu 300.000; chứng từ bàn giao 290.000 | Mở lệch 10.000, có người xử lý; không ghi đối soát đủ hoặc làm đổi POD |
| Người không có quyền xác nhận | Bên điều phối cố tạo xác nhận thực nhận thay kho | Không áp dụng chuyển bên giữ; ghi nhận thao tác bị từ chối hoặc chuyển yêu cầu xác minh đúng quy trình |
| Sửa sự kiện nhận sai kiện | Có đề nghị sửa kèm tham chiếu sự kiện gốc | Chỉ cập nhật theo quyền/phê duyệt quy định; giữ được lịch sử gốc và quan hệ điều chỉnh |

### Câu hỏi đi sâu khi làm việc với từng bên

- **Với kho:** thao tác nào là quét dự kiến, thao tác nào là xác nhận thực nhận? Nhận có điều kiện được biểu diễn ra sao? Ai được xác nhận vị trí cuối ca?
- **Với nhà vận tải:** mã nào nhận diện kiện, mã nào chỉ nhận diện lô? Có thể báo đủ lô nhưng thiếu chi tiết không? Khi đổi nhà thực hiện, ai cung cấp bằng chứng bàn giao?
- **Với bên xử lý hồ sơ:** dữ liệu lấy từ ai, phản hồi đến từ đâu, ai được sửa dữ kiện và ai xác nhận đã hoàn thành yêu cầu bổ sung?
- **Với đơn vị giao:** POD gắn với kiện hay cả đơn? Một lần giao lại có mã riêng không? Khi mất mạng, thao tác nào được lưu cục bộ và người điều phối nhìn thấy gì?
- **Với tài chính:** số phải thu được chốt ở thời điểm nào? Cách đối chiếu từ lần giao tới biên nhận, bảng kê và khoản chuyển tiền là gì? Ai được duyệt xử lý chênh lệch?
- **Với điều phối:** ai là đầu mối cho người bán, nhưng ai mới có quyền xác nhận từng thực tế? Khi hai nguồn mâu thuẫn, ai mở và ai đóng xác minh?

Không cần chọn công nghệ trước khi trả lời các câu hỏi này. Tích hợp quét mã, POD điện tử hay đồng bộ ngoại tuyến chỉ có ý nghĩa khi giúp kho và giao nhận ghi đúng sự kiện, tránh đếm trùng, truy được trách nhiệm và giảm thời gian xử lý ngoại lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Gán mọi việc cho một tác nhân “đối tác logistics” | Nhầm tên hợp đồng với vai trò thực hiện; không tìm được người xác nhận nhận thiếu hoặc tiền thiếu | Tách bên giữ hàng, điều phối, hồ sơ, giao cuối, tài chính theo từng chặng; ví dụ Cầu Nối mở yêu cầu, Bến Bình mới xác nhận thực nhận |
| Ghi kho nhập nhận đủ khi nhận tin “chuyến đã đến” | Dùng mốc chuyến làm bằng chứng theo kiện; kiện thiếu bị che và lệnh giao có thể tạo sai | Giữ mốc chuyến riêng; chỉ ghi nhận A khi kiểm đếm A, mở ngoại lệ cho B; yêu cầu nguồn, phạm vi kiện và biên bản nhận |
| Đánh dấu cả đơn đã giao từ một vận đơn con có POD | Nhầm đơn, kiện, vận đơn và lần giao; báo hoàn tất sai và thu nhầm tiền phần chưa giao | Ánh xạ W-LM-071-A tới P-071-A và DA-A-02; tổng hợp đơn 1/2 kiện, chỉ thu 300.000 VND theo phân bổ được chấp thuận |
| Xem “đã gửi hồ sơ” là được phép xuất kho giao | Nhầm hành động của bên được ủy quyền với kết quả có thẩm quyền; có thể đưa hàng đi khi điều kiện chưa đủ | Lưu yêu cầu, phiên bản hồ sơ và kết quả riêng; chỉ cho giao khi đủ điều kiện hồ sơ, đang giữ đúng kiện, không có lệnh giữ và có phân công |
| Tạo thêm lần giao hoặc COD khi thiết bị đồng bộ lại | Không nhận diện sự kiện gửi lại; tăng sai năng suất giao và nghĩa vụ nộp tiền | Dùng hệ nguồn + event_id, kiểm tra nội dung; bản giống nhau chỉ ghi dấu vết nhận lại, bản khác nhau chuyển xác minh; không chặn mọi quét của cùng kiện |
| Tin “đang giao” nhận sau ghi đè trạng thái đã giao | Xếp lịch sử theo giờ nhận thay vì quan hệ nghiệp vụ; người dùng tưởng hàng bị giao lại | Đối chiếu giờ xảy ra, giờ nhận, lần giao, nguồn và POD; tin 14:30 đến sau chỉ bổ sung lịch sử DA-A-02, không đảo kết quả 15:10 |
| Sửa COD đã thu từ 300.000 xuống 290.000 để bảng kê khớp | Nhầm thu từ người nhận với bàn giao cho tài chính; xóa dấu vết thiếu 10.000 VND | Giữ biên nhận 300.000 và chứng từ bàn giao 290.000, mở lệch 10.000; mọi điều chỉnh phải có căn cứ và người duyệt, không đổi POD |
| Sửa lần nhận thiếu thành nhận đủ sau khi tìm thấy B | Muốn lịch sử trông liền mạch; mất căn cứ xác định thời gian và bên xử lý thiếu | Giữ HO-071-IMPORT-01 lúc 09:40, thêm bàn giao bổ sung 12:30 liên kết ngoại lệ và quyết định đóng; kiểm tra được cả trước/sau |

## Bài thực hành

Các bài độc lập, tăng từ đối chiếu dữ kiện đến thiết kế xử lý ngoại lệ. Ngoài Bài 1 dùng tuyến An–Bình đã mô tả, mỗi bài dưới có bộ mã riêng; không cộng dồn hàng hay tiền giữa các bài. Mọi tuyến, quyền và chính sách bổ sung đều giả lập; hàng chỉ là hàng thông thường không nguy hiểm như phạm vi đầu bài.

### Bài 1. Đối chiếu tuyến An–Bình

Dùng đúng dữ kiện của `O-XB-071`, không thêm thuế, phí hoặc lần thu tiền khác:

1. Tại 09:40 ngày 13/04, xác định bên giữ hàng đã được xác nhận cho A và tình trạng xác nhận của B. Ai cần tham gia xử lý thiếu B?
2. Người điều phối đề nghị đánh dấu vận đơn quốc tế “đã nhận đủ tại đầu nhập” vì chuyến đã đến. Hãy nêu bằng chứng còn thiếu và phạm vi có thể cập nhật an toàn.
3. Tại 15:50, hệ thống nhận tin “đang giao” sau POD. Cần đối chiếu những dữ liệu nào trước khi quyết định có đổi trạng thái không?
4. Tính số kiện đã giao, COD đã thu, tiền đã bàn giao, chênh lệch phải xác minh và phần COD chưa thu cuối ngày. Gán từng số cho đúng đối tượng.
5. Viết một yêu cầu nghiệm thu bảo đảm tài chính không bị ghi nhận hai lần khi nhận lại cùng sự kiện giao A.

<details>
<summary>Đáp án gợi ý Bài 1: đối chiếu năm yêu cầu</summary>

1. A đã được Bến Bình xác nhận nhận. B chưa được kho nhập xác nhận nhận ở mốc đó; điểm giữ gần nhất có xác nhận vẫn thuộc chuỗi do Đường Xa tiếp nhận, cần đối chiếu bàn giao và dỡ nhận. Không suy vị trí hiện tại chỉ từ bản ghi cũ. Bến Bình ghi thiếu, Đường Xa kiểm tra phía giao/dỡ, Cầu Nối điều phối xác minh.
2. Còn thiếu bằng chứng nhận từng kiện hoặc một xác nhận đủ có phạm vi, nguồn và quyền hợp lệ theo quy tắc đã chốt. Chỉ cập nhật mốc chuyến đến và mốc nhận A đang có bằng chứng; không đổi cả hai kiện thành đã được kho nhập nhận.
3. Đối chiếu `occurred_at`, `received_at`, mã kiện, mã lần giao, nguồn, quyền xác nhận và POD. Ở dữ kiện đã cho, tin đang giao xảy ra lúc 14:30 trước giao thành công lúc 15:10 của cùng DA-A-02; nó chỉ bổ sung lịch sử, không đảo kết quả đã giao.
4. Đã giao **1 kiện** là A. COD đã thu **300.000 VND**, bàn giao có chứng từ **290.000 VND**, chênh lệch bàn giao **10.000 VND**, đều thuộc khoản thu của A. COD **180.000 VND** của B chưa được thu vì B chưa giao; không phải lệch của A. Đơn có tổng phân bổ **480.000 VND** nhưng chưa giao đủ và chưa đối soát hoàn tất.
5. Ví dụ: “Khi sự kiện giao thành công của DA-A-02 đã được chấp nhận, việc nhận lại cùng `event_id` từ cùng hệ nguồn phải trả kết quả đã xử lý, không tạo lần giao mới, không cộng thêm 300.000 VND và không thay liên kết tới RC-A-02; vẫn lưu được dấu vết nhận lại để kiểm tra.”

</details>

### Bài 2. Đồng bộ ngoại tuyến và xung đột sự kiện

**Đầu vào độc lập:** Đơn `O-082` có đúng một kiện sổ giấy `P-082`, vận đơn chặng cuối `W-082`, lần giao `DA-082-01`, COD bằng 0. Kho Nhánh đã bàn giao hợp lệ cho đơn vị giao Gió; kết quả hồ sơ đủ và không có lệnh giữ. Các thời điểm dưới cùng ngày 20/04/2027, UTC+07:00. Gió là nguồn có quyền báo giao; POD `POD-082` đã được kiểm tra hợp lệ.

| Hệ nguồn / event_id | Giờ xảy ra | Giờ trung tâm nhận | Nội dung |
|---|---|---|---|
| GIO / E-082-D | 10:20 | 10:50 | Giao thành công DA-082-01, tham chiếu POD-082; thiết bị mất mạng trước 10:50 |
| GIO / E-082-D | 10:20 | 10:52 | Giống hoàn toàn bản đã nhận lúc 10:50 |
| GIO / E-082-O | 09:50 | 10:55 | Đang giao DA-082-01 |
| GIO / E-082-D | 10:20 | 11:00 | Cùng mã nhưng đổi kết quả thành giao thất bại, bỏ POD; không có đề nghị sửa được duyệt |

**Yêu cầu đầu ra:** Lập bảng quyết định cho cả bốn lần nhận, nêu trạng thái kiện sau từng lần, số lần giao/số lần thành công cuối cùng, xử lý xung đột và thông tin trung tâm được phép công bố trước 10:50. Viết thêm một tiêu chí nghiệm thu cho lần nhận 11:00.

<details>
<summary>Đáp án gợi ý Bài 2</summary>

| Giờ nhận | Quyết định | Trạng thái và lý do |
|---|---|---|
| 10:50 | Chấp nhận bằng chứng từ nguồn có quyền | P-082 đã giao theo DA-082-01; lưu giờ xảy ra 10:20 và giờ nhận 10:50 để giải thích độ trễ |
| 10:52 | Nhận diện gửi lại GIO + E-082-D, không tạo kết quả mới | Vẫn đã giao; lưu dấu vết nhận lại vì nội dung giống nhau |
| 10:55 | Bổ sung lịch sử đang giao lúc 09:50 | Vẫn đã giao; sự kiện xảy ra trước POD của cùng lần giao không đảo kết quả |
| 11:00 | Cách ly bản xung đột và yêu cầu Gió xác minh | Giữ kết quả đã chấp nhận, không ghi đè POD chỉ vì bản mới đến sau; lưu được cả nội dung xung đột và đầu mối xử lý |

Cuối cùng có **một lần giao, một lần thành công**, COD bằng 0; không có lần giao thứ hai. Trước 10:50, trung tâm chưa nhận bằng chứng giao, nên chỉ công bố mốc đã xác nhận gần nhất và việc chưa có cập nhật mới; không khẳng định giao thất bại hay đã giao từ dữ liệu còn trên thiết bị.

Tiêu chí: Given GIO/E-082-D đã được chấp nhận kèm POD-082; When nhận lại cùng khóa nhưng kết quả khác, không có điều chỉnh hợp lệ; Then giữ kết quả và liên kết POD đã chấp nhận, không tăng số lần giao, tạo hồ sơ xung đột cho Gió và lưu hai bản để kiểm tra. Chỉ người có quyền mới quyết định điều chỉnh sau xác minh.

</details>

### Bài 3. Đối soát theo khoản thu, không theo tổng tiền của đơn

**Đầu vào độc lập:** Đơn `O-093` có ba kiện áo vải `P-093-X`, `P-093-Y`, `P-093-Z`, COD phân bổ lần lượt 120.000, 80.000, 50.000 VND. Tuyến giả lập cho nhận từng kiện, không thu phí hoặc quy đổi tiền. X đã giao, biên nhận `RC-093-X` thu 120.000; Y đã giao, `RC-093-Y` thu 80.000; Z chưa giao, còn ở kho. Bảng kê bàn giao `ST-093` có chứng từ nhận 120.000 cho RC-093-X và 75.000 cho RC-093-Y. Không có điều chỉnh được duyệt; chưa có bằng chứng chuyển trả người bán.

**Yêu cầu đầu ra:** Lập bảng theo từng kiện gồm đã giao/chưa giao, phải thu cho phần đã giao, thực thu, tiền bàn giao và chênh lệch; tính tổng. Nêu ai cung cấp chứng từ, ai xác nhận lệch và vì sao không được tính 50.000 của Z vào thiếu tiền bàn giao. Viết một tiêu chí nghiệm thu ngăn đánh dấu toàn đơn đã đối soát đủ.

<details>
<summary>Đáp án gợi ý Bài 3</summary>

| Kiện | Giao hàng | Phải thu phần đã giao | Thực thu | Đã bàn giao | Thiếu bàn giao |
|---|---|---:|---:|---:|---:|
| X | Đã giao | 120.000 | 120.000 | 120.000 | 0 |
| Y | Đã giao | 80.000 | 80.000 | 75.000 | 5.000 |
| Z | Chưa giao | 0 | 0 | 0 | 0 |
| Tổng (VND) | 2/3 kiện | 200.000 | 200.000 | 195.000 | 5.000 |

COD phân bổ toàn đơn là 250.000 VND; 50.000 của Z còn chờ thu khi giao, không phải tiền đã thu nhưng thiếu bàn giao. Đơn vị giao cung cấp POD, biên nhận X/Y và bảng kê tiền; tài chính đối chiếu chứng từ nhận và mở lệch 5.000 của RC-093-Y. Không đổi số thu Y xuống 75.000, vì bằng chứng thu và bằng chứng bàn giao chứng minh hai thực tế khác nhau. Cũng chưa thể ghi chuyển trả người bán vì chưa có bằng chứng tương ứng.

Tiêu chí: Given RC-093-X/Y thu tổng 200.000, ST-093 nhận 195.000 và Z chưa giao; When chạy đối soát; Then ghi thiếu 5.000 gắn RC-093-Y và người phụ trách, giữ Z chưa thu 50.000, không đánh dấu toàn đơn đối soát đủ, giao đủ hay chuyển trả đủ.

</details>

### Bài 4. Thiết kế điểm bàn giao có điều kiện hồ sơ

**Đầu vào độc lập:** Đơn `O-104` có hai kiện sổ giấy `P-104-M/N`, cùng vận đơn quốc tế `W-INT-104`, không COD. Nhà vận tải Biển Mây giao cho Kho Cổng theo bảng kê `MF-104-V1` dự kiến cả hai kiện. Ngày 21/04/2027, UTC+07:00: lúc 08:00 Kho Cổng xác nhận nhận M, chưa thấy N; lúc 08:30 nhận thông báo chuyến đã đến. Kết quả hồ sơ cho M đã đủ, cho N còn yêu cầu bổ sung. Lúc 11:00 N được tìm thấy, kiểm đếm và bàn giao bổ sung có chứng cứ. Hồ sơ của N vẫn chưa đủ; không có lệnh giữ riêng khác. Đơn vị giao Lá đã được phân công cho M, chưa được phân công cho N. Điều phối Trục chỉ được mở/theo dõi ngoại lệ; đơn vị hồ sơ Bút được gửi hồ sơ theo ủy quyền và chuyển kết quả có tham chiếu; không được tự tạo quyết định chấp thuận.

**Yêu cầu đầu ra:** Thiết kế một bảng quy tắc tối thiểu bốn dòng cho mốc 08:00, 08:30, 11:00 và điều kiện giao; chỉ rõ nguồn có quyền, phạm vi kiện và bằng chứng. Liệt kê các trường bắt buộc của bản ghi bàn giao, phân công người mở/đóng ngoại lệ theo giả định có nêu rõ. Viết hai tiêu chí Given–When–Then: một từ chối xác nhận nhận thay của Trục và một chặn N đi giao dù đã tìm thấy.

<details>
<summary>Đáp án gợi ý Bài 4</summary>

| Mốc / điều kiện | Nguồn và bằng chứng | Quy tắc và kết quả |
|---|---|---|
| 08:00 thực nhận | Kho Cổng xác nhận kiểm đếm M, Biển Mây đối chiếu phần giao theo MF-104-V1 | Chỉ M được nhận kho; mở ngoại lệ thiếu N; không kết luận vị trí hiện tại của N khi chưa có kiểm chứng |
| 08:30 chuyến đến | Thông báo từ nguồn vận tải được xác thực | Ghi mốc chuyến, không biến thành kiểm đếm đủ M/N hoặc kết quả hồ sơ |
| 11:00 nhận bổ sung | Kho Cổng và bên giao có bằng chứng kiểm đếm N, liên kết bản ghi thiếu | Thêm lần bàn giao N; đóng ngoại lệ thiếu sau kiểm tra theo quyền, giữ bản gốc; yêu cầu bổ sung hồ sơ N vẫn mở |
| Xuất giao | Kho xác nhận giữ đúng kiện, kết quả hồ sơ hợp lệ có tham chiếu, không có lệnh giữ, phân công giao hợp lệ | M đủ điều kiện tạo lệnh xuất theo dữ kiện, nhưng chỉ chuyển bên giữ sang Lá khi có bàn giao thực tế; N chưa đủ hồ sơ và chưa phân công nên bị chặn |

Bản ghi cần mã lần bàn giao, bên giao/nhận và vai trò người xác nhận, chặng, mã kiện dự kiến/thực nhận/thiếu, phiên bản bảng kê, giờ xảy ra/giờ ghi nhận/múi giờ, tình trạng, bằng chứng, kết quả hồ sơ liên quan và mã ngoại lệ. Những trường này tách số dự kiến khỏi thực tế và truy được nguồn xác nhận.

Giả định phân quyền đề xuất cho bài này: nhân viên Kho Cổng mở ngoại lệ khi kiểm đếm thiếu; giám sát kho được đóng sau khi đối chiếu chứng cứ với Biển Mây; Trục theo dõi/đôn đốc nhưng không thay kho xác nhận. Quyền này phải được các bên chốt khi triển khai. Bút chuyển yêu cầu tới bên cung cấp dữ kiện và cập nhật kết quả hồ sơ có nguồn hợp lệ; không đóng thiếu kiện thay kho.

1. Given Trục không có quyền xác nhận thực nhận; When Trục gửi xác nhận đã nhận N thay Kho Cổng; Then không áp dụng chuyển bên giữ, ghi dấu vết từ chối và chuyển yêu cầu tới kho; không mất thông tin ngoại lệ hiện có.
2. Given N đã được nhận bổ sung lúc 11:00 nhưng hồ sơ chưa đủ và chưa phân công; When yêu cầu xuất N đi giao; Then chặn lệnh, hiển thị cả hai điều kiện còn thiếu và đầu mối xử lý, vẫn giữ trạng thái đã nhận kho. Tìm được hàng không thay thế kết quả hồ sơ hoặc phân công giao.

</details>

## Câu hỏi tự kiểm tra

1. Một doanh nghiệp vừa điều phối vừa vận tải thì có thể chỉ lưu tên doanh nghiệp làm nguồn xác nhận cho mọi sự kiện không? Vì sao?
2. Người nhận cuối có mặc nhiên là bên chịu trách nhiệm toàn bộ hồ sơ nhập không? Cần xác nhận thêm điều gì?
3. Vì sao một vận đơn quốc tế không thể thay cho mã kiện và mã lần giao trong toàn bộ hành trình?
4. Một phiếu bàn giao ký xác nhận “nhận một, thiếu một” chứng minh điều gì và chưa chứng minh điều gì về nguyên nhân hoặc bồi thường?
5. Vì sao sự kiện cùng mã kiện nhưng ở hai điểm bàn giao khác nhau không được mặc nhiên coi là quét trùng?
6. Nếu đối tác chỉ cần xác nhận dỡ nhận kiện, họ có cần thấy giá bán, toàn bộ POD và mọi chứng từ COD của người nhận không? Thiết kế chia sẻ thế nào?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Không. Cần thêm vai trò đang thực hiện, chặng và quyền xác nhận, vì quyền điều phối không tự cấp quyền xác nhận nhận hàng hay tiền. Một doanh nghiệp có nhiều vai trò vẫn phải chịu kiểm tra đúng phạm vi của sự kiện.
2. Không. Cần xác nhận bên đứng tên/chịu trách nhiệm hồ sơ và phạm vi đại diện/ủy quyền trên tuyến thực tế. Địa chỉ người nhận chỉ phục vụ giao hàng, không tự xác lập trách nhiệm hồ sơ.
3. Vận đơn quản lý phạm vi chuyên chở, có thể chứa nhiều kiện và đổi giữa các chặng; một kiện lại có nhiều lần giao. Dùng chung một mã sẽ không chỉ ra được kiện nào thiếu hoặc POD thuộc lần giao nào, nên phải lưu các mã riêng cùng ánh xạ.
4. Chứng minh phạm vi thực nhận và phần chênh lệch tại điểm đó theo bằng chứng đã ký, không phải nhận đủ. Nó chưa tự xác định nguyên nhân thiếu, vị trí kiện còn lại hay nghĩa vụ bồi thường; các kết luận đó cần hồ sơ xác minh và quyết định đúng thẩm quyền.
5. Một kiện có thể được nhận hợp lệ nhiều lần bởi các bên nối tiếp. Phải xét hệ nguồn, event_id, loại hành động, lần bàn giao và nội dung; chỉ dựa mã kiện sẽ loại nhầm lịch sử thật và làm sai bên giữ hàng.
6. Không mặc nhiên cần. Cấp dữ liệu theo nhiệm vụ: mã kiện, bảng kê thuộc phạm vi, tình trạng và bằng chứng cần đối chiếu; giới hạn hoặc che thông tin giá bán/người nhận/tài chính không cần thiết. Tham chiếu bằng chứng phải ổn định nhưng truy cập vẫn kiểm soát theo vai trò, vì có mã tham chiếu không có nghĩa được xem mọi nội dung.

</details>

## Checklist nghiệm thu

- [ ] Mỗi điểm bàn giao chỉ rõ bên giao, bên nhận, chặng và người có quyền xác nhận; kiểm tra từ chối nguồn không có quyền.
- [ ] Mã đơn, kiện, vận đơn từng chặng và lần giao có ánh xạ; tra được POD về đúng kiện và đúng lần giao.
- [ ] Bảng kê có phiên bản và tách kiện dự kiến, thực nhận, thiếu; nhận A không tự sinh mốc nhận B.
- [ ] Thông báo chuyến đến không tự cập nhật đã nhận kho, đủ hồ sơ hoặc đã giao theo từng kiện.
- [ ] Quy tắc xuất giao kiểm tra giữ đúng kiện, kết quả hồ sơ có nguồn hợp lệ, lệnh giữ và phân công giao; nêu rõ điều kiện thiếu khi chặn.
- [ ] Giao một phần cập nhật đúng số kiện/đơn và số COD được phân bổ đã duyệt; không thu phần của kiện chưa giao.
- [ ] Gửi lại cùng hệ nguồn + event_id và cùng nội dung không tăng số lần giao hay tiền; nội dung xung đột được giữ để xác minh.
- [ ] Tin đến muộn được kiểm tra giờ xảy ra, giờ nhận, múi giờ, lần giao và quyền nguồn; không tự đảo POD hợp lệ theo thứ tự nhận tin.
- [ ] Trạng thái chờ đồng bộ của thiết bị được tách khỏi đã xác nhận trung tâm; đồng bộ lại không làm mất thời gian thực tế hoặc tạo trùng.
- [ ] Bàn giao bổ sung và sửa sai liên kết bản ghi gốc, lý do và quyền phê duyệt; lịch sử thiếu ban đầu vẫn truy được.
- [ ] Đối soát nối POD, biên nhận thu, bảng kê và chứng từ bàn giao/chuyển trả; chênh lệch có số tiền, loại tiền và đầu mối xử lý riêng.
- [ ] Bằng chứng chỉ chia sẻ với vai trò được phép; đối tác tra được phần mình cần mà không thấy dữ liệu người nhận/tài chính ngoài phạm vi.

## Kết luận

Phân tích các bên trong logistics xuyên biên giới không dừng ở việc vẽ người gửi, nhà vận tải và người nhận. Cần chỉ rõ từng bên đang đóng vai trò gì, nhận bàn giao đối tượng nào, có quyền xác nhận điều gì và dựa trên bằng chứng nào. Luồng vật lý, hồ sơ, giao hàng và tiền thu hộ phải liên kết nhưng không nhập làm một. Làm rõ được các điểm đó thì trạng thái giao một phần, thiếu kiện, quét trùng, tin đến muộn và lệch COD mới có quy tắc xử lý nhất quán, có người chịu trách nhiệm và có thể nghiệm thu.

## Tài liệu tham khảo

- [World Customs Organization — WCO Data Model](https://www.wcoomd.org/): tra cứu mục WCO Data Model về cấu trúc dữ liệu phục vụ cơ quan biên giới và trao đổi thông tin giữa các bên; dùng để đối chiếu vai trò, dữ liệu và chứng từ, không suy quy định cụ thể của từng nước từ mô hình chung.
- [UNECE — UN/CEFACT](https://unece.org/): tra cứu UN/CEFACT, Buy-Ship-Pay Reference Data Model và Recommendation No. 33 về Single Window; dùng để phân tích liên kết bên tham gia, quá trình thương mại–vận tải và trao đổi dữ liệu với cơ quan quản lý, không đồng nhất việc nộp dữ liệu với được chấp thuận.
- [GS1 — EPCIS](https://www.gs1.org/standards/epcis): tra cứu chuẩn chia sẻ sự kiện về đối tượng, thời gian, địa điểm và ngữ cảnh nghiệp vụ trong chuỗi cung ứng; dùng để đối chiếu thiết kế nhật ký quét, tiếp nhận và bàn giao giữa doanh nghiệp. Các mã, chính sách COD và ngưỡng kiểm tra trong bài là quy tắc giả lập, không phải yêu cầu do EPCIS đặt ra.
