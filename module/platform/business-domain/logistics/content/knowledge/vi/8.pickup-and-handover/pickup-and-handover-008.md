# Bảo quản hàng trên phương tiện trong hành trình về kho

> Nhận kiện tại điểm lấy mới bắt đầu một khoảng nhận giữ cần được kiểm soát, không chứng minh kiện sẽ giữ nguyên tình trạng cho đến cửa kho. Yêu cầu nghiệp vụ phải nối được từng kiện đã nhận, điều kiện bảo quản đã chấp thuận, sự cố quan sát được và bằng chứng kho tiếp nhận; xe đến nơi hoặc một lần quét không tự kết thúc trách nhiệm trên hành trình.

## Mục tiêu học tập

- Phân biệt danh sách kiện dự kiến, tập thực giữ trên từng chặng và tập kho đã chấp nhận theo đúng mức kiểm.
- Chuyển yêu cầu bảo quản của hàng thông thường thành điều kiện, mốc xác nhận và bằng chứng đủ để nghiệm thu.
- Lập kết quả bàn giao kho có bảo lưu mà vẫn xác định được người giữ từng kiện và công việc sự cố còn mở.
- Xử lý bản ghi bố trí, ảnh quan sát và chỉ dẫn tải lên muộn hoặc gửi lại mà không tạo thêm kiện hoặc đảo nhận giữ hiện tại.
- Đối chiếu kết quả chặng về kho với POD và COD đúng phạm vi, tách tiền chưa thu khỏi tiền đã thu chưa nộp.

Bài học xem xét chặng từ khi nhân viên lấy hàng chấp nhận kiện đến khi kho xác nhận nhận giữ đúng phạm vi. Đối tượng minh họa là sách, đồ nhựa gia dụng và hàng dễ vỡ thông thường, **không phải hàng nguy hiểm, thực phẩm, thuốc hay hàng cần chuỗi lạnh**. Các cấu hình xe, vùng đặt, số tiền, mã và mốc giờ dưới đây là dữ liệu của dịch vụ giả định. Đây là bài phân tích nghiệp vụ, không thay thế hướng dẫn vận hành xe, kỹ thuật chằng buộc, tiêu chuẩn an toàn hoặc quy trình xử lý vật liệu của người có chuyên môn.

## 1. Xác định đúng phạm vi bảo quản và nhận giữ

“Bảo quản trên xe” không chỉ là một ô chọn “có che mưa”. Phải chỉ rõ phần hàng đang thuộc chặng nào, ai đã nhận giữ, điều kiện nào có hiệu lực và bằng chứng nào xác nhận việc bàn giao tiếp theo.

| Đối tượng | Cần theo dõi trong chặng về kho | Không được dùng thay thế |
|---|---|---|
| Đơn hàng | Phần nhu cầu đã được nhận, phần còn ở người gửi | Một kiện được lấy không kéo cả đơn sang đã lấy |
| Kiện hàng | Danh tính vật lý, bao bì, tình trạng, nơi đặt và người giữ | Số lượt quét không phải số kiện riêng biệt |
| Vận đơn | Phạm vi dịch vụ và tập kiện liên quan | Nhãn vận đơn không chứng minh kho nhận mọi kiện |
| Nhiệm vụ lấy/chuyến về kho | Phân công, phạm vi xe thực giữ, điểm lấy và bàn giao | Kế hoạch xếp xe không phải danh sách thực nhận |
| Lần giao người nhận | Kết quả giao cuối và POD theo phần hàng | Bàn giao kho không phải giao cho người nhận cuối |
| Khoản thu | Phí phát sinh hoặc COD theo điều kiện riêng | Hàng được giữ tốt không chứng minh tiền đã thu/nộp |

Một chuyến có thể chở kiện của nhiều đơn và nhiều vận đơn. Ngược lại, các kiện của một đơn có thể về kho trên nhiều chuyến. Vì vậy, bản ghi chuyến cần liên kết với **tập kiện có hiệu lực theo từng chặng**, không chỉ lưu số lượng đầu chuyến rồi giữ nguyên đến cuối.

Cũng cần phân biệt ba dạng trách nhiệm:

- **Nhận giữ vận hành:** bên đang chấp nhận giữ phần hàng cụ thể, kèm thời điểm và điều kiện bàn giao.
- **Thực hiện công việc:** người được giao kiểm điều kiện, theo dõi hoặc đưa hàng tới điểm tiếp nhận.
- **Giải quyết sự cố:** người có quyền quyết định giữ lại, chuyển khu xử lý, kiểm thêm hoặc chấp thuận phương án khác.

Ba vai trò có thể do các cá nhân khác nhau thực hiện. Tên người lái trên lịch không tự chứng minh người đó có quyền mở kiện, sửa yêu cầu bảo quản hoặc kết luận nguyên nhân hư hỏng. Bài học chỉ mô tả trách nhiệm vận hành, không suy ra quyền sở hữu hay mức bồi thường pháp lý.

## 2. Chuyển yêu cầu bảo quản thành điều kiện kiểm được

Yêu cầu “giữ hàng cẩn thận” khó nghiệm thu vì không nêu điều gì được phép làm và khi nào phải dừng. Người phân tích cần đưa ra bộ câu hỏi đủ cụ thể cho từng loại kiện, theo quy trình dịch vụ đã được phê duyệt.

| Nhóm điều kiện | Câu hỏi cần chốt | Đầu ra nghiệp vụ hữu ích |
|---|---|---|
| Phạm vi dịch vụ | Xe/chặng có được chấp nhận chở nhóm hàng này không? | Cấu hình dịch vụ và phiên bản áp dụng |
| Bao bì lúc nhận | Mức kiểm ngoại quan nào đã làm, phần nào chưa kiểm? | Tình trạng ban đầu cùng ảnh/biên bản đúng kiện |
| Bố trí trên xe | Nhóm hàng được đặt tại vùng nào, có yêu cầu tư thế hay tránh tác động nào? | Chỉ dẫn theo quy trình được duyệt, người xác nhận thực hiện |
| Tương thích | Có được cùng chuyến với các nhóm hàng đang có không? | Kết quả kiểm theo danh mục tương thích được duyệt |
| Che chắn và tình trạng khoang | Điều kiện phương tiện đã được người có thẩm quyền xác nhận chưa? | Bản kiểm trước nhận/xuất và ngoại lệ còn mở |
| Nhận thêm giữa đường | Tập kiện và điều kiện bố trí thay đổi thế nào khi thêm điểm lấy? | Kiểm lại tải/điều kiện và phiên bản danh sách thực giữ |
| Thời gian | Có giới hạn vận hành hoặc mốc phải chuyển cấp không? | Mốc theo cấu hình dịch vụ, không tự suy từ ETA |
| Sự cố | Dấu hiệu nào phải báo và ai quyết định việc đi tiếp? | Luồng ngoại lệ, người xử lý và điều kiện giải phóng |
| Bàn giao kho | Kho nhận ở khu nào, xác nhận đến cấp kiện hay cấp đơn vị chứa? | Cửa nghiệm thu đúng phạm vi và mức kiểm |

**Điều kiện được khai báo, điều kiện được chấp thuận và điều kiện quan sát được là ba lớp khác nhau.** Người gửi có thể yêu cầu “không đặt vật khác lên trên”, nhưng nếu phương tiện/chặng hiện tại không đáp ứng thì cần phương án được chấp thuận, không chỉ in thêm nhãn. Một chỉ dẫn được duyệt cũng chưa chứng minh nhân viên đã áp dụng cho kiện cụ thể.

Đối với thao tác liên quan đến an toàn xe, xếp hàng hoặc thiết bị giữ hàng, yêu cầu chỉ định người đủ năng lực thực hiện theo quy trình của đơn vị. Hệ thống có thể cần lưu kết quả kiểm, căn cứ và quyền cho xuất, nhưng không nên biến vài trường trên biểu mẫu thành hướng dẫn kỹ thuật tự chế. Khi hàng chưa xác định hoặc có dấu hiệu không an toàn, không đưa vào luồng thông thường; chuyển người chuyên trách theo quy trình hiện hành.

### 2.1. Cấu hình không được đánh đồng với sự việc

Có thể có cấu hình: “kiện sách cần giữ khô; kiện dễ vỡ đặt trong vùng đã được duyệt cho nhóm này”. Dữ liệu thực hiện cần trả lời thêm:

- Ai kiểm khoang và điều kiện trước chuyến? Kết quả thuộc đúng xe, đúng thời điểm nào?
- Kiện nào được nhận vào vùng nào? Kết quả là người thực hiện xác nhận hay chỉ là phương án dự kiến?
- Sau điểm lấy thứ hai, bố trí có thay đổi không? Người nào kiểm lại?
- Nếu phát hiện hộp ẩm, phần hàng nào bị ảnh hưởng và điều gì còn chưa biết?

Không cần bắt nhân viên nhập một câu mô tả dài cho mỗi lần xe di chuyển. Cần chọn những mốc có thay đổi phạm vi, điều kiện hoặc căn cứ quyết định; thu thập đủ để nghiệm thu và xử lý ngoại lệ, tránh tạo thao tác trùng không đem lại bằng chứng mới.

## 3. Duy trì danh sách thực giữ qua từng điểm lấy

Một phương án bảo quản đúng trước điểm A có thể không còn đúng sau khi nhận thêm tại B. Danh sách thực giữ phải phản ánh các kiện đã có xác nhận bàn giao, không tự cộng toàn bộ số kiện khách khai.

Tại mỗi mốc, cần phân biệt:

1. **Dự kiến nhận:** tập kiện có trong kế hoạch đang hiệu lực.
2. **Được xuất trình:** những kiện nhân viên thực sự quan sát tại điểm lấy.
3. **Chấp nhận nhận giữ:** những kiện đã qua điều kiện nhận và được hai bên xác nhận đúng phạm vi.
4. **Chưa bàn giao/từ chối/chờ:** những kiện không đi vào tập thực giữ, kèm lý do và bên đang giữ.
5. **Đã bàn giao tiếp:** những kiện kho hoặc bên tiếp theo đã xác nhận nhận, không chỉ dỡ xuống.

Quy tắc kiểm đếm ở một chặng có thể viết như sau:

**Tập đang giữ sau mốc = tập đã giữ trước mốc + kiện mới được chấp nhận − kiện đã được bên tiếp theo chấp nhận.**

Phép cộng/trừ là trên danh tính kiện không trùng, không phải số bản ghi. Quét lại cùng kiện, in lại nhãn hoặc nhận bản tin gửi lại không tạo thêm phần tử. Nếu đổi nhãn hợp lệ, phải nối về cùng kiện vật lý; nếu hai nhãn mâu thuẫn thì mở xác minh, không tự chọn một mã để cân số lượng.

| Mốc thay đổi | Điều phải kiểm trước khi cho tiếp tục | Sai lầm cần chặn |
|---|---|---|
| Nhận thêm tại điểm sau | Phạm vi thực nhận, điều kiện bố trí, khả năng xe/chặng | Thêm kiện nhưng giữ nguyên kết quả kiểm cũ |
| Một kiện chưa sẵn sàng | Phần chưa nhận vẫn có chủ thể giữ và người xử lý | Đánh dấu cả vận đơn đã lấy đủ |
| Đổi phương tiện | Quyền phê duyệt, người nhận mới, tập kiện và tình trạng | Đổi biển số trên màn hình thay cho bàn giao |
| Dỡ tại kho | Đối chiếu từng kiện, mức kiểm, xác nhận tiếp nhận | Dỡ đủ số thùng nhưng chưa xác định danh tính |
| Chuyển khu ngoại lệ | Khu/người nhận giữ mới và hồ sơ sự cố liên kết | Cho rằng “có vấn đề” nghĩa là không ai nhận giữ |

Tổng khối lượng trong bảng kê giúp kiểm phạm vi và lập phương án. Tuy nhiên, khối lượng khớp không chứng minh đủ kiện hoặc bao bì không thay đổi. Nếu năm kiện dự kiến có tổng 35 kg, một lần cân chung 35 kg không thay cho việc xác định đúng năm mã kiện và tình trạng của chúng.

## 4. Kiểm soát hành trình bằng bằng chứng vừa đủ

Bảo quản là việc ngoài hiện trường; dữ liệu chỉ có giá trị khi mô tả đúng phạm vi đã quan sát. GPS, ảnh, mã quét và cảm biến có thể hỗ trợ nhưng không thay nhau chứng minh mọi điều.

| Dữ kiện | Có thể hỗ trợ kết luận | Chưa đủ để kết luận |
|---|---|---|
| Xe xuất phát từ điểm lấy | Phương tiện bắt đầu di chuyển theo nguồn quan sát | Mọi kiện trong kế hoạch đều có trên xe |
| Vị trí xe gần kho | Phương tiện ở vùng lân cận tại thời điểm nguồn báo | Kho đã nhận hàng, tình trạng mọi kiện đạt |
| Ảnh khoang tại một mốc | Phần nhìn thấy và bố trí được ghi trong ảnh | Mọi mặt kiện hoặc mọi thời điểm đều tương tự |
| Ảnh vỏ hộp ẩm | Có dấu ẩm tại mặt nhìn thấy của đúng kiện | Hàng bên trong đã hỏng hoặc xác định nguyên nhân |
| Kết quả kiểm điều kiện xe | Phạm vi đã kiểm theo quy trình và mốc ghi | Xe không thể phát sinh sự cố sau đó |
| Dữ liệu quan sát điều kiện | Giá trị đo của nguồn và vị trí/mốc áp dụng | Mọi kiện đều chịu cùng điều kiện, nội dung vẫn tốt |
| Xác nhận nhận của kho | Kho chấp nhận phạm vi được liệt kê, theo mức kiểm nêu | Tất cả công việc xác minh/bồi hoàn đã kết thúc |

Trong bài này không có điều kiện nhiệt độ chuyên biệt, không đặt ngưỡng cảm biến. Nếu một dịch vụ thật có yêu cầu riêng, hồ sơ cần chỉ ra nguồn yêu cầu, phạm vi áp dụng, chất lượng dữ liệu và người đánh giá; không tự lấy một số đo tiện có làm tiêu chuẩn nghiệm thu.

### 4.1. Các trường cần thiết cho mốc quan sát hoặc sự cố

Một bản ghi có thể cần các nhóm thông tin sau, tùy quyết định mà nó phục vụ:

- Mã sự kiện nguồn, loại sự việc và nguồn phát sinh.
- Mã chuyến/chặng, xe, người thao tác và vai trò tại thời điểm đó.
- Tập kiện hoặc đơn vị chứa bị quan sát; mức kiểm có chạm đến từng kiện bên trong hay không.
- Thời điểm sự việc, thời điểm nguồn ghi, thời điểm máy chủ nhận và thời điểm chấp nhận kết luận.
- Địa điểm quan sát; không mặc định nơi quét chính là nơi hàng vẫn đang nằm.
- Mô tả khách quan, tài liệu/ảnh liên quan, điều chưa xác định và đối tượng cần kiểm thêm.
- Hành động tạm thời theo quyền, người đang giữ hàng, người xử lý tiếp và trạng thái quyết định.
- Quan hệ với bản ghi bị sửa, biên bản bàn giao hoặc phiên bản chỉ dẫn đang được áp dụng.

Ví dụ mô tả phù hợp: “10:25, quan sát K-02 có vùng ẩm trên góc dưới ngoài hộp; ảnh ANH-02 cho thấy mã kiện và vị trí quan sát; chưa mở kiện”. Mô tả “hàng đã hỏng do xe dột” đi xa hơn dữ kiện nếu chưa có kiểm tra và kết luận của người có thẩm quyền.

Công nghệ nên được lựa chọn theo khoảng trống vận hành: thiếu liên kết ảnh–kiện, không biết ai đang giữ, hoặc không phân biệt thời điểm xảy ra và tải lên. Không cần thiết kế API hay thuật toán giám sát trong bài này; cần mô tả dữ liệu đủ cho quy tắc và tiêu chí nghiệm thu.

## 5. Xử lý bất thường mà không làm mất danh tính và trách nhiệm

Phát hiện bất thường không đồng nghĩa toàn chuyến phải chuyển cùng một trạng thái. Trước hết xác định tính an toàn và phạm vi theo quy trình, sau đó ghi rõ phần có thể xử lý bình thường và phần cần quyết định riêng.

```mermaid
flowchart TD
    A["Chấp nhận nhận giữ đúng tập kiện"] --> B["Xác nhận điều kiện và bố trí theo quy trình"]
    B --> C["Ghi danh sách thực giữ của chặng"]
    C --> D["Vận chuyển về điểm tiếp nhận kho"]
    D --> E{"Có thay đổi hoặc bất thường?"}
    E -->|Không| F["Đến điểm bàn giao và đối chiếu kiện"]
    E -->|Có| G["Kiểm an toàn theo quyền và ghi quan sát"]
    G --> H["Khoanh phạm vi và giao người quyết định"]
    H --> I["Lập phương án có căn cứ, giữ lịch sử"]
    I --> F
    F --> J["Kho xác nhận từng phần cùng bảo lưu"]
    J --> K["Đóng nhận giữ của chặng đúng phạm vi"]
    K --> L["Tiếp tục hồ sơ sự cố và nghĩa vụ khác"]
```

Các nhóm tình huống nên tách riêng:

| Tình huống | Đầu ra cần có | Điều không được suy |
|---|---|---|
| Bố trí không còn phù hợp sau nhận thêm | Kết quả kiểm lại, phương án được duyệt và tập kiện ảnh hưởng | Đã có chỗ trống nghĩa là được xếp vào bất kỳ vị trí nào |
| Bao bì biến đổi giữa hai mốc | Quan sát trước/sau, thời điểm phát hiện, hồ sơ xác minh | Biến đổi vỏ ngoài đồng nghĩa toàn bộ hàng mất phẩm chất |
| Kiện không có trong danh sách thực giữ | Xác minh danh tính, căn cứ nhận và bên đang giữ | Cứ thêm mã vào cuối bảng kê để đủ số |
| Xe hoặc chặng phải thay đổi | Bàn giao phần hàng thực tế với bên nhận mới, quyền phê duyệt | Sửa kế hoạch là trách nhiệm đã chuyển |
| Kho chưa sẵn sàng nhận | Phương án chờ được duyệt, người giữ và mốc chuyển cấp | Xe đã tới cổng là đã hết trách nhiệm |
| Kho nhận có bảo lưu | Phạm vi được nhận, tình trạng/ngoại lệ, khu giữ và người nhận | Bảo lưu nghĩa là kho không thực sự nhận giữ |
| Hàng chưa rõ hoặc có dấu hiệu không an toàn | Chuyển luồng chuyên trách theo quy trình | Tự mở, thử, đóng lại hoặc tiếp tục chở để giữ tiến độ |

Hành động tạm thời không được viết thành một kết luận nguyên nhân. Có thể cần giữ riêng một kiện chờ kiểm trong phạm vi được phép, nhưng hồ sơ vẫn phải ghi bên nhận giữ gần nhất, quan sát hiện tại và quyết định chưa có. “Chờ xử lý” là trạng thái công việc, không phải một địa điểm hay người giữ hàng.

Việc dừng xe, tiếp cận hàng, xếp dỡ hoặc thay phương tiện phải do người đủ năng lực thực hiện theo quy trình an toàn của đơn vị. Đề bài nghiệp vụ cần yêu cầu xác nhận điều đó, không tự ấn định thao tác kỹ thuật hay cho phép bỏ qua an toàn để kịp giờ kho.

## 6. Bàn giao kho là một cổng tiếp nhận riêng

Cần mô tả ít nhất ba mốc khác nhau:

1. **Đến điểm tiếp nhận:** xe đã tới nơi dự kiến; kiện vẫn thuộc bên đang giữ trên chặng cho đến khi có căn cứ chuyển nhận giữ.
2. **Xuất trình/dỡ hàng:** hàng được đưa vào phạm vi đối chiếu theo quy trình; chưa tự chứng minh kho chấp nhận đủ.
3. **Kho xác nhận nhận:** bên nhận có thẩm quyền chấp nhận đúng tập kiện, tình trạng và mức kiểm; đây mới là căn cứ kết thúc nhận giữ của chặng trong cấu hình ví dụ.

Nếu kho nhận năm kiện nhưng một kiện đi vào khu ngoại lệ, kết quả có thể là **năm kiện được kho nhận giữ, bốn kiện đi luồng thường, một kiện chờ kiểm**. Không ghi thành bốn kiện đã bàn giao rồi bỏ mất kiện thứ năm, cũng không ghi năm kiện đều “tốt” để khép chuyến.

Bên nhận cần thấy liên kết từ ghi nhận ban đầu đến sự cố và kết quả tại kho. Chỉ gửi ảnh qua nhóm chat không đủ nếu biên bản nhận không chỉ ra ảnh thuộc kiện nào hoặc người ký không biết đang bảo lưu điều gì. Nội dung bảo lưu phải mô tả quan sát và giới hạn xác nhận, không dùng câu chung “có thể hỏng” thay cho dữ kiện.

### 6.1. Điều kiện đóng phần nhận giữ của chuyến

Có thể đóng phần nhận giữ đối với một kiện khi:

- Kiện đã được xác định đúng danh tính và phạm vi chuyến.
- Kho/bên tiếp theo có xác nhận hợp lệ nhận giữ kiện đó tại mốc thật.
- Bằng chứng bàn giao chỉ ra tình trạng, mức kiểm và bảo lưu nếu có.
- Không còn một công việc chưa rõ về ai đang giữ chính kiện đó.

Đóng nhận giữ không tự đóng điều tra sự cố, tranh chấp chứng từ, xử lý thương mại hoặc COD. Nếu một chứng từ được tải lên muộn, cần ghi mốc máy chủ biết và mốc kết luận được chấp nhận; không sửa lại rằng mọi bộ phận đã biết từ lúc xe vào cổng.

## 7. Ví dụ hoàn chỉnh: năm kiện về kho, một kiện có bao bì ẩm

### 7.1. Dữ kiện và quy tắc dịch vụ giả định

Chuyến `CX-808` do nhân viên `NV-M` thực hiện trên xe `XE-08`, lấy tại hai điểm A và B rồi về kho `KHO-H`. Phương tiện và quy trình bố trí đã được người phụ trách xác nhận phù hợp với hàng thông thường của chuyến. Không có hàng nguy hiểm hoặc yêu cầu nhiệt độ riêng.

| Đơn/vận đơn | Kiện | Hàng mô tả | Khối lượng khai để lập kế hoạch | COD kế hoạch |
|---|---|---|---:|---:|
| DH-A / VD-A | K-01 | Sách đã đóng hộp | 8 kg | 200.000 đồng |
| DH-A / VD-A | K-02 | Đồ gốm gia dụng đã đóng hộp | 6 kg | 300.000 đồng |
| DH-A / VD-A | K-03 | Hộp nhựa gia dụng | 4 kg | 150.000 đồng |
| DH-B / VD-B | K-04 | Vở đã đóng hộp | 10 kg | 250.000 đồng |
| DH-B / VD-B | K-05 | Đồ nhựa lưu trữ | 7 kg | 100.000 đồng |
| DH-B / VD-B | K-06 | Khung tranh đã đóng hộp | 5 kg | 50.000 đồng |
| **Tổng kế hoạch** | **6 kiện** | | **40 kg** | **1.050.000 đồng** |

Quy tắc của tình huống:

- Được phép nhận từng kiện. Danh sách chưa được giao vẫn do người gửi giữ, có đầu mối xác nhận kế hoạch sau.
- Bàn giao lấy và bàn giao kho đều cần bên nhận chấp nhận tập kiện cụ thể. Vào cổng, dỡ xuống và chụp ảnh không tự thay thế xác nhận đó.
- Nhóm sách/vở cần giữ khô; đồ gốm được bố trí theo vùng và quy trình riêng đã được duyệt. Bản kiểm không kết luận chất lượng hàng bên trong hộp kín.
- Nếu quan sát bao bì thay đổi, phải tạo hồ sơ theo kiện, bảo toàn ảnh trước/sau và chuyển người có quyền. Quyết định tiếp tục về kho cần có căn cứ về điều kiện thực hiện; không mặc định tất cả trường hợp đều được đi tiếp.
- KHO-H có luồng tiếp nhận thường và khu ngoại lệ `XN-1`. Kho có thể chấp nhận nhận giữ với bảo lưu; người nhận phải được phân quyền đúng khu.
- Phí vận chuyển được thanh toán riêng, không cộng vào các khoản COD trong bảng. COD chỉ thu cho kiện được người nhận cuối chấp nhận theo chính sách giả định.

Tại điểm A, các vùng đặt `Z-1`, `Z-2`, `Z-3` là nhãn vị trí nội bộ theo phương án được duyệt, không phải tiêu chuẩn kỹ thuật chung. Việc xác nhận đặt đúng vùng do nhân viên thực hiện sau thao tác; bản dự kiến không được tự đánh dấu thành thực tế.

### 7.2. Nhật ký nhận, bảo quản và tiếp nhận kho

Các mốc dưới đây cùng ngày D0; “máy chủ nhận” chỉ ghi khi cần phân biệt việc tải lên.

| Mốc | Dữ kiện/bằng chứng | Quyết định và phạm vi có căn cứ |
|---|---|---|
| 08:40 | Kiểm điều kiện XE-08 theo quy trình, kết quả hợp lệ cho cấu hình chuyến | Được thực hiện nhận hàng trong phạm vi đã duyệt; chưa có kiện nào được nhận |
| 09:00 tại A | A và NV-M xác nhận K-01, K-02, K-03; ảnh đầu vào không ghi bất thường nhìn thấy | NV-M nhận giữ 3 kiện, 18 kg theo dữ liệu kế hoạch; không xác nhận bên trong |
| 09:10 | Nhân viên ghi đã bố trí ba kiện theo phương án; trạng thái điểm A hoàn tất đúng phạm vi | Danh sách thực giữ v1 gồm ba mã, không phải cả sáu mã của chuyến |
| 10:00 tại B | K-04 và K-05 được xuất trình/chấp nhận; K-06 chưa đóng xong, B xác nhận còn giữ | Nhận thêm 2 kiện; danh sách thực giữ v2 là 5 kiện, 35 kg; K-06 chưa nhận |
| 10:10 | Kiểm lại điều kiện bố trí theo quy trình sau nhận thêm; kết quả được chấp thuận | Có căn cứ đi chặng B–KHO-H với đúng năm kiện; không dùng kiểm 08:40 thay cho mốc này |
| 10:25 | Tại điểm dừng hợp lệ theo quy trình, quan sát góc dưới ngoài hộp K-02 có dấu ẩm; ảnh ANH-02 nối đúng mã; thiết bị mất mạng | Mở hồ sơ BT-02, ghi quan sát tại 10:25; chưa kết luận nguyên nhân hoặc chất lượng đồ gốm |
| 10:35 | Người phụ trách tiếp nhận thông tin qua kênh được phép, duyệt phương án theo quy trình: giữ điều kiện bảo vệ được xác nhận, về XN-1 để kho kiểm; quyết định QD-02 có bằng chứng | NV-M vẫn giữ K-02; có quyết định đi tiếp đúng phạm vi, không coi sự cố đã giải quyết |
| 10:55 | Máy chủ nhận EV-AM-02; 10:56 nhận lại cùng mã/nội dung | Một quan sát, một hồ sơ BT-02; bản gửi lại không thành sự cố thứ hai |
| 11:00 | XE-08 vào cổng KHO-H | Xe đến nơi; cả năm kiện chưa tự chuyển nhận giữ sang kho |
| 11:10 | Kho và NV-M đối chiếu mã/tình trạng; kiểm nhận theo phạm vi bàn giao | Bốn kiện không ghi bất thường mới; K-02 có bảo lưu ngoại quan và hồ sơ BT-02 |
| 11:20 | Người nhận kho có quyền ký BG-KHO-01: nhận K-01, K-03, K-04, K-05 vào luồng thường; nhận K-02 giữ tại XN-1 với bảo lưu | Kho nhận giữ đủ 5 kiện; NV-M kết thúc nhận giữ chặng với đúng năm mã |
| 11:25 | Máy chủ nhận bản ghi bố trí 10:10 tải lên muộn | Bổ sung lịch sử; không đưa K-02 từ kho trở lại xe, không xóa quan sát ẩm |
| 13:00 | Người có thẩm quyền ghi kết quả kiểm và xử lý bao bì K-02 theo quy trình; ảnh trước/sau, việc thay phần vỏ liên kết cùng mã kiện | Ghi công việc đã làm và giới hạn kiểm; không tự kết luận bồi thường hoặc tạo kiện mới |

Không dùng “về XN-1” như một cách né xác nhận nhận giữ. Ở 11:20, người nhận kho đã nhận chính K-02, có nơi giữ và tình trạng. Hồ sơ sự cố có thể còn mở sau đó để làm rõ nguyên nhân và hành động thương mại, nhưng hàng không còn thuộc danh sách NV-M đang giữ.

### 7.3. Sản phẩm đầu ra: phiếu bàn giao và bảng phạm vi

**Phiếu nhận giữ của chặng CX-808** cần chỉ ra:

| Chỉ tiêu tại 11:20 | Kết quả |
|---|---|
| Dự kiến ban đầu | 6 kiện, 40 kg theo dữ liệu lập kế hoạch |
| Đã nhận tại A | K-01, K-02, K-03 |
| Đã nhận tại B | K-04, K-05 |
| Chưa được hãng nhận | K-06, 5 kg kế hoạch; B còn giữ, đầu mối xử lý là điều phối yêu cầu lấy |
| Thực giữ trên chặng về kho | 5 kiện, 35 kg kế hoạch của năm kiện; không phải phép cân chung mới |
| Kho nhận luồng thường | K-01, K-03, K-04, K-05 |
| Kho nhận tại XN-1 | K-02, bảo lưu quan sát vỏ ẩm; BT-02 và QD-02 liên kết |
| Còn trên xe sau bàn giao | 0 kiện trong tập thực giữ đã xác nhận |
| Sự cố chưa khép toàn bộ | BT-02 tiếp tục theo người xử lý được giao; không cản việc xác nhận ai đang giữ K-02 |

Các phương trình đối chiếu:

- Kế hoạch ban đầu: **6 = 5 đã nhận + 1 chưa nhận**.
- Khối lượng kế hoạch cùng phạm vi: **40 = 35 + 5 kg**.
- Kho tiếp nhận: **5 = 4 luồng thường + 1 khu ngoại lệ**.
- Nhận giữ chặng sau bàn giao: **5 đã nhận từ người gửi − 5 kho chấp nhận = 0 còn trên xe**.

Không đổi bảng kế hoạch ban đầu thành năm kiện để làm “khớp thực tế”. Có thể tạo phiên bản kế hoạch tiếp theo cho K-06, nhưng hồ sơ CX-808 vẫn giải thích được vì sao có sáu dự kiến và chỉ năm đã nhận. Cũng không cộng K-02 vào cả “đã bàn giao” và “chưa bàn giao” chỉ vì hồ sơ sự cố còn mở.

### 7.4. Vì sao chọn cách thiết kế này?

1. **Tách danh tính và tình trạng:** K-02 vẫn là cùng kiện khi bao bì được xử lý theo quyền; nhãn hoặc ảnh mới không tạo thêm hàng. Nếu thực sự tách/gộp nội dung, phải có quy trình thay cấu trúc khác, không mượn bản sửa ngoại quan.
2. **Tách nơi giữ với việc cần làm:** KHO-H nhận giữ đủ năm kiện, nhưng K-02 đi vào luồng kiểm riêng. Người tìm hàng thấy đúng nơi giữ, người xử lý sự cố thấy đúng công việc còn mở.
3. **Tách bằng chứng theo mốc:** kiểm 08:40, bố trí sau A, kiểm lại sau B và quan sát 10:25 là những kết quả khác nhau. Một ảnh không được đại diện cho mọi thời điểm của chuyến.
4. **Tách kết thúc chặng với kết thúc mọi nghĩa vụ:** NV-M đã bàn giao đúng phạm vi; hồ sơ BT-02, K-06 chưa lấy và COD tương lai có chủ thể riêng. Không dùng một nút “hoàn tất chuyến” để xóa cả ba.

Nếu ở 10:35 chưa có phương án hợp lệ hoặc điều kiện an toàn chưa được xác nhận, **không mặc định áp dụng nhánh đi tiếp của bảng**. Hồ sơ phải giữ mốc chờ quyết định, bên đang giữ và người xử lý theo quy trình. Đây là nhánh độc lập, không được cộng thêm một lần vận chuyển hay một khoản tiền vào kết quả của luồng chính.

### 7.5. Liên kết POD và COD sau chặng về kho

Ngày D1, các kiện K-01, K-03, K-04, K-05 được giao cho người nhận cuối, có POD theo đúng kiện/lần giao. K-02 không giao, sau đó được hoàn theo chỉ dẫn hợp lệ của nhánh dịch vụ; K-06 chưa từng vào mạng ở CX-808.

| Phần hàng | Kết quả hàng ở nhánh này | COD thực thu được chấp nhận |
|---|---|---:|
| K-01 | Giao thành công theo POD-01 | 200.000 đồng |
| K-02 | Không giao; hoàn theo bằng chứng riêng | 0 đồng |
| K-03 | Giao thành công theo POD-03 | 150.000 đồng |
| K-04 | Giao thành công theo POD-04 | 250.000 đồng |
| K-05 | Giao thành công theo POD-05 | 100.000 đồng |
| K-06 | Chưa nhận vào chuyến, còn ở người gửi | 0 đồng |
| **Tổng thực thu** | | **700.000 đồng** |

Bảng kê thô có năm dòng thu vì phiếu K-04 bị gửi lại: 200.000 + 150.000 + 250.000 + 100.000 + 250.000 = **950.000 đồng**. Hai dòng 250.000 đồng liên quan cùng phiếu thu K-04 đã được xác định là một giao dịch và một bản gửi lại, không phải hai khoản thu độc lập. Sau loại bản trùng theo danh tính giao dịch và căn cứ, tổng thực thu là **700.000 đồng**.

Quỹ xác nhận nhận **690.000 đồng**, nên chênh nộp cần xử lý là **10.000 đồng**. Không lấy 1.050.000 đồng COD kế hoạch trừ 690.000 đồng rồi gọi 360.000 đồng là thất thoát: 300.000 thuộc K-02 chưa thu và 50.000 thuộc K-06 chưa nhận, không phải tiền nhân viên đã thu rồi chưa nộp. Không sửa POD hợp lệ hoặc quan sát vỏ ẩm để làm cân bảng kê tiền.

Việc giữ hàng trên xe được nghiệm thu ở chặng về kho, kết quả giao cuối có lần giao/POD riêng, tiền có phiếu thu/bảng kê riêng. Liên kết các hồ sơ giúp truy vết nhưng không cho phép một hồ sơ thay thế toàn bộ các hồ sơ khác.

## 8. Quy tắc nghiệp vụ và tiêu chí nghiệm thu

Các tiêu chí dưới đây mô tả kết quả quan sát được, không ấn định công nghệ triển khai:

| Mã | Tình huống | Điều kiện đạt |
|---|---|---|
| AC-01 | Nhận thêm tại điểm B | Danh sách thực giữ tăng đúng K-04/K-05; không tự thêm K-06 |
| AC-02 | Đổi bố trí sau nhận thêm | Lưu kết quả kiểm/phương án theo quyền cho phạm vi mới; không sửa kết quả ban đầu |
| AC-03 | Một kiện có vỏ bất thường | BT-02 gắn đúng K-02, quan sát và giới hạn kiểm; không tự gán mọi kiện cùng tình trạng |
| AC-04 | Bản ghi ngoại tuyến được gửi lại | Giữ một sự kiện có hiệu lực; bản truyền lại có dấu vết, không tăng số kiện/sự cố |
| AC-05 | Bố trí 10:10 tải lên sau bàn giao kho | Bổ sung lịch sử nhưng không đổi người giữ hiện tại hoặc xóa BT-02 |
| AC-06 | Xe vào cổng kho | Chỉ ghi đến điểm; không kết thúc nhận giữ năm kiện |
| AC-07 | Kho nhận có bảo lưu | Ghi đủ năm mã, bốn luồng thường/một XN-1; người nhận và phạm vi bảo lưu rõ |
| AC-08 | Một kiện chưa được kho chấp nhận | Chỉ đóng phần đã có bằng chứng; kiện còn lại có bên giữ và đầu mối xử lý |
| AC-09 | Xử lý bao bì K-02 theo quyền | Giữ danh tính kiện, ảnh trước/sau, thời điểm và người thực hiện; không tạo kết quả kiểm nội dung không có căn cứ |
| AC-10 | Chuyến hoàn tất nhận giữ | Tập còn trên xe bằng rỗng sau khi kho nhận đủ; BT-02 và K-06 vẫn có công việc riêng |
| AC-11 | Tính COD sau giao một phần | Loại bản gửi lại K-04, thực thu 700.000; không coi COD chưa thu là thiếu nộp |
| AC-12 | Quỹ xác nhận 690.000 | Mở chênh 10.000 đúng người/phiếu/bảng kê; không đảo kết quả giao hay nhận kho |

Cần kiểm cả nhánh chưa đủ căn cứ. Ví dụ, kho chỉ có bản quét một bao ngoài nhưng chưa xác nhận danh sách kiện bên trong theo mức kiểm của dịch vụ: không tự nghiệm thu rằng mọi kiện đã được kiểm ngoại quan tại kho. Mô tả đúng mức xác nhận rồi tạo công việc đối chiếu tiếp, thay vì ép một trạng thái “đã nhận tốt” cho vừa quy trình.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả vận hành | Cách sửa cụ thể |
|---|---|---|
| Tạo vận đơn xong là đưa tất cả kiện vào danh sách trên xe | K-06 chưa bàn giao bị báo mất trên hành trình | Tạo tập thực giữ từ xác nhận nhận từng kiện; để phần chưa lấy riêng |
| Có nhãn dễ vỡ thì mặc định điều kiện bố trí đã đạt | Chỉ dẫn trên nhãn không được kiểm trong phương án thực tế | Kiểm điều kiện dịch vụ và ghi xác nhận thực hiện theo quy trình được duyệt |
| Dùng ảnh đầu chuyến chứng minh cả hành trình | Bỏ sót thay đổi sau nhận thêm hoặc sự cố giữa đường | Ghi mốc có thay đổi, liên kết phạm vi kiện và ảnh trước/sau |
| Nhìn vỏ ẩm rồi kết luận đồ bên trong hỏng do xe | Kết luận vượt quan sát, khó xác minh nguyên nhân và trách nhiệm | Ghi đúng dấu hiệu, giới hạn kiểm và chuyển người có quyền đánh giá |
| GPS tới kho tự đóng toàn bộ nhận giữ | Hàng chờ dỡ/chờ nhận không còn người chịu trách nhiệm | Tách đến cổng, xuất trình và kho chấp nhận từng phần |
| Đưa kiện vào khu ngoại lệ nhưng bỏ khỏi bảng kho nhận | Hai bên không xác định được ai đang giữ kiện | Kho ghi nhận giữ có bảo lưu, khu giữ và người nhận rõ ràng |
| Bản ghi bố trí cũ đến muộn ghi đè trạng thái mới | Kiện đã ở kho bị quay lại xe, sự cố bị xóa | Lưu lịch sử theo sự việc, kiểm điều kiện áp hiệu lực trước khi đổi kết luận hiện tại |
| Lấy COD kế hoạch trừ quỹ để tính thiếu nộp | Gộp tiền chưa thu với tiền đã thu chưa nộp | Đối chiếu phiếu thu hợp lệ với quỹ; tách kiện chưa giao/chưa nhận và bản trùng |

## Bài thực hành

Mỗi bài là một tình huống độc lập, không cộng vào bộ dữ liệu CX-808.

### Bài 1 — Kho nhận đủ nhưng có bảo lưu

Chuyến T-1 nhận tại người gửi bốn kiện A, B, C, D. Xe vào cổng kho lúc 10:00; lúc 10:20 kho chấp nhận A, B, C vào luồng thường và D vào khu kiểm với bảo lưu “vỏ móp bên ngoài, chưa kiểm nội dung”. Biên bản có người nhận được phân quyền. Lúc 10:30, nhân viên điều phối đề nghị chỉ đánh dấu ba kiện đã bàn giao vì hồ sơ D chưa đóng.

Yêu cầu: lập bảng bên đang giữ từng kiện tại 10:05 và 10:25; tính số kiện còn trên xe theo bằng chứng; viết hai tiêu chí chặn việc đánh đồng bảo lưu với chưa nhận giữ. Không kết luận chất lượng nội dung D.

### Bài 2 — Nhận thêm và bản ghi tải lên muộn

Xe T-2 nhận K1, K2 lúc 08:00. Điểm sau dự kiến K3, K4 nhưng chỉ K3 được bàn giao lúc 09:00. K4 còn do người gửi giữ. Mốc kiểm bố trí sau nhận K3 xảy ra 09:10 nhưng tải lên 11:00. Kho đã chấp nhận K1, K2, K3 lúc 10:30. Lúc 11:02 máy chủ nhận lại bản ghi 09:10 cùng mã/nội dung.

Yêu cầu: xác định tập đang giữ trên chặng 09:20 và sau 10:30; nêu cách xử lý hai lần tải lên; chỉ ra ba kết luận không được rút ra từ bản ghi bố trí này. Viết một đầu ra cần có cho phần K4 chưa lấy.

### Bài 3 — Tách sự cố ngoại quan và chênh nộp

Một chuyến về kho có P1, P2, P3. Vỏ P2 có vết rách được ghi ảnh và kho nhận giữ có bảo lưu. Nhánh giao cuối sau đó: P1 được giao, thực thu 180.000 đồng; P2 không giao, COD kế hoạch 220.000; P3 được giao, thực thu 120.000. Bảng kê có ba dòng: phiếu TH1 180.000; TH3 120.000; TH3 120.000 gửi lại cùng giao dịch. Quỹ xác nhận 290.000 đồng. Không có phí, khấu trừ hoặc khoản thu nào khác trong tình huống.

Yêu cầu: tính tổng dòng thô, thực thu không trùng và chênh nộp; lập bảng phân biệt hồ sơ ngoại quan, kết quả giao, nhận giữ kho và tiền; viết ba điều không được tự thay đổi để làm khớp số. Không suy rằng vết rách là nguyên nhân duy nhất của việc P2 không giao.

### Bài 4 — Chỉ dẫn mới chưa được áp dụng và bản ghi cũ đến muộn

Xe T-4 có ba kiện hàng thông thường A, B, C. Nhân viên M đã nhận giữ A/B lúc 08:20 và C lúc 09:00, có xác nhận của người gửi; ảnh đầu vào không ghi bất thường nhìn thấy. M xác nhận đã bố trí cả ba theo phương án v1 lúc 09:05. Lúc 09:12, điều phối gửi chỉ dẫn v2 đổi vị trí của B theo quy trình đã duyệt, nhưng thiết bị của M mất mạng. Có bản ghi M xác nhận tiếp nhận v2 lúc 09:45, không có căn cứ đã nhận trước mốc này; lúc 09:50 mới có xác nhận thực hiện v2.

Lúc 09:30, tại điểm dừng phù hợp quy trình, M ghi nhận một góc vỏ hộp B có dấu ẩm, chụp đúng mã và chưa mở kiện. Người phụ trách nhận thông tin qua kênh được phép lúc 09:35, ghi quyết định có căn cứ cho về khu nhận có bảo lưu của kho; không kết luận nguyên nhân hay tình trạng bên trong. Xe đến cổng lúc 10:05; kho chấp nhận A/C lúc 10:20, chưa chấp nhận B. Kho chấp nhận B vào khu ngoại lệ lúc 10:35, có người nhận đúng quyền và bảo lưu ngoại quan. Hồ sơ sự cố B vẫn chưa có kết luận cuối. Bản ghi bố trí v1 lúc 09:05 tải lên 10:45 và gửi lại cùng mã/nội dung lúc 10:46.

Yêu cầu: (a) lập bảng người giữ A/B/C và phần nhận giữ chặng còn mở tại 09:40, 10:25 và 10:40; (b) tách bằng chứng ban hành, tiếp nhận và thực hiện v2, nêu điều chưa được phép kết luận về dấu ẩm; (c) quy định tác động của hai lần tải bản ghi v1; (d) viết ba tiêu chí nghiệm thu cho bàn giao từng phần, dữ liệu muộn và sự cố chưa khép. Không tự thêm kết quả giao cuối hoặc tiền vào tình huống này.

<details>
<summary>Đáp án gợi ý Bài thực hành 1–4</summary>

1. **Bài 1 — Nhận giữ có bảo lưu:** kết quả tại hai mốc như sau.

   | Mốc | A/B/C | D | Tập nhận giữ chặng còn mở |
   |---|---|---|---|
   | 10:05 | Bên giữ trước đó, chưa có bằng chứng kho nhận | Bên giữ trước đó | A, B, C, D: 4 kiện |
   | 10:25 | Kho đã chấp nhận luồng thường | Kho đã chấp nhận khu kiểm có bảo lưu | Rỗng: 0 kiện |

   Tại 10:05, đến cổng chưa chuyển nhận giữ nên chưa được giải phóng bên giữ trước. Tại 10:25, kho đã nhận cả bốn kiện; việc D chờ kiểm không biến nó thành chưa bàn giao. Hai tiêu chí đạt: **khi** kho nhận D có bảo lưu hợp lệ, **thì** danh sách kho giữ vẫn có D với đúng khu/người nhận; **khi** đóng nhận giữ chặng, **thì** hồ sơ kiểm tiếp D vẫn mở theo chủ thể của nó, không tự kết luận nội dung D nguyên vẹn.

2. **Bài 2 — Một mốc kiểm, hai bản truyền:** tại 09:20, T-2 đang giữ K1/K2/K3; sau 10:30 kho giữ đúng ba kiện đó, tập nhận giữ của chặng bằng rỗng. K4 vẫn do người gửi giữ và không được cộng vào tập thực nhận. Bản tải 11:00 bổ sung mốc kiểm 09:10 vào lịch sử; bản 11:02 là truyền lại cùng mã/nội dung nên không thêm mốc kiểm hoặc kiện mới. Ba kết luận bị chặn: K4 đã được nhận; ba kiện quay lại xe; kho đã biết nội dung bản kiểm từ 09:10 dù chưa có căn cứ tiếp nhận. Đầu ra cho K4 phải có kết quả chưa bàn giao, người gửi đang giữ, người điều phối xử lý, hạn xác nhận và phương án tiếp theo được chấp thuận. Không có dữ kiện để tự ghi một ngày lấy mới.

3. **Bài 3 — Hàng và tiền có căn cứ riêng:** tổng dòng thô = 180.000 + 120.000 + 120.000 = **420.000 đồng**. Phiếu TH3 lặp cùng giao dịch nên thực thu = 180.000 + 120.000 = **300.000 đồng**. Quỹ nhận 290.000 nên chênh nộp cần xử lý **10.000 đồng**.

   | Hồ sơ/chiều thông tin | Kết quả có căn cứ | Phần chưa được suy |
   |---|---|---|
   | Ngoại quan P2 | Vỏ rách, có ảnh; công việc xác minh riêng | Nội dung đã hỏng hoặc nguyên nhân duy nhất không giao |
   | Nhận giữ kho | Kho đã nhận P2 với bảo lưu | P2 vẫn trên xe vì hồ sơ chưa đóng |
   | Giao cuối | P1/P3 đã giao; P2 chưa giao | Cả đơn đều giao hoặc toàn đơn thất bại |
   | Tiền | 300.000 thực thu, 290.000 quỹ nhận, 10.000 lệch | COD P2 220.000 chưa thu là tiền đã mất |

   Ba điều không được sửa để làm cân số: xóa ghi nhận vỏ rách, đổi POD/thực thu hợp lệ của P1/P3, hoặc biến TH3 gửi lại thành khoản thu mới. Mỗi việc đó làm mất căn cứ thay vì giải quyết chênh nộp; nguyên nhân không giao P2 vẫn phải xác minh riêng.

4. **Bài 4 — Hiệu lực chỉ dẫn và nhận giữ theo từng mốc:** kết quả của ba kiện như sau.

   | Mốc | Người giữ A/C | Người giữ B | Phần nhận giữ chặng chưa kết thúc |
   |---|---|---|---|
   | 09:40 | M theo xác nhận nhận ban đầu | M, có quan sát ẩm và quyết định 09:35 | A, B, C: 3 kiện |
   | 10:25 | Kho theo xác nhận 10:20 | M vì kho chưa chấp nhận B | B: 1 kiện |
   | 10:40 | Kho | Kho tại khu ngoại lệ, bảo lưu theo 10:35 | Rỗng: 0 kiện |

   Việc đã dỡ hoặc xuất trình B nếu có cũng chưa thay thế xác nhận nhận giữ còn thiếu ở 10:25. Phương án v2 **được gửi 09:12**, có căn cứ M **tiếp nhận 09:45**, và có xác nhận **thực hiện 09:50**; không được hồi tố rằng B đã được đổi vị trí từ 09:12. Dấu ẩm 09:30 có trước mốc xác nhận thực hiện v2, nhưng thứ tự đó chưa chứng minh vị trí theo v1 gây ẩm, M làm sai, hoặc hàng bên trong đã hỏng. Phải giữ giới hạn của ảnh/quan sát và công việc xác minh.

   Hai bản tải 10:45/10:46 đại diện một xác nhận bố trí 09:05; lưu dấu truyền lại, không tạo thêm kiện, không đưa B từ kho trở lại xe và không xóa quan sát 09:30. Ba tiêu chí nghiệm thu: (i) sau 10:20 chỉ A/C được đóng phần nhận giữ của M, B còn mở đến xác nhận 10:35; (ii) bản v1 đến muộn không đổi người giữ hiện tại hay mốc áp dụng v2; (iii) sau 10:35 kho giữ B có bảo lưu trong khi hồ sơ sự cố vẫn có chủ thể và chưa bị tự đóng. Không có POD hay phiếu thu trong dữ liệu, nên chưa được sinh kết quả giao cuối hoặc COD.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao phương án bảo quản đã được duyệt chưa chứng minh từng kiện đã được bố trí đúng trên xe?
2. Khi GPS báo xe ở cổng kho, cần thêm căn cứ gì để đóng phần nhận giữ của chặng?
3. Kho nhận một kiện vào khu ngoại lệ có bảo lưu khác gì với kho chưa chấp nhận nhận kiện đó?
4. Ảnh cho thấy vỏ hộp ẩm cho phép ghi nhận điều gì và chưa cho phép kết luận điều gì?
5. Bản xác nhận bố trí cũ tới sau biên bản kho nhận có nên bị xóa hay ghi đè kết quả kho nhận không? Vì sao?
6. Trong case CX-808, vì sao 1.050.000 đồng COD kế hoạch trừ 690.000 đồng quỹ không phải chênh nộp cần xử lý?

<details>
<summary>Đáp án gợi ý Câu hỏi tự kiểm tra 1–6</summary>

1. **Duyệt là điều kiện cho phép, thực hiện là sự việc riêng.** Cần xác nhận của người thực hiện gắn đúng xe, kiện, phương án và mốc sau nhận thêm. Một bản duyệt trước điểm A chưa phản ánh thay đổi sau điểm B.
2. **Cần bên nhận đúng quyền chấp nhận đúng tập kiện**, cùng tình trạng, mức kiểm và bảo lưu nếu có. GPS chỉ cho biết vị trí phương tiện; hàng có thể còn chờ đối chiếu, dỡ hoặc quyết định nhận.
3. **Nhận có bảo lưu vẫn có nhận giữ hợp lệ**, nhưng giới hạn xác nhận tình trạng và công việc tiếp theo được ghi riêng. Chưa chấp nhận nhận thì chưa có căn cứ chuyển nhận giữ khỏi bên trước; phải xác định rõ bên giữ và người xử lý phần đang chờ.
4. **Được ghi dấu ẩm ở mặt nhìn thấy, mã kiện và mốc quan sát** theo ảnh. Chưa được suy mọi mặt đều ẩm, nội dung hỏng, nguyên nhân do xe hay mức bồi thường; các kết luận ấy cần phạm vi kiểm và thẩm quyền khác.
5. **Không chọn cả hai cách đó.** Giữ bản cũ trong lịch sử cùng thời điểm tiếp nhận, phân biệt bản truyền lại, rồi kiểm tác động đúng phạm vi. Nó có thể chứng minh một mốc bố trí trước đây nhưng không tự hủy biên bản nhận kho xảy ra sau đó.
6. **Hai số thuộc hai lớp khác nhau.** K-02 có 300.000 chưa thu và K-06 có 50.000 chưa nhận, không phải tiền đã thu chưa nộp. Bảng thô 950.000 còn lặp phiếu K-04 250.000; thực thu hợp lệ 700.000 đối chiếu quỹ 690.000 mới cho chênh nộp **10.000 đồng**. Không được sửa hàng hoặc POD để cân tiền.

</details>

## Checklist nghiệm thu

- [ ] Xác định đủ đơn, vận đơn và mã kiện thực nhận trên từng chặng; số lượt quét không tăng số kiện.
- [ ] Giữ riêng tập dự kiến, tập xuất trình, tập chấp nhận và phần chưa bàn giao, cùng người đang giữ.
- [ ] Mỗi yêu cầu bảo quản có phạm vi dịch vụ, phiên bản, điều kiện kiểm được và người đủ quyền xác nhận.
- [ ] Nhận thêm hoặc đổi phương tiện có kết quả kiểm lại theo phạm vi mới; không mượn kiểm đầu chuyến thay cho mốc thay đổi.
- [ ] Ảnh/quan sát gắn đúng kiện, mặt nhìn thấy, thời điểm và giới hạn kiểm; không suy nguyên nhân hoặc chất lượng nội dung chưa kiểm.
- [ ] Mọi bất thường có đầu mối, quyết định tạm thời và điều kiện đi tiếp theo quy trình; hàng chưa rõ/không an toàn chuyển chuyên trách.
- [ ] Tách xe đến cổng, xuất trình/dỡ và kho chấp nhận; chỉ đóng nhận giữ cho đúng phần có bằng chứng.
- [ ] Kiện kho nhận có bảo lưu vẫn nằm trong tập kho giữ, có khu/người nhận và công việc sự cố riêng.
- [ ] Bản tin trùng/muộn, chỉ dẫn mới và sửa chứng từ giữ được lịch sử, không tạo nhận giữ kép hoặc áp dụng chỉ dẫn hồi tố thiếu căn cứ.
- [ ] Đối chiếu COD từ phiếu thực thu không trùng với quỹ, tách phần chưa thu/chưa nhận và không đảo POD để khép chênh tiền.

## 9. Ghi nhớ khi mô tả chặng về kho

Một hành trình được quản lý tốt phải trả lời được: **xe nhận những kiện nào, điều kiện nào được chấp thuận và đã kiểm đến đâu, biến đổi nào được quan sát, ai ra quyết định tiếp theo và kho đã nhận phần nào bằng chứng gì**. Chỉ có bản đồ hành trình hoặc trạng thái “đang về kho” sẽ không đủ khi kiện nhận tách, hộp có bất thường hoặc dữ liệu đồng bộ muộn.

Giữ danh tính kiện xuyên các mốc, nhưng tách nhận giữ, công việc sự cố, kết quả giao cuối và dòng tiền. Nhờ vậy, một chặng được bàn giao xong vẫn có thể còn việc xác minh mà không mất dấu người giữ; một quan sát chưa đủ căn cứ vẫn được theo dõi mà không thành kết luận hư hỏng hoặc thiếu tiền giả.

## Tài liệu tham khảo

- [GS1 — EPCIS and CBV Implementation Guideline](https://ref.gs1.org/guidelines/epcis-cbv/): tra cách mô tả đối tượng, thời điểm, địa điểm và bối cảnh của sự kiện; đối chiếu mức thông tin quan sát với kết luận vận hành. Không coi hướng dẫn này là quy trình bảo quản riêng của ví dụ.
- [GS1 — Core Business Vocabulary, transporting](https://ref.gs1.org/cbv/BizStep-transporting): tra nghĩa bước vận chuyển và phân biệt với tiếp nhận, kiểm tra, đóng gói khi thống nhất các mốc xuyên chặng. Mã bước không tự quyết định trách nhiệm pháp lý hoặc chất lượng hàng.
- [DHL — An Essential Packing Guide](https://www.dhl.com/content/dam/dhl/global/dhl-express/documents/pdf/dhl-express-packing-guide-en.pdf): tham khảo quan hệ giữa bao gói, nhãn chỉ dẫn và vận chuyển/bảo quản; áp dụng đúng phạm vi dịch vụ thật thay vì sao chép một hướng dẫn thành cam kết chung cho mọi chuyến.
