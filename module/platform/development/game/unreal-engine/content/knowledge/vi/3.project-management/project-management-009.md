# Đánh giá asset bên ngoài theo giấy phép, chất lượng và chi phí tích hợp

> **Trọng tâm bài học:** Đánh giá asset ngoài theo đúng quyền sử dụng, điều kiện chất lượng của tính năng và tổng chi phí có bằng chứng, không dùng giá hoặc ảnh đẹp để thay một cổng bắt buộc. **Nguyên tắc cốt lõi:** Kiểm nguồn và quyền trước thực thi, thử từng ứng viên từ cùng baseline rồi tách dữ kiện giả lập, ước tính và kết quả thật; mục chưa kiểm vẫn là NOT RUN hoặc BLOCKED.

## Mục tiêu học tập

1. Tách quyền sử dụng asset, quyền phân phối sản phẩm và quyền bàn giao source thành những câu hỏi có bằng chứng riêng.
2. Lập bảng kiểm chất lượng theo vai trò của asset trong trò chơi, thay vì chấm theo ảnh quảng cáo.
3. Thiết kế phép thử trên bản sao cô lập, giữ được mốc so sánh và không đưa plugin chưa xác minh vào dự án chính.
4. Tính chi phí mua, sửa, kiểm thử, hỗ trợ và thay thế với giả định rõ ràng.
5. Viết một quyết định chấp nhận có điều kiện, hoãn hoặc loại, kèm người chịu trách nhiệm và điều kiện đánh giá lại.

## 1. Bối cảnh, phạm vi và đầu ra

Một bộ đèn nhìn đẹp trong trang giới thiệu vẫn có thể không phù hợp với trò chơi: giấy phép chưa rõ, pivot đặt sai, vật liệu khó thay đổi, phụ thuộc plugin không hỗ trợ nền tảng đích hoặc thời gian sửa lớn hơn tự làm. Việc đánh giá asset vì thế không kết thúc ở câu hỏi “có tải được và mở được không?”.

Bài học này xây một quy trình ra quyết định cho nội dung đưa từ bên ngoài vào dự án Unreal Engine. Ta đi từ nhu cầu sử dụng, bằng chứng quyền sử dụng và kiểm tra nguồn đến chất lượng trong ngữ cảnh, phép thử kỹ thuật và tổng chi phí sở hữu. Kết quả là một hồ sơ có thể bàn giao, không phải một lời khẳng định chung rằng asset “tốt”.

Toàn bộ tên gói, giá, dữ kiện đo và điều kiện dự án trong tình huống LanternShelf bên dưới là **giả lập phục vụ học tập**. Không có asset thương mại nào được mua, tải, mở hoặc chạy để viết bài. Các kết quả số là đầu vào đề bài, không phải benchmark Unreal đã thực hiện.

Phạm vi chính là mesh, material, texture, Blueprint đóng gói và các gói có plugin đi kèm. Khi dùng animation, âm thanh hay font, cấu trúc hồ sơ vẫn áp dụng nhưng tiêu chí chuyên môn phải bổ sung tương ứng. Một bài kiểm tra mesh không chứng minh được quyền dùng một đoạn nhạc nằm trong cùng gói.

Bài không thay thế việc đọc hợp đồng có hiệu lực, kiểm tra an toàn phần mềm hoặc phê duyệt phát hành. Với trường hợp pháp lý cụ thể chưa rõ, ghi đúng phần thiếu và chuyển cho người phụ trách quyền sử dụng của dự án; không biến suy đoán của người tích hợp thành kết luận pháp lý.

Đầu ra tối thiểu gồm:

- Một phiếu nhu cầu có nền tảng, phiên bản engine và cách phát hành.
- Một sổ nguồn và giấy phép gắn với đúng phiên bản gói.
- Một bảng kiểm kỹ thuật với bằng chứng quan sát được.
- Một bảng chi phí có đơn vị, phạm vi và mức bất định.
- Một bản quyết định có điều kiện chấp nhận, nhánh dừng và kế hoạch rút lui.

### 1.1. Luồng đánh giá có cổng dừng

```mermaid
flowchart TD
    A[Khóa nhu cầu] --> B[Kiểm nguồn và quyền]
    B --> C{Đủ bằng chứng?}
    C -- Không --> X[Dừng và bổ sung hồ sơ]
    C -- Có --> D[Chấp nhận môi trường thử]
    D --> E[Kiểm chất lượng và phụ thuộc]
    E --> F[Đo cùng baseline]
    F --> G[Tính chi phí và điểm]
    G --> H{Đạt cổng bắt buộc?}
    H -- Không --> I[Hoãn hoặc loại có lý do]
    H -- Có --> J[Chọn tích hợp có điều kiện]
    J --> K[Theo dõi điều kiện xem lại]
```

### 1.2. Ba lớp kết luận

Hãy gắn nhãn cho mỗi nhận xét:

| Lớp | Ví dụ | Điều được phép kết luận |
|---|---|---|
| Dữ kiện nguồn cung cấp | Listing nói hỗ trợ một phiên bản engine | Đây là tuyên bố của nhà cung cấp tại thời điểm ghi nhận |
| Kết quả kiểm tra của nhóm | Bản thử cụ thể mở được map và thấy đúng material | Chỉ đúng trong phạm vi môi trường và bước thử đã ghi |
| Ước tính hoặc quyết định | Dự kiến cần một ngày để giảm số material slot | Là giả định lập kế hoạch, cần kiểm chứng; không phải kết quả đã đạt |

## 2. Khóa nhu cầu trước khi tìm asset

Viết trước một phiếu ngắn:

```yaml
reviewId: LS-REVIEW-01
feature: LanternShelf
use: Đèn trang trí cho khu trưng bày trong trò chơi một người
engineBaseline: Unreal Engine 5.6
target: Windows Development để đánh giá, Windows Shipping cần kiểm sau
camera: Góc nhìn người thứ ba, có một vị trí quan sát gần
concurrency: 24 đèn có thể cùng hiện trong cảnh thử
runtimeCodeNeed: Không có yêu cầu plugin runtime
sourceHandoff: Repository riêng cho nhóm nội bộ được phép truy cập
publicDelivery: Bản trò chơi đóng gói, không phát hành gói asset nguồn
evaluationStatus: NOT RUN
```

Đây là đặc tả giả lập, không phải cấu hình đã có trên máy bạn. Nếu dự án thực dùng UE khác, nhiều người chơi hoặc thiết bị di động, sửa phiếu và đánh giá lại; không giữ kết luận từ bài chỉ vì tên asset giống nhau.

### 2.1. Tách bắt buộc khỏi mong muốn

Ví dụ cho LanternShelf:

| Loại | Yêu cầu |
|---|---|
| Bắt buộc về quyền | Có bằng chứng phù hợp cho sử dụng trong game thương mại và cách chia sẻ nội bộ dự kiến |
| Bắt buộc về đầu vào | Có định dạng nguồn mà pipeline đã chọn có thể sử dụng hợp lệ |
| Bắt buộc về vận hành | Không cần plugin runtime không được dự án chấp nhận |
| Bắt buộc về hình học | Có thể đặt trên bệ mà không lệch tỷ lệ; điểm bám và collision đáp ứng trường hợp sử dụng |
| Bắt buộc về bàn giao | Có thể tạo bản build thử và ghi lại danh mục phụ thuộc cần thiết |
| Mong muốn | Có biến thể màu, tài liệu rõ, sửa material ít thao tác, tổ chức folder dễ hiểu |

Một yêu cầu bắt buộc không được bù bằng điểm thẩm mỹ. Asset có điểm hình ảnh cao nhất nhưng không đủ quyền sử dụng vẫn bị chặn ở cổng đầu.

### 2.2. Định nghĩa ngân sách theo cảnh, không theo một mesh đơn lẻ

Con số trong Static Mesh Editor hữu ích nhưng không mô tả trọn chi phí của 24 đèn cùng xuất hiện, bóng đổ, ánh sáng, texture và các vật thể khác.

Trong bài, nhóm đặt các ngưỡng **nội bộ giả lập** cho phép thử:

- Cùng một camera và 24 vị trí đèn cố định.
- Cùng ánh sáng, cấu hình chất lượng, độ phân giải và loại build.
- Một đèn chuẩn chỉ dùng làm đối chứng, không đại diện cho mọi cảnh.
- Chênh lệch thời gian khung hình P95 của cảnh thử so với mốc không quá 2,0 ms.
- Phần dữ liệu texture trong phạm vi đánh giá không tăng quá 64 MiB theo cách đo đã thống nhất.
- Không có lỗi material mất tham chiếu; collision không cản sai đường đi mẫu.

Các ngưỡng này không phải khuyến cáo chung của Epic. Chúng là bài toán của một nhóm giả lập. Khi chưa có phép đo phù hợp, trạng thái là NOT RUN, không phải PASS mặc định.

## 3. Giấy phép là cổng vào, không phải một điểm cộng

“Miễn phí”, “đã trả tiền”, “có trong thư viện” và “dùng được trong Unreal” đều chưa trả lời đầy đủ quyền sử dụng.

Một **license ledger** nhỏ giúp buộc mỗi kết luận đi cùng nguồn:

| Trường | Cần ghi |
|---|---|
| Danh tính nội dung | ID listing hoặc mã hợp đồng, nhà cung cấp, phiên bản, ngày ghi nhận |
| Nguồn lấy | Kênh chính thức đã được nhóm chấp nhận, không phải bản chia sẻ lại chưa rõ nguồn |
| Tài liệu điều chỉnh | Tên điều khoản, phiên bản hoặc ngày hiệu lực, đường dẫn và bản lưu theo chính sách |
| Người nhận quyền | Cá nhân hay tổ chức, tài khoản hoặc bộ phận nắm hồ sơ giao dịch |
| Phạm vi dự định | Chạy trong game, quảng cáo, video, mod kit, công cụ sáng tạo hay source project |
| Chia sẻ nội bộ | Ai cần source, vì mục đích gì, theo điều kiện nào |
| Phân phối bên ngoài | Người chơi nhận gì, nhà thầu nhận gì, có bàn giao source hay không |
| Điều kiện cần thực hiện | Credit, thông báo, giới hạn truy cập, yêu cầu seat hoặc điều kiện khác nếu có |
| Trạng thái | Chưa đủ bằng chứng, đã được người có trách nhiệm xác nhận theo phạm vi, bị từ chối |
| Người xác nhận | Vai trò, thời điểm, tài liệu dựa vào và điều kiện phải xem lại |

Không ghi “giấy phép OK” chỉ vì người nhập asset không thấy cảnh báo. Nếu không biết người nhận quyền là ai, dừng ở bước bổ sung hồ sơ.

### 3.1. Phân biệt ba họ tài liệu thường gặp

Tại thời điểm soạn bài, tài liệu chính thức về Fab liệt kê Standard và CC-BY, đồng thời mô tả trường hợp nội dung chuyển từ Marketplace còn dùng điều khoản cũ. Vì vậy phải đọc loại giấy phép của chính nội dung, không suy từ tên sàn. Xem [Licenses and Pricing của Fab](https://dev.epicgames.com/documentation/en-us/fab/licenses-and-pricing-in-fab).

Trang [Fab EULA](https://www.fab.com/eula?lang=en) có phần tóm tắt thuận tiện nhưng tự nêu rằng văn bản điều khoản đầy đủ mới có giá trị ràng buộc. Đừng dùng ảnh chụp riêng phần tóm tắt thay toàn bộ thỏa thuận khi cần phê duyệt trường hợp cụ thể.

Một khác biệt đáng kiểm tra là quyền dùng asset trong một sản phẩm khác với phân phối lại asset độc lập. Phần tóm tắt Standard cho phép sử dụng trong phạm vi nhất định nhưng không đồng nghĩa mua đứt quyền sở hữu. Các mức giá Personal và Professional cũng không phải nhãn đánh giá chất lượng. Reference-Only có giới hạn khác về hình thức truy cập; không giả định có source để sửa chỉ vì nhìn thấy nội dung.

Nếu hồ sơ áp dụng [Epic Content License Agreement](https://www.unrealengine.com/eula/content), phải kiểm tra phạm vi và các điều kiện tương ứng của tài liệu đó. Không trộn quyền được mô tả trong một giấy phép với nội dung đang được cấp theo giấy phép khác.

Với nội dung ghi CC BY 4.0, đọc đúng [trang giấy phép chính thức](https://creativecommons.org/licenses/by/4.0/) và legal code được liên kết. Các yêu cầu về ghi công, liên kết giấy phép và đánh dấu sửa đổi cần được đưa vào quy trình bàn giao; một file ghi chú tồn tại trong máy người nhập chưa chứng minh credit đã đi cùng sản phẩm cần phát hành.

### 3.2. Những suy luận không được dùng

- Asset giá bằng không nên có thể đưa source lên repository công khai.
- Một người trong nhóm đã mua nên mọi nhà thầu đều tự có quyền dùng.
- Gói hỗ trợ Unreal nên mọi tài nguyên bên trong đều được cấp cùng quyền.
- Có thể chuyển material bằng Migrate nên quyền sử dụng cũng được chuyển.
- Đã sửa mesh, đổi màu hoặc tối ưu texture nên điều kiện ban đầu không còn liên quan.
- Listing ghi Personal nên chỉ được làm dự án sở thích; phải đọc điều kiện thật thay vì đoán từ tên.
- Plugin có trong gói nên điều kiện số người dùng chắc giống mesh trang trí.
- Tác giả cho một ảnh quảng cáo đẹp nên đã xử lý mọi quyền của logo, hình người hoặc âm thanh phụ trợ.

Các dòng này là **lỗi tư duy cần tránh**, không phải phát biểu thay cho điều khoản cụ thể. Trường hợp chưa xác minh được phải có trạng thái và người xử lý, không có một từ “chắc” trong phiếu.

### 3.3. Kiểm soát bản lưu mà không phát tán nội dung

Hồ sơ có thể chứa giấy phép, chứng từ và thông tin tài khoản. Phân quyền của chúng không nhất thiết giống repository code.

Chỉ bàn giao cho người cần dùng:

1. ID nội dung và kênh chính thức.
2. Bản điều khoản hoặc tham chiếu được lưu theo quy định của tổ chức.
3. Phạm vi đã được xác nhận và điều kiện còn phải làm.
4. Vị trí lưu chứng từ được phép truy cập.
5. Danh mục file source mà nhóm thực sự được chia sẻ.

Không chép số thẻ, token, thông tin tài khoản hoặc toàn bộ hợp đồng riêng vào README công khai. Một hồ sơ truy vết tốt cần đúng địa chỉ và quyền truy cập, không cần sao chép mọi nội dung sang mọi nơi.

## 4. Kiểm nguồn và ranh giới thực thi trước khi mở gói

Mesh chỉ có dữ liệu và plugin có mã thực thi không cùng mức rủi ro vận hành. Một project lạ cũng có thể mang plugin, script hoặc cấu hình mà người xem chưa lường tới.

Đừng đưa gói chưa xác minh vào dự án chính để “xem thử cho nhanh”. Quy trình nội bộ đề xuất của bài là:

1. Ghi kênh cung cấp, ID, phiên bản và danh mục file dự kiến.
2. Xác định gói là nội dung, source code, binary plugin hay project mẫu.
3. Kiểm điều kiện sử dụng trước hành động lấy hoặc chia sẻ nội dung.
4. Cho đầu vào đi qua quy trình kiểm nguồn của nhóm.
5. Chuẩn bị môi trường đánh giá riêng, không chứa dữ liệu sản xuất hay bí mật.
6. Chỉ mở hoặc thực thi sau khi người có trách nhiệm chấp nhận loại đầu vào đó.

Một folder có tên `Sandbox` trên cùng máy không tự tạo thành ranh giới an toàn. Bản sao giúp bảo toàn dự án; cơ chế cô lập thực thi, quyền mạng và kiểm tra phần mềm là vấn đề riêng. Khi chưa có môi trường phù hợp, ghi BLOCKED và dừng; bài không yêu cầu chạy plugin không rõ nguồn.

Tài liệu [Plugins của Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6) cho thấy plugin có thể chứa code, content và nhiều loại module. Vì vậy checkbox Enabled, folder Content hoặc ảnh hiển thị trong Editor đều không thay cho kiểm tra thành phần cần vận hành.

### 4.1. Hồ sơ tương thích tối thiểu

| Nhóm | Câu hỏi thực tế |
|---|---|
| Engine | Phiên bản được tác giả tuyên bố và phiên bản nhóm đã thử có trùng nhau không? |
| Nền tảng | Đã có bằng chứng cho đúng Windows, mobile hoặc target khác của dự án chưa? |
| Loại build | Mới mở Editor, đã cook, đã package hay đã chạy bản đó? |
| Plugin | Cần plugin nào, thuộc Editor hay runtime, nguồn và artifact do ai quản lý? |
| Toolchain | Nếu có code, nhóm có công cụ và source cần thiết để duy trì không? |
| File nguồn | Có định dạng chỉnh sửa cần thiết, hay chỉ có đầu ra đã biên dịch? |
| Cập nhật | Phiên bản nào được pin, ai chấp nhận thay đổi và phục hồi bằng cách nào? |

“Có source” không tự bảo đảm source đủ, build được hoặc có quyền sửa theo cách dự án muốn. “Không có source” cũng không tự động loại mọi asset; điều cần biết là khả năng duy trì có đáp ứng nhu cầu đã khóa không.

### 4.2. Không dùng project mẫu làm mốc hiệu năng

Cảnh demo có thể có ánh sáng, post-process, camera và chất lượng khác dự án đích. Nó hữu ích để hiểu ý đồ tác giả nhưng không phải phép đo thay cho trò chơi.

Giữ hai mốc riêng:

- **Vendor demo:** tài liệu để đọc cách dùng, tham chiếu và khả năng trình bày.
- **Evaluation fixture:** cảnh tối giản do nhóm kiểm soát, đặt asset vào đúng số lượng và điều kiện sử dụng.

Nếu chỉ mở demo rồi nói “chạy mượt”, người sau không biết kết luận dựa vào máy nào, tuyến camera nào, thời điểm nào hay loại build nào.

## 5. Chất lượng phải gắn với vai trò trong gameplay

Không phải mọi lỗi bề mặt đều quan trọng như nhau. Một vật nền xa camera khác một đèn người chơi cầm sát mặt; một mesh trang trí không va chạm khác vật làm chướng ngại đường đi.

### 5.1. Tỷ lệ, hướng và điểm bám

Lập một mốc kích thước trước khi đặt hàng loạt. Với đèn cao 60 cm của LanternShelf:

- Đọc kích thước mesh trong đơn vị dự án đã xác nhận.
- Đặt một instance có Scale bằng 1 để quan sát trạng thái nhập ban đầu.
- Ghi hướng mặt trước và pivot theo cách asset được cung cấp.
- Kiểm tra cách đặt đáy đèn lên bệ chuẩn.
- Phân biệt sửa transform của instance với sửa mesh nguồn dùng chung.

Tài liệu [Static Mesh Editor UI](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-mesh-editor-ui-in-unreal-engine?application_version=5.6) mô tả các khu vực xem hình, UV, collision và thuộc tính. Chọn công cụ theo câu hỏi, không thay đổi giá trị chỉ để làm cửa sổ preview trông giống ảnh bán hàng.

### 5.2. Geometry, UV và vật liệu

Bảng kiểm ban đầu của bài:

| Hạng mục | Cách quan sát trong fixture | Bằng chứng cần ghi |
|---|---|---|
| Silhouette | Ba khoảng cách và góc ngược sáng cố định | Ảnh có ID camera; vị trí cần chi tiết thực sự |
| Hướng mặt và lỗi bề mặt | Quan sát nhiều hướng, dùng chế độ hiển thị thích hợp | Khu vực lỗi và điều kiện tái hiện |
| UV và texture | Đọc UV/asset texture, xem chỗ nối và mật độ chi tiết | Tên kênh, đường dẫn texture, ảnh có cùng ánh sáng |
| Material slot | Kiểm số slot, material gán và biến thể cần sửa | Danh sách slot, ý nghĩa, số biến thể phải duy trì |
| Collision | Bật hiển thị dạng collision phù hợp rồi thử đường đi mẫu | Hình bao, trạng thái thiết lập, kết quả thử riêng |
| Khả năng sửa | Đổi một tham số cần thiết trên bản đánh giá | Số nơi sửa, phụ thuộc, phạm vi instance/asset |
| LOD hoặc công nghệ hình học | Xem cách chuyển theo khoảng cách và điều kiện target | Phiên bản, lựa chọn đang dùng, lỗi nhìn thấy |

Không suy từ số slot thành số draw call cuối cùng của cả cảnh bằng một phép nhân cố định. Nó là dấu hiệu cần khảo sát, còn cách render, số pass, instancing và điều kiện cảnh ảnh hưởng kết quả thực.

Tương tự, bật một tính năng tối ưu không miễn cho asset khỏi kiểm texture, shader, bóng và khả năng tương thích của target.

### 5.3. Collision: kiểm điều cần dùng, không cố làm chính xác tuyệt đối

Với đèn chỉ trang trí trên kệ, nhóm có thể chọn không cho đèn chặn đường người chơi và để kệ chịu trách nhiệm va chạm. Nếu gameplay cần nhặt hoặc đặt đèn, yêu cầu khác phải được ghi riêng.

Tài liệu [Setting Up Collisions With Static Meshes](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-collisions-with-static-meshes-in-unreal-engine?application_version=5.6) phân biệt hình hiển thị và hình collision. Trong đánh giá, ghi cấu hình đang thực sự sử dụng rồi kiểm hành vi tương ứng. Đừng nhận xét “collision đạt” chỉ vì thấy một hình bao màu trong cửa sổ asset.

Một phép thử collision của bài chỉ yêu cầu nhân vật đi theo lối đã định và thử thao tác tương tác đã có trong fixture. Nó không chứng minh mọi truy vấn, ragdoll hay vật lý phức tạp đều đúng.

### 5.4. Blueprint, animation và âm thanh cần nhánh kiểm khác

Nếu gói có Blueprint:

- Đọc danh mục class và plugin phụ thuộc trước khi tích hợp.
- Kiểm nơi giữ trạng thái và sự kiện bắt đầu/kết thúc.
- Chạy nhiều instance trong fixture đã được chấp nhận để phát hiện tham chiếu cứng vào demo map.
- Đọc log và kiểm hành vi khi thiếu input bắt buộc.
- Xác định phần phải duy trì khi thay engine.

Nếu gói có animation, cần kiểm skeleton/rig, tỷ lệ, retargeting và yêu cầu chuyển động của nhân vật đích. Nếu có âm thanh, kiểm vòng lặp, mức âm, định dạng và quyền của đúng phần âm thanh. 

Trong LanternShelf, yêu cầu ban đầu không cần logic runtime. Một plugin chỉ để điều khiển ánh sáng trang trí sẽ phải chứng minh lợi ích tương xứng với chi phí duy trì, chứ không được đưa vào chỉ vì đi kèm gói.

## 6. Đo chi phí kỹ thuật trong bối cảnh có thể lặp lại

Đánh giá hiệu năng không bắt đầu từ “FPS bao nhiêu?” mà từ “so với mốc nào, ở đâu và bằng phép đo nào?”.

Một quy trình thử có kiểm soát:

1. Lưu mốc `EVAL-BASE` của bản đánh giá và danh sách cấu hình.
2. Chuẩn bị ba camera có tên, cùng đường đi và số instance.
3. Chạy lượt nền không có ứng viên rồi ghi log và dữ liệu thô theo kế hoạch.
4. Thêm một ứng viên, không đổi đồng thời ánh sáng hay chất lượng.
5. Lặp cùng điều kiện, phân biệt lượt làm nóng tài nguyên với lượt lấy mẫu.
6. Ghi trạng thái shader/streaming và sự kiện bất thường.
7. Đối chiếu dữ liệu, không chỉ một ảnh hiển thị bộ đếm.
8. Kiểm lại trên loại build và thiết bị thực sự cần quyết định.

Tài liệu [Stat Commands của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6) cung cấp các nhóm như `stat unit`, `stat gpu` và `stat memory`. Đây là công cụ quan sát; bật bộ đếm không tự tạo báo cáo thống kê P95.

Ví dụ lệnh tra cứu trong một phiên đánh giá được phép:

```text
stat unit
stat gpu
stat memory
stat streaming
```

Các lệnh sẵn có và dữ liệu hiển thị phụ thuộc bản engine, nền tảng và cấu hình build. Nếu không có nhóm cần dùng, đọc tài liệu phiên bản và chọn phương pháp thích hợp; không sửa build sản xuất chỉ để ép một lệnh xuất hiện.

### 6.1. Đừng nhập nhằng các loại bộ nhớ và dung lượng

| Con số | Câu hỏi nó giúp trả lời | Nó không tự chứng minh |
|---|---|---|
| Kích thước file nguồn trên đĩa | Tải và lưu đầu vào lớn đến đâu | Bộ nhớ runtime thực dùng |
| Thông tin trong Size Map | Phụ thuộc nào có thể kéo theo dữ liệu đáng chú ý | Toàn bộ bộ nhớ tiến trình tại một thời điểm |
| Counter texture streaming | Nhu cầu và trạng thái của phần streaming đang quan sát | Tổng VRAM của mọi hệ thống |
| Bộ nhớ tiến trình theo công cụ đã chọn | Footprint tiến trình trong bối cảnh đo | Riêng asset nào tạo ra toàn bộ chênh lệch |
| Kích thước bản đóng gói | Đầu ra phát hành của phép build cụ thể | Số byte nguồn đã được phép phân phối |

Tài liệu [Texture Streaming Metrics](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-metrics-in-unreal-engine?application_version=5.6) phân biệt các pool và mips. Ghi đúng tên counter, đơn vị và thời điểm; không đổi tên một counter thành “VRAM của asset” trong báo cáo.

Nếu tăng ngân sách pool để làm cảnh báo biến mất, bạn vừa thay giả định của phép so. Đó không phải bằng chứng asset đã nhẹ hơn hay thiết bị đích còn đủ bộ nhớ.

### 6.2. Phụ thuộc: đủ để mở chưa chắc đủ để bàn giao

Khi chuyển ứng viên đã được phép từ project đánh giá sang project thử đích, dùng quy trình và bản sao đã khóa. [Migrate của Unreal](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine?application_version=5.6) hỗ trợ sao chép asset và phụ thuộc được báo cáo; kiểm Asset Report và xung đột đích trước khi xác nhận.

Bài không yêu cầu bấm ghi đè khi đích đã có tên trùng. Dừng, kiểm ID/path và chọn phương án do người sở hữu nội dung chấp nhận. Việc chuyển được file không thay quyền dùng, code/plugin còn thiếu hoặc dữ liệu tải động ngoài graph.

Cuối cùng, [Packaging Unreal Engine Projects](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6) tách build, cook, stage và package. Một ứng viên mở được trong Editor chưa chứng minh toàn bộ chuỗi này đã hoàn tất hoặc bản game đã chạy đúng.

## 7. Tổng chi phí: giá mua chỉ là một dòng

Dùng một đơn vị tiền thống nhất và tách giờ công khỏi tiền mua:

```text
Chi phí dự kiến =
  Chi phí quyền sử dụng và giao dịch đã biết
  + Giờ tích hợp × Đơn giá giờ
  + Giờ kiểm thử × Đơn giá giờ
  + Giờ bảo trì dự phòng × Đơn giá giờ
  + Chi phí phụ thuộc hoặc thay thế đã xác định
```

Đây là mô hình lập kế hoạch của bài, không phải công thức kế toán. Thuế, biến động giá, seat, công cụ bổ sung, storage và điều khoản hỗ trợ phải được thêm nếu trường hợp thật cần.

Không cộng rủi ro hai lần: nếu hai giờ bảo trì dự phòng đã bao gồm một việc cụ thể, đừng thêm cùng việc đó dưới tên “phí rủi ro” nữa. Phân biệt:

- **Đã chi:** có chứng từ, phạm vi và thời điểm.
- **Đã đo:** giờ thực hiện một tác vụ trong môi trường cụ thể.
- **Ước tính:** dự kiến công việc chưa làm, có biên và cơ sở.
- **Chưa biết:** không có đủ cơ sở để ra một con số đáng tin.

Một con số `0` không được dùng thay `unknown`. Nếu chưa biết có phải mua thêm quyền cho người dùng plugin, tổng tiền phải được đánh dấu chưa hoàn tất; không giả định một bản mua phủ mọi người.

### 7.1. Chi phí bảo trì nằm ở đâu?

Ví dụ các việc dễ bị quên:

| Công việc | Vì sao phát sinh | Bằng chứng để ước lượng |
|---|---|---|
| Chuẩn hóa pivot, tỷ lệ, naming | Gói được làm cho quy trình khác | Mẫu đại diện và số lần thao tác thực |
| Sửa material | Cần đổi phong cách hoặc target | Số shader/master/material instance thật sự liên quan |
| Kiểm plugin | Có code hoặc dependency riêng | Phiên bản, source, loại target, công cụ cần duy trì |
| Thử hồi quy | Cập nhật engine hoặc vendor package | Ma trận tính năng và map sử dụng |
| Thay asset | Nhà cung cấp ngừng hỗ trợ hoặc không còn phù hợp | Số consumer, data contract, định dạng nguồn và mức gắn chặt |
| Bàn giao quyền sử dụng | Đổi người làm, nhà thầu hoặc cách phát hành | Ledger quyền và quy trình truy cập |

### 7.2. Chấm điểm có trọng số sau khi qua cổng bắt buộc

Mô hình của bài dùng bốn nhóm điểm từ 0 tới 5:

| Nhóm | Trọng số | Ví dụ câu hỏi |
|---|---:|---|
| Phù hợp hình ảnh | 35% | Đúng silhouette, tỷ lệ và mức chi tiết ở camera cần dùng? |
| Geometry và hành vi | 25% | Đặt được, collision phù hợp, biến thể có kiểm soát? |
| Hiệu năng trong fixture | 20% | Đạt giới hạn đã định và có bằng chứng đúng loại? |
| Khả năng tích hợp, duy trì | 20% | Phụ thuộc, tài liệu, sửa đổi và bàn giao có rõ? |

```text
Điểm / 100 = (35 × Hình ảnh + 25 × Hành vi
              + 20 × Hiệu năng + 20 × Tích hợp) / 5
```

Đây là quy ước nội bộ giả lập. Trọng số không biến thành tiêu chuẩn của Unreal hay nhà cung cấp. Nhóm đặt mức 75/100 cho shortlist, nhưng mọi cổng bắt buộc vẫn phải đạt riêng.

## 8. Sản phẩm mẫu: chọn gói đèn cho LanternShelf

### 8.1. Đề bài và hồ sơ ứng viên

Nhóm giả lập cần 24 đèn cao khoảng 60 cm cho khu trưng bày. Không cần plugin runtime. Bản trò chơi được đóng gói cho người chơi; source chỉ dành cho người được phép trong nhóm.

Ba ứng viên do đề bài cung cấp:

| ID | Mô tả giả lập | Giá giả lập | Trạng thái hồ sơ quyền |
|---|---|---:|---|
| LS-A | Bộ mesh/material có thể chỉnh sửa, nhiều biến thể | 80 ĐV | Người phụ trách đã xác nhận đủ cho đúng phạm vi của fixture; còn phải kiểm phạm vi khi phát hành thật |
| LS-B | Bộ mesh/material ít biến thể nhưng hợp phong cách hơn | 140 ĐV | Cùng trạng thái xác nhận giả lập như LS-A |
| LS-C | Bộ có plugin phát sáng tự động, đường dẫn chia sẻ không rõ nguồn | 0 ĐV | Thiếu nguồn chính thức và chưa xác định điều khoản áp dụng; BLOCKED |

ĐV là **đơn vị ngân sách của bài**, không phải giá thị trường hoặc loại tiền thật. Không có listing thật tương ứng với các tên này. Trạng thái hồ sơ của LS-A/LS-B là dữ kiện do đề bài đặt ra, không phải kết luận từ việc đọc Fab EULA.

LS-C không được tải, cài, bật plugin hay đưa vào fixture để lấy thêm điểm. Hành động phù hợp là giữ ID hồ sơ và câu hỏi còn thiếu. Thời gian hoàn tất không được ước lượng bằng một ngày cố định khi chưa biết có thể bổ sung quyền hay không.

### 8.2. Fixture đại diện

Nếu nhóm đã có đầu vào hợp lệ và môi trường được chấp nhận, chuẩn bị:

- Project đánh giá riêng `LanternShelfEval`.
- Map `L_LanternShelf_Eval`.
- Một hàng kệ có 24 vị trí mang ID `LS_01` tới `LS_24`.
- Ba camera `CAM_Wide`, `CAM_Mid`, `CAM_Close`.
- Một mesh chuẩn do nhóm sở hữu làm mốc kích thước, không tính như ứng viên ngoài.
- Ba trạng thái độc lập: baseline không có đèn, LS-A, LS-B.
- Ánh sáng và post-process giữ nguyên giữa các lượt.
- Một tuyến đi qua kệ và một lần quan sát gần để phát hiện lỗi bề mặt.
- Bản chụp cấu hình và manifest trước khi bắt đầu.

Không đặt LS-A và LS-B đồng thời rồi quy chênh lệch toàn cảnh cho từng gói. Mỗi lượt trở về baseline đã được xác minh.

Các đường dẫn trong bài là **đích thiết kế cho fixture**, không phải file đã được tạo:

```text
/Game/Evaluation/LanternShelf/Maps/L_LanternShelf_Eval
/Game/Evaluation/LanternShelf/Baseline/SM_SizeMarker
/Game/Evaluation/LanternShelf/Candidates/LS_A
/Game/Evaluation/LanternShelf/Candidates/LS_B
```

Nếu ứng viên phụ thuộc đường dẫn gốc hoặc có xung đột, không tự di chuyển source để ép khớp cây trên. Ghi mapping thực, cập nhật kế hoạch và kiểm lại các consumer.

### 8.3. Phiếu quan sát hình học

Dữ liệu giả lập được đề bài cho sẵn:

| Kiểm tra | LS-A | LS-B |
|---|---|---|
| Chiều cao ở Scale 1 | 60 cm | 60 cm |
| Hướng mặt chính | Hợp quy ước của fixture | Hợp quy ước của fixture |
| Pivot | Tại tâm, cần quy tắc đặt theo đáy | Tại đáy, thuận vị trí gắn kệ |
| Material slot | 4 | 2 |
| Biến thể màu cần dùng | Sửa ba nguồn liên quan | Có tham số trên material instance theo yêu cầu |
| Collision của gói | Không phù hợp đường đi mẫu, cần chỉnh trên bản đánh giá | Đáp ứng đường đi mẫu trong dữ liệu giả lập |
| Lỗi ở CAM_Close | Một vùng nối dễ thấy | Không có lỗi vượt tiêu chí đã đặt trong dữ liệu |
| Plugin runtime bắt buộc | Không | Không |

Số slot ít hơn là thuận lợi để điều tra chứ không đủ chứng minh LS-B nhanh hơn. Kết luận hiệu năng phải dựa vào phần đo riêng.

Pivot tại tâm cũng không phải lý do tự động loại LS-A. Nó tạo một quy tắc đặt và một khoản chi phí; nhóm cần biết ai thực hiện và bằng chứng sau sửa.

### 8.4. Bảng dữ liệu hiệu năng giả lập

Giả định các số sau đến từ một phép thử hợp lệ của fixture, cùng máy và điều kiện đã mô tả. Người học **không được trình bày chúng như kết quả tự chạy**.

| Lượt | Frame P95 | Phần texture theo phương pháp giả lập thống nhất | Lỗi chức năng chặn |
|---|---:|---:|---|
| Baseline | 12,0 ms | Mốc 0 MiB tăng thêm | Không |
| LS-A | 14,6 ms | Tăng 88 MiB | Collision sai tuyến đi và vùng nối gần cần sửa |
| LS-B | 13,4 ms | Tăng 48 MiB | Không trong phạm vi fixture |
| LS-C | NOT RUN | NOT RUN | Bị chặn trước thực thi |

Tính chênh lệch:

- LS-A: `14,6 - 12,0 = 2,6 ms`, vượt giới hạn 2,0 ms; texture vượt `88 - 64 = 24 MiB`.
- LS-B: `13,4 - 12,0 = 1,4 ms`, còn trong giới hạn; tăng 48 MiB thấp hơn mức 64 MiB.
- LS-C: không có phép trừ và không có điểm hiệu năng. NOT RUN không được đổi thành 0 ms.

Dữ liệu này chỉ cho phép nói LS-B đạt các cổng kỹ thuật của **bộ dữ kiện giả lập**. Không suy rằng LS-B sẽ đạt mobile, mọi camera hoặc một cảnh có 200 đèn.

### 8.5. Bảng công việc và chi phí

Đơn giá giả lập của bài là `20 ĐV/giờ`. Các giờ dưới đây là **ước tính**, chưa phải thời gian đã làm.

| Công việc | LS-A | LS-B |
|---|---:|---:|
| Kiểm và hoàn chỉnh hồ sơ đầu vào | 1 giờ | 1 giờ |
| Chuẩn hóa placement/collision | 3 giờ | 1 giờ |
| Sửa material/texture theo fixture | 3 giờ | 1 giờ |
| Tích hợp vào map thử đích | 2 giờ | 1 giờ |
| Kiểm hồi quy và reopen | 1 giờ | 1 giờ |
| Dự phòng bảo trì đã giới hạn | 2 giờ | 1 giờ |
| Tổng giờ dự kiến | 12 giờ | 6 giờ |

Tổng cơ sở:

```text
LS-A = 80 + 12 × 20 = 320 ĐV
LS-B = 140 + 6 × 20 = 260 ĐV
Chênh lệch cơ sở = 320 - 260 = 60 ĐV
```

LS-B đắt hơn 60 ĐV ở giá mua nhưng rẻ hơn 60 ĐV trong mô hình cơ sở này. Đó là hệ quả của giả định giờ công, không phải bằng chứng mọi gói đắt đều rẻ hơn.

Dùng thêm biên ước tính:

| Ứng viên | Biên giờ dự kiến | Biên tổng chi phí |
|---|---:|---:|
| LS-A | 9–16 giờ | `80 + 9×20 = 260` tới `80 + 16×20 = 400 ĐV` |
| LS-B | 5–9 giờ | `140 + 5×20 = 240` tới `140 + 9×20 = 320 ĐV` |

Hai khoảng chồng nhau. Không nói LS-B luôn rẻ hơn. Điểm đáng chọn ở dữ kiện hiện có là LS-B đang đạt cổng kỹ thuật và không cần đặt cược rằng sửa LS-A sẽ đủ.

Nếu đơn giá giờ đổi, phải tính lại. Điểm hòa vốn cho hai ước tính cơ sở:

```text
80 + 12r = 140 + 6r
6r = 60
r = 10 ĐV/giờ
```

Với `r > 10`, LS-B rẻ hơn trong mô hình cơ sở; với `r < 10`, LS-A rẻ hơn về tiền dự kiến nhưng vẫn đang không đạt các cổng kỹ thuật. Chi phí thấp không biến một kết quả FAIL thành PASS.

### 8.6. Chấm điểm và áp cổng bắt buộc

Điểm giả lập ban đầu:

| Nhóm | LS-A | LS-B |
|---|---:|---:|
| Hình ảnh | 4 | 4 |
| Geometry và hành vi | 3 | 4 |
| Hiệu năng | 2 | 4 |
| Tích hợp, duy trì | 3 | 4 |
| Điểm tính theo trọng số | 63/100 | 80/100 |

Kiểm phép tính LS-A:

```text
(35×4 + 25×3 + 20×2 + 20×3) / 5
= (140 + 75 + 40 + 60) / 5
= 315 / 5
= 63
```

LS-B có mọi nhóm bằng 4 nên đạt `4/5 × 100 = 80`.

Quyết định trên giấy:

| Ứng viên | Cổng quyền | Cổng kỹ thuật theo dữ kiện | Điểm | Kết luận của fixture |
|---|---|---|---:|---|
| LS-A | Đủ theo giả định giới hạn | FAIL | 63 | Hoãn; chỉ mở nhánh sửa nếu có lý do và ngân sách rõ |
| LS-B | Đủ theo giả định giới hạn | PASS | 80 | Chọn có điều kiện cho lượt tích hợp thử |
| LS-C | BLOCKED | NOT RUN | Không tính | Dừng trước thực thi; thiếu hồ sơ nguồn/quyền và có plugin ngoài nhu cầu |

Không xếp LS-C cuối bảng bằng số 0 rồi giả rằng đã đánh giá đủ. Nó không đủ điều kiện đi vào phép so số.

### 8.7. Vì sao chọn thiết kế này?

1. **Tách cổng quyền khỏi điểm chất lượng:** tránh đổi một ràng buộc không thể bù bằng tiền hoặc hình ảnh thành điểm thấp vẫn có thể thắng.
2. **Dùng 24 instance và ba camera cố định:** mô phỏng điều kiện tiêu thụ của tính năng, thay vì chỉ thử một mesh trong preview đẹp nhất.
3. **Giữ baseline và trạng thái ứng viên độc lập:** chênh lệch có thể truy ngược về thay đổi đã biết, giảm nhầm lẫn với ánh sáng hay cấu hình.
4. **Tách số đo giả lập, ước tính giờ và trạng thái NOT RUN:** báo cáo không biến kế hoạch thành thành quả.
5. **Giữ quyền rút lui trước tích hợp:** khi một cổng thất bại, bản chính không bị phụ thuộc vào asset đang tranh luận.

### 8.8. Nhánh ngoại lệ và điều kiện dừng

- **Bằng chứng giấy phép mới khác hồ sơ:** dừng đưa thêm nội dung vào sản phẩm; chuyển đúng mâu thuẫn cho người phụ trách. Không tự kết luận điều khoản “chắc không áp dụng”.
- **LS-B cần plugin chưa ghi trong manifest:** quyết định cũ không còn đủ. Trở lại bước kiểm thành phần và đánh giá runtime/maintenance.
- **Nhánh sửa LS-A đạt thẩm mỹ nhưng chưa đo lại:** tiếp tục hoãn; không dùng ước tính 12 giờ làm kết quả đạt giới hạn.
- **Đích có asset cùng path:** không ghi đè tự động. Lập mapping, kiểm consumer và xử lý trên bản sao được phép.
- **Không có thiết bị hoặc loại build cần thử:** ghi BLOCKED hoặc NOT RUN với lý do; thu hẹp kết luận nếu chỉ đủ bằng chứng cho Editor.
- **Biên giờ của LS-B tăng vượt 9 giờ:** mở lại mô hình tiền và lịch; lý do chọn không còn giống phiếu ban đầu.

### 8.9. Phiếu quyết định đầu-cuối

```json
{
  "reviewId": "LS-REVIEW-01",
  "feature": "LanternShelf",
  "evidenceKind": "SYNTHETIC_LEARNING_DATA",
  "selectedCandidate": "LS-B",
  "decision": "CONDITIONAL_FOR_INTEGRATION_TRIAL",
  "rightsGate": "PASS_AS_STATED_IN_EXERCISE_ONLY",
  "technicalGate": {
    "fixtureData": "PASS",
    "realProject": "NOT_RUN"
  },
  "costModel": {
    "unit": "DV",
    "hourRate": 20,
    "baseHours": 6,
    "acquisitionCost": 140,
    "baseTotal": 260,
    "rangeTotal": [240, 320]
  },
  "integrationTrial": {
    "environment": "Approved isolated evaluation environment",
    "engine": "UE 5.6",
    "target": "Windows",
    "instanceCount": 24,
    "executionStatus": "NOT_RUN",
    "observedFrameDeltaMs": null,
    "observedTextureDeltaMiB": null
  },
  "blockedCandidate": "LS-C",
  "recheckTriggers": [
    "License or delivery scope changes",
    "New runtime plugin dependency",
    "Engine or target change",
    "Estimated work exceeds agreed range"
  ]
}
```

Phiếu có giá trị vì tách rõ việc chọn bằng dữ kiện học tập với việc chưa chạy tích hợp thật. Trường quan sát chưa có dùng `null`, không điền 0 để làm dashboard trông hoàn chỉnh.

### 8.10. Tiêu chí nghiệm thu hồ sơ

| ID | Điều phải nhìn thấy | Không chấp nhận thay bằng |
|---|---|---|
| LS-01 | Nhu cầu và cổng bắt buộc được khóa trước so sánh | Danh sách link đẹp |
| LS-02 | Mỗi ứng viên có danh tính, nguồn và trạng thái quyền riêng | Một câu “cùng trên sàn nên cùng quyền” |
| LS-03 | LS-C dừng trước thực thi, có câu hỏi thiếu rõ ràng | Điểm 0 giả như đã benchmark |
| LS-04 | Phép trừ hiệu năng LS-A/LS-B đúng đơn vị và mốc | FPS quan sát bằng mắt |
| LS-05 | Tổng tiền và biên giờ tính đúng, không cộng đôi dự phòng | Giá mua thấp nhất |
| LS-06 | Điểm 63/80 khớp trọng số và cổng FAIL vẫn chặn | Điểm trung bình làm mất veto |
| LS-07 | Manifest tách dữ kiện giả lập với kết quả chưa chạy | Gọi JSON là log chạy thật |
| LS-08 | Có nhánh dừng khi thay license, target hoặc dependency | Quyết định chấp nhận vĩnh viễn |

### 8.11. Bàn giao kỳ vọng và chặn kết luận vượt bằng chứng

Bảng dưới là **đầu ra tham chiếu khi giải bộ dữ kiện**, không phải nhật ký đã chạy. Giữ nó cạnh JSON ở mục 8.9 để người nhận biết phép tính nào có thể đối chiếu trên giấy và phép thử nào còn thiếu trong dự án thật.

| Cổng | Given — đầu vào | When — thao tác đánh giá | Then — kết quả tham chiếu và trạng thái bàn giao |
|---|---|---|---|
| LS-G1: nguồn và quyền | LS-A/LS-B có xác nhận giới hạn do đề bài đặt; LS-C thiếu nguồn/điều khoản và có plugin | Kiểm ledger trước lấy hoặc thực thi | LS-C giữ BLOCKED, không có benchmark hay điểm; A/B chỉ qua cổng **trong bài**, không tạo quyền cho một gói thật |
| LS-G2: kỹ thuật | Cùng baseline 12,0 ms, giới hạn delta 2,0 ms và texture tăng tối đa 64 MiB | Đối chiếu hai lượt độc lập ở mục 8.4 | A có delta 2,6 ms và tăng 88 MiB nên FAIL; B có delta 1,4 ms và tăng 48 MiB nên PASS **theo dữ kiện giả lập**; trường quan sát dự án thật vẫn null/NOT_RUN |
| LS-G3: chi phí và điểm | Đơn giá 20 ĐV/giờ, giờ và trọng số đã khóa | Tính từ mục 8.5–8.6, không dùng điểm bù cổng FAIL | A có 320 ĐV/63 điểm, B có 260 ĐV/80 điểm; các biên tiền vẫn chồng nhau, nên chọn B có điều kiện chứ không kết luận luôn rẻ hơn |
| LS-G4: lượt tích hợp thật | Quyết định trên giấy chọn B, chưa có build hay trace thực được tạo trong bài | Bàn giao nhiệm vụ thử cho đúng môi trường và người phụ trách | Chỉ định baseline/build/camera/24 instance và nơi giữ bằng chứng; trước khi chạy, executionStatus là NOT_RUN, hai observed delta là null, không ký PASS phát hành |
| LS-G5: thay đổi phạm vi | Phiếu B không cần plugin và chỉ bao phủ nhu cầu đã khóa | Phát hiện dependency mới, cách chia sẻ khác hoặc biên giờ vượt 9 | Mở lại cổng tương ứng; giữ quyết định mới ở BLOCKED hoặc chưa hoàn tất tới khi có bằng chứng và xác nhận đúng phạm vi, không kế thừa PASS cũ |

Nếu chưa chỉ được người phụ trách hoặc địa chỉ bằng chứng được phép truy cập, ghi phần thiếu vào bàn giao. Không tạo tên người, link chứng từ hay kết quả đo để lấp trường trống; một phiếu đầy đủ về cấu trúc vẫn có thể công khai phần chưa hoàn tất.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa có thể kiểm chứng |
|---|---|---|
| Chọn asset vì đang giảm giá | Giá bị xem là toàn bộ chi phí; thiếu thời gian sửa và kiểm | Điền cùng bảng giờ cho cả ứng viên, tính lại tổng và biên |
| “Đã mua nên đưa source công khai được” | Lẫn quyền sử dụng với quyền phân phối lại | Xác định đúng vật được chia sẻ và điều khoản áp dụng; chặn chia sẻ khi chưa đủ bằng chứng |
| Một giấy phép cho cả gói chưa kiểm | File phụ có nguồn hoặc điều kiện khác; hồ sơ mất truy vết | Kiểm danh mục thành phần, gắn ngoại lệ vào ledger trước dùng |
| Bật plugin lạ ngay trong project chính | Thử nghiệm làm lẫn rủi ro thực thi và thay đổi sản xuất | Dừng, bảo toàn mốc; chỉ đánh giá sau kiểm nguồn trong môi trường đã được chấp nhận |
| Mesh đẹp trong demo nhưng sai tỷ lệ | Demo che vấn đề placement; mọi instance cần sửa tay | Dùng mốc kích thước, Scale 1 và ba camera, ghi pivot/tỷ lệ thực |
| Collision “có hình” nên đánh PASS | Hình bao không chứng minh đúng đường đi hoặc truy vấn cần dùng | Chạy ca hành vi có đầu vào/đầu ra, tách cấu hình với kết quả |
| Mọi số bộ nhớ được gọi là VRAM | Nhầm đĩa, pool, dependency và tiến trình; quyết định tối ưu sai | Ghi tên công cụ/counter/đơn vị, không gộp chỉ số khác phạm vi |
| Tăng pool làm hết cảnh báo rồi báo asset nhẹ | Ngân sách thay đổi nhưng tài nguyên chưa được giảm | Trở lại mốc; đo lại cùng ngân sách, ghi thay đổi thành thí nghiệm riêng |
| Mở Editor được nên đánh hỗ trợ Shipping | Bỏ qua cook, plugin target và chạy bản đóng gói | Dùng ma trận loại build; mục chưa chạy giữ NOT RUN |
| Cho 5 điểm chỗ chưa đo | Điểm chính xác che sự thiếu bằng chứng | Dừng tính tổng hoặc ghi khoảng có lý do; lập phép thử còn thiếu |
| Ước tính 6 giờ thành “đã tích hợp 6 giờ” | Lẫn kế hoạch với actual; người sau tin sai tiến độ | Gắn nhãn từng dòng, chỉ điền actual khi có bản ghi công việc |
| Không thể bỏ asset sau khi thử | Tích hợp quá rộng, dependency không được quản lý | Giữ feature boundary, danh sách consumer và mốc phục hồi trước thử |
| Update vendor package trên bản đang làm | Kết quả cũ bị thay đầu vào mà không biết | Pin phiên bản, kiểm changelog và tạo lượt đánh giá mới trên bản sao |
| Ghi đè asset trùng path khi Migrate | Material/consumer của đích có thể đổi nguồn | Dừng ở xung đột, ghi mapping và xin quyết định đúng người sở hữu |
| Dùng “free” thay trạng thái pháp lý | Giá không xác lập đầy đủ quyền hay nguồn đáng tin | Điền license ledger; thiếu tài liệu giữ BLOCKED, không lấy ảnh làm bằng chứng |
| Mang toàn bộ chứng từ vào repo công khai | Rò thông tin và có thể chia sẻ quá mức cần thiết | Giữ tham chiếu/ID trong báo cáo, lưu bằng chứng nhạy cảm tại nơi có quyền phù hợp |

## 10. Bài thực hành

Mỗi bài dưới đây có đủ dữ kiện riêng. Làm trước khi mở phần đáp án, ghi rõ phần nào tính được và phần nào chưa thể quyết định.

### Bài 1. Giá mua thấp hơn có rẻ hơn không?

Ứng viên X có giá giả lập 60 ĐV và cần 10 giờ công. Y giá 120 ĐV và cần 4 giờ công. Đơn giá là 15 ĐV/giờ. Cả hai đã qua cổng bắt buộc trong dữ kiện bài, các giờ đều là ước tính có cùng phạm vi.

1. Tính tổng cơ sở mỗi ứng viên.
2. Tính điểm hòa vốn theo đơn giá giờ.
3. Nêu một lý do không được gọi kết quả là chi phí thực đã phát sinh.
4. Nếu X cần thêm plugin chưa rõ chi phí quyền, trạng thái mô hình phải đổi thế nào?

### Bài 2. Thông tin nào còn thiếu trước khi lấy nội dung?

Một người gửi đường dẫn chia sẻ lại của “gói miễn phí”, có 40 mesh, một plugin và một bản README không ghi nhà cung cấp. Họ nói gói dùng được trong game thương mại. Bạn chưa có tài liệu giấy phép hoặc nguồn chính thức. Dự án của bạn chỉ cần ba mesh trang trí và không cần plugin.

Viết một quyết định ban đầu và năm mục cần bổ sung. Có được mở project mẫu để lấy số đo trước không? Giải thích mà không kết luận gói đó chắc chắn vi phạm hoặc chắc chắn an toàn.

### Bài 3. Đọc đúng phép so hiệu năng

Một fixture có baseline P95 = 10,5 ms. Hai lượt ứng viên có:

| Lượt | P95 | Thay đổi ngoài ứng viên |
|---|---:|---|
| P | 11,8 ms | Không, cùng cấu hình và đường đi |
| Q | 10,9 ms | Đã giảm độ phân giải và tắt bóng |
| R | NOT RUN | Không có bản target phù hợp |

Giới hạn chênh lệch là 1,5 ms. Giả định P có phép thu dữ liệu hợp lệ; chưa có bằng chứng tương đương cho Q.

1. Lượt nào đủ cơ sở đối chiếu giới hạn?
2. Vì sao Q không chứng minh tốt hơn P?
3. Có thể tính R là tăng 0 ms không?
4. Viết phép thử tiếp theo cho Q mà không trộn biến.

### Bài 4. Giới hạn chia sẻ phải đi cùng đầu ra

Dự án giả lập có hai đầu ra: trò chơi đóng gói cho người chơi và source project cho một nhà thầu mới. Hồ sơ hiện có chỉ xác nhận sử dụng nội dung trong trò chơi đóng gói; chưa ghi cách chia sẻ source cho nhà thầu.

Hãy phân loại hai đầu ra, nêu điều còn thiếu và viết một dòng BLOCKED đủ cụ thể để người phụ trách giải quyết. Không tự suy rằng game được phép thì mọi hình thức source cũng được phép.

### Bài 5. Điểm chất lượng không vượt cổng bắt buộc

Quy ước nội bộ: bốn nhóm hình ảnh/hành vi/hiệu năng/tích hợp có trọng số 35/25/20/20, thang 0–5, shortlist từ 75.

- U: điểm `5, 4, 4, 3`; hồ sơ quyền chưa đủ.
- V: điểm `4, 4, 4, 4`; quyền đủ theo dữ kiện, kỹ thuật đạt trong fixture.
- W: điểm `4, 3, 3, 4`; quyền đủ nhưng vượt ngân sách bộ nhớ bắt buộc.

Tính điểm, quyết định ứng viên nào được đi vào lượt tích hợp thử và viết điều kiện để xem lại hai ứng viên còn lại. Không dùng điểm cao để thay trạng thái quyền hay ngân sách.

### Bài 6. Tách dự đoán khỏi quan sát

Một phiếu JSON viết:

```json
{
  "candidate": "Lamp-Q",
  "expectedFrameDeltaMs": 1.0,
  "observedFrameDeltaMs": 0.0,
  "runtimeStatus": "PASS",
  "notes": "Chưa có thiết bị target và chưa chạy build"
}
```

Sửa phiếu để không mất dự đoán nhưng phản ánh đúng việc chưa chạy. Thêm một cổng chấp nhận và một điều kiện đánh giá lại. Không tự tạo số đo thay cho trường thiếu.

## 11. Đáp án gợi ý Bài thực hành

<details>
<summary>Mở sau khi tự làm sáu bài tập</summary>

### Bài 1

X: `60 + 10×15 = 210 ĐV`. Y: `120 + 4×15 = 180 ĐV`. Y rẻ hơn 30 ĐV theo mô hình cơ sở.

Hòa vốn: `60 + 10r = 120 + 4r`, nên `6r = 60`, `r = 10 ĐV/giờ`. Với cùng giả định, trên mức này Y rẻ hơn; dưới mức này X rẻ hơn về tổng dự kiến.

Giờ công là ước tính, chưa có actual nên không được gọi 210/180 là tiền thực đã chi. Nếu X phát sinh plugin chưa rõ điều kiện hoặc giá quyền, mô hình X trở thành chưa hoàn tất; phải mở lại cổng phụ thuộc/quyền và chi phí, không coi khoản đó bằng 0.

### Bài 2

Quyết định phù hợp là BLOCKED trước lấy và thực thi đầu vào, không phải tuyên bố chắc có vi phạm. Cần nguồn chính thức, danh tính nhà cung cấp, điều khoản áp dụng cho đúng nội dung, danh mục thành phần và hồ sơ quyền cho cách sử dụng/chia sẻ dự định; đồng thời làm rõ plugin có thể loại khỏi phạm vi mà không mất ba mesh cần dùng hay không.

Không mở project lạ để lấy số đo trước chỉ vì thiếu dữ liệu kỹ thuật. Tách yêu cầu giấy phép/nguồn và chấp nhận môi trường thực thi khỏi đánh giá hình ảnh. Bản sao thường trên máy không tự là môi trường cô lập an toàn.

### Bài 3

P có delta `11,8 - 10,5 = 1,3 ms`, trong giới hạn 1,5 ms theo dữ kiện bài. Đây là kết luận cho phép thử P, chưa bao trùm mọi tiêu chí khác.

Q đổi độ phân giải và bóng nên không cùng mốc. Số 10,9 ms là kết quả của nhiều thay đổi, không quy riêng cho ứng viên. Phép tiếp theo là trở về cùng baseline, cùng độ phân giải/bóng/đường đi, chỉ thay ứng viên rồi thu lại theo cùng phương pháp. Nếu muốn thử cấu hình giảm chất lượng, tạo một nhánh có baseline riêng tương ứng.

R là NOT RUN; không có số đo nên không có delta 0. Giữ trường quan sát rỗng và lý do thiếu target.

### Bài 4

Đầu ra game đóng gói có hồ sơ xác nhận trong phạm vi dữ kiện. Source project cho nhà thầu là hình thức chia sẻ khác, chưa được hồ sơ hiện tại bao phủ. Không được gộp hai đầu ra thành một PASS.

Ví dụ dòng chặn: “BLOCKED: bàn giao source của nội dung A-17 cho nhà thầu N chưa có xác nhận về người nhận, mục đích, thời hạn và điều kiện truy cập theo giấy phép áp dụng; giữ bàn giao này trước khi cấp quyền repository.”

Người phụ trách cần đối chiếu tài liệu có hiệu lực và cấu trúc chia sẻ thật. Dòng chặn không khẳng định nhà thầu không bao giờ được dùng; nó chỉ xác định phạm vi chưa đủ bằng chứng.

### Bài 5

U: `(35×5 +25×4 +20×4 +20×3)/5 = (175+100+80+60)/5 = 83`.

V: mọi nhóm bằng 4 nên 80.

W: `(140+75+60+80)/5 = 355/5 = 71`.

Chỉ V đủ điều kiện tới lượt tích hợp thử theo dữ kiện. U có 83 nhưng thiếu quyền, nên dừng ở cổng quyền. W vừa dưới shortlist vừa không đạt ngân sách bắt buộc.

Xem lại U khi có hồ sơ quyền phù hợp được người có trách nhiệm xác nhận. Xem lại W khi có nhánh tối ưu hợp lệ, số đo lại cùng điều kiện chứng minh đạt ngân sách và điểm được đánh giá lại; việc dự định giảm texture chưa đủ.

### Bài 6

Một dạng sửa hợp lệ:

```json
{
  "candidate": "Lamp-Q",
  "expectedFrameDeltaMs": 1.0,
  "observedFrameDeltaMs": null,
  "runtimeStatus": "NOT_RUN",
  "blocker": "Target device and executed target build are unavailable",
  "acceptanceGate": {
    "maxFrameDeltaMs": 1.5,
    "requiresComparableBaseline": true
  },
  "recheckWhen": "Target device and approved build are available"
}
```

Dự đoán 1,0 vẫn còn để đối chiếu sau. Giá trị quan sát phải là null vì chưa đo; 0,0 sẽ là một khẳng định định lượng không có bằng chứng. Cổng chấp nhận không tự biến thành kết quả PASS.

</details>

## 12. Câu hỏi tự kiểm tra

1. Vì sao ảnh quảng cáo, tuyên bố hỗ trợ engine và kết quả chạy fixture cần ba nhãn bằng chứng riêng?
2. Tại sao quyền phát hành game đóng gói không tự giải quyết quyền chia sẻ source project?
3. Một asset đang dùng trong Editor có đủ chứng minh target Shipping hỗ trợ không?
4. Vì sao 4 material slot không đủ để suy số draw call cuối cùng bằng một công thức cố định?
5. Size Map, file nguồn trên đĩa và counter streaming có cùng nghĩa bộ nhớ không?
6. Khi nào tổng chi phí nên để chưa hoàn tất thay vì in một số chính xác?
7. Vì sao cần pin phiên bản và giữ nhánh rút lui trước khi tích hợp?
8. Một kết luận PASS của fixture cần bị xem lại khi nào?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Chúng trả lời những câu hỏi khác nhau: nhà cung cấp nói gì, nhóm quan sát gì và phạm vi nào đã được kiểm. Gộp lại làm một PASS sẽ che phần chưa kiểm hoặc điều kiện chưa tái hiện.
2. Hai đầu ra có vật được chia sẻ, người nhận và điều kiện khác nhau. Phải đọc đúng quyền của mỗi hình thức, không lấy một xác nhận hẹp làm quyền rộng.
3. Chưa. Editor, module target, cook/package và chạy bản target là các bước khác. Mục chưa thực hiện phải giữ NOT RUN hoặc BLOCKED có lý do.
4. Slot là đặc điểm cấu trúc giúp điều tra; pass render, instancing và điều kiện cảnh còn ảnh hưởng kết quả. Cần dữ liệu runtime đúng phạm vi thay cho phép nhân đơn giản.
5. Không. Một số nói về đầu vào lưu trữ, số khác mô tả phụ thuộc hoặc hệ streaming tại thời điểm đo. Ghi nhầm tên sẽ dẫn đến so sánh khác đơn vị/phạm vi.
6. Khi quyền, seat, phụ thuộc hoặc khối lượng công việc chưa có cơ sở. Gán unknown bằng 0 tạo ra độ chính xác giả và che chi phí còn treo.
7. Để biết đầu vào nào tạo ra kết quả và có thể bỏ thay đổi mà không kéo dependency chưa chấp nhận vào bản chính. Update không được xem là giữ nguyên quyết định cũ.
8. Khi license/cách chia sẻ, phiên bản, nền tảng, số lượng sử dụng, camera, dependency hoặc giả định giờ/chi phí thay đổi. PASS là kết luận có phạm vi, không phải danh hiệu vĩnh viễn.

</details>

## 13. Checklist nghiệm thu asset ngoài

- [ ] Tôi viết rõ tính năng cần asset, số lượng đồng thời, camera và nền tảng đích.
- [ ] Tôi tách yêu cầu bắt buộc khỏi mong muốn và không dùng điểm bù cho cổng bắt buộc.
- [ ] Mỗi gói có ID, nhà cung cấp, phiên bản và nguồn đầu vào đã xác minh.
- [ ] Hồ sơ quyền nêu đúng người nhận quyền, nội dung và cách chia sẻ/phát hành dự định.
- [ ] Điều kiện credit, thông báo, người dùng hoặc source chưa rõ được giao đúng người xử lý, không đoán.
- [ ] Mã/plugin/project lạ không được mở trong dự án chính hoặc môi trường chưa được chấp nhận.
- [ ] Fixture có baseline, cấu hình, camera, số instance và loại build được ghi lại.
- [ ] Tôi kiểm tỷ lệ, pivot, material, collision và phần cần sửa theo đúng vai trò của asset.
- [ ] Mỗi chỉ số có tên công cụ, đơn vị, cách thu và phạm vi; file size không bị gọi là runtime memory.
- [ ] Đích migration và các xung đột đã được xem trước, không tự ghi đè để vượt qua cảnh báo.
- [ ] Chi phí mua, giờ công, dự phòng và phụ thuộc được tách; unknown không bị thay bằng 0.
- [ ] Điểm số chỉ được tính khi đủ dữ kiện và các cổng FAIL vẫn giữ hiệu lực.
- [ ] Phiếu bàn giao phân biệt dữ kiện giả lập, expected, observed và NOT RUN.
- [ ] Có người chịu trách nhiệm, điều kiện đánh giá lại và nhánh rút lui trước khi dùng rộng.
- [ ] Tôi chưa tuyên bố asset sẵn phát hành chỉ từ một lượt mở Editor hay một cảnh demo.

## 14. Kết luận

Một asset phù hợp là asset có **quyền sử dụng đúng phạm vi, chất lượng đáp ứng tính năng và chi phí duy trì chấp nhận được bằng bằng chứng**. Giá bằng không không xóa điều kiện giấy phép; giá cao không bảo đảm chất lượng; một lần mở thành công không chứng minh đã tích hợp hoàn chỉnh.

Trong LanternShelf, LS-B được chọn có điều kiện vì đạt cổng của dữ kiện giả lập, có điểm 80 và mô hình cơ sở 260 ĐV. LS-A hoãn vì còn FAIL kỹ thuật; LS-C bị chặn trước thực thi vì thiếu hồ sơ nguồn/quyền và có plugin ngoài nhu cầu. Quyết định thật chỉ có thể được chốt sau khi các bằng chứng thực tương ứng đã được tạo và duyệt.

## Tài liệu tham khảo

Các trang Unreal bên dưới chọn nhánh tài liệu **5.6** để khớp baseline bài; giao diện và khả năng target phải được đối chiếu lại nếu dùng phiên bản khác. Các trang giấy phép có thể thay đổi, nên dự án thật phải lưu và kiểm tài liệu điều chỉnh đúng nội dung và giao dịch của mình.

- [Licenses and Pricing — Fab](https://dev.epicgames.com/documentation/en-us/fab/licenses-and-pricing-in-fab): xác định nhóm giấy phép và không suy quyền chỉ từ tên sàn.
- [Fab EULA và phần tóm tắt Standard](https://www.fab.com/eula?lang=en): đối chiếu văn bản áp dụng, không dùng phần tóm tắt như phê duyệt pháp lý.
- [Epic Content License Agreement](https://www.unrealengine.com/eula/content): tham chiếu khi hồ sơ nội dung áp dụng thỏa thuận này.
- [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/): nguồn chính thức và liên kết legal code cho nội dung ghi đúng giấy phép đó.
- [Plugins — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/plugins-in-unreal-engine?application_version=5.6): nhận diện content, code, module và phạm vi tích hợp.
- [Static Mesh Editor UI — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/static-mesh-editor-ui-in-unreal-engine?application_version=5.6): kiểm hình học, UV, collision, thuộc tính và công cụ audit.
- [Setting Up Collisions With Static Meshes — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-collisions-with-static-meshes-in-unreal-engine?application_version=5.6): tách hình hiển thị với va chạm cần thử.
- [Stat Commands — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/stat-commands-in-unreal-engine?application_version=5.6): nhóm công cụ quan sát runtime.
- [Texture Streaming Metrics — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/texture-streaming-metrics-in-unreal-engine?application_version=5.6): hiểu đúng counter và phạm vi bộ nhớ.
- [Migrating Assets — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/migrating-assets-in-unreal-engine?application_version=5.6): kiểm danh mục phụ thuộc và xung đột khi chuyển giữa project.
- [Packaging Unreal Engine Projects — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): phân biệt các bước build, cook, stage, package và xác minh trên target.
