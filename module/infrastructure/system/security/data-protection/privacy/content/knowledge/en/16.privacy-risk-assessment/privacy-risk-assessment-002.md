# Tác hại đối với cá nhân

**Chương:** Đánh giá rủi ro privacy  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một nền tảng học trực tuyến phát triển tính năng dự đoán học viên có nguy cơ bỏ khóa. Dữ liệu gồm tiến độ, thời điểm đăng nhập và một số hoạt động hỗ trợ. Bộ phận kinh doanh nhìn thấy lợi ích: nhắc học sớm và nâng tỷ lệ hoàn thành. Bộ phận bảo mật nhìn thấy nguy cơ: dữ liệu dự đoán bị truy cập trái phép. Nhưng **học viên có thể chịu những tác hại nào ngay cả khi không ai tấn công hệ thống?**

Nếu điểm dự đoán bị diễn giải là “thiếu kỷ luật” và gửi cho quản lý doanh nghiệp, học viên có thể bị đánh giá bất lợi, mất cơ hội đào tạo hoặc ngại yêu cầu hỗ trợ. Nếu điểm dự đoán sai, tác hại có thể phát sinh từ **xử lý dữ liệu được thực hiện đúng quy trình kỹ thuật nhưng sai mục đích, sai ngữ cảnh hoặc thiếu kiểm soát**. Đây là lý do đánh giá rủi ro quyền riêng tư phải lấy **con người** làm trung tâm.

**Tác hại đối với cá nhân (harm to individuals)** là hậu quả bất lợi thực tế hoặc có thể xảy ra đối với một người do hoạt động xử lý dữ liệu liên quan đến họ, bao gồm các hậu quả về **an toàn, tài chính, danh dự, quan hệ xã hội, cảm xúc, cơ hội, công bằng, khả năng tự quyết và kiểm soát thông tin**. Đánh giá rủi ro quyền riêng tư tìm hiểu **điều gì có thể xảy ra, bằng con đường nào, với ai, nghiêm trọng đến đâu và biện pháp nào có thể giảm rủi ro**.

> **Giới hạn pháp lý và học thuật:** Không có một bảng chấm điểm tác hại duy nhất phù hợp với mọi luật, ngành và nhóm người. Các loại quyền, yêu cầu PIA/DPIA, tiêu chí mức độ rủi ro và nghĩa vụ thông báo sự cố phải được xác định theo chế độ pháp luật thực sự áp dụng. Bài đưa ra mô hình phân tích và các kịch bản giả định; các thang điểm là **công cụ thảo luận nội bộ**, không phải ngưỡng pháp lý hoặc công thức khoa học đo được chính xác tổn thương của con người.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **rủi ro quyền riêng tư với cá nhân** khác với rủi ro pháp lý, tài chính hoặc danh tiếng của tổ chức.
2. Phân biệt **hoạt động xử lý**, **sự kiện rủi ro**, **đường dẫn gây hại**, **tác hại** và **rủi ro còn lại**.
3. Nhận diện tác hại **hữu hình lẫn vô hình**, trực tiếp và gián tiếp, ngắn hạn hoặc tích lũy.
4. Xem xét vai trò của **bối cảnh, quan hệ quyền lực, người nhận dữ liệu, khả năng sửa sai** và các nhóm dễ bị tổn thương.
5. Đánh giá mức độ nghiêm trọng, khả năng xảy ra và độ bất định bằng cách **nêu lý do cùng bằng chứng**, tránh độ chính xác giả tạo.
6. Chuyển kết quả đánh giá sang kiểm soát **Privacy by Design**, PIA/DPIA, quyền của chủ thể và cách theo dõi tác động sau triển khai.

## 2. Đánh giá rủi ro bắt đầu từ người bị ảnh hưởng

Tổ chức thường hỏi: “Nếu dữ liệu bị lộ, công ty sẽ bị phạt bao nhiêu?”, “Dịch vụ có ngừng hoạt động không?”, “Sẽ có bao nhiêu khách hàng khiếu nại?”. Đây là các câu hỏi quản trị có thể quan trọng, nhưng **không đủ để đánh giá rủi ro đối với cá nhân**.

| Góc nhìn | Câu hỏi điển hình | Ví dụ |
|---|---|---|
| **Rủi ro tổ chức** | Tổ chức mất gì hoặc chịu trách nhiệm gì? | Chi phí xử lý sự cố, gián đoạn dịch vụ, tổn thất hợp đồng, uy tín, nghĩa vụ pháp lý. |
| **Rủi ro đối với cá nhân** | Người có dữ liệu có thể chịu hậu quả gì? | Bị mạo danh, quấy rối, giám sát quá mức, bị từ chối cơ hội, lộ thông tin riêng tư hoặc không thể sửa kết luận sai. |
| **Rủi ro xã hội/nhóm** | Một hoạt động có thể ảnh hưởng đến nhóm người hoặc niềm tin chung ra sao? | Một lớp học hoặc nhóm nhân viên tránh tìm hỗ trợ vì sợ hành vi bị xếp hạng. |

Hai góc nhìn có thể liên quan nhưng **không tỷ lệ thuận**. Một dữ liệu bị lộ chỉ liên quan một học viên có thể ít gây tổn thất tài chính cho công ty, nhưng lại gây hậu quả nghiêm trọng cho chính học viên ấy. Ngược lại, một sự cố vận hành tốn kém có thể không gây ảnh hưởng quyền riêng tư đáng kể nếu không liên quan dữ liệu cá nhân.

### Một câu hỏi để chuyển góc nhìn

Thay vì chỉ hỏi:

> “Hệ thống có thể bị mất dữ liệu không?”

Hãy hỏi thêm:

> “Nếu người không có quyền nhìn thấy thông tin này, hoặc người có quyền dùng nó ngoài bối cảnh dự kiến, **ai có thể chịu tác hại, tác hại đó là gì và họ có thể tự bảo vệ hoặc sửa sai không?**”

Đánh giá cần xem **cả việc bị tấn công lẫn những cách dùng dữ liệu hợp lệ về mặt kỹ thuật nhưng có tác động bất lợi**.

## 3. Phân biệt sự kiện, lỗ hổng, tác hại và rủi ro

Những thuật ngữ liên quan thường bị gộp làm một, khiến nhóm dự án chỉ đưa ra danh sách lỗ hổng mà không hiểu hậu quả với con người.

| Khái niệm | Ý nghĩa trong phân tích | Ví dụ LearnHub |
|---|---|---|
| **Hoạt động xử lý** | Hành động thu, ghi, dùng, suy luận, chia sẻ hoặc xóa dữ liệu. | Tạo điểm dự đoán nguy cơ bỏ khóa từ tiến độ học. |
| **Nguồn nguy cơ / yếu tố tạo rủi ro** | Tác nhân, điều kiện hoặc đặc điểm làm tăng nguy cơ. | Quyền quản lý doanh nghiệp quá rộng; mô hình có độ lệch; không có kênh sửa dữ liệu. |
| **Sự kiện đáng lo ngại** | Điều có thể xảy ra trong luồng xử lý. | Điểm dự đoán sai được hiển thị như kết luận chắc chắn. |
| **Đường dẫn gây hại** | Các bước nối sự kiện với tác động. | Điểm sai → quản lý tin là sự thật → đưa vào đánh giá nhân viên. |
| **Tác hại** | Hậu quả bất lợi với cá nhân hoặc nhóm. | Giảm cơ hội được tham gia đào tạo, chịu áp lực hoặc bị đánh giá không công bằng. |
| **Rủi ro** | Khả năng và mức độ hậu quả của một kịch bản chưa chắc xảy ra. | Nguy cơ học viên bị đánh giá bất lợi do suy luận sai và chia sẻ ngoài ngữ cảnh. |
| **Biện pháp kiểm soát** | Cách ngăn sự kiện, giảm khả năng hoặc hạn chế hậu quả. | Không đưa điểm dự đoán vào báo cáo nhân sự; kiểm tra dữ liệu; cho yêu cầu sửa sai. |
| **Rủi ro còn lại** | Rủi ro sau khi tính đến các kiểm soát thực sự vận hành. | Có thể vẫn có lỗi nhắc học, nhưng không được dùng làm quyết định kỷ luật. |

**Sự kiện chưa chắc là tác hại.** Ví dụ “có bản export chứa email” mô tả một hoạt động/sự kiện; cần xem bản export **đến tay ai**, họ có thể làm gì với nó, mức độ liên kết danh tính và hậu quả với cá nhân. Tuy nhiên, không nên đợi đến khi nạn nhân chứng minh thiệt hại thực tế mới xem xét rủi ro: tác hại **có thể xảy ra** vẫn cần phòng ngừa.

## 4. Các nhóm tác hại cần nhận diện

Không nên giới hạn privacy harm ở “mất tiền” hoặc “dữ liệu nhạy cảm bị lộ”. Tác hại có thể liên quan tới **quyền tự chủ, quyền quyết định về thông tin và các cơ hội trong cuộc sống**.

| Nhóm tác hại | Ví dụ về hậu quả | Tình huống dữ liệu có thể dẫn đến |
|---|---|---|
| **Thiệt hại tài chính và tài sản** | Mất tiền do gian lận, chi phí khắc phục danh tính, thiệt hại giao dịch. | Thông tin thanh toán hoặc định danh bị khai thác để mạo danh. |
| **An toàn thân thể hoặc an toàn cá nhân** | Bị đe dọa, theo dõi, quấy rối hoặc nguy hiểm trong đời sống. | Vị trí, lịch trình hoặc thông tin liên hệ của người cần bảo vệ bị lộ. |
| **Tâm lý và cảm xúc** | Lo lắng kéo dài, sợ bị theo dõi, xấu hổ, mất cảm giác an toàn. | Thông tin nhạy cảm bị công bố; cơ chế giám sát quá chi tiết. |
| **Danh dự và uy tín** | Bị gán nhãn sai hoặc bị hiểu nhầm tiêu cực. | Điểm “nguy cơ bỏ học” bị coi như bằng chứng thiếu năng lực. |
| **Quan hệ xã hội và sự riêng tư trong đời sống** | Mâu thuẫn gia đình, bị quấy rối, lộ mối quan hệ hoặc hoàn cảnh cá nhân. | Nội dung ticket riêng tư gửi tới người không có quyền. |
| **Cơ hội kinh tế, học tập và nghề nghiệp** | Mất cơ hội tuyển dụng/đào tạo hoặc bị đánh giá bất lợi. | Hồ sơ suy luận và kết quả học được dùng cho quyết định ngoài mục đích ban đầu. |
| **Công bằng và không phân biệt đối xử** | Một nhóm chịu kết quả bất lợi không tương xứng. | Mô hình đánh giá sai nhóm có lịch học không đều hoặc thiết bị yếu. |
| **Tự chủ, lựa chọn và quyền kiểm soát** | Không thể từ chối theo dõi, không biết dữ liệu dùng làm gì, khó rút đồng ý. | Dark patterns hoặc dùng lại dữ liệu mà không có điều kiện phù hợp. |
| **Mất khả năng sửa sai hoặc thực hiện quyền** | Hồ sơ sai tiếp tục lan truyền, yêu cầu sửa/xóa bị bỏ sót. | Dữ liệu đã sửa ở hệ thống chính nhưng vẫn tồn tại trong BI và vendor. |
| **Bị khai thác thông qua nhắm chọn** | Bị thao túng hành vi hoặc tiếp thị xâm phạm sự riêng tư. | Hồ sơ hành vi chi tiết được dùng để nhắm mục tiêu một người dễ bị tác động. |
| **Hạn chế biểu đạt/tham gia (chilling effect)** | Ngại tìm hỗ trợ, học nội dung nhạy cảm hoặc phản ánh sai phạm. | Người học tin mọi câu hỏi và hành vi sẽ được báo cho quản lý. |
| **Tác động tập thể/tích lũy** | Hình thành môi trường giám sát hoặc định kiến với một nhóm. | Nhiều hệ thống chia sẻ điểm hành vi khiến một nhóm liên tục bị phân loại tiêu cực. |

Các nhóm có thể **chồng lấn**: việc lộ thông tin cá nhân có thể vừa gây quấy rối, vừa gây lo lắng, mất cơ hội và ảnh hưởng quan hệ. Trong đánh giá, nên mô tả các đường dẫn chính, tránh đếm chồng tất cả nhóm thành một con số “thiệt hại” không có cơ sở.

## 5. Tác hại hữu hình và vô hình đều đáng xem xét

Một cách đánh giá thiên lệch là chỉ hỏi “Có thiệt hại có thể quy ra tiền không?”. Nhưng nhiều tổn thương quyền riêng tư không dễ đo bằng tiền hoặc chưa có sự kiện đủ để tạo khiếu nại chính thức.

**Tác hại hữu hình** có thể bao gồm chi phí khôi phục danh tính, mất tài sản, mất công việc, bị từ chối dịch vụ hoặc phải thay đổi số điện thoại vì bị quấy rối.

**Tác hại vô hình** có thể bao gồm mất quyền kiểm soát thông tin, sợ bị giám sát, cảm giác bị bêu xấu, giảm lòng tin, tự hạn chế việc tìm trợ giúp hoặc nói lên ý kiến. Những điều này có thể không tạo một hóa đơn chi phí nhưng vẫn có ý nghĩa lớn với người bị ảnh hưởng.

### Không tự suy đoán tổn thương của người khác

Nhóm đánh giá không nên viết “người dùng chắc chắn sẽ bị trầm cảm” nếu không có bằng chứng. Cách diễn đạt phù hợp hơn:

> “Việc chia sẻ ticket chứa thông tin sức khỏe riêng tư tới người không có quyền có thể gây căng thẳng, xấu hổ, quấy rối hoặc tác động khác; mức độ phụ thuộc nội dung và bối cảnh người nhận.”

Khi có dữ liệu phản hồi thực tế, có thể dùng bằng chứng đã được xử lý phù hợp. Không yêu cầu cá nhân kể lại trải nghiệm nhạy cảm vượt nhu cầu để chứng minh một rủi ro là có thật.

## 6. Tác hại trực tiếp, gián tiếp và dây chuyền

Một hành động xử lý có thể gây hậu quả ngay hoặc thông qua quyết định của người khác.

- **Trực tiếp:** địa chỉ nhà của người dùng bị tiết lộ cho người đang quấy rối họ.
- **Gián tiếp:** báo cáo AI dự đoán bỏ học được quản lý sử dụng như tín hiệu đánh giá năng suất.
- **Dây chuyền:** điểm suy luận sai → đưa vào báo cáo → được sao chép sang hệ thống nhân sự → người học bị giảm cơ hội → không thể sửa do không biết nguồn kết luận.
- **Tích lũy:** mỗi lần thu thêm dữ liệu nhỏ có thể không gây hậu quả rõ ràng, nhưng khi liên kết nhiều nguồn sẽ tạo hồ sơ hành vi chi tiết ngoài kỳ vọng của cá nhân.

### Sơ đồ đường dẫn từ dữ liệu đến tác hại

~~~mermaid
flowchart LR
    A["Hoạt động xử lý: dự đoán nguy cơ bỏ học"] --> B["Dữ liệu đầu vào có lỗi hoặc lệch bối cảnh"]
    B --> C["Điểm suy luận không đáng tin cậy"]
    C --> D["Chia sẻ cho người quản lý ngoài mục đích hỗ trợ"]
    D --> E["Kết quả bị diễn giải là năng lực làm việc"]
    E --> F["Tác hại: đánh giá bất lợi, mất cơ hội, lo ngại"]
    C --> G["Kiểm soát: kiểm thử chất lượng và giải thích giới hạn"]
    D --> H["Kiểm soát: giới hạn bên nhận và mục đích"]
    E --> I["Kiểm soát: không dùng cho quyết định nhân sự"]
    F --> J["Khắc phục: kênh sửa sai và xem xét phù hợp"]
~~~

**Điểm quan trọng:** chỉ mã hóa dữ liệu đầu vào không tự ngăn đường dẫn này, vì chia sẻ và diễn giải sai có thể do người **đang được cấp quyền kỹ thuật** thực hiện. Vì thế phải kiểm soát **mục đích, người nhận, cách trình bày kết quả và khả năng phản hồi**, không chỉ bảo mật đường truyền.

## 7. Tác hại có thể phát sinh dù không có data breach

Đánh giá privacy risk không đồng nghĩa chỉ đánh giá nguy cơ dữ liệu bị đánh cắp.

| Hoạt động/sự kiện | Không nhất thiết có xâm nhập trái phép | Tác hại có thể xảy ra |
|---|---|---|
| **Thu quá mức** | Form hợp lệ yêu cầu thông tin không cần thiết. | Người dùng bị ép tiết lộ, mất quyền tự chủ hoặc tăng bề mặt rủi ro lâu dài. |
| **Dùng vượt mục đích** | Nhân viên có quyền xem log rồi dùng để chấm năng suất. | Bị giám sát ngoài kỳ vọng và đánh giá bất lợi. |
| **Tái sử dụng sai bối cảnh** | Dữ liệu hỗ trợ được dùng cho gợi ý bán hàng. | Người dùng mất lòng tin, sợ tìm hỗ trợ, có thể bị nhắm chọn nhạy cảm. |
| **Quyết định từ suy luận sai** | Mô hình chạy đúng nhưng đầu ra không đáng tin. | Mất cơ hội hoặc bị đối xử thiếu công bằng. |
| **Giữ dữ liệu quá lâu** | Kho lưu trữ vẫn trong hệ thống được bảo mật. | Khó kiểm soát quá khứ, tăng nguy cơ bị liên kết hoặc khai thác sau này. |
| **Thiếu minh bạch** | Điều khoản dài, không nêu rõ bên nhận hoặc kết quả AI. | Cá nhân không thể đưa ra lựa chọn có ý nghĩa hoặc thực hiện quyền. |
| **Không xử lý yêu cầu sửa/xóa** | Workflow lỗi hoặc không có Owner. | Thông tin sai/lỗi thời tiếp tục lan truyền, hậu quả kéo dài. |
| **Chia sẻ cho bên nhận hợp đồng nhưng quá rộng** | Vendor nhận cả hồ sơ học viên thay vì email đích. | Mở rộng người truy cập, tăng khả năng tái sử dụng và rủi ro liên kết. |

**Security và Privacy bổ sung nhau.** Security chú trọng kiểm soát truy cập trái phép, tính toàn vẹn và an toàn hệ thống; đánh giá Privacy còn phải xem **một hoạt động được cho phép trong hệ thống có phù hợp mục đích, cần thiết, minh bạch và tôn trọng quyền của cá nhân không**.

## 8. Cùng dữ liệu, tác hại khác nhau theo bối cảnh

Không thể chỉ lấy “tên trường” làm căn cứ duy nhất để chấm mức độ tác hại. Ví dụ cùng một địa chỉ email:

- Trong ứng dụng học cá nhân, email có thể là kênh đăng nhập.
- Trong một danh sách học viên thuộc chương trình bảo vệ thông tin nhạy cảm, sự xuất hiện của email có thể làm lộ việc cá nhân tham gia chương trình.
- Nếu kết hợp email với thời gian đăng nhập, địa điểm và lịch học, một bên có thể suy ra thói quen hoặc lịch trình.
- Với một người đang bị quấy rối, việc lộ email công việc hoặc thông tin liên lạc có thể tăng nguy cơ bị tiếp cận.

### Những biến bối cảnh quan trọng

1. **Ai là chủ thể dữ liệu?** Vai trò, khả năng tự bảo vệ, quan hệ lệ thuộc và tình huống cá nhân có thể khác nhau.
2. **Ai sẽ thấy dữ liệu?** Chủ tài khoản, Support, người quản lý, nhà cung cấp, cộng đồng hay kẻ tấn công?
3. **Dữ liệu có liên kết được với ai?** Thông tin riêng lẻ hay kết hợp được với nhiều nguồn để định danh?
4. **Thông tin được dùng để làm gì?** Hỗ trợ học tập hay đánh giá kỷ luật, marketing hoặc tuyển dụng?
5. **Tồn tại trong bao lâu?** Một bản ghi giới hạn thời gian khác với hồ sơ hành vi tích lũy nhiều năm.
6. **Có thể sửa hoặc rút lại không?** Kết quả có thể sửa trước khi ảnh hưởng người dùng hay đã lan sang bên thứ ba?
7. **Người bị ảnh hưởng có biết không?** Không biết xử lý đang diễn ra khiến họ khó phản ứng và kiểm soát.

**Quy tắc:** mức độ nhạy cảm của dữ liệu là một tín hiệu, không phải phép đo đủ của tác hại. Phải mô tả **cách dùng, người nhận và hệ quả**.

## 9. Tác hại với nhóm dễ bị tổn thương và quan hệ mất cân bằng

Hai cá nhân gặp cùng sự kiện không nhất thiết chịu hậu quả giống nhau. Đánh giá cần xem khả năng tiếp cận nguồn lực, quyền lực trong quan hệ, mức tự chủ và những điều kiện khiến cá nhân khó từ chối, sửa hoặc khiếu nại.

| Bối cảnh | Vì sao cần xem kỹ | Tình huống minh họa |
|---|---|---|
| **Trẻ em/người chưa thành niên khi thuộc phạm vi** | Khả năng hiểu và ra quyết định, ảnh hưởng dài hạn, điều kiện đại diện. | Hồ sơ học tập được lập quá chi tiết và giữ lâu, dẫn tới nhãn đánh giá kéo dài. |
| **Nhân viên** | Quan hệ quyền lực với người sử dụng lao động, áp lực khi từ chối. | Nhật ký đăng nhập dùng ngoài mục đích an toàn để xếp hạng năng suất. |
| **Học viên B2B** | Đơn vị mua dịch vụ khác với người chịu tác động dữ liệu. | Kết quả học cá nhân bị xuất cho quản lý không thuộc phạm vi chương trình. |
| **Người có ít khả năng tiếp cận công nghệ** | Khó tìm thông báo, yêu cầu quyền hoặc tự sửa dữ liệu. | Kênh yêu cầu xóa chỉ hoạt động trên một ứng dụng/thiết bị không dùng được. |
| **Người chịu quấy rối hoặc đe dọa** | Một chi tiết liên hệ/vị trí có thể gây hậu quả an toàn lớn. | Thông tin nơi học hoặc lịch trực tuyến bị tiết lộ. |
| **Người phụ thuộc vào dịch vụ thiết yếu** | Khó từ chối xử lý không cần thiết khi mất quyền tiếp cận dịch vụ. | Bắt đồng ý theo dõi bổ sung mới cho sử dụng phần dịch vụ cơ bản trong tình huống không phù hợp. |
| **Người có thông tin đặc biệt nhạy cảm** | Việc suy ra hoặc tiết lộ thông tin có thể tạo hệ quả xã hội và tâm lý lớn. | Một ticket có thông tin sức khỏe riêng tư bị chia sẻ sang hệ thống báo cáo rộng. |

Không nên tự gán nhãn rằng **tất cả thành viên một nhóm đều dễ tổn thương như nhau**. Hãy xem **mối liên hệ giữa hoạt động xử lý và rủi ro**, sử dụng dữ liệu/bằng chứng phù hợp, tránh yêu cầu người dùng tiết lộ đặc điểm nhạy cảm chỉ để tham gia đánh giá.

## 10. Tác hại tập thể và hiệu ứng làm người dùng tự kiểm duyệt

Rủi ro không chỉ nằm ở một người có bản ghi bị truy cập. Một môi trường xử lý dữ liệu có thể làm cả nhóm thay đổi hành vi:

- Học viên ngại hỏi câu “ngớ ngẩn” vì nghĩ mọi tin nhắn hỗ trợ sẽ gửi cho quản lý.
- Nhân viên tránh tham gia một khóa học về vấn đề nhạy cảm vì dữ liệu tham gia có thể xuất hiện trong hồ sơ nhân sự.
- Người dùng không đăng ký một chương trình hỗ trợ cần thiết vì sợ bị gán nhãn.
- Một nhóm liên tục nhận cảnh báo “rủi ro cao” từ mô hình có dữ liệu đầu vào lệch, dẫn đến sự đối xử bất công có hệ thống.

Đây có thể là **chilling effect** — người dùng **tự hạn chế hành vi** do cảm giác bị giám sát hoặc lo ngại thông tin bị sử dụng chống lại họ. Tác hại này khó quan sát từ log, nhưng có thể được tìm hiểu qua nghiên cứu hành vi, phản hồi người dùng và đánh giá bối cảnh.

**Không suy ra từ một chỉ số duy nhất.** Nếu số ticket hỗ trợ giảm, không thể khẳng định đó là bằng chứng người dùng sợ bị theo dõi; có thể sản phẩm đã ít lỗi hơn. Phải xem bằng chứng và giả thuyết cạnh tranh trước khi kết luận.

## 11. Tác hại do suy luận và thông tin không chính xác

Một dữ liệu sai trong hệ thống có thể lan truyền qua nhiều bước xử lý:

1. Sự kiện nộp bài bị thiếu do đồng bộ lỗi.
2. Tiến độ hiển thị là “chưa hoàn thành”.
3. Mô hình gán nguy cơ bỏ học cao.
4. Kết quả được gửi cho người quản lý như đánh giá về người học.
5. Người học không biết nguồn điểm và không có cách yêu cầu sửa.

Tác hại không chỉ là “trường `completion_status` sai”. Hậu quả có thể là **mất cơ hội, uy tín, bị giám sát quá mức hoặc phải dành nhiều công sức chứng minh dữ liệu đúng**. Kiểm soát cần gồm **chất lượng dữ liệu, giới hạn ý nghĩa của điểm dự đoán, bên nhận, quyền sửa sai và cơ chế xem xét phù hợp**, không chỉ tăng độ chính xác trung bình của mô hình.

### Khác biệt giữa kết quả, dự đoán và nguyên nhân

Không viết “AI biết người học không có động lực” nếu hệ thống chỉ dự đoán từ số lần đăng nhập. **Tương quan** hoặc mức ảnh hưởng của một đặc trưng trong mô hình **không tự chứng minh quan hệ nhân quả**. Giải thích quá chắc chắn có thể khiến người nhận tin sai và tạo tác hại ngoài dự kiến.

## 12. Tác hại từ liên kết dữ liệu, tái nhận diện và mục đích mới

Một bảng dữ liệu không có tên có thể vẫn cho phép liên kết tới cá nhân khi chứa mã ổn định, thời gian chi tiết, lịch học hoặc các trường có thể kết hợp với nguồn khác.

| Hoạt động | Rủi ro cần xem | Biện pháp hướng tới |
|---|---|---|
| Gộp dữ liệu B2C và B2B theo email. | Chuyển lịch sử học cá nhân vào báo cáo doanh nghiệp. | Tách mục đích, tenant, chương trình, kiểm tra quyền record-level. |
| Công bố dashboard theo nhóm quá nhỏ. | Người xem suy ra dữ liệu của cá nhân từ số liệu tổng hợp. | Ngưỡng nhóm, tổng hợp phù hợp, kiểm thử truy vấn kết hợp. |
| Dùng mã giả ổn định qua nhiều hệ thống. | Liên kết hành vi dài hạn hoặc tái nhận diện qua bảng ánh xạ. | Kiểm soát ánh xạ, giới hạn mục đích và khả năng liên kết. |
| Lấy log an toàn để phân tích năng suất. | Người lao động bị giám sát ngoài kỳ vọng và mất cơ hội. | Tách mục đích, đánh giá căn cứ, giảm tần suất/độ chi tiết, hạn chế người nhận. |
| Chia sẻ dữ liệu với nhà cung cấp có mục đích độc lập. | Tạo hồ sơ marketing hoặc huấn luyện ngoài phạm vi ban đầu. | Kiểm tra vai trò, hợp đồng, mục đích, dữ liệu gửi và điều kiện xử lý. |

**Pseudonymization không đồng nghĩa anonymization.** Giảm định danh có thể làm rủi ro thấp hơn, nhưng mức bảo vệ phụ thuộc thiết kế, khả năng liên kết, dữ liệu phụ trợ và người nhận thực tế.

## 13. Viết một kịch bản tác hại đủ cụ thể

Một câu như “Nguy cơ rò rỉ dữ liệu: cao” thường **không đủ để quyết định biện pháp**. Hãy mô tả kịch bản bằng các thành phần:

1. **Hoạt động:** tổ chức đang làm gì với loại dữ liệu nào, vì mục đích gì?
2. **Chủ thể và ngữ cảnh:** ai có dữ liệu, trong quan hệ nào, có bất cân xứng quyền lực không?
3. **Sự kiện:** điều gì có thể xảy ra?
4. **Đường dẫn:** sự kiện gây tác hại qua những bước và quyết định nào?
5. **Hậu quả:** cá nhân có thể chịu loại tác hại gì?
6. **Điều kiện:** trường hợp nào làm khả năng hoặc hậu quả tăng/giảm?
7. **Biện pháp hiện có:** kiểm soát nào thực sự đang chạy?
8. **Độ bất định:** nhóm đánh giá biết gì, chưa biết gì và cần kiểm tra thêm?

### Công thức mô tả ngắn

> Nếu **[hoạt động hoặc sự kiện]** xảy ra đối với **[chủ thể/bối cảnh]**, thì qua **[đường dẫn sử dụng hoặc tiết lộ dữ liệu]** có thể dẫn đến **[tác hại cụ thể]**; rủi ro tăng khi **[điều kiện]** và có thể giảm bằng **[kiểm soát]**.

**Ví dụ rõ ràng:**

> Nếu điểm dự đoán bỏ học của học viên do doanh nghiệp A phân công được hiển thị cho quản lý như kết luận chắc chắn về năng lực làm việc, kết quả sai có thể ảnh hưởng cơ hội đào tạo và uy tín cá nhân; rủi ro tăng khi không có giải thích giới hạn và cơ chế phản hồi. Biện pháp gồm giới hạn mục đích/bên nhận, không dùng điểm cho quyết định nhân sự, kiểm thử sai lệch và tạo kênh sửa sai.

Không cần viết “chắc chắn sẽ bị sa thải” nếu không có bằng chứng về cách quản lý ra quyết định.

## 14. Từ một nguy cơ đến nhiều tác hại

Một sự kiện có thể có nhiều đường dẫn. Ví dụ **lộ lịch học và lịch đăng nhập**:

| Đường dẫn | Tác hại có thể xảy ra | Điều kiện làm thay đổi rủi ro |
|---|---|---|
| Người ngoài suy ra thời gian cá nhân có mặt hoặc vắng mặt. | Rủi ro theo dõi, quấy rối hoặc an toàn cá nhân. | Dữ liệu có thời gian/địa điểm chi tiết, người nhận biết danh tính. |
| Người quản lý suy ra lịch sinh hoạt ngoài giờ làm. | Giám sát vượt kỳ vọng, áp lực quan hệ lao động. | Mục đích sử dụng, mức quyền lực và quy tắc đánh giá nhân sự. |
| Dữ liệu được dùng nhắm quảng cáo theo hành vi. | Mất tự chủ, bị tiếp thị xâm phạm hoặc thao túng. | Mức chi tiết hồ sơ, nhà cung cấp, tần suất nhắm chọn. |
| Dữ liệu giữ nhiều năm và kết hợp nguồn khác. | Tăng khả năng lập hồ sơ sâu hoặc tái nhận diện. | Thời hạn, mã định danh bền vững, quyền truy cập và tính liên kết. |

**Tránh nhân bốn tác hại rồi cộng thẳng thành một tổng điểm.** Tốt hơn là nêu những **kịch bản khác nhau**, mức hậu quả và biện pháp đặc thù, sau đó quyết định ưu tiên dựa trên mức đáng lo và rủi ro còn lại.

## 15. Đánh giá khả năng xảy ra: dựa vào con đường thực tế

Khả năng xảy ra (likelihood) không nhất thiết là xác suất thống kê chính xác. Với privacy risk, thường thiếu dữ liệu quan sát, đặc biệt với tác hại hiếm nhưng nghiêm trọng. Hãy phân tích **các điều kiện cần để tác hại xảy ra**, không chỉ ước lượng tùy ý.

| Điều kiện | Câu hỏi |
|---|---|
| **Tiếp xúc (exposure)** | Bao nhiêu hệ thống/nhân sự/đối tác có thể tiếp cận dữ liệu? |
| **Khả năng liên kết (linkability)** | Dữ liệu có thể gắn với một cá nhân hoặc nhóm nhỏ không? |
| **Đường chuyển (propagation)** | Dữ liệu hoặc điểm suy luận có thể được sao chép/gửi tiếp không? |
| **Lỗi hoặc cách dùng sai** | Có test, giới hạn quyền hoặc phê duyệt trước cách dùng mới không? |
| **Khả năng bị khai thác** | Người nhận có động cơ, khả năng hoặc điều kiện thực tế để dùng sai không? |
| **Kiểm soát hiện hành** | Có đang hoạt động, được kiểm thử, được giám sát và có cơ chế xử lý lỗi không? |
| **Tần suất và quy mô** | Hoạt động diễn ra hằng ngày với mọi người hay chỉ trong một trường hợp giới hạn? |

### Thang ước lượng định tính minh họa

| Mức | Ý nghĩa vận hành | Ví dụ điều kiện |
|---|---|---|
| **L1 — Khó xảy ra** | Cần nhiều điều kiện hiếm, kiểm soát độc lập đã được chứng minh hiệu lực. | Dữ liệu chỉ truy cập được bởi vai trò hẹp, không xuất ra bên ngoài và có kiểm thử quyền đáng tin cậy. |
| **L2 — Có thể xảy ra nhưng bị hạn chế** | Có đường dẫn khả thi, một số rào cản đang hoạt động. | Có quyền xuất dữ liệu nhưng cần duyệt thủ công và ghi log đối soát. |
| **L3 — Có khả năng đáng kể** | Nhiều điều kiện thuận lợi, kiểm soát còn thiếu hoặc chưa chứng minh. | Báo cáo chia sẻ rộng, không có test phạm vi hoặc cảnh báo. |
| **L4 — Có thể thường xuyên hoặc đã quan sát** | Đường dẫn lặp lại hoặc sự kiện đang xảy ra trong phạm vi đánh giá. | API hiện trả dữ liệu ngoài quyền trong test và chưa có biện pháp ngăn. |

Các mức L1–L4 **không phải tần suất phần trăm** và không thể tự áp làm tiêu chuẩn pháp lý. Nếu không có đủ dữ liệu, ghi **“chưa xác định”** và kế hoạch kiểm chứng; đừng hạ mức thành L1 chỉ vì chưa có khiếu nại.

## 16. Đánh giá mức độ nghiêm trọng của tác hại

Mức độ nghiêm trọng (severity) cần xem **hậu quả với cá nhân**, không chỉ số bản ghi hay độ nổi tiếng của sản phẩm.

### Những thuộc tính cần thảo luận

1. **Cường độ hậu quả:** bất tiện nhỏ, tổn thất đáng kể hay nguy cơ an toàn/nghề nghiệp lớn?
2. **Thời gian kéo dài:** có thể sửa trong vài giờ hay tạo hồ sơ/định kiến dài hạn?
3. **Khả năng đảo ngược:** có thể rút lại dữ liệu, sửa sai hoặc khôi phục cơ hội đã mất không?
4. **Khả năng người bị ảnh hưởng tự kiểm soát:** họ có biết và có kênh phản hồi thực chất không?
5. **Người nhận và môi trường sử dụng:** dữ liệu tới người có thể quyết định điều kiện học tập, việc làm hoặc an toàn không?
6. **Quy mô và mức tập trung:** một người có hậu quả rất lớn hay một nhóm đông người có hậu quả tích lũy?
7. **Đặc điểm dữ liệu và bối cảnh:** dữ liệu nhạy cảm hoặc sự kiện bất thường có tạo hậu quả đặc biệt không?

### Thang mức độ minh họa

| Mức | Mô tả | Ví dụ giả định |
|---|---|---|
| **S1 — Hạn chế** | Bất tiện hoặc khó chịu nhẹ, dễ nhận biết và khắc phục, ít hệ quả kéo dài. | Lời nhắc học sai được sửa kịp thời trước khi chia sẻ hoặc ra quyết định. |
| **S2 — Đáng kể** | Có ảnh hưởng rõ tới riêng tư, cảm xúc, thời gian hoặc hoạt động; cần công sức xử lý. | Thông tin liên hệ bị sử dụng cho tiếp thị ngoài kỳ vọng, khó dừng và phải yêu cầu hỗ trợ nhiều lần. |
| **S3 — Nghiêm trọng** | Tác động lớn tới cơ hội, danh dự, tài chính, tâm lý hoặc quyền kiểm soát; khó phục hồi. | Hồ sơ suy luận sai lan sang bộ phận nhân sự, ảnh hưởng cơ hội đào tạo và khó sửa. |
| **S4 — Rất nghiêm trọng** | Có thể đe dọa an toàn, gây thiệt hại lớn hoặc kéo dài, khó/không thể đảo ngược. | Vị trí của người đang bị đe dọa bị công bố cho bên gây hại. |

Đây là **ví dụ tham chiếu**, không phải quy định phân loại sự cố. Cùng một loại dữ liệu có thể tạo mức nghiêm trọng khác nhau; khi chưa đủ thông tin, cần mô tả dải kịch bản và độ bất định.

## 17. Ma trận định tính: đừng biến con số thành sự thật tuyệt đối

Ma trận giúp **sắp xếp thảo luận**, không phải máy tự tính ra “mức độ quyền riêng tư” của một con người. Có thể dùng L1–L4 và S1–S4 để tham chiếu, nhưng phải giữ **bằng chứng, điều kiện và tác hại cụ thể**.

| Khả năng / Hậu quả | **S1 — Hạn chế** | **S2 — Đáng kể** | **S3 — Nghiêm trọng** | **S4 — Rất nghiêm trọng** |
|---|---|---|---|---|
| **L1 — Khó xảy ra** | Theo dõi | Theo dõi | Rà soát thêm | Ưu tiên xem hậu quả |
| **L2 — Bị hạn chế** | Theo dõi | Cải thiện | Ưu tiên giảm thiểu | Ưu tiên cao |
| **L3 — Đáng kể** | Cải thiện | Ưu tiên giảm thiểu | Ưu tiên cao | Ưu tiên rất cao |
| **L4 — Đang có/thuận lợi** | Ưu tiên giảm thiểu | Ưu tiên cao | Ưu tiên rất cao | Ưu tiên rất cao |

**Các nhãn là ví dụ nội bộ**, không xác lập mức chấp nhận được theo luật. Một tình huống có **khả năng thấp nhưng hậu quả rất nghiêm trọng**, hoặc đe dọa người đặc biệt dễ bị tổn thương, có thể đòi hỏi biện pháp ưu tiên cao hơn suy luận từ ô ma trận.

### Ví dụ cách ghi đánh giá có trách nhiệm

> Kịch bản: báo cáo B2B vô tình lộ lịch sử khóa cá nhân ngoài chương trình. Khả năng sơ bộ: L3 vì chưa có test record-level cho luồng export. Hậu quả: S3 trong trường hợp dữ liệu bị dùng đánh giá nhân viên, do có thể ảnh hưởng cơ hội và khó phản bác. Bằng chứng: đặc tả export và kết quả test còn thiếu. Kiểm soát yêu cầu: lọc theo chương trình ở backend, kiểm thử API/export, giới hạn bên nhận, giám sát truy cập. Đánh giá lại sau khi có bằng chứng.

Không ghi “rủi ro = 9,72 điểm” khi dữ liệu chỉ là ước lượng định tính.

## 18. Độ bất định và giả định: phải xuất hiện trong báo cáo

Không phải lúc nào nhóm cũng biết đầy đủ tác hại. Có thể chưa biết bên nhận sẽ sử dụng dữ liệu ra sao hoặc mô hình có sai lệch với nhóm người cụ thể hay không.

| Vấn đề chưa chắc chắn | Cách thể hiện và xử lý |
|---|---|
| Chưa kiểm kê đầy đủ nơi dữ liệu được sao chép. | Ghi phạm vi thiếu; thực hiện data lineage và review vendor, không tuyên bố đã xóa mọi bản sao. |
| Không biết mô hình có thiên lệch với một nhóm người không. | Đánh giá chất lượng theo nhóm có thể kiểm tra hợp lệ, xem dữ liệu đại diện, tránh thu đặc điểm nhạy cảm quá mức. |
| Không biết người quản lý có dùng điểm dự đoán cho đánh giá nhân sự không. | Xác minh quy trình dùng kết quả, hợp đồng, chính sách hiển thị và kiểm soát sử dụng. |
| Chưa biết tác động tâm lý với người bị ảnh hưởng. | Mô tả là tác hại có thể xảy ra; nghiên cứu người dùng phù hợp và không ép cung cấp câu chuyện riêng tư. |
| Thiếu dữ liệu sự cố quá khứ. | Không tự suy ra rủi ro bằng 0; xem khả năng và đường dẫn kỹ thuật/nghiệp vụ. |

**Gợi ý quản trị:** gắn cho mỗi đánh giá một trạng thái như `EVIDENCE_CONFIRMED`, `REASONED_ESTIMATE` hoặc `REVIEW_REQUIRED`. Một quyết định phát hành cần biết phần nào còn chưa chắc chắn và ai chịu trách nhiệm tìm hiểu.

## 19. Phân tích privacy harm bằng chuỗi “điều kiện → hệ quả”

Đối với từng kịch bản, nên tìm **nút có thể can thiệp** trong chuỗi trước khi tác hại xảy ra.

~~~mermaid
flowchart TD
    A["Hoạt động xử lý có dữ liệu cá nhân"] --> B{"Có thu và dùng đúng mục đích cần thiết?"}
    B -->|"Chưa"| C["Giảm thu thập hoặc thiết kế lại mục đích"]
    B -->|"Có"| D["Tạo dữ liệu gốc và dẫn xuất"]
    D --> E{"Có giới hạn người nhận và cách diễn giải?"}
    E -->|"Không"| F["Nguy cơ dùng sai bối cảnh / suy luận sai"]
    E -->|"Có"| G["Hệ thống giới hạn luồng và quyền"]
    F --> H["Đường dẫn tới hậu quả đối với cá nhân"]
    H --> I["Tác hại: mất cơ hội, riêng tư, an toàn, tự chủ..."]
    G --> J["Theo dõi, quyền và kiểm thử định kỳ"]
    C --> J
    I --> K["Khắc phục, ngăn lặp và đánh giá lại"]
~~~

**Một biện pháp tốt có thể chặn nhiều đường dẫn.** Ví dụ giới hạn báo cáo B2B chỉ còn “hoàn thành/chưa hoàn thành” theo chương trình có thể vừa giảm tiết lộ điểm chi tiết, vừa hạn chế suy luận không cần thiết. Tuy nhiên, kiểm tra liệu trạng thái đó vẫn có thể gây tác hại trong quan hệ lao động và có đáp ứng điều kiện chia sẻ theo luật hay không.

## 20. Chọn biện pháp giảm thiểu tương ứng với tác hại

Không nên bắt đầu bằng giải pháp quen thuộc như “mã hóa thêm” trước khi biết tác hại xảy ra do đâu.

| Tác hại cần giảm | Can thiệp ở thiết kế | Can thiệp vận hành và kiểm chứng |
|---|---|---|
| **Mạo danh, gian lận** | Giảm dữ liệu nhận diện, xác thực phù hợp, bảo vệ bí mật, quyền truy cập hẹp. | Giám sát truy cập, xử lý sự cố, xác minh người nhận bản xuất. |
| **Bị giám sát ngoài mục đích** | Tách dữ liệu an toàn khỏi HR, purpose-bound access, hạn chế độ chi tiết log. | Kiểm toán cách dùng dữ liệu, rà soát quyền và mục đích mới. |
| **Mất cơ hội do suy luận sai** | Giới hạn phạm vi kết quả, cấm dùng cho quyết định không phù hợp, cho sửa dữ liệu. | Kiểm thử lỗi/bias, giải thích giới hạn, xem xét và phản hồi khi cần. |
| **Lộ thông tin nhạy cảm tới người không có quyền** | Tách tenant, kiểm soát record-level, DTO theo mục đích, không gửi email nội dung nhạy cảm. | Test cross-tenant, kiểm tra export, nhật ký truy cập có giới hạn. |
| **Mất khả năng kiểm soát lựa chọn** | UI trung tính, lựa chọn theo mục đích, trạng thái không mặc định đồng ý. | Kiểm tra SDK/queue, đồng bộ trạng thái rút đồng ý tới vendor. |
| **Tổn thương kéo dài do dữ liệu tồn dư** | Retention rule, giới hạn bản sao, thiết kế xóa/ẩn danh phù hợp. | Đối soát DB, BI, cache, đối tác và backup theo quy trình. |
| **Không thể sửa sai hoặc thực hiện quyền** | Kênh yêu cầu dễ tiếp cận, data inventory và đường cập nhật. | Owner, hạn theo luật áp dụng, kiểm tra trạng thái và bằng chứng hoàn tất. |
| **Hiểu sai hệ quả xử lý** | Giải thích đúng mục đích, dữ liệu, bên nhận, giới hạn AI. | Usability test, teach-back, đối chiếu văn bản với hành vi hệ thống. |

**Biện pháp “không triển khai” cũng là một lựa chọn.** Nếu mục đích không có căn cứ phù hợp, rủi ro không thể giảm xuống mức chấp nhận theo điều kiện áp dụng hoặc yêu cầu xử lý quá xâm phạm so với giá trị chức năng, tổ chức cần cân nhắc **loại bỏ hoạt động hoặc thay đổi đáng kể thiết kế**.

## 21. Bảo vệ dữ liệu xuyên suốt vòng đời để giảm tác hại

Đánh giá tác hại phải nối với **nơi rủi ro phát sinh trong vòng đời dữ liệu**:

| Giai đoạn | Câu hỏi về tác hại | Biện pháp ví dụ |
|---|---|---|
| **Xác định mục đích** | Hoạt động có tạo giám sát hoặc suy luận ngoài kỳ vọng không? | Chốt mục đích cụ thể, đánh giá căn cứ và tính tương xứng. |
| **Thu thập** | Có buộc người dùng tiết lộ thông tin không cần thiết không? | Thu tối thiểu, thông báo đúng lúc, lựa chọn có ý nghĩa. |
| **Sử dụng/biến đổi** | Dữ liệu có tạo nhãn sai hoặc hồ sơ quá sâu không? | Chất lượng dữ liệu, giải thích đầu ra, giới hạn đặc trưng, quyền sửa sai. |
| **Truy cập/chia sẻ** | Người nhận có thể khai thác hoặc diễn giải sai không? | Quyền theo nhiệm vụ, scope theo tenant/mục đích, hợp đồng và kiểm tra vendor. |
| **Lưu giữ** | Dữ liệu tồn quá lâu có tạo tác động tích lũy không? | Retention schedule theo từng mục đích và nguồn dữ liệu. |
| **Xóa/kết thúc** | Hồ sơ sai hoặc nhạy cảm còn ở bản sao nào? | Workflow xóa/hạn chế, đối soát và xử lý khôi phục backup. |
| **Thực hiện quyền** | Cá nhân có thể biết, sửa, phản đối hoặc yêu cầu xử lý phù hợp không? | Intake, xác minh tương xứng, theo dõi hạn và phản hồi trung thực. |

### Vì sao xóa dữ liệu có thể là biện pháp giảm tác hại?

Một tập log được giữ lâu hơn mục đích có thể làm tăng **khả năng liên kết hành vi** và tạo thêm cơ hội cho việc dùng ngoài phạm vi ban đầu. Xóa/hạn chế đúng hạn có thể giảm cả xác suất bị truy cập trong tương lai lẫn mức độ hậu quả nếu một hệ thống bị lộ. Tuy nhiên, cần xem **nghĩa vụ lưu giữ hợp lệ** và các trường hợp cần giữ bằng chứng; không hứa xóa ngay tất cả dữ liệu khi không đúng thực tế.

## 22. PIA/DPIA: ghi nhận tác hại như một phần của quyết định thiết kế

**Privacy Impact Assessment (PIA)** giúp xem xét hoạt động xử lý có thể ảnh hưởng thế nào đến quyền riêng tư của cá nhân và cần biện pháp nào. **DPIA** có nghĩa vụ, phạm vi và điều kiện cụ thể trong một số chế độ pháp luật (ví dụ GDPR với trường hợp xử lý có rủi ro cao theo điều kiện áp dụng). Không dùng thuật ngữ DPIA như nhãn tự động cho mọi buổi họp hoặc mọi feature AI.

Một hồ sơ đánh giá nên có:

1. **Hoạt động, mục đích, căn cứ và bối cảnh áp dụng**.
2. **Nhóm người, loại dữ liệu, nguồn và nơi nhận**.
3. **Tính cần thiết và phương án ít xâm phạm hơn** đã được xem xét.
4. **Kịch bản tác hại cụ thể**, gồm đường dẫn và nhóm chịu ảnh hưởng.
5. **Đánh giá khả năng, mức độ, độ bất định** và bằng chứng/giả định.
6. **Biện pháp hiện có và biện pháp bổ sung**, với người phụ trách, trạng thái triển khai.
7. **Rủi ro còn lại**, quyết định xử lý và điều kiện cần đáp ứng trước phát hành.
8. **Cơ chế giám sát và rà soát** khi dữ liệu, mô hình, mục đích hoặc bên nhận thay đổi.

**Không viết “đã có DPIA nên an toàn”.** Tài liệu đánh giá chỉ có ý nghĩa khi biện pháp được thực thi và kiểm chứng; nếu hoạt động thay đổi, đánh giá cần được cập nhật.

## 23. Mẫu hồ sơ kịch bản tác hại

Mẫu YAML dưới đây là **tài liệu minh họa** cho quản trị; tất cả quyết định thực tế cần rà soát theo tổ chức, luật và bằng chứng cụ thể.

~~~yaml
privacy_risk_id: PRH-LEARN-001
service_name: SECURITY_DATA_PROTECTION_PRIVACY
module_topic: harm_to_individuals
assessment_status: DRAFT_REQUIRES_REVIEW
processing_activity:
  name: learner_dropout_prediction
  purpose: propose_learning_support_before_deadline
  legal_basis_review: PENDING_CONTEXTUAL_REVIEW
data_categories:
  - assigned_course_progress
  - learning_activity_timestamps
  - derived_dropout_risk_score
data_subject_groups:
  - employees_enrolled_by_enterprise
affected_context:
  power_relationship: employee_employer
  recipient_boundary: assigned_program_only
risk_scenario:
  event: uncertain_score_sent_to_manager
  pathway:
    - model_score_misinterpreted_as_work_performance
    - manager_uses_score_in_training_decision
  potential_harms:
    - unfair_loss_of_opportunity
    - reputational_harm
    - anxiety_and_chilling_effect
likelihood:
  qualitative: L3
  reason: role_and_use_controls_not_yet_verified
severity:
  qualitative: S3
  reason: meaningful_impact_on_training_opportunities
confidence: REASONED_ESTIMATE
existing_controls: []
proposed_controls:
  - block_hr_use_outside_approved_purpose
  - restrict_recipient_and_tenant_scope
  - verify_model_quality_and_limitations
  - enable_correction_and_review_workflow
residual_risk: NOT_YET_ASSESSED
decision_owner: product_privacy_review
release_gate: DO_NOT_RELEASE_UNTIL_REVIEWED
review_triggers:
  - new_data_category
  - new_model_version
  - new_recipient
  - material_purpose_change
~~~

Các giá trị `L3` và `S3` chỉ là **ước lượng tình huống học tập**, không phải kết quả đánh giá một hệ thống thật. `PENDING_CONTEXTUAL_REVIEW` và `DRAFT_REQUIRES_REVIEW` biểu thị công việc chưa hoàn tất; không được thay bằng “đạt” chỉ vì có tài liệu.

## 24. Ghi bằng chứng mà không tạo thêm rủi ro quyền riêng tư

Đánh giá tác hại có thể cần ví dụ, dữ liệu sự cố, phản hồi từ chủ thể và kết quả kiểm thử. Nhưng **bản thân hoạt động đánh giá cũng là một hoạt động xử lý dữ liệu**, vì thế phải giảm thu thập và bảo vệ bằng chứng.

### Nguồn bằng chứng có thể phù hợp

- **Sơ đồ luồng và data contract:** trường dữ liệu, nơi nhận, bản sao và phân quyền thực tế.
- **Kết quả test:** quyền theo tenant, API trả trường dư, lỗi đồng bộ hoặc cơ chế xóa.
- **Phản hồi người dùng:** mô tả trải nghiệm, hiểu sai hoặc khó thực hiện quyền đã được xử lý giảm định danh khi phù hợp.
- **Lịch sử vận hành:** số lỗi tương tự, tình trạng đối soát, biện pháp đã thực thi.
- **Tài liệu sản phẩm:** mục đích, cách ra quyết định, giới hạn của mô hình và hồ sơ bên nhận.
- **Đánh giá chuyên môn:** phân tích tác hại có cơ sở và giả định được công khai nội bộ.

### Những điều không nên làm

- Dùng hồ sơ cá nhân thật đưa vào bản demo đánh giá khi có thể dùng dữ liệu giả.
- Sao chép tin nhắn hỗ trợ chứa thông tin nhạy cảm vào nhiều file hoặc nhóm chat không phân quyền.
- Yêu cầu cá nhân kể lại tổn thương riêng tư để làm bằng chứng khi không cần.
- Ghi tên và danh tính trực tiếp vào tất cả risk scenario.
- Giữ bản ghi nghiên cứu/ảnh giấy tờ vô thời hạn “để kiểm toán”.
- Báo cáo rằng đã xác minh rủi ro bằng số liệu khi thực ra chỉ dựa trên một giả thuyết.

**Đạo đức nghiên cứu và minimization áp dụng ngay cả khi mục đích nghiên cứu là bảo vệ người dùng.**

## 25. Case study: báo cáo tiến độ B2B và nguy cơ mất cơ hội

**Bối cảnh giả định:** doanh nghiệp A mua chương trình đào tạo Privacy cho nhân viên. LearnHub thu mã người học, khóa được phân công, tiến độ, điểm đánh giá và dữ liệu đăng nhập. Product muốn tạo báo cáo “người học có nguy cơ không hoàn thành”, trong khi HR doanh nghiệp muốn nhận điểm để “đánh giá thái độ học tập”.

### 25.1. Xác định mục đích và người bị ảnh hưởng

Mục đích ban đầu có thể là **hỗ trợ hoàn tất chương trình đào tạo**. Sử dụng điểm dự đoán để **đánh giá năng suất lao động** là hoạt động khác có hệ quả mới. Nhóm bị ảnh hưởng gồm học viên trong quan hệ lao động, có thể không có lựa chọn tự do để từ chối mọi hoạt động của doanh nghiệp.

### 25.2. Lập bản đồ dữ liệu và người nhận

| Dữ liệu | Dùng cho mục đích nào? | Câu hỏi rủi ro |
|---|---|---|
| Mã học viên và chương trình được phân công | Liên kết tiến độ đúng chương trình. | Có lẫn khóa tự mua ngoài B2B không? |
| Trạng thái hoàn thành khóa | Theo dõi tiến độ học. | Người nhận có hiểu đây chỉ là trạng thái đào tạo không? |
| Điểm chi tiết từng câu | Có thể cần cho một số hoạt động đánh giá đã xác định. | Có thật sự cần chia sẻ cho HR để nhắc học không? |
| Lịch đăng nhập | Có thể phục vụ an toàn hoặc phân tích theo mục đích riêng. | Có đang dùng cho đánh giá lao động ngoài ngữ cảnh? |
| Điểm suy luận nguy cơ bỏ học | Mục đích phân tích mới nếu triển khai. | Có sai lệch, bị coi là kết luận hoặc gây bất lợi không? |
| Ticket hỗ trợ | Giải quyết yêu cầu riêng của học viên. | Có thể chứa thông tin không liên quan và rất riêng tư. |

### 25.3. Nêu các kịch bản tác hại

**Kịch bản A — Vượt ranh giới báo cáo.** Dữ liệu khóa cá nhân tự mua bị xuất cho doanh nghiệp vì hệ thống gộp theo email. Người quản lý có thể suy ra sở thích riêng tư hoặc đánh giá người học ngoài chương trình.

**Kịch bản B — Suy luận sai và dùng quá mục đích.** Một lỗi đồng bộ khiến điểm dự đoán tăng. HR hiểu sai là thái độ lao động và gây bất lợi khi phân công đào tạo.

**Kịch bản C — Hiệu ứng tự kiểm duyệt.** Học viên biết ticket hỗ trợ có thể vào hồ sơ quản lý, từ đó không dám hỏi vấn đề cần hỗ trợ hoặc phản ánh dữ liệu sai.

**Kịch bản D — Tồn dư dữ liệu.** Sau khi chương trình kết thúc, bản sao báo cáo và điểm suy luận vẫn nằm ở nhiều hệ thống, làm tăng khả năng dùng lại trong tương lai.

### 25.4. Phương án thiết kế ít xâm phạm

Thay vì gửi điểm rủi ro cho HR, có thể gửi **lời nhắc học trực tiếp tới học viên** dựa trên hạn khóa và trạng thái hoàn thành; nếu doanh nghiệp cần báo cáo, chỉ cung cấp **trường và phạm vi đã được đánh giá thực sự cần thiết** cho chương trình. Không tự đưa dữ liệu ticket, lịch sử khóa tự mua hoặc điểm AI vào báo cáo doanh nghiệp.

### 25.5. Kiểm soát và bằng chứng

| Biện pháp | Tác hại được nhắm tới | Kiểm thử/bằng chứng |
|---|---|---|
| Chặn truy cập cross-tenant, lọc theo chương trình tại backend. | Tiết lộ dữ liệu và mất riêng tư ngoài B2B. | Test API/export với tài khoản có khóa B2B và B2C. |
| Không dùng điểm suy luận cho quyết định nhân sự ngoài phạm vi được đánh giá. | Mất cơ hội, gán nhãn bất lợi. | Quy tắc sản phẩm, hợp đồng, hạn chế API và review cách sử dụng. |
| Kiểm tra dữ liệu đầu vào, độ bất định và sai lệch mô hình. | Quyết định dựa trên kết quả không tin cậy. | Báo cáo đánh giá, test dữ liệu và giới hạn cách diễn giải. |
| Cho người học truy cập/sửa tiến độ theo điều kiện áp dụng. | Tác hại kéo dài do dữ liệu sai. | Kịch bản DSAR, update propagation và kết quả đối soát. |
| Áp retention riêng cho tiến độ, log, dự đoán và bản export. | Hồ sơ tồn dư và tái sử dụng không phù hợp. | Job xóa, data lineage và xác nhận nhà cung cấp. |
| Minh bạch dữ liệu và bên nhận trong chương trình B2B. | Mất tự chủ, hiểu sai khả năng doanh nghiệp theo dõi. | Thông báo đúng bối cảnh và kiểm thử người học hiểu phạm vi. |

### 25.6. Đánh giá rủi ro còn lại

Sau khi triển khai biện pháp, **đừng tự chuyển mọi kịch bản sang “thấp”**. Cần đọc lại kết quả test, xem những luồng export còn tồn tại, khả năng điểm sai, mức phụ thuộc vào quyết định của HR và cơ chế khắc phục. Nếu còn đường dẫn tác hại nghiêm trọng mà tổ chức không thể kiểm soát phù hợp, cần **đổi thiết kế, giới hạn chức năng hoặc chưa phát hành**.

## 26. Case study: dữ liệu vị trí, liên hệ và an toàn cá nhân

**Bối cảnh giả định:** một ứng dụng học lưu địa chỉ IP, vị trí gần đúng và lịch học để “cá nhân hóa”. Có đề xuất cho người học chia sẻ lịch với cộng đồng; mặc định chia sẻ bị bật và một hồ sơ chứa cả thông tin liên hệ.

### Phân tích kịch bản

- **Sự kiện:** lịch học và thông tin liên hệ của một người bị người không mong muốn truy cập.
- **Đường dẫn:** liên kết các mốc thời gian với thông tin công khai khác để suy ra lịch sinh hoạt hoặc tiếp cận cá nhân.
- **Tác hại có thể có:** quấy rối, theo dõi, lo ngại mất an toàn; với một số người trong tình huống cụ thể, hậu quả có thể rất nghiêm trọng.
- **Bối cảnh tăng rủi ro:** chia sẻ công khai mặc định, nhóm quá nhỏ, địa điểm chi tiết, khả năng kết hợp dữ liệu khác, thiếu cơ chế rút chia sẻ.
- **Biện pháp:** không thu hoặc lưu vị trí khi mục đích không cần; mặc định hạn chế chia sẻ, điều khiển phạm vi người xem, tách danh tính, xóa/giới hạn theo mục đích, kiểm thử truy cập và cho người dùng đổi lựa chọn.

Không nên khẳng định mọi người bị lộ lịch học sẽ gặp nguy hiểm; **mức nghiêm trọng phụ thuộc bối cảnh**. Đánh giá phải cho phép kịch bản nghiêm trọng được nhận diện và kiểm soát mà không phải thu thập hồ sơ nhạy cảm của mọi học viên để chứng minh.

## 27. Case study: yêu cầu xóa bị bỏ sót và tổn thương kéo dài

**Bối cảnh giả định:** người học yêu cầu xóa tài khoản. Hệ thống chính xóa hồ sơ, nhưng kho BI vẫn còn điểm dự đoán, một công cụ hỗ trợ còn nội dung ticket và vendor email tiếp tục giữ danh sách.

| Điểm hỏng | Tác hại có thể có | Biện pháp cần xem |
|---|---|---|
| Chỉ xóa trên UI hoặc DB chính. | Người dùng không thể kiểm soát dữ liệu còn được sử dụng; thông tin lỗi thời có thể tái xuất hiện. | Inventory, lineage và workflow theo từng mục đích/bản sao. |
| Không ghi trạng thái từng bên nhận. | Người dùng được báo “đã xóa” sai sự thật, khó biết bước tiếp. | Đối soát desired/observed state, trạng thái chưa hoàn tất và phản hồi chính xác. |
| Khôi phục backup đưa dữ liệu đã xóa trở lại. | Tác hại lặp lại hoặc kéo dài sau khi người dùng tưởng dữ liệu đã biến mất. | Quy trình restore và tái áp quyết định xử lý/xóa khi phù hợp. |
| Dùng ngoại lệ lưu chứng từ để giữ toàn bộ hồ sơ. | Dữ liệu được giữ ngoài phạm vi nghĩa vụ, tăng nguy cơ tái sử dụng. | Phân loại hồ sơ cần giữ, giới hạn thời hạn và quyền. |
| Không có kênh hỏi hoặc sửa sai. | Mất quyền tự chủ, tốn thời gian và công sức theo đuổi. | Intake dễ tìm, Owner, hạn, phản hồi và cơ chế khiếu nại nếu áp dụng. |

**Lưu ý:** quyền xóa không tuyệt đối trong mọi chế độ. Đánh giá phải xem nghĩa vụ giữ hợp lệ và ngoại lệ của từng nhóm dữ liệu; việc tiếp tục giữ phải có **mục đích, phạm vi, điều kiện và thời hạn phù hợp**, không trở thành lý do mặc định giữ toàn bộ dữ liệu.

## 28. Từ đánh giá tác hại đến quyết định sản phẩm

Kết luận rủi ro nên là **quyết định có điều kiện và bằng chứng**, không chỉ là một màu đỏ/vàng/xanh.

### Các lựa chọn có thể có

1. **Ngăn bằng cách bỏ hoạt động:** không thu dữ liệu hoặc không tạo điểm suy luận nếu mục đích không cần thiết/phù hợp.
2. **Thiết kế lại:** thay một hồ sơ theo dõi chi tiết bằng trạng thái hoàn thành tối thiểu.
3. **Giới hạn phạm vi:** chỉ xử lý chương trình B2B đã phân công, không liên kết khóa tự mua.
4. **Bổ sung kiểm soát:** quyền theo bản ghi, kiểm thử model, giải thích, hạn lưu và kênh thực hiện quyền.
5. **Thay người nhận/cách dùng:** trả kết quả trực tiếp cho cá nhân thay vì xuất sang người có thể đánh giá họ.
6. **Chờ thêm bằng chứng hoặc đánh giá:** chưa triển khai khi rủi ro có thể nghiêm trọng nhưng thiếu điều kiện cần thiết.
7. **Chấp thuận rủi ro còn lại khi phù hợp:** chỉ sau khi đánh giá có trách nhiệm và trong giới hạn pháp luật, tiêu chuẩn và chính sách được áp dụng.

### Không đánh đổi quyền của người dùng bằng một chữ ký nội bộ

Một quản lý có thể quyết định ưu tiên sản phẩm trong phạm vi được giao, nhưng **không thể tự biến một hoạt động thiếu căn cứ thành hợp pháp** chỉ vì đã “accept risk”. Nếu biện pháp pháp luật bắt buộc chưa đáp ứng hoặc tác hại chưa được xử lý phù hợp, cần chuyển đúng đầu mối Privacy/Legal và quyết định thiết kế.

## 29. Theo dõi tác hại sau triển khai

Rủi ro có thể thay đổi khi tính năng tăng quy mô, dữ liệu được dùng lại, mô hình đổi hoặc nhà cung cấp thay đổi. PbD đòi **giám sát và đánh giá lại**, không coi PIA là giấy thông hành vĩnh viễn.

| Dấu hiệu cần theo dõi | Có thể báo điều gì? | Không nên suy diễn |
|---|---|---|
| Khiếu nại về báo cáo sai hoặc chia sẻ B2B. | Mục đích, chất lượng dữ liệu, quyền hoặc lời giải thích có vấn đề. | Không có khiếu nại nghĩa là không có tác hại. |
| Số trường ngoài allowlist trong API/export. | Dữ liệu đang truyền ngoài phạm vi dự kiến. | Đếm trường không thể tự đo mức tổn thương của cá nhân. |
| Lỗi sửa sai không đồng bộ ở BI/vendor. | Tác hại do hồ sơ sai có thể kéo dài. | Job thành công một lần nghĩa là mọi nơi đã cập nhật. |
| Kết quả mô hình lệch theo nhóm được kiểm tra hợp lệ. | Có khả năng phân loại bất công hoặc không đáng tin. | Một chỉ số tổng thể tốt nghĩa là mọi cá nhân đều được đối xử công bằng. |
| Người dùng không hiểu ai được xem dữ liệu. | Minh bạch chưa đủ hoặc cách trình bày gây hiểu sai. | Tăng số lượt click “đã đọc” nghĩa là đã hiểu. |
| Vendor thêm mục đích hoặc nhà thầu phụ. | Đường dẫn chia sẻ và khả năng liên kết dữ liệu mới. | Hợp đồng cũ tự bao phủ mọi cách dùng tương lai. |
| Tăng số yêu cầu rút đồng ý/xóa. | Có thể phản ánh nhu cầu kiểm soát tăng hoặc rủi ro trải nghiệm. | Mỗi yêu cầu là bằng chứng đã có một tác hại. |

Khi phát hiện tác hại **đang xảy ra**, phải phối hợp xử lý theo quy trình phù hợp, bảo vệ cá nhân và đáp ứng nghĩa vụ sự cố/quyền theo luật áp dụng; không chỉ cập nhật một ô điểm rủi ro.

## 30. Những sai lầm phổ biến trong đánh giá tác hại

1. **Chỉ chấm tiền phạt và uy tín công ty** thay vì hậu quả đối với người có dữ liệu.
2. **Chỉ xem data breach**, bỏ qua theo dõi quá mức, dùng sai mục đích, kết quả AI sai và quyền không thực thi được.
3. **Mặc định dữ liệu không nhạy cảm thì tác hại thấp**, bỏ qua bối cảnh, khả năng liên kết và người nhận.
4. **Mặc định dữ liệu đã mã hóa thì không có rủi ro privacy**, dù cách dùng vẫn vượt mục đích.
5. **Đếm số bản ghi thay cho mức tác hại**, bỏ qua hậu quả rất lớn với số ít người.
6. **Dùng ma trận điểm như xác suất chính xác**, không nêu bằng chứng hoặc giả định.
7. **Hạ mức rủi ro vì chưa thấy khiếu nại**, dù quyền yêu cầu khó tìm hoặc người dùng không biết đang bị xử lý.
8. **Chỉ xem người dùng trung bình**, không xem quan hệ lao động, trẻ em hoặc nhóm khó tự bảo vệ khi có liên quan.
9. **Gộp tác hại tâm lý, xã hội và cơ hội thành “khó chịu nhẹ”** mà không xem tính kéo dài hoặc khả năng phục hồi.
10. **Viết tác hại như chắc chắn xảy ra** mà không có đường dẫn và bằng chứng.
11. **Dùng rủi ro pháp lý làm đại diện đầy đủ** cho rủi ro với cá nhân.
12. **Chỉ kiểm tra độ chính xác trung bình của AI**, không xem tác động với từng nhóm hoặc cách người nhận dùng kết quả.
13. **Không có đường sửa sai**, khiến dữ liệu sai tồn tại lâu hơn hoặc lan sang nhiều hệ thống.
14. **Tin rằng consent giải quyết tất cả**, bỏ qua tính cần thiết, giới hạn mục đích, chia sẻ, lưu giữ và quyền.
15. **Coi văn bản PIA/DPIA là biện pháp kỹ thuật**, không kiểm tra kiểm soát đã được triển khai.
16. **Quên dữ liệu dẫn xuất và vendor**, khiến đánh giá không bao phủ hồ sơ suy luận hoặc bản sao.
17. **Xóa dữ liệu trong môi trường chính nhưng bỏ backup/BI**, tạo sai lệch giữa thông báo và thực tế.
18. **Chấp thuận rủi ro không có Owner**, không biết ai kiểm tra lại khi bối cảnh đổi.

## 31. Bài tập thực hành có lời giải

### Câu 1 — Đâu là tác hại với cá nhân?

**Tình huống:** báo cáo rủi ro ghi “Nếu chia sẻ sai dữ liệu tiến độ, công ty có thể bị phạt và giảm uy tín”.

**Gợi ý:** Đây chủ yếu là **rủi ro tổ chức**. Cần bổ sung đường dẫn gây hại tới cá nhân: ai thấy dữ liệu, liệu nó có làm lộ khóa học riêng tư, gây đánh giá sai, mất cơ hội hoặc lo ngại không; mô tả mức độ và điều kiện phù hợp.

### Câu 2 — Dữ liệu được mã hóa

**Tình huống:** nhóm Data muốn dùng log an toàn đã mã hóa để đánh giá năng suất nhân viên và cho rằng không có privacy risk.

**Gợi ý:** Mã hóa giảm rủi ro truy cập trái phép nhưng **không tự giải quyết việc sử dụng ngoài mục đích, giám sát hoặc hệ quả lao động**. Cần đánh giá mục đích mới, dữ liệu cần, căn cứ, người nhận, minh bạch và tác hại.

### Câu 3 — Nguy cơ hiếm nhưng nghiêm trọng

**Tình huống:** thông tin lịch học và vị trí của một người có nguy cơ bị quấy rối có thể bị lộ trong một luồng hiếm gặp.

**Gợi ý:** Không tự hạ ưu tiên vì xác suất thấp. Xem mức độ nghiêm trọng, khả năng đảo ngược và điều kiện an toàn của cá nhân; giới hạn thu thập, chia sẻ và kiểm thử truy cập, cân nhắc loại bỏ dữ liệu vị trí nếu không cần.

### Câu 4 — Điểm AI bị dùng sai

**Tình huống:** mô hình dự đoán nguy cơ bỏ khóa đạt độ chính xác tổng thể cao, nhưng HR nhận điểm và dùng để lựa chọn người tham gia khóa nâng cao.

**Gợi ý:** Rủi ro nằm ở **cách dùng và hệ quả với cơ hội**, không chỉ accuracy. Phải xem mục đích, căn cứ, độ tin cậy, sai lệch theo bối cảnh, bên nhận, quyền sửa và giới hạn dùng điểm trong quyết định nhân sự.

### Câu 5 — Không có khiếu nại

**Tình huống:** trang quyền riêng tư khó tìm, người dùng không biết công ty được xem tiến độ nhưng không ai gửi khiếu nại.

**Gợi ý:** Không thể kết luận rủi ro bằng 0. Thiếu minh bạch có thể làm người dùng không biết để yêu cầu hoặc phản đối. Kiểm tra notice UX, mục đích/bên nhận và phỏng vấn người dùng theo phương pháp bảo vệ dữ liệu.

### Câu 6 — Mức L và S có phải số đo pháp lý?

**Tình huống:** một báo cáo ghi “L2 × S3 = 6, vậy không cần DPIA”.

**Gợi ý:** Sai về phương pháp. L/S là thang định tính minh họa, không tự xác định nghĩa vụ pháp luật. Cần xem điều kiện DPIA/PIA, bối cảnh hoạt động và rủi ro đối với quyền/tự do của cá nhân theo luật áp dụng, không chỉ phép nhân điểm.

### Câu 7 — Xóa dữ liệu nhưng điểm suy luận còn

**Tình huống:** học viên sửa tiến độ sai ở ứng dụng; data warehouse vẫn lưu điểm nguy cơ bỏ khóa cũ, tiếp tục gửi cho quản lý.

**Gợi ý:** Cần kiểm kê dữ liệu dẫn xuất và pipeline, thiết kế cập nhật/đánh giá lại kết quả, hạn chế dùng điểm lỗi thời, theo dõi trạng thái sửa và thông báo phù hợp. Tác hại có thể là **mất cơ hội hoặc danh dự** do thông tin sai kéo dài.

### Câu 8 — Nghiên cứu tác hại tạo kho dữ liệu mới

**Tình huống:** nhóm đánh giá yêu cầu học viên tải lên toàn bộ ticket và giấy tờ cá nhân vào một spreadsheet dùng chung để “đo mức tổn thương”.

**Gợi ý:** Cách này có thể tạo rủi ro mới. Sử dụng dữ liệu giả/đã giảm định danh khi có thể, thu đúng phần cần cho giả thuyết, phân quyền, thời hạn, nguồn bằng chứng và điều kiện xử lý phù hợp. Không cần bắt cá nhân bộc lộ dữ liệu nhạy cảm quá mức.

## 32. Checklist đánh giá tác hại đối với cá nhân

- [ ] Đã xác định **mục đích, hoạt động và loại dữ liệu** đang được xử lý, không chỉ nêu tên hệ thống?
- [ ] Đã phân biệt **rủi ro đối với cá nhân** với chi phí, tiền phạt và uy tín tổ chức?
- [ ] Mỗi kịch bản có **sự kiện, đường dẫn, nhóm người bị ảnh hưởng và tác hại cụ thể**?
- [ ] Đã xem hậu quả **tài chính, an toàn, danh dự, tâm lý, cơ hội, công bằng, tự chủ và khả năng sửa sai** khi liên quan?
- [ ] Đã xem **cách dùng dữ liệu hợp lệ về kỹ thuật nhưng vượt mục đích hoặc sai bối cảnh**, không chỉ breach?
- [ ] Có xem **trẻ em, nhân viên, B2B, người phụ thuộc hoặc dễ bị tổn thương** trong những hoạt động liên quan?
- [ ] Đã đánh giá **người nhận, khả năng liên kết/tái nhận diện, thời hạn và khả năng dữ liệu lan sang hệ thống khác**?
- [ ] Đã phân biệt **tác hại trực tiếp, gián tiếp, kéo dài và tác động tập thể** nếu có?
- [ ] Đánh giá **likelihood/severity** có lý do, điều kiện và bằng chứng; không coi điểm số là xác suất chính xác?
- [ ] Đã nêu **giả định, độ bất định và phần cần kiểm chứng** thay vì tự hạ rủi ro vì thiếu dữ liệu?
- [ ] Đã kiểm tra **căn cứ, minimization, purpose limitation, minh bạch, chia sẻ và retention** theo quy định áp dụng?
- [ ] Biện pháp có **chặn đúng đường dẫn tác hại**, không chỉ mã hóa hoặc thêm thông báo hình thức?
- [ ] Có giải pháp **sửa sai, thực hiện quyền và đối soát dữ liệu gốc/dẫn xuất/vendor/backup** khi phù hợp?
- [ ] Với AI, đã xem **suy luận sai, sai lệch, người nhận, tác động và giới hạn giải thích**?
- [ ] Đã xem **nhu cầu PIA/DPIA** theo điều kiện thật và không dựa vào phép nhân điểm?
- [ ] Có **Owner, điều kiện phát hành, kiểm thử biện pháp và rủi ro còn lại** được ghi nhận?
- [ ] Có **trigger rà soát** khi thêm trường, mục đích, bên nhận, vendor hoặc phiên bản mô hình?
- [ ] Kết quả đánh giá được lưu và chia sẻ **với dữ liệu tối thiểu, phân quyền và thời hạn phù hợp**?

## 33. Ghi nhớ và ứng dụng

**Tác hại đối với cá nhân** là câu trả lời cho câu hỏi: **“Người có dữ liệu có thể mất điều gì về an toàn, cơ hội, danh dự, riêng tư, công bằng, cảm xúc hoặc khả năng tự quyết do hoạt động xử lý này?”**. Một tổ chức có thể không bị tấn công và cũng chưa nhận khiếu nại, nhưng vẫn tạo rủi ro quyền riêng tư thông qua việc **thu quá mức, tái sử dụng sai mục đích, chia sẻ sai bối cảnh, suy luận không đáng tin hoặc không cho sửa dữ liệu sai**.

Khi đánh giá, hãy đi theo chuỗi **Hoạt động → Sự kiện → Đường dẫn → Tác hại với người cụ thể trong bối cảnh → Khả năng/Mức độ/Độ bất định → Kiểm soát → Rủi ro còn lại → Theo dõi**. Điều quan trọng nhất không phải một điểm số đẹp, mà là quyết định thiết kế **giảm nguy cơ và hậu quả thực sự**, tôn trọng quyền của chủ thể trong toàn vòng đời dữ liệu và có thể kiểm chứng bằng bằng chứng vận hành.
