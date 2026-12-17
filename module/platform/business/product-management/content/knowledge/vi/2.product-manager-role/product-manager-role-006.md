# Quản lý phụ thuộc giữa các nhóm và trách nhiệm ra quyết định

> **Trọng tâm bài học:** Biến các đầu vào do nhóm khác kiểm soát thành thỏa thuận có người cung cấp, người tiếp nhận, tiêu chí hoàn tất và ảnh hưởng tới kết quả người dùng. **Nguyên tắc cốt lõi:** PM điều phối để đúng người ra đúng quyết định; không cam kết thay nhóm khác, không coi đã gửi là đã được tiếp nhận và không dùng sức ép tiến độ thay cho điều kiện kiểm soát bắt buộc.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phụ thuộc, rủi ro, vướng mắc đang xảy ra và quyết định còn mở.
- Lập bản đồ phụ thuộc với đầu ra, bên cung cấp, bên sử dụng và tiêu chí nhận bàn giao rõ ràng.
- Phân định người thúc đẩy quyết định, người có quyền chốt và người cần tham vấn.
- Thương lượng phạm vi, thứ tự và thời điểm giao việc giữa các nhóm mà không tự cam kết thay họ.
- Đưa vấn đề lên đúng cấp khi vượt thẩm quyền, đồng thời giữ lại phương án và căn cứ ra quyết định.
- Theo dõi ảnh hưởng của phụ thuộc đến kiểm chứng giả thuyết, lộ trình, ra mắt và kết quả sau phát hành.

Một thay đổi sản phẩm thường cần nhiều nhóm cùng góp phần: nghiên cứu người dùng, thiết kế, kỹ thuật, dữ liệu, vận hành, pháp chế hoặc kinh doanh. Mỗi nhóm có thể hoàn thành phần việc riêng mà kết quả chung vẫn không xuất hiện. Giao diện đã xong nhưng dịch vụ chưa sẵn sàng; tính năng đã phát hành nhưng chưa đo được hiệu quả; chiến dịch đã công bố nhưng đội hỗ trợ chưa biết cách xử lý sự cố.

Trong vai trò Product Manager (PM), quản lý phụ thuộc giúp nối những phần việc đó với vấn đề của người dùng và mục tiêu sản phẩm. Làm rõ quyền quyết định giúp nhóm biết ai có thể chốt điều gì, dựa trên bằng chứng nào và trong giới hạn nào. Hai việc này cần đi cùng nhau: một phụ thuộc chưa có người quyết định dễ trở thành thời gian chờ không ai nhận trách nhiệm.

## 1. Phụ thuộc là gì và vì sao PM cần quan tâm?

**Phụ thuộc** tồn tại khi một công việc, quyết định hoặc kết quả cần một đầu vào do bên khác kiểm soát. Đầu vào có thể là sản phẩm kỹ thuật, dữ liệu, năng lực con người hoặc sự chấp thuận trong một lĩnh vực cụ thể.

Ví dụ, nhóm ứng dụng cần một giao diện tích hợp đã thống nhất để hoàn thiện luồng đăng ký. Nhóm dữ liệu cần định nghĩa sự kiện trước khi xây báo cáo kích hoạt. Nhóm kinh doanh cần biết phạm vi đủ điều kiện ra mắt trước khi công bố với khách hàng.

Không phải mọi quan hệ trao đổi đều cần quản lý thành phụ thuộc chính thức. Một cuộc trao đổi tư vấn ngắn, không ảnh hưởng thứ tự hay khả năng hoàn thành công việc, có thể chỉ cần ghi chú. Hãy ưu tiên ghi nhận những quan hệ có thể làm thay đổi phạm vi, chi phí, mức độ an toàn, chất lượng hoặc thời điểm tạo ra giá trị.

### 1.1. Những loại phụ thuộc thường gặp

| Loại | Ví dụ | Điều PM cần làm rõ |
|---|---|---|
| Vấn đề và bằng chứng | Nhóm thiết kế cần biết nhóm người dùng nào thực sự gặp khó khăn | Cần bằng chứng gì để bắt đầu, ai cung cấp và độ tin cậy đến đâu? |
| Quyết định sản phẩm | Chưa chốt phân khúc nên chưa chọn được luồng ưu tiên | Ai chốt, lựa chọn nào đang mở, khi nào phải chốt? |
| Kỹ thuật | Giao diện cần dịch vụ, quyền truy cập hoặc môi trường kiểm thử | Hợp đồng tích hợp, đầu ra dùng được và tiêu chí tương thích là gì? |
| Dữ liệu và đo lường | Phân tích thử nghiệm cần sự kiện và cách phân nhóm nhất quán | Định nghĩa chỉ số, cách kiểm tra dữ liệu và quyền sử dụng là gì? |
| Năng lực dùng chung | Hai sản phẩm cùng cần một nhóm hạ tầng | Ai có quyền ưu tiên năng lực và việc nào sẽ phải lùi? |
| Chính sách và kiểm soát | Cần đánh giá bảo mật hoặc quyền riêng tư trước khi mở cho người dùng | Ai có thẩm quyền đánh giá, điều kiện nào bắt buộc phải đạt? |
| Ra mắt và vận hành | Hỗ trợ khách hàng cần tài liệu, công cụ và quy trình xử lý | Đã sẵn sàng cho lượng người dùng và tình huống nào? |
| Bên ngoài tổ chức | Nhà cung cấp cần bật dịch vụ hoặc xác nhận tích hợp | Điều gì đã được xác nhận, điều gì còn là giả định và phương án thay thế là gì? |

Một phụ thuộc có thể đi qua nhiều giai đoạn. Nếu không thể đo hành vi kích hoạt, nhóm có thể phát hành được phần mềm nhưng chưa thể kết luận giả thuyết sản phẩm đúng hay sai. Vì vậy, PM cần nhìn cả chuỗi tạo giá trị, không chỉ danh sách việc của đội phát triển.

### 1.2. Phân biệt bốn khái niệm dễ bị trộn lẫn

| Khái niệm | Dấu hiệu | Ví dụ |
|---|---|---|
| Phụ thuộc | Cần đầu vào từ một bên khác | Nhóm ứng dụng cần đặc tả quyền truy cập từ nhóm danh tính |
| Rủi ro | Một điều bất lợi có thể xảy ra | Nhóm danh tính có thể bị điều sang xử lý sự cố |
| Vướng mắc đang xảy ra | Công việc hiện không thể tiếp tục như dự kiến | Môi trường thử nghiệm chưa được cấp nên kiểm thử bị dừng |
| Quyết định còn mở | Có lựa chọn cần người có thẩm quyền chốt | Mở thử cho khách mới hay cho cả khách hiện hữu? |

Một mục có thể liên quan cả bốn, nhưng cần ghi riêng hành động tương ứng. “Theo dõi rủi ro” không giải quyết được một vướng mắc đã xảy ra. “Chờ quyết định” cũng không đủ nếu chưa xác định người quyết định và hạn cần chốt.

## 2. Bắt đầu từ kết quả người dùng, rồi tìm phụ thuộc

Nếu lập bản đồ chỉ từ cơ cấu phòng ban, PM dễ tạo ra rất nhiều cuộc họp mà bỏ sót những đầu vào thật sự quan trọng. Cách thực tế hơn là đi từ kết quả cần đạt ngược về các điều kiện cần có.

Ví dụ minh họa xuyên suốt bài: một sản phẩm quản lý công việc cho doanh nghiệp muốn giúp nhóm khách hàng mới tự tạo không gian làm việc và mời đồng đội. Giả thuyết là giảm trở ngại khi bắt đầu sẽ giúp nhiều nhóm đạt hành vi kích hoạt hơn. Đây là tình huống giả định để học cách phối hợp, không phải số liệu hay cam kết của một doanh nghiệp cụ thể.

PM lần lượt hỏi:

1. **Người dùng cần làm được gì?** Tạo không gian, mời đồng đội và bắt đầu cộng tác.
2. **Làm sao biết họ đã nhận được giá trị?** Có định nghĩa kích hoạt và quan sát được hành vi liên quan.
3. **Điều gì phải đúng để cung cấp trải nghiệm đó?** Quyền truy cập chính xác, luồng sử dụng rõ, lời mời hoạt động, dữ liệu đo được, hỗ trợ sẵn sàng.
4. **Ai kiểm soát từng điều kiện?** Nhóm danh tính, nhóm ứng dụng, thiết kế, dữ liệu, bộ phận kiểm soát liên quan và hỗ trợ.
5. **Điều gì có thể làm trước, điều gì bắt buộc chờ?** Thiết kế có thể dùng mẫu dữ liệu; kiểm thử tích hợp thật vẫn cần dịch vụ dùng được.
6. **Quyết định nào đang ngăn các nhóm bắt đầu?** Phạm vi khách hàng, cách mời, điều kiện mở thử và ngưỡng dừng.

Một sơ đồ đơn giản có thể làm lộ những điểm thường bị quên:

```mermaid
flowchart TD
    A["Giả thuyết và phân khúc đã rõ"] --> B["Thống nhất phạm vi và quyền truy cập"]
    B --> C["Hợp đồng tích hợp"]
    C --> D["Dịch vụ dùng được"]
    D --> E["Tích hợp"]
    E --> F["Kiểm thử toàn luồng đạt"]
    B --> G["Định nghĩa sự kiện"]
    G --> H["Ghi nhận sự kiện"]
    H --> I["Kiểm tra dữ liệu đạt"]
    B --> J["Nội dung hỗ trợ"]
    J --> K["Hướng dẫn xử lý và chuyển tiếp sự cố"]
    B --> L["Yêu cầu kiểm soát"]
    L --> M["Đánh giá và xử lý điểm chưa đạt"]
    F --> N["Đối chiếu đủ bằng chứng bắt buộc"]
    I --> N
    K --> N
    M --> N
    N --> O{"Người có quyền cho phép mở thử?"}
    O -->|Cho phép| P["Mở trong phạm vi đã duyệt"]
    O -->|Chưa cho phép| Q["Ghi điều kiện thiếu và người xử lý"]
    Q --> N
    P --> R["Đo kết quả và quyết định bước tiếp theo"]
```

Sơ đồ thể hiện quan hệ cần thiết, không thay thế kế hoạch chi tiết. “Kiểm thử xong” và “được mở thử” là hai mốc khác nhau. Một mốc phản ánh bằng chứng thực thi; mốc còn lại cần quyết định của người có thẩm quyền trên cơ sở các điều kiện đã thống nhất.

## 3. Chuyển phụ thuộc thành thỏa thuận có thể kiểm chứng

Một dòng “cần nhóm dữ liệu hỗ trợ” gần như không thể điều phối. Không rõ cần việc gì, lúc nào, tiêu chuẩn ra sao và ai đã đồng ý. Mỗi phụ thuộc quan trọng nên có tối thiểu:

- **Đầu ra cụ thể:** một bản định nghĩa, dịch vụ dùng được, kết quả đánh giá hoặc tài liệu đủ để sử dụng.
- **Bên cung cấp và đầu mối:** người nhận trách nhiệm điều phối việc cung cấp đầu vào trong nhóm mình.
- **Bên sử dụng và đầu mối:** người xác nhận đầu ra đáp ứng nhu cầu sử dụng.
- **Ngày cần có và lý do:** gắn với việc kế tiếp hoặc quyết định nào, thay vì một ngày tùy ý.
- **Dự báo bàn giao:** dự kiến hiện tại của bên cung cấp, mức độ chắc chắn và giả định đi kèm.
- **Tiêu chí nhận bàn giao:** bằng chứng nào cho thấy bên sử dụng bắt đầu hoặc hoàn tất được phần việc của họ.
- **Trạng thái, bước tiếp theo và thời điểm kiểm tra lại.**
- **Ảnh hưởng nếu trễ và phương án ứng phó.**

### 3.1. Mẫu sổ phụ thuộc

| Mã | Đầu ra và bên sử dụng | Bên cung cấp | Ngày cần / dự báo | Tiêu chí nhận | Trạng thái và bước tiếp theo |
|---|---|---|---|---|---|
| DEP-01 | Hợp đồng tích hợp tạo không gian cho nhóm ứng dụng | Đầu mối nhóm danh tính | Cần trước khi bắt đầu tích hợp; dự báo chờ xác nhận | Có luồng thành công, lỗi và quyền truy cập; hai bên rà soát | Đã yêu cầu; hai đầu mối thống nhất vào buổi lập kế hoạch |
| DEP-02 | Định nghĩa sự kiện kích hoạt cho ứng dụng và phân tích | Đầu mối dữ liệu | Cần trước khi gắn sự kiện | Có điều kiện phát, thuộc tính cần thiết, cách chống đếm trùng và giới hạn dữ liệu | Đang làm; cần chốt định nghĩa hành vi kích hoạt |
| DEP-03 | Kết quả đánh giá quyền truy cập cho quyết định mở thử | Đầu mối bảo mật | Cần trước mốc mở thử | Có kết luận, các điều kiện bắt buộc và bằng chứng xử lý điểm chưa đạt | Chưa được nhận lịch; PM xác nhận năng lực và phương án phạm vi |

“Ngày cần” thuộc nhu cầu của bên sử dụng. “Dự báo” thuộc đánh giá của bên cung cấp. Chỉ khi các bên thống nhất khả năng thực hiện, phạm vi và điều kiện mới có thể gọi đó là cam kết chung. PM không biến mong muốn của mình thành hạn chót đã được nhóm khác chấp thuận.

### 3.2. Trạng thái phải phản ánh việc thực, không phản ánh mong muốn

Một luồng trạng thái gọn có thể là:

```mermaid
flowchart LR
    A["Đã nhận diện"] --> B["Đã yêu cầu"]
    B --> C["Đã thống nhất"]
    C --> D["Đang thực hiện"]
    D --> E["Đã bàn giao"]
    E -->|Đủ tiêu chí nhận| F["Đã được tiếp nhận"]
    E -->|Còn thiếu đầu ra| D
```

Kèm theo đó có thể gắn cờ “có nguy cơ trễ” hoặc “đang bị chặn”. Không nhất thiết biến mọi tình trạng thành một cột quy trình mới.

- **Đã yêu cầu** chưa có nghĩa bên cung cấp đã dành năng lực.
- **Đã thống nhất** cần có đầu ra, người phụ trách và điều kiện bàn giao được hai bên hiểu giống nhau.
- **Đã bàn giao** chưa có nghĩa bên sử dụng đã chạy được phần việc tiếp theo.
- **Đã được tiếp nhận** cần bằng chứng đáp ứng tiêu chí nhận, không chỉ lời xác nhận “đã gửi”.

Ví dụ, tài liệu tích hợp đã gửi nhưng thiếu cách xử lý lỗi mà giao diện bắt buộc phải hiển thị thì chưa hoàn tất phụ thuộc đó. Hai bên cần bổ sung phần thiếu hoặc điều chỉnh có chủ đích phạm vi đã thỏa thuận.

## 4. Làm rõ ai làm việc và ai được ra quyết định

PM chịu trách nhiệm nối mục tiêu, bằng chứng và lựa chọn sản phẩm; điều đó không tự động trao quyền chỉ huy mọi nhóm hoặc phê duyệt mọi rủi ro. Quyền quyết định phải phù hợp cơ cấu tổ chức, phạm vi ngân sách, chuyên môn và các yêu cầu kiểm soát đang áp dụng.

Một câu hỏi cần được đặt ngay từ đầu là: **quyết định cụ thể nào cần được chốt?** “Ai phụ trách tính năng?” quá rộng. “Ai chốt nhóm khách hàng được tham gia thử nghiệm?” rõ hơn và có thể phân quyền.

### 4.1. Bốn vai trò thực dụng cho một quyết định

| Vai trò | Trách nhiệm |
|---|---|
| Người thúc đẩy | Làm rõ câu hỏi, thu thập bằng chứng, tổ chức tham vấn, theo dõi thời điểm cần chốt và ghi kết quả |
| Người có quyền chốt | Chọn phương án trong phạm vi được giao; chịu trách nhiệm về quyết định đó |
| Người đóng góp | Cung cấp chuyên môn, dữ liệu, ràng buộc và phản biện trước khi chốt |
| Người cần được thông báo | Cần biết kết quả để triển khai, điều chỉnh kế hoạch hoặc hỗ trợ người dùng |

Cách phân vai này thường được mô tả bằng [DACI của Atlassian Team Playbook](https://www.atlassian.com/team-playbook/plays/daci): Driver, Approver, Contributors, Informed. Tên khung ít quan trọng hơn việc mọi người hiểu quyền hạn thực tế. Với mỗi quyết định đã khoanh phạm vi, nên xác định một người chốt rõ ràng. Nếu tổ chức bắt buộc một hội đồng phê duyệt, phải ghi quy tắc biểu quyết hoặc điều kiện thông qua và đầu mối chịu trách nhiệm đưa hồ sơ đến kết luận.

Người thúc đẩy và người chốt có thể là một người trong quyết định nhỏ, dễ đảo ngược. Với quyết định cần kiểm soát độc lập, không được gộp vai trò chỉ để nhanh hơn.

### 4.2. Đừng nhầm phân công thực hiện với quyền quyết định

RACI thường được dùng để phân công công việc: ai thực hiện, ai chịu trách nhiệm cuối, ai được tham vấn và ai được thông báo. Một bảng RACI cho dự án không tự giải đáp mọi tranh chấp quyết định bên trong dự án.

Ví dụ, PM có thể chịu trách nhiệm đưa sáng kiến đến kết quả, trưởng nhóm kỹ thuật chịu trách nhiệm giải pháp triển khai, và đầu mối bảo mật có quyền xác nhận điều kiện kiểm soát thuộc lĩnh vực của mình. Không nên ghi một dòng “PM chịu trách nhiệm cuối cho toàn bộ” rồi suy ra PM được bỏ qua kết luận bảo mật.

Hãy tách quyết định rộng thành các câu hỏi vừa đủ hẹp:

| Quyết định minh họa | Người thúc đẩy | Người chốt theo thẩm quyền giả định trong ví dụ | Người cần tham vấn |
|---|---|---|---|
| Chọn phân khúc và giả thuyết cần kiểm chứng | PM | PM trong phạm vi mục tiêu đã được giao | Nghiên cứu, dữ liệu, kinh doanh |
| Chọn giải pháp tích hợp và cách vận hành kỹ thuật | Trưởng nhóm kỹ thuật | Người được giao quyền kiến trúc/kỹ thuật | Nhóm cung cấp, nhóm sử dụng, vận hành |
| Kết luận điều kiện bảo mật bắt buộc đã đạt hay chưa | Đầu mối bảo mật | Người có thẩm quyền bảo mật | Kỹ thuật, PM, các bên liên quan |
| Dời ưu tiên giữa hai sáng kiến dùng chung một nhóm | PM liên quan | Chủ sở hữu danh mục hoặc lãnh đạo được giao quyền phân bổ | Các PM, quản lý kỹ thuật, vận hành |
| Mở thử khi các điều kiện bắt buộc đã đạt | PM | Người có quyền cho phép phát hành trong phạm vi này | Kỹ thuật, dữ liệu, hỗ trợ, kiểm soát liên quan |

Đây là cách phân quyền minh họa, không phải quy định chung cho mọi công ty. Khi bắt đầu một sáng kiến, hãy xác nhận người thực sự giữ từng quyền quyết định và người thay thế nếu họ vắng mặt.

### 4.3. Tham vấn không đồng nghĩa mọi người đều phải đồng ý

Tham vấn tốt cần đủ cơ hội phản biện, câu hỏi cụ thể và thời gian phản hồi phù hợp. Sau đó, người có quyền chốt đưa ra kết luận trong phạm vi của mình, giải thích đánh đổi và phân công hành động.

Cần phân biệt:

- **Ý kiến khuyến nghị:** góp phần cải thiện lựa chọn nhưng không tự trở thành quyền phủ quyết.
- **Điều kiện bắt buộc:** yêu cầu đã được xác định từ chính sách, hợp đồng hoặc thẩm quyền kiểm soát có liên quan.
- **Quyết định ngoài phạm vi:** phải chuyển tới người có quyền, không thể giải quyết bằng biểu quyết tùy ý trong nhóm dự án.

Không mặc định im lặng là đồng ý, nhất là với điều kiện phát hành hoặc rủi ro cần phê duyệt rõ ràng. Nếu hết thời gian tham vấn mà thiếu phản hồi quan trọng, người thúc đẩy phải ghi nhận phần thiếu và xử lý theo cơ chế đã thống nhất, thay vì ghi “mọi bên đã duyệt”.

## 5. Thiết kế một quyết định có thể chốt được

Một yêu cầu “xin ý kiến về kế hoạch” dễ tạo ra nhiều bình luận mà không có kết luận. Một đề nghị quyết định tốt thường có các phần sau:

1. **Câu hỏi phải chốt:** một câu, có phạm vi rõ.
2. **Mục tiêu và tiêu chí:** kết quả người dùng, mức rủi ro chấp nhận được và giới hạn tài nguyên.
3. **Dữ kiện và điều chưa biết:** phân biệt quan sát, ước tính và giả định.
4. **Các phương án thực tế:** gồm cả giảm phạm vi, lùi hoặc chưa làm khi phù hợp.
5. **Đánh đổi:** giá trị, thời gian chờ, chi phí phối hợp, rủi ro, khả năng đo và khả năng đảo ngược.
6. **Đề xuất và người chốt:** nêu phương án được đề nghị, lý do và giới hạn quyền quyết định.
7. **Thời điểm cần chốt:** gắn với một công việc sẽ bị ảnh hưởng nếu chậm.
8. **Điều kiện xem xét lại:** dữ kiện mới hoặc ngưỡng kết quả nào khiến quyết định cần được mở lại.

Không cần một hồ sơ dài cho mọi việc. Quyết định về câu chữ trong một thử nghiệm nhỏ có thể chỉ cần vài dòng. Quyết định mở cho nhiều khách hàng, sử dụng dữ liệu nhạy cảm hoặc thay đổi hợp đồng cần mức kiểm tra tương xứng.

### Mẫu nhật ký quyết định

```text
Mã: DEC-04
Câu hỏi: Mở thử luồng tự tạo không gian cho nhóm khách mới nào?
Người thúc đẩy: PM của sáng kiến
Người chốt: Người được giao quyền cho phép mở thử
Cần chốt trước: Khi chuẩn bị cấu hình nhóm đủ điều kiện

Phương án:
A. Mở cho toàn bộ khách mới đủ điều kiện kỹ thuật
B. Mở cho một nhóm nhỏ, có hỗ trợ và theo dõi
C. Chưa mở, hoàn thiện thêm các điều kiện còn thiếu

Dữ kiện đã biết: Chưa có xác nhận năng lực từ nhóm danh tính;
chưa có kết luận đánh giá quyền truy cập và kiểm tra dữ liệu.
Giả định chưa kiểm chứng: Nhóm khách mới gặp trở ngại ở bước mời đồng đội.
Điều kiện bắt buộc: Đạt kiểm tra quyền truy cập, kiểm tra dữ liệu,
có hướng dẫn hỗ trợ và người có thẩm quyền cho phép mở thử.
Đề xuất và đánh đổi: Chuẩn bị phương án B để giới hạn ảnh hưởng,
nhưng đề nghị C ở thời điểm hiện tại vì chưa đủ điều kiện mở thật.

Kết luận thực tế: Chưa có, đang chờ người có quyền chốt
Lý do và ý kiến khác biệt cần lưu: Kinh doanh muốn mở rộng sớm;
nhóm danh tính chưa xác nhận khả năng cung cấp đầu vào.
Hành động chuẩn bị: PM xác nhận người chốt trước buổi rà soát mở thử;
các đầu mối bổ sung bằng chứng trước khi đề nghị cho phép phát hành.
Điều kiện mở lại quyết định: Năng lực, phạm vi hoặc kết luận kiểm soát thay đổi.
```

Nhật ký cần lưu kết luận thực tế, không chỉ đề xuất ban đầu. Sau khi chốt, thông báo tới các nhóm phải thay đổi kế hoạch. Nếu điều kiện nền tảng thay đổi, mở lại quyết định một cách minh bạch thay vì để nhóm này làm theo phiên bản cũ, nhóm khác làm theo phiên bản mới.

## 6. Lập kế hoạch theo luồng phụ thuộc và năng lực thực

### 6.1. Phân biệt thời gian thực hiện với thời gian chờ

Một nhóm có thể chỉ cần một ngày làm việc để tạo báo cáo, nhưng phải chờ hai tuần mới được tiếp nhận yêu cầu. Vì thế, dự báo phải tính cả hàng đợi và khả năng dành người thực hiện. Hỏi “việc này mất bao lâu?” là chưa đủ; cần hỏi “khi nào có thể bắt đầu, với năng lực nào và dưới điều kiện nào?”.

Không cộng tất cả thời lượng như thể mọi việc đều tuần tự, cũng không chọn thời lượng dài nhất như thể mọi việc đều chạy song song. Cần nhìn quan hệ trước sau và giới hạn nguồn lực.

### 6.2. Ví dụ đường phụ thuộc dài nhất

Giả sử các nhóm đã xác nhận đủ năng lực làm song song, không có thời gian chờ ngoài các quan hệ dưới đây. Thời lượng là ước tính minh họa, tính bằng ngày làm việc từ mốc `t = 0`:

| Việc | Thời lượng | Chỉ bắt đầu sau | Bắt đầu sớm nhất | Kết thúc sớm nhất |
|---|---:|---|---:|---:|
| A. Thống nhất hợp đồng tích hợp | 2 | Không | 0 | 2 |
| B. Xây dịch vụ | 4 | A | 2 | 6 |
| C. Làm giao diện bằng dữ liệu mô phỏng | 3 | A | 2 | 5 |
| D. Tích hợp và kiểm thử toàn luồng | 2 | B và C | 6 | 8 |
| E. Kiểm tra dữ liệu và điều kiện vận hành | 1 | D | 8 | 9 |

Theo các giả định này, mốc hoàn thành sớm nhất là `t = 9`, không phải tổng `2 + 4 + 3 + 2 + 1 = 12`. Đường A → B → D → E dài 9 ngày và chi phối mốc hoàn thành. C có một ngày dự trữ trong kế hoạch này: kết thúc ở `t = 5`, trong khi D phải chờ B đến `t = 6`.

Nếu B tăng từ 4 lên 6 ngày, B kết thúc ở `t = 8`, D ở `t = 10` và E ở `t = 11`. Mốc chung lùi 2 ngày nếu các giả định khác không đổi. Cố thúc nhóm giao diện xong sớm hơn không bù được phần trễ này.

Đây là mô hình đơn giản, không phải lời bảo đảm ngày phát hành. Nếu B và C dùng chung một người, đánh giá bắt buộc phát sinh thêm hoặc phạm vi thay đổi, phải lập lại dự báo. PM dùng mô hình để chỉ ra nơi cần xử lý, không dùng độ chính xác bề ngoài để che giấu bất định.

### 6.3. Các cách giảm phụ thuộc

| Cách xử lý | Khi hữu ích | Điều phải lưu ý |
|---|---|---|
| Giảm phạm vi đợt đầu | Một phần nhỏ đã đủ kiểm chứng giả thuyết | Không cắt điều kiện an toàn, quyền riêng tư hoặc đo lường thiết yếu |
| Thống nhất giao diện làm việc sớm | Hai nhóm có thể phát triển song song | Cần quản lý phiên bản và kiểm thử tương thích |
| Dùng mô phỏng hoặc nguyên mẫu | Có thể học về trải nghiệm trước khi dịch vụ thật hoàn tất | Kết quả với mô phỏng chưa chứng minh hệ thống thật vận hành đúng |
| Thay thứ tự công việc | Có việc độc lập tạo giá trị trong lúc chờ | Tránh chỉ tạo nhiều việc đang làm dở |
| Dành năng lực rõ ràng | Nhóm dùng chung có nhiều ưu tiên cạnh tranh | Người có quyền phân bổ phải chấp thuận; nêu việc khác bị ảnh hưởng |
| Thay thiết kế tổ chức hoặc ranh giới hệ thống | Phụ thuộc giống nhau lặp lại qua nhiều sáng kiến | Đầu tư có chi phí, không phải cách xử lý tức thời cho mọi lần trễ |

Mục tiêu không phải xóa hết phụ thuộc. Chuyên môn hóa có giá trị. Điều cần giảm là phụ thuộc không cần thiết, hàng đợi mơ hồ và các điểm bàn giao mà không ai biết thế nào là hoàn tất.

## 7. Điều phối mà không biến mình thành nút thắt

Một nhịp làm việc hữu ích có ba lớp:

- **Cập nhật ngắn tại nguồn:** đầu mối cập nhật trạng thái khi dự báo, phạm vi hoặc trở ngại thay đổi. Mỗi cập nhật có bước tiếp theo và người thực hiện.
- **Rà soát theo mức rủi ro:** tập trung vào những phụ thuộc gần mốc cần, đang trễ, chưa có cam kết hoặc ảnh hưởng đường chi phối. Không đọc lại toàn bộ danh sách trong mọi cuộc họp.
- **Phiên ra quyết định khi cần:** mời đúng người có quyền chốt, đưa phương án và kết thúc bằng kết luận hoặc thông tin còn thiếu kèm người bổ sung.

PM giữ góc nhìn chung và bảo đảm thông tin tới đúng nơi. Các đầu mối vẫn trao đổi trực tiếp với nhau về hợp đồng bàn giao; không cần mọi câu hỏi kỹ thuật đi qua PM. Trưởng nhóm kỹ thuật, quản lý chương trình hoặc người quản lý dự án có thể điều phối chi tiết tùy tổ chức. Phải thống nhất ranh giới vai trò để không có hai người cùng duy trì hai kế hoạch khác nhau.

Một cập nhật tốt có thể ngắn như sau:

> DEP-01 chưa được tiếp nhận vì thiếu trường hợp quyền truy cập bị từ chối. Đầu mối danh tính và ứng dụng sẽ chốt phần bổ sung trước buổi lập kế hoạch kế tiếp. Nếu chưa có kết luận tại mốc đó, tích hợp toàn luồng phải lùi; PM đang chuẩn bị phương án giảm phạm vi đợt mở thử.

Cập nhật này nêu đầu ra thiếu, người hành động, mốc kiểm tra và ảnh hưởng. “Đang phối hợp, cố gắng đúng tiến độ” không giúp người nhận quyết định điều gì.

## 8. Xử lý xung đột và đưa vấn đề lên đúng cấp

Xung đột phụ thuộc thường bắt nguồn từ mục tiêu khác nhau hoặc thiếu năng lực, không chỉ do thiếu thiện chí. Nhóm danh tính có thể ưu tiên độ ổn định; nhóm kinh doanh muốn kịp chiến dịch; PM muốn sớm kiểm chứng nhu cầu. Cần làm rõ đánh đổi thay vì yêu cầu mọi người “ưu tiên hơn”.

### 8.1. Thứ tự xử lý

1. **Xác minh vấn đề với hai đầu mối.** Bất đồng nằm ở đầu ra, năng lực, mức ưu tiên, rủi ro hay quyền quyết định?
2. **Nêu ảnh hưởng tới mục tiêu chung.** Công việc nào bị chờ, người dùng nào bị ảnh hưởng, bằng chứng nào sẽ chưa có?
3. **Tìm phương án trong thẩm quyền.** Giảm phạm vi, đổi thứ tự, chia bàn giao hoặc thay thời điểm kiểm chứng.
4. **Đưa lên đúng người nếu vượt quyền.** Ví dụ, phân bổ lại năng lực giữa hai sản phẩm cần người quản lý danh mục, không phải PM tự đặt ưu tiên cho nhóm dùng chung.
5. **Ghi và triển khai quyết định.** Cập nhật sổ phụ thuộc, lộ trình, phạm vi và thông tin cho những bên chịu ảnh hưởng.

Nên thống nhất trước các tín hiệu phải đưa lên cấp có thẩm quyền: không có người nhận trách nhiệm, dự báo vượt mốc chung, hai nhóm không thể giải quyết xung đột năng lực, hoặc có điều kiện kiểm soát bắt buộc chưa đạt. Tần suất rà soát và thời gian phản hồi cần phù hợp mức ảnh hưởng, không có một con số cố định áp dụng cho mọi tổ chức.

### 8.2. Một đề nghị xử lý xung đột có thể hành động được

> Hai sáng kiến đang cần cùng một nhóm danh tính trong cùng khoảng thời gian. Nhóm xác nhận không đủ năng lực làm cả hai theo phạm vi hiện tại. Nếu giữ ưu tiên sáng kiến còn lại, luồng tự tạo không gian sẽ chậm hơn dự báo; chúng ta có thể mở một thử nghiệm nhỏ hơn nhưng chưa kiểm chứng được toàn bộ trải nghiệm tự phục vụ. Đề nghị chủ sở hữu danh mục chọn giữa: giữ ưu tiên hiện tại và giảm phạm vi thử nghiệm; đổi thứ tự hai sáng kiến; hoặc cấp năng lực bổ sung đã xác nhận khả thi. Cần chốt trước khi các nhóm khóa kế hoạch kỳ tới.

Đề nghị này không đổ lỗi và không yêu cầu tăng tốc vô điều kiện. Nó chỉ rõ người có quyền quyết định, lựa chọn và hệ quả. Với điểm chưa đạt thuộc bảo mật, pháp lý hay an toàn, cần đi theo quy trình phê duyệt có thẩm quyền; sức ép tiến độ không thay thế được việc đáp ứng điều kiện bắt buộc.

## 9. Áp dụng xuyên suốt từ khám phá đến sau ra mắt

### 9.1. Khi khám phá vấn đề

Đừng gọi một giải pháp là “bắt buộc” quá sớm chỉ vì một nhóm đã sẵn sàng xây. Với tình huống tự tạo không gian, trước hết cần kiểm tra người dùng đang gặp khó khăn ở bước nào và vì sao. Phụ thuộc lúc này có thể là khả năng tiếp cận đúng nhóm khách hàng, dữ liệu hành vi đủ tin cậy hoặc sự đồng thuận về phân khúc cần nghiên cứu.

Một quyết định quan trọng là bằng chứng nào đủ để tiến sang thử nghiệm. PM tổ chức việc đó với nghiên cứu và dữ liệu theo thẩm quyền đã thống nhất, thay vì để hạn ra mắt mặc nhiên quyết định giả thuyết nào được coi là đúng.

### 9.2. Khi ưu tiên và lập lộ trình

Hai tính năng có giá trị kỳ vọng tương tự nhưng cấu trúc phụ thuộc khác nhau có thể cần thứ tự khác nhau. Hãy đưa vào đánh giá:

- Giá trị với người dùng và mục tiêu sản phẩm.
- Độ chắc chắn của bằng chứng, không chỉ độ tự tin của người đề xuất.
- Năng lực đang có và phần phải thương lượng với nhóm khác.
- Thời gian đến khi học được điều có ích, không chỉ thời gian hoàn thành giao diện.
- Chi phí tạo ra hoặc giảm đi cho các sáng kiến tiếp theo.

Lộ trình nên thể hiện rõ phần đã thống nhất và phần còn điều kiện. Nếu một mốc phụ thuộc vào năng lực chưa được xác nhận, hãy ghi là dự báo có điều kiện, không trình bày như cam kết chắc chắn.

### 9.3. Khi chuẩn bị ra mắt

Trong ví dụ, một đợt mở thử có thể cần bằng chứng về:

- Luồng tạo không gian và mời đồng đội hoạt động với đúng quyền truy cập.
- Các yêu cầu kiểm soát liên quan đã được đáp ứng và người có thẩm quyền xác nhận.
- Sự kiện được ghi đúng, định nghĩa chỉ số đã thống nhất và dữ liệu kiểm tra được.
- Nhóm hỗ trợ biết đối tượng được mở, giới hạn hiện tại và đường chuyển tiếp vấn đề.
- Có chủ sở hữu vận hành, điều kiện dừng và cách thu hẹp hoặc tắt đợt thử khi cần.
- Người có quyền mở thử đã quyết định phạm vi thực tế.

Không phải “mọi nhóm đều xanh” là đủ. Mỗi điều kiện phải có bằng chứng cụ thể; điều kiện chưa đạt cần có người xử lý và ảnh hưởng rõ ràng.

### 9.4. Khi đọc kết quả sau ra mắt

Giả sử nhóm thống nhất chỉ số học tập là tỷ lệ không gian mới có ít nhất một thành viên được mời tham gia và hoàn thành một công việc chung trong 7 ngày. Đây là định nghĩa minh họa, không phải chuẩn kích hoạt cho mọi sản phẩm.

Để đọc kết quả, các nhóm phải thống nhất mẫu số, cửa sổ thời gian, cách xác định hành vi và nguồn dữ liệu. Một không gian mới tạo hôm qua chưa đủ cửa sổ 7 ngày để kết luận chưa kích hoạt. Cần tránh so sánh nhóm đã theo dõi đủ với nhóm chưa đủ thời gian rồi quy kết thay đổi do tính năng.

Kết quả không đạt kỳ vọng cũng chưa chứng minh giả thuyết sai nếu luồng lỗi hoặc dữ liệu thiếu. PM cần phối hợp phân biệt vấn đề cung cấp trải nghiệm, vấn đề đo lường và vấn đề giá trị sản phẩm, sau đó đưa tới quyết định tiếp tục, điều chỉnh hay dừng.

## 10. Đo chất lượng phối hợp mà không thưởng cho hình thức

Các chỉ số điều phối là tín hiệu để cải thiện hệ thống làm việc, không thay thế chỉ số kết quả sản phẩm.

| Tín hiệu | Cách hiểu hữu ích | Cạm bẫy |
|---|---|---|
| Thời gian chờ đầu vào | Khoảng từ lúc bên sử dụng đủ điều kiện chờ đến lúc nhận được đầu vào dùng được | Gộp cả thời gian yêu cầu chưa rõ sẽ khó tìm nguyên nhân |
| Độ trễ quyết định | Khoảng từ lúc hồ sơ đủ điều kiện để chốt đến lúc có kết luận | Ép chốt nhanh khi thiếu dữ kiện hoặc thiếu tham vấn quan trọng |
| Tỷ lệ bàn giao được tiếp nhận ngay | Phần bàn giao đáp ứng tiêu chí nhận mà không phải làm lại | Hạ tiêu chí để làm đẹp chỉ số |
| Phụ thuộc chưa có người nhận | Những mục quan trọng còn thiếu đầu mối hoặc thẩm quyền | Đếm tên được điền nhưng không kiểm tra người đó đã nhận trách nhiệm |
| Biến động dự báo | Mức và nguyên nhân thay đổi mốc theo thời gian | Phạt việc cập nhật trung thực, khiến nhóm giấu thông tin |
| Quyết định bị mở lại | Số trường hợp cùng nguyên nhân tái diễn | Coi mọi lần đổi quyết định là thất bại dù có bằng chứng mới |

Có thể bắt đầu bằng vài tín hiệu đơn giản, xem từng trường hợp cùng bối cảnh và kết hợp với kết quả người dùng. Không nên dùng một bảng xếp hạng “nhóm gây chậm” làm công cụ quy trách nhiệm. Một nhóm thường xuyên bị chờ có thể đang là nơi tập trung quá nhiều yêu cầu vượt năng lực.

## Sản phẩm mẫu: Hồ sơ phối hợp từ phụ thuộc đến quyết định mở thử

### Bối cảnh và đầu vào

Tiếp nối sản phẩm quản lý công việc, nhóm muốn kiểm chứng luồng tự tạo không gian và mời đồng đội với **tối đa 20 không gian khách mới**. Tất cả dữ kiện, thời lượng và kết quả trong mục này là giả định phục vụ học tập, không phải dữ liệu doanh nghiệp. Không có dữ liệu nhóm đối chứng, nên bài mẫu không kết luận tính năng tạo ra mức tăng kích hoạt.

Tại `t = 0`, danh tính chưa xác nhận năng lực; ứng dụng cần hợp đồng tích hợp; dữ liệu chưa chốt sự kiện; hỗ trợ chưa có hướng dẫn; bảo mật chưa kết luận quyền truy cập. Trong tình huống này, tổ chức giao PM quyền chốt phạm vi sản phẩm trong giới hạn thử nghiệm, chủ sở hữu danh mục quyền đổi ưu tiên nguồn lực, đầu mối có thẩm quyền bảo mật quyền xác nhận điều kiện bảo mật và giám đốc sản phẩm quyền cho phép mở thử. Các quyền này phải được xác nhận riêng, không suy từ chức danh ngoài ví dụ.

### Đầu ra 1: Sổ phụ thuộc và bàn giao đã hoàn chỉnh

PM cùng hai đầu mối của từng phụ thuộc xác nhận hồ sơ sau. `t` tính theo ngày làm việc; dự báo áp dụng khi năng lực song song đã được chấp thuận và không phát sinh thay đổi phạm vi.

| Mã | Đầu ra / bên cung cấp → bên sử dụng | Mốc cần và dự báo đã thống nhất | Tiêu chí tiếp nhận / bằng chứng trong hồ sơ giả định |
|---|---|---|---|
| DEP-C1 | Năng lực danh tính / quản lý danh tính và chủ danh mục → ứng dụng | Trước khi bắt đầu A; chốt tại t = 0 | Chủ danh mục chấp thuận ưu tiên; quản lý xác nhận người thực hiện. Sáng kiến còn lại lùi 3 ngày làm việc và chủ sở hữu của nó đã được thông báo |
| DEP-C2 | Hợp đồng tích hợp / danh tính → ứng dụng | Cần t = 2 để B và C bắt đầu; dự báo t = 2 | Hợp đồng v1 có thành công, từ chối quyền, lỗi và lời mời hết hạn; ứng dụng xác nhận đủ để triển khai. Biên bản tiếp nhận tại t = 2 |
| DEP-C3 | Dịch vụ và giao diện để tích hợp / danh tính và ứng dụng → đầu mối kiểm thử | B dự báo t = 6; C dự báo t = 5; D cần cả hai | Cùng hợp đồng v1; có môi trường thử, kiểm thử tương thích đạt. D chạy t = 6 đến t = 8; đầu mối kiểm thử tiếp nhận kết quả toàn luồng |
| DEP-C4 | Định nghĩa và kiểm tra dữ liệu / dữ liệu cùng ứng dụng → PM, người cho phép mở thử | Định nghĩa trước gắn sự kiện; kiểm tra hoàn tất trước mở thử, dự báo t = 9 | Sự kiện thử đối chiếu được, không đếm trùng; định nghĩa cửa sổ 7 ngày lịch và mẫu số thống nhất. Đầu mối dữ liệu ghi nhận kết quả đạt |
| DEP-C5 | Kết luận quyền truy cập / bảo mật → người cho phép mở thử | Phải đạt trước mở thử; hồ sơ kết luận có tại t = 9 | Không đọc được không gian ngoài quyền; lời mời hết hạn bị từ chối. Người có thẩm quyền bảo mật xác nhận các điểm bắt buộc đã được xử lý |
| DEP-C6 | Hướng dẫn vận hành / hỗ trợ và kỹ thuật → trực hỗ trợ, người cho phép mở thử | Cần trước mở; dự báo t = 9 | Danh sách đủ điều kiện, kịch bản lỗi, đầu mối trực và cách tắt thử nghiệm đã diễn tập; đầu mối hỗ trợ tiếp nhận |

Nếu chưa có bằng chứng ở cột cuối, mục tương ứng phải giữ trạng thái thực tế, không sao chép trạng thái hoàn tất của bài mẫu. Mốc `t = 9` là kết quả của kế hoạch đơn giản ở mục 6, không phải hạn cho phép bỏ qua kiểm soát.

### Đầu ra 2: Nhật ký quyết định và quy tắc mở thử

| Quyết định | Người thúc đẩy / người chốt đã được giao quyền | Lựa chọn và kết luận trong bài mẫu | Hành động sau chốt |
|---|---|---|---|
| DEC-C1: Dành năng lực cho sáng kiến nào? | PM / chủ sở hữu danh mục | So sánh giữ ưu tiên cũ và lùi thử nghiệm với đổi thứ tự và lùi sáng kiến kia 3 ngày. Chọn đổi thứ tự sau khi xác nhận ảnh hưởng chấp nhận được | Quản lý danh tính xác nhận năng lực; hai PM cập nhật dự báo và thông báo bên bị ảnh hưởng tại t = 0 |
| DEC-C2: Phạm vi nào còn kiểm chứng được giả thuyết? | PM / PM trong giới hạn được giao | Chọn tối đa 20 không gian khách mới có luồng tạo và mời thật; không dùng bản mô phỏng để đo kích hoạt thực | Ứng dụng cấu hình danh sách đủ điều kiện; dữ liệu ghi định nghĩa nhóm thử, loại không gian nội bộ/kiểm thử |
| DEC-C3: Điều kiện bảo mật đã đạt chưa? | Đầu mối bảo mật / người có thẩm quyền bảo mật | Xác nhận đạt dựa trên DEP-C5; đây không phải quyết định thay cho phạm vi hay nguồn lực | Lưu kết luận và phiên bản được đánh giá; thay đổi mô hình quyền phải được xem xét lại |
| DEC-C4: Có cho phép mở thử? | PM / giám đốc sản phẩm được giao quyền mở thử | Tại t = 9, chỉ sau khi kiểm tra đủ DEP-C2 đến C6 và cấu hình đúng phạm vi, cho phép mở tối đa 20 không gian | Kỹ thuật mở cờ thử; hỗ trợ theo dõi; PM hẹn rà soát sau khi nhóm quan sát đủ cửa sổ |

**Quy tắc nghiệm thu Given–When–Then dùng cho hồ sơ này:**

1. **Given** mọi bằng chứng bắt buộc đã được tiếp nhận và có quyết định DEC-C4, **When** một không gian thuộc danh sách đủ điều kiện bắt đầu luồng, **Then** mới bật trải nghiệm thử; không mở cho không gian ngoài danh sách.
2. **Given** tài liệu hợp đồng đã gửi nhưng thiếu hành vi lời mời hết hạn, **When** ứng dụng rà soát bàn giao, **Then** DEP-C2 vẫn là “đã bàn giao, chưa được tiếp nhận”; danh tính bổ sung và hai bên kiểm tra lại trước khi đóng mục.
3. **Given** bất kỳ điều kiện bắt buộc nào chưa đạt hoặc người chốt vắng mà chưa có ủy quyền hợp lệ, **When** tới mốc dự kiến mở, **Then** giữ cờ tắt, ghi điều kiện thiếu và chuyển đúng cấp; PM không tự chấp thuận thay.
4. **Given** thử nghiệm đang mở, **When** phát hiện một trường hợp truy cập không gian ngoài quyền, **Then** kỹ thuật trực tắt thử theo quy trình đã duyệt, chuyển xử lý cho bảo mật và lưu sự cố; chỉ mở lại sau kiểm tra và quyết định có thẩm quyền mới.

Sau khi cả 20 không gian đã được theo dõi đủ **7 ngày lịch kể từ lúc tạo**, dữ liệu hợp lệ cho thấy 12/20 không gian có thành viên được mời tham gia và hoàn thành công việc chung, tức 60%. Đây chỉ là mô tả nhóm thử. PM quyết định chưa đề nghị mở rộng, phối hợp nghiên cứu trở ngại của 8 không gian còn lại và chuẩn bị thử nghiệm tiếp theo; không gọi 60% là mức tăng hay bằng chứng nhân quả khi thiếu đối chứng và ngưỡng thành công đã chốt trước. Nhật ký ghi người phụ trách bước tiếp theo và quyết định mở rộng vẫn thuộc người được giao quyền.

### Vì sao thiết kế như vậy và xử lý biên ra sao?

- **Tách người cung cấp khỏi người tiếp nhận:** nhóm danh tính có thể hoàn tất phần viết tài liệu nhưng ứng dụng mới xác nhận tài liệu đủ dùng. Nhờ vậy, thời gian chờ thực không bị che bởi trạng thái “đã gửi”.
- **Tách bốn câu hỏi quyết định:** quyền chốt phạm vi của PM không tự bao gồm quyền chuyển nguồn lực, xác nhận bảo mật hay cho phép phát hành. Mỗi hồ sơ giữ đúng thẩm quyền và người phải biết kết quả.
- **Đặt đo lường, hỗ trợ và khả năng dừng ngang hàng với tích hợp:** thử nghiệm chỉ có ích khi đọc được dữ liệu và xử lý được lỗi. Việc mở một nhóm nhỏ giới hạn ảnh hưởng nhưng không miễn điều kiện quyền truy cập.
- **Giữ điều kiện mở lại:** nếu năng lực thay đổi hoặc hợp đồng chuyển phiên bản, dự báo và bằng chứng liên quan phải rà lại. Không tái sử dụng kết luận v1 cho phạm vi mới một cách mặc định.

**Trường hợp biên:** nếu tới buổi đọc kết quả mới có 12 không gian đủ cửa sổ 7 ngày, chỉ báo cáo nhóm đã đủ cửa sổ và số còn chờ, không dùng cả 20 làm mẫu số đánh giá kích hoạt hoàn chỉnh. Nếu sự kiện bị mất, đánh dấu kết quả chưa đủ tin cậy, giao dữ liệu điều tra trước khi dùng tỷ lệ để chọn bước phát triển sản phẩm.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Chỉ lập danh sách tên nhóm | Không biết đang chờ đầu ra nào | Ghi đầu ra và tiêu chí nhận trước tên người |
| PM hứa ngày thay nhóm cung cấp | Tạo cam kết không có năng lực bảo đảm | Tách ngày cần, dự báo và cam kết đã được chấp thuận |
| Mọi quyết định đều cần đồng thuận tuyệt đối | Thời gian chờ kéo dài, quyền chốt bị mờ | Xác định người chốt và ràng buộc bắt buộc theo từng câu hỏi |
| Coi người chịu trách nhiệm dự án có mọi quyền phê duyệt | Quyết định vượt chuyên môn hoặc thẩm quyền | Tách quyền sản phẩm, kỹ thuật, nguồn lực và kiểm soát |
| Đánh dấu xong khi gửi tài liệu | Nhóm sau vẫn chưa làm được việc | Chỉ đóng khi đầu ra được tiếp nhận theo tiêu chí |
| Bàn ưu tiên mà không nêu việc phải lùi | Mọi việc đều thành khẩn cấp | Trình bày các lựa chọn và chi phí cơ hội |
| Gọi họp nhiều nhưng không có câu hỏi cần chốt | Tăng chi phí phối hợp mà không giảm thời gian chờ | Mỗi phiên cần có đầu ra, người quyết định hoặc hành động tiếp theo |
| Không cập nhật sau quyết định | Các nhóm thực hiện theo giả định khác nhau | Ghi kết luận, phiên bản phạm vi và thông báo đúng đối tượng |
| Chỉ theo dõi đến ngày phát hành | Không biết có tạo giá trị hay không | Giữ các phụ thuộc đo lường và quyết định sau ra mắt trong kế hoạch |

## Bài thực hành

### Bài 1. Phân loại để chọn đúng hành động

**Đầu vào:** nhóm thanh toán ghi bốn thông tin: (a) ứng dụng cần đặc tả mã lỗi từ nhóm thanh toán; (b) chuyên gia có thể nghỉ vào kỳ triển khai; (c) môi trường chưa cấp quyền nên kiểm thử hiện đã dừng; (d) chưa chốt có mở thử cho khách hiện hữu hay không. Không có thông tin nào cho biết đặc tả đã trễ.

**Đầu ra:** lập bảng 4 dòng gồm loại chính — phụ thuộc, rủi ro, vướng mắc hoặc quyết định còn mở — và một hành động tiếp theo có người chịu trách nhiệm theo vai trò. Giải thích tại sao không nên gắn cả bốn vào một nhãn “đang chờ”.

### Bài 2. Từ chối đóng phụ thuộc khi bàn giao chưa đủ

**Đầu vào:** hai nhóm đã thống nhất tài liệu lời mời phải có luồng thành công, từ chối quyền và hết hạn. Nhóm cung cấp gửi bản chỉ có luồng thành công, rồi báo “xong”. Ứng dụng chưa xây được hai thông báo lỗi. PM không có quyền bỏ tiêu chí bảo mật; mốc tích hợp kế tiếp dự kiến bắt đầu sau buổi rà soát bàn giao.

**Đầu ra:** viết một cập nhật phụ thuộc tối đa 100 từ nêu trạng thái thật, phần thiếu, bên bổ sung, bên tiếp nhận và mốc kiểm tra gắn với bước tích hợp. Viết thêm hai tiêu chí Given–When–Then cho việc nhận hoặc từ chối bàn giao. Chỉ ra cách xử lý nếu tới mốc đó chưa có đầu ra đủ dùng, thay vì tự tuyên bố gia hạn đã được duyệt.

### Bài 3. Dự báo với phụ thuộc và năng lực hữu hạn

**Đầu vào:** từ `t = 0`, việc A mất 1 ngày; B mất 5 ngày sau A; C mất 2 ngày sau A; D mất 2 ngày sau cả B và C; E mất 1 ngày sau D. Ban đầu B và C có người riêng, đủ năng lực làm song song; không có hàng đợi hay công việc khác. Trong biến thể, B và C phải dùng cùng một chuyên gia, không thể làm đồng thời; các giả định khác giữ nguyên.

**Đầu ra:** tính bắt đầu/kết thúc sớm nhất cho từng việc trong kế hoạch ban đầu, chỉ ra đường chi phối và thời gian dự trữ của C. Với biến thể, đưa một thứ tự khả thi và mốc sớm nhất mới. Viết một câu giải thích cho bên liên quan tại sao đây là dự báo có điều kiện, không phải cam kết ngày phát hành.

### Bài 4. Thiết kế hồ sơ điều phối và quyết định tổng hợp

**Đầu vào độc lập:** một nhóm sản phẩm muốn mở thử luồng tự tạo không gian và mời đồng đội cho một nhóm khách mới. Nhóm ứng dụng cần hợp đồng tích hợp từ nhóm danh tính. Nhóm danh tính chưa xác nhận năng lực vì đang phục vụ một sáng kiến khác. Nhóm dữ liệu chưa được yêu cầu thống nhất hành vi kích hoạt. Hỗ trợ khách hàng biết có đợt mở thử nhưng chưa biết ai đủ điều kiện. Bảo mật yêu cầu đánh giá quyền truy cập trước khi mở. PM có quyền đề xuất phạm vi thử nghiệm, nhưng thay đổi ưu tiên của nhóm danh tính cần chủ sở hữu danh mục quyết định. Người có quyền cho phép mở thử chưa được chỉ định. Đề bài không xác nhận người chốt phạm vi hay kết luận bảo mật đã có.

**Đầu ra:**

1. Ghi ít nhất năm phụ thuộc, với đầu ra, bên cung cấp, bên sử dụng và tiêu chí nhận.
2. Tách ba quyết định: ưu tiên năng lực, phạm vi thử nghiệm và cho phép mở thử. Chỉ ra quyền chốt nào đã rõ và quyền nào phải xác nhận thêm.
3. Soạn đề nghị ra quyết định về năng lực với ít nhất hai phương án và hệ quả.
4. Chọn hai công việc có thể làm trong lúc chờ nhóm danh tính, giải thích giới hạn của việc làm song song.
5. Nêu bằng chứng cần có trước khi mở thử và điều cần kiểm tra sau mở thử. Không tự bổ sung cam kết năng lực, quyền phê duyệt hoặc kết quả kiểm tra chưa được đề bài cho.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài 1–4 sau khi tự làm</summary>

**Bài 1.**

| Dữ kiện | Loại chính | Hành động và vai trò phụ trách |
|---|---|---|
| a | Phụ thuộc | Đầu mối ứng dụng cùng thanh toán thống nhất đặc tả, tiêu chí nhận và dự báo; chưa gọi là vướng mắc vì chưa biết việc đã bị chặn |
| b | Rủi ro | Quản lý nhóm xác nhận khả năng sẵn sàng và người thay thế; đây là việc có thể xảy ra, chưa phải sự cố hiện tại |
| c | Vướng mắc đang xảy ra | Đầu mối môi trường xử lý quyền truy cập; đầu mối kiểm thử cập nhật ảnh hưởng và kiểm tra lại sau cấp quyền |
| d | Quyết định còn mở | PM làm rõ lựa chọn, tác động và tìm người được giao quyền chốt phạm vi; không mặc nhiên nhận quyền chốt |

Bốn loại có hành động khác nhau: lập thỏa thuận, phòng ngừa, gỡ chặn và ra quyết định. Gộp thành “đang chờ” sẽ che mất ai phải làm gì để tiến triển.

**Bài 2.** Cập nhật mẫu:

> DEP-INV đã bàn giao nhưng chưa được ứng dụng tiếp nhận: thiếu xử lý từ chối quyền và hết hạn. Đầu mối danh tính bổ sung hai luồng, đầu mối ứng dụng kiểm tra theo tiêu chí đã thống nhất tại buổi rà soát trước tích hợp. Nếu vẫn thiếu, tích hợp các nhánh lỗi bị chặn; PM trình ảnh hưởng và phương án đổi thứ tự hoặc giảm phần thử không thiết yếu cho người có quyền. Không đóng phụ thuộc hoặc bỏ điều kiện bảo mật.

- **Given** tài liệu đủ ba luồng và được kiểm tra theo tiêu chí đã thống nhất, **When** ứng dụng xác nhận có thể triển khai từng luồng, **Then** mới chuyển sang “đã được tiếp nhận” và lưu bằng chứng xác nhận.
- **Given** thiếu một trong hai luồng lỗi, **When** kiểm tra nhận bàn giao, **Then** giữ “đã bàn giao, chưa được tiếp nhận”, ghi phần thiếu và giao bổ sung cho bên cung cấp.

Nếu chưa đủ tại mốc kiểm tra, PM cập nhật dự báo có điều kiện và đưa đề nghị cho người có quyền chốt thay đổi, không nói lịch mới đã được duyệt. Tiêu chí đã thống nhất mới là căn cứ đóng mục, không phải thời điểm gửi tài liệu.

**Bài 3.**

| Việc | Bắt đầu sớm nhất | Kết thúc sớm nhất |
|---|---:|---:|
| A | 0 | 1 |
| B | 1 | 6 |
| C | 1 | 3 |
| D | 6 | 8 |
| E | 8 | 9 |

Đường A → B → D → E dài **9 ngày**; C có **3 ngày dự trữ** vì có thể kết thúc muộn nhất t = 6 mà chưa làm trễ D. Khi dùng chung chuyên gia, thứ tự A → B → C → D → E cho các mốc kết thúc 1, 6, 8, 10, 11, nên sớm nhất là **11 ngày**. B rồi C hay C rồi B đều cần tổng 7 ngày của chuyên gia sau A; không thể giữ mốc 9 bằng cách vẽ song song trên bảng. Có thể nói: “Mốc sớm nhất hiện là 11 ngày làm việc nếu chuyên gia được dành trọn năng lực và không có hàng đợi phát sinh; cần xác nhận các điều kiện trước khi cam kết.”

**Bài 4.** Một hồ sơ có cơ sở có thể gồm:

| Phụ thuộc | Bên cung cấp → bên sử dụng | Tiêu chí nhận tối thiểu |
|---|---|---|
| Năng lực danh tính | Quản lý danh tính, với ưu tiên do chủ danh mục chốt → nhóm sáng kiến | Có xác nhận năng lực, phạm vi và dự báo; hiện chưa có nên không ghi “đã cam kết” |
| Hợp đồng tích hợp | Danh tính → ứng dụng | Có thành công, lỗi, quyền truy cập và xác nhận đủ dùng từ ứng dụng |
| Định nghĩa và kiểm tra kích hoạt | Dữ liệu cùng ứng dụng → PM và phân tích | Thống nhất hành vi, mẫu số, cửa sổ, sự kiện, cách kiểm tra và kết quả kiểm tra dữ liệu |
| Kết luận quyền truy cập | Người có thẩm quyền bảo mật → người cho phép mở thử | Có kết luận đạt và bằng chứng xử lý các điểm bắt buộc; “đã đánh giá” không đủ |
| Hướng dẫn hỗ trợ | PM chốt đầu vào phạm vi qua đúng thẩm quyền, hỗ trợ soạn hướng dẫn → trực hỗ trợ | Biết ai đủ điều kiện, giới hạn, lỗi thường gặp, người trực và cách chuyển tiếp |
| Cho phép mở thử | Người được giao quyền, hiện chưa xác định → nhóm vận hành phát hành | Có người chốt, điều kiện bắt buộc và kết luận cho phạm vi cụ thể |

Không nhất thiết mỗi mục là một tài liệu riêng; cần giữ đủ đầu ra và thẩm quyền. Với ưu tiên năng lực, chủ sở hữu danh mục đã được chỉ rõ là người chốt, PM là người thúc đẩy. Với phạm vi, PM mới được quyền **đề xuất**, nên phải xác nhận người chốt, không suy ra PM tự phê duyệt. Với mở thử, còn thiếu người chốt: phải yêu cầu xác nhận người được giao quyền cùng cơ chế thay thế trước mốc đề nghị mở.

Đề nghị mẫu: “Nhóm danh tính chưa xác nhận năng lực do sáng kiến khác. Đề nghị chủ danh mục chọn giữ ưu tiên hiện tại và lùi hoặc thu hẹp đợt thử, hay đổi thứ tự để dành năng lực cho luồng mới và chấp nhận ảnh hưởng tới sáng kiến kia. Nhờ quản lý hai nhóm bổ sung dự báo ảnh hưởng trước khi chốt, vì hiện chưa đủ dữ kiện định lượng. Cần kết luận trước khi khóa kế hoạch tích hợp; chưa có kết luận thì mốc mở vẫn có điều kiện.” Không coi năng lực bổ sung là phương án chắc chắn nếu chưa kiểm tra khả thi.

Có thể làm song song (1) nguyên mẫu giao diện bằng dữ liệu mô phỏng và (2) bản nháp kế hoạch đo với dữ liệu, gồm định nghĩa hành vi và ca kiểm tra sự kiện. Nguyên mẫu chưa chứng minh dịch vụ thật hoạt động; kế hoạch đo chưa chứng minh sự kiện đã được ghi đúng. Cũng có thể soạn tài liệu hỗ trợ nháp, nhưng phải đánh dấu các phần chờ phạm vi và hợp đồng cuối.

Trước mở cần kiểm thử toàn luồng, quyền truy cập đạt, kiểm tra dữ liệu, hỗ trợ và khả năng dừng sẵn sàng, phạm vi được chốt và quyết định cho phép của đúng người. Giảm phạm vi không được bỏ điều kiện kiểm soát hoặc khả năng học từ thử nghiệm. Sau mở, kiểm tra sự cố trải nghiệm, tính đầy đủ của sự kiện và nhóm đã đủ cửa sổ quan sát trước khi đọc kích hoạt; sau đó mới đề nghị tiếp tục, điều chỉnh hay dừng dựa trên bằng chứng.

</details>

## Câu hỏi tự kiểm tra

1. Nếu nhóm cung cấp nói “đã xong” nhưng nhóm sử dụng vẫn chưa bắt đầu được, bạn cần kiểm tra điều gì?
2. Nếu mọi người được tham vấn đều có ý kiến khác nhau, ai được chốt và dựa trên giới hạn nào?
3. Nếu người có quyền chốt vắng mặt, cần kiểm tra cơ chế thay thế hoặc chuyển cấp nào? Vì sao im lặng không phải phê duyệt?
4. Nếu một phụ thuộc lặp đi lặp lại qua nhiều sáng kiến, cần xem xét thay đổi cách phối hợp hay ranh giới trách nhiệm nào?
5. “Ngày cần”, “dự báo” và “cam kết” khác nhau ra sao? Điều gì xảy ra nếu PM ghi cả ba thành một ngày chắc chắn?
6. Vì sao phần mềm đã phát hành vẫn có thể chưa kiểm chứng được giả thuyết sản phẩm? Nêu hai phụ thuộc phải kiểm tra trước khi diễn giải số liệu.

### Đáp án gợi ý câu hỏi tự kiểm tra

<details>
<summary>Mở đáp án Câu 1–6</summary>

1. Kiểm tra đầu ra thực nhận, tiêu chí nhận đã thống nhất, phiên bản và phần còn thiếu. “Đã gửi” là hành động của bên cung cấp; phụ thuộc chỉ hoàn tất khi bên sử dụng có thể dùng đầu vào theo tiêu chí, nếu không thời gian chờ sẽ bị giấu.
2. Người được giao quyền chốt quyết định trong phạm vi đã xác nhận, sau khi cân nhắc phản biện và điều kiện bắt buộc. Bất đồng khuyến nghị không đồng nghĩa mọi người đều có quyền phủ quyết; ngược lại, người chốt không được bỏ qua điều kiện kiểm soát hoặc quyết định vượt thẩm quyền.
3. Kiểm tra người được ủy quyền hợp lệ, phạm vi ủy quyền và tuyến chuyển cấp. Nếu chưa có, người thúc đẩy yêu cầu xác nhận thay vì tự nhận quyền. Không có phản hồi không tạo ra bằng chứng đã xem xét và chấp thuận điều kiện mở thử, nên phải giữ trạng thái chưa được cho phép.
4. Tìm nguyên nhân mang tính hệ thống: nhóm dùng chung quá tải, hợp đồng thiếu ổn định, quyền chốt mơ hồ hoặc ranh giới dịch vụ buộc bàn giao quá nhiều. Có thể đổi cách dành năng lực, ổn định giao diện hoặc điều chỉnh ranh giới sở hữu. Chỉ tăng số cuộc họp không sửa được cấu trúc gây chờ.
5. Ngày cần phản ánh nhu cầu bên sử dụng; dự báo phản ánh ước tính hiện tại của bên cung cấp; cam kết cần các bên đã thống nhất phạm vi, năng lực và điều kiện. Nhập chung ba khái niệm tạo kỳ vọng giả và khó biết phải thương lượng lại điều gì khi giả định thay đổi.
6. Trải nghiệm có thể lỗi nên người dùng chưa nhận giá trị, hoặc dữ liệu đo có thể thiếu và sai cửa sổ. Cần kiểm tra phụ thuộc chất lượng toàn luồng và phụ thuộc dữ liệu gồm định nghĩa, sự kiện, mẫu số, thời gian quan sát. Chỉ có trạng thái “đã phát hành” không chứng minh kết quả hành vi, càng chưa chứng minh quan hệ nhân quả.

</details>

## Checklist nghiệm thu

- [ ] Mỗi phụ thuộc quan trọng gắn với một đầu ra cần cho kết quả người dùng, không chỉ tên nhóm.
- [ ] Bên cung cấp và bên sử dụng đều có đầu mối đã xác nhận trách nhiệm; tiêu chí nhận có thể kiểm tra.
- [ ] Ngày cần, dự báo và cam kết được ghi riêng, kèm giả định năng lực và ảnh hưởng nếu trễ.
- [ ] Kế hoạch đã xét quan hệ trước sau, hàng đợi và nguồn lực dùng chung trước khi báo mốc hoàn thành.
- [ ] Mỗi quyết định có câu hỏi, phạm vi quyền chốt, người thúc đẩy, người chốt và bên phải được thông báo.
- [ ] Đề nghị thay đổi ưu tiên nêu ít nhất hai lựa chọn, việc phải lùi và người có quyền phân bổ nguồn lực.
- [ ] Chỉ đóng phụ thuộc khi có bằng chứng bên sử dụng tiếp nhận; lỗi và trường hợp biên bắt buộc đã được kiểm tra.
- [ ] Trước mở thử có kết luận kiểm soát đạt, dữ liệu được kiểm tra, hỗ trợ sẵn sàng và quyết định cho phép rõ ràng; im lặng không tính là duyệt.
- [ ] Có quy trình dừng thử nghiệm, người xử lý sự cố và điều kiện để người có quyền xem xét mở lại.
- [ ] Nhật ký lưu quyết định, lý do, hành động tiếp theo và điều kiện mở lại; kết quả sau mở chỉ được đọc với dữ liệu hợp lệ và cửa sổ quan sát đầy đủ.

## Tóm tắt

Quản lý phụ thuộc bắt đầu từ kết quả người dùng và đi ngược về các đầu vào cần thiết. Với mỗi phụ thuộc quan trọng, cần biết bên nào cung cấp, bên nào sử dụng, thế nào là dùng được và điều gì xảy ra nếu đầu vào đến muộn. Với mỗi quyết định, cần rõ câu hỏi, người có quyền chốt, bằng chứng, thời điểm và giới hạn thẩm quyền.

PM tạo ra sự rõ ràng đó, kết nối các nhóm và đưa xung đột tới đúng nơi giải quyết. Kết quả tốt là các nhóm chủ động phối hợp, đánh đổi được nhìn thấy, quyết định được thực thi và sản phẩm có thể kiểm chứng giá trị sau ra mắt.

## Tài liệu tham khảo

1. [Atlassian Team Playbook — Dependency Mapping](https://www.atlassian.com/team-playbook/plays/dependency-mapping). Tra cứu cách nhận diện hệ thống chịu ảnh hưởng, chủ sở hữu, rủi ro và nhịp phản hồi để duy trì bản đồ phụ thuộc giữa các nhóm.
2. [Atlassian Team Playbook — DACI Decision-Making Framework](https://www.atlassian.com/team-playbook/plays/daci). Tra cứu vai trò Driver, Approver, Contributors, Informed; cách chuẩn bị phương án, ghi kết luận và thông báo sau quyết định.
3. [Ken Schwaber và Jeff Sutherland — The Scrum Guide, 2020](https://scrumguides.org/scrum-guide.html). Tra cứu mục Scrum Team, Product Owner và Definition of Done để đối chiếu trách nhiệm sản phẩm với trách nhiệm tạo đầu ra đạt chất lượng. Đây là định nghĩa trong Scrum, không phải quy định rằng mọi Product Manager đều là Product Owner hoặc có quyền phê duyệt mọi lĩnh vực.
