# Người đại diện và người được ủy quyền

Trong chương **Chủ thể và phạm vi dữ liệu** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, việc xác định “dữ liệu của ai?” chỉ là bước đầu. Khi một người khác thay mặt chủ thể dữ liệu liên hệ với tổ chức, bài toán trở thành: **người đó là ai, họ có căn cứ đại diện hay được ủy quyền hợp lệ không, họ được thực hiện hành vi nào, trong thời gian và điều kiện nào?**

Một phụ huynh hỏi về dữ liệu học tập của con, người giám hộ hỗ trợ người được giám hộ thực hiện quyền, hoặc học viên trưởng thành ủy quyền cho một người hỗ trợ lấy bản sao hồ sơ đều là tình huống có thật. Nếu từ chối mọi trường hợp đại diện, tổ chức có thể cản trở việc thực hiện quyền của chủ thể dữ liệu. Nếu chấp nhận mọi lời khẳng định “tôi là người nhà”, tổ chức có thể tiết lộ hoặc xóa dữ liệu trái phép.

Bài học đặt **người đại diện** và **người được ủy quyền** trong vòng đời bảo vệ dữ liệu cá nhân: xác định mục đích, giới hạn thu thập, thông báo minh bạch, tiếp nhận yêu cầu quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ và xóa, cùng với đánh giá tác động quyền riêng tư theo nguyên tắc **Privacy by Design**.

> **Nguyên tắc cốt lõi:** Quan hệ thân thuộc, chức danh hoặc quyền truy cập hệ thống không tự động tạo ra quyền đại diện đầy đủ. Mỗi yêu cầu cần xác minh **danh tính — căn cứ thẩm quyền — phạm vi hành động — hiệu lực tại thời điểm xử lý**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chủ thể dữ liệu**, **người đại diện theo pháp luật**, **người đại diện theo ủy quyền**, **người hỗ trợ** và **người được cấp quyền truy cập nghiệp vụ**.
2. Nhận diện khi nào một người có thể hành động thay người khác và tại sao quan hệ gia đình hoặc vai trò công việc không đủ để chứng minh thẩm quyền.
3. Xây dựng quy trình xác minh một yêu cầu xem, sửa, xóa hoặc chia sẻ dữ liệu được gửi qua người đại diện/người được ủy quyền.
4. Thiết kế quyền truy cập và nhật ký truy vết theo nguyên tắc tối thiểu, có hiệu lực thời gian, có thể thu hồi.
5. Giải quyết các tình huống nhạy cảm liên quan đến trẻ em, người cần hỗ trợ, tranh chấp quyền đại diện và nhiều chủ thể dữ liệu trong cùng hồ sơ.
6. Liên hệ đại diện/ủy quyền với **Privacy by Design**, minh bạch, quyền của chủ thể dữ liệu, lịch lưu giữ, quản lý chia sẻ và đánh giá tác động quyền riêng tư.

## 2. Những khái niệm cần phân biệt

### 2.1. Chủ thể dữ liệu và người hành động thay mặt

**Chủ thể dữ liệu** (data subject) là cá nhân mà dữ liệu cá nhân liên quan đến, khi được nhận diện hoặc có thể nhận diện theo phạm vi pháp luật áp dụng. Việc một người khác điền biểu mẫu, thanh toán phí hay đứng tên hợp đồng không tự động làm người đó trở thành chủ thể của mọi dữ liệu trong hồ sơ.

Trong ví dụ về nền tảng học tập:

- Lịch sử học, kết quả kiểm tra và lựa chọn riêng tư của học viên A là dữ liệu liên quan đến A.
- Tên, số điện thoại và chứng cứ ủy quyền của người B được A ủy quyền có thể đồng thời là dữ liệu cá nhân của B.
- Một hồ sơ có thông tin của cả A và B đòi hỏi xem xét quyền của **từng người**, không đơn giản coi “chủ tài khoản” sở hữu tất cả dữ liệu.

**Người đại diện** là người có căn cứ để thực hiện một hoặc một số hành vi nhân danh chủ thể dữ liệu. Căn cứ đó có thể phát sinh theo pháp luật/quyết định có hiệu lực hoặc theo sự ủy quyền hợp lệ của chủ thể dữ liệu, tùy hệ thống pháp luật và hoàn cảnh.

**Người được ủy quyền** là người được giao thực hiện những hành vi cụ thể trong phạm vi ủy quyền hợp lệ. Không có quy tắc chung rằng người được ủy quyền luôn có thể đồng ý cho mọi mục đích xử lý, truy cập mọi dữ liệu hoặc xóa mọi hồ sơ.

### 2.2. Bảng so sánh vai trò

| Vai trò | Căn cứ điển hình | Được làm gì? | Điều cần kiểm tra |
| --- | --- | --- | --- |
| **Chủ thể dữ liệu** | Dữ liệu liên quan đến chính cá nhân đó. | Trực tiếp thực hiện các quyền áp dụng cho mình. | Xác minh đúng người, loại quyền và điều kiện pháp lý tương ứng. |
| **Người đại diện theo pháp luật** | Quan hệ, tình trạng pháp lý hoặc quyết định có hiệu lực được pháp luật công nhận. | Hành động trong phạm vi mà pháp luật cho phép. | Căn cứ đại diện, hiệu lực, giới hạn thẩm quyền, lợi ích và quyền của người được đại diện. |
| **Người đại diện theo ủy quyền / người được ủy quyền** | Sự ủy quyền hợp lệ của người có quyền ủy quyền. | Thực hiện hành vi nằm trong phạm vi, mục đích, thời hạn và điều kiện ủy quyền. | Danh tính bên ủy quyền/bên nhận, sự hợp lệ, tính cụ thể, trạng thái còn hiệu lực. |
| **Người hỗ trợ** | Đề nghị giúp đỡ, hỗ trợ kỹ thuật hoặc giao tiếp; có thể không có ủy quyền đại diện. | Hỗ trợ chuẩn bị hồ sơ, giải thích, thao tác theo cách được phép. | Việc hỗ trợ có bao gồm quyền nhận dữ liệu hay ra quyết định không? |
| **Nhân viên được phân quyền** | Quyền nghiệp vụ do tổ chức cấp cho tài khoản. | Truy cập để thực hiện nhiệm vụ đã được phê duyệt. | Vai trò nội bộ không phải căn cứ nhân danh chủ thể dữ liệu để quyết định mục đích mới. |
| **Đơn vị xử lý dữ liệu theo hợp đồng** | Vai trò và chỉ dẫn xử lý được xác định theo quan hệ với tổ chức. | Xử lý dữ liệu trong phạm vi nhiệm vụ và chỉ dẫn hợp lệ. | Không đồng nhất bên xử lý dữ liệu với người đại diện của cá nhân. |

**Ví dụ phân biệt:** Nhân viên trung tâm hỗ trợ có quyền đọc trạng thái khóa học để xử lý sự cố. Quyền nghiệp vụ ấy **không có nghĩa** họ được nhân danh học viên đồng ý cho nhận quảng cáo, rút lại lựa chọn riêng tư hoặc yêu cầu xóa tài khoản. Đó là các hành động với **vai trò và căn cứ khác nhau**.

### 2.3. Đại diện theo pháp luật và đại diện theo ủy quyền

Hai hình thức có thể đưa đến kết quả “một người thực hiện yêu cầu thay người khác”, nhưng cách xác minh khác nhau:

- Với **đại diện theo pháp luật**, cần xác định trường hợp nào luật công nhận tư cách đại diện; có thể yêu cầu bằng chứng phù hợp về quan hệ, quyết định hoặc tình trạng pháp lý, nếu cần.
- Với **đại diện theo ủy quyền**, cần biết **ai trao quyền, trao quyền gì, có điều kiện nào và quyền còn hiệu lực không**.
- Một người có thể có quan hệ với chủ thể dữ liệu nhưng **không có thẩm quyền đối với yêu cầu cụ thể**; ngược lại, người không có quan hệ gia đình có thể được ủy quyền hợp lệ trong phạm vi nhất định.

Các độ tuổi, khả năng tự thực hiện quyền, điều kiện xác lập ủy quyền, biểu mẫu và bằng chứng hợp lệ **phụ thuộc pháp luật hiện hành và từng tình huống**. Bài học này mô tả khung quản trị quyền riêng tư và vận hành; không thay thế việc xác định quy định cụ thể tại nơi xử lý.

## 3. Bốn phép kiểm tra trước khi chấp nhận yêu cầu

Hãy hình dung một yêu cầu: “Tôi đại diện cho học viên A. Hãy gửi toàn bộ lịch sử hoạt động của A vào email của tôi.” Hệ thống cần trả lời **bốn nhóm câu hỏi**, không chỉ yêu cầu người gửi đăng nhập.

### 3.1. Danh tính: Người yêu cầu là ai?

Có thể xác minh bằng phương thức xác thực tài khoản, liên hệ qua kênh đã được thiết lập, hoặc tài liệu nhận diện phù hợp mức rủi ro. Nếu dùng tài liệu, phải giới hạn những trường thực sự cần thiết và bảo vệ chúng trong lúc truyền, lưu giữ và xóa.

Không nên yêu cầu bản chụp giấy tờ đầy đủ cho mọi yêu cầu nhỏ khi có cách xác minh tương đương, ít xâm lấn hơn. Ngược lại, việc yêu cầu xuất toàn bộ dữ liệu nhạy cảm hoặc xóa tài khoản thường cần mức bảo đảm cao hơn thay đổi tùy chọn giao diện.

### 3.2. Căn cứ thẩm quyền: Vì sao họ được hành động?

Một lời tự giới thiệu “tôi là mẹ”, “tôi quản lý lớp”, “tôi trả tiền” hoặc “tôi đang cầm điện thoại” chưa đủ. Tùy trường hợp, tổ chức cần căn cứ hợp lệ về đại diện theo pháp luật hoặc hồ sơ ủy quyền do người có quyền lập.

Cần kiểm tra cả **người trao quyền có đủ thẩm quyền trao quyền đó không**. Một người chỉ được ủy quyền nhận thông báo không mặc nhiên có quyền ủy quyền lại cho bên thứ ba.

### 3.3. Phạm vi: Hành động nào được phép?

Đừng gom tất cả thao tác thành quyền “quản lý hộ”. Một ủy quyền có thể chỉ cho phép:

- Nhận thông báo về tiến độ học.
- Gửi yêu cầu sửa một kết quả bị ghi sai.
- Nhận bản sao một nhóm hồ sơ được xác định.
- Nộp yêu cầu xóa một loại dữ liệu nhất định, **nếu phạm vi ủy quyền và điều kiện xử lý cho phép**.

Ngay cả với người đại diện theo pháp luật, quyền đối với từng loại dữ liệu hoặc từng hành vi vẫn cần được xem xét theo quy định và lợi ích của người được đại diện.

### 3.4. Hiệu lực và hoàn cảnh: Quyền có còn đúng tại thời điểm này?

Kiểm tra thời điểm bắt đầu, thời điểm hết hạn, tình trạng thu hồi hoặc chấm dứt, điều kiện thực hiện, tranh chấp có thông tin đáng tin cậy và sự thay đổi trong khả năng tự thực hiện quyền của chủ thể dữ liệu.

Một ủy quyền từng hợp lệ **không bảo đảm tiếp tục hợp lệ mãi mãi**. Những thao tác kéo dài hoặc lặp lại cần kiểm tra hiệu lực ngay trước khi thực thi, đặc biệt khi có yêu cầu mới, thay đổi phạm vi hoặc dữ liệu nhạy cảm.

Có thể ghi nhớ bằng công thức vận hành:

~~~text
Cho phép hành động thay mặt =
    Xác minh đúng người gửi
  + Có căn cứ đại diện/ủy quyền hợp lệ
  + Hành động và loại dữ liệu nằm trong phạm vi
  + Quyền còn hiệu lực tại thời điểm xử lý
  + Điều kiện pháp lý/riêng tư của yêu cầu được đáp ứng
~~~

Dấu cộng ở đây chỉ các điều kiện cần xét đồng thời, **không phải công thức pháp lý tự động**. Nếu thiếu bằng chứng, nên chuyển sang xác minh bổ sung hoặc xử lý bằng kênh phù hợp thay vì tiết lộ dữ liệu ngay.

## 4. Không nhầm ủy quyền với đồng ý xử lý dữ liệu

Trong quyền riêng tư, **ủy quyền đại diện** và **sự đồng ý cho một hoạt động xử lý dữ liệu** là hai vấn đề khác nhau:

- **Ủy quyền** xác định một người có được thực hiện hành vi nào thay người khác hay không.
- **Đồng ý xử lý dữ liệu**, khi được sử dụng làm cơ sở theo luật áp dụng, liên quan đến **mục đích, loại dữ liệu, chủ thể xử lý, cách thực hiện, lựa chọn và các điều kiện hợp lệ** của hoạt động xử lý.
- Một người đã được ủy quyền **nộp đơn yêu cầu truy cập** không tự động được quyền đồng ý cho việc **chia sẻ dữ liệu sang đối tác tiếp thị**.
- Tổ chức không nên giả định mọi hoạt động xử lý dữ liệu cá nhân đều bắt buộc dựa trên đồng ý; cơ sở pháp lý và các quyền liên quan phụ thuộc từng hoạt động và luật áp dụng.
- Nếu việc đại diện đưa ra hoặc rút lại lựa chọn riêng tư được luật và phạm vi thẩm quyền cho phép, hệ thống phải xác minh đúng **người đại diện, mục đích và hành vi cụ thể**.

Một thao tác được người đại diện hợp lệ thực hiện cũng không xóa bỏ trách nhiệm của tổ chức về **minh bạch, tối thiểu hóa dữ liệu, bảo mật, giới hạn mục đích và giải quyết yêu cầu**.

**Ví dụ:** A ủy quyền B nhận bản sao chứng chỉ. B không vì thế có quyền đăng ký A vào chương trình quảng cáo. Bản sao chứng chỉ gửi cho B vẫn là một hoạt động tiết lộ dữ liệu cần đúng phạm vi, kênh an toàn và bằng chứng xử lý phù hợp.

## 5. Tình huống cần chú ý theo nhóm chủ thể

### 5.1. Trẻ em và người chưa thành niên

Trẻ em có quyền riêng tư đối với dữ liệu liên quan đến mình. Cha mẹ, người giám hộ hoặc người đại diện khác có thể có vai trò thực hiện một số hành vi theo pháp luật, nhưng **phạm vi và điều kiện phụ thuộc độ tuổi, mức độ trưởng thành, loại dữ liệu, hoàn cảnh và luật áp dụng**.

Ví dụ, người chăm sóc muốn xem tình trạng hoàn thành bài học của trẻ để hỗ trợ học tập. Mục đích có thể hợp lý, nhưng không đồng nghĩa họ được xem mọi cuộc trao đổi riêng tư của trẻ, nội dung hỗ trợ tâm lý, thông tin của bạn học hoặc dữ liệu không cần thiết.

Những câu hỏi cần đặt ra:

1. Ai là người được pháp luật công nhận có thẩm quyền trong tình huống này?
2. Có giới hạn hoặc tranh chấp nào về quyền đại diện hay quyền tiếp cận dữ liệu không?
3. Việc tiết lộ có phù hợp **lợi ích và quyền của trẻ** không?
4. Có thể cung cấp bản tóm tắt tiến độ thay vì toàn bộ lịch sử chi tiết không?
5. Trẻ có quyền được biết, bày tỏ ý kiến hoặc trực tiếp thực hiện quyền trong hoàn cảnh này không?

Không nên thiết lập một ngưỡng tuổi dùng cho mọi quốc gia hoặc mọi loại dữ liệu nếu chưa xác minh luật áp dụng. Khi không đủ chắc chắn, chuyển trường hợp cho quy trình đánh giá chuyên trách và giới hạn dữ liệu tiết lộ trong lúc chờ kết luận.

### 5.2. Người cần hỗ trợ trong việc thực hiện quyền

Người lớn tuổi, người khuyết tật, người gặp rào cản ngôn ngữ hay người cần hỗ trợ giao tiếp **không tự động mất khả năng tự quyết**. Tổ chức nên tạo điều kiện tiếp cận: giao diện dễ sử dụng, biểu mẫu phù hợp, kênh hỗ trợ, khả năng thực hiện trực tiếp và cơ chế ủy quyền khi hợp lệ.

**Người hỗ trợ giao tiếp** có thể giúp đọc hoặc điền yêu cầu mà không cần nhận dữ liệu chi tiết hoặc quyết định thay. Chỉ khi có căn cứ hợp lệ mới mở rộng thành quyền đại diện đối với hành vi tương ứng.

Nếu pháp luật xác định cơ chế đại diện hoặc giám hộ trong hoàn cảnh đặc biệt, cần kiểm tra giới hạn quyền và bảo vệ lợi ích của người được đại diện. Không nên suy diễn tư cách đại diện chỉ từ tình trạng sức khỏe, khả năng vận động hoặc mối quan hệ gia đình.

### 5.3. Người thân, vợ/chồng hoặc người cùng thanh toán

Việc là vợ/chồng, anh/chị/em, bạn đời, người cùng địa chỉ hoặc người trả phí dịch vụ **không tự động tạo quyền truy cập toàn bộ dữ liệu cá nhân** của người còn lại.

Ví dụ: người B thanh toán học phí cho A và muốn xem điểm số của A. Hệ thống cần xác định có căn cứ pháp lý hoặc ủy quyền thích hợp hay không. Có thể phát hành **biên lai khoản thanh toán của B** mà không tiết lộ kết quả học tập của A, tùy thông tin và vai trò của từng người.

### 5.4. Hồ sơ có nhiều người liên quan

Một email hỗ trợ có thể chứa thông tin của cả học viên, người hướng dẫn và bạn cùng lớp; dữ liệu gia đình cũng có thể đồng thời liên quan đến nhiều cá nhân. Người đại diện cho A không mặc nhiên được nhận toàn bộ dữ liệu của B và C.

Cần xem xét từng trường dữ liệu, che hoặc tách thông tin của người khác, kiểm tra khả năng tác động đến quyền riêng tư của họ và áp dụng ngoại lệ hợp lệ.

### 5.5. Đại diện tổ chức và đại diện cá nhân

Người ký hợp đồng thay mặt công ty có thể được phép điều hành tài khoản doanh nghiệp, nhưng **không đồng nghĩa họ đại diện cho quyền riêng tư cá nhân của mọi nhân viên hoặc khách hàng** trong hệ thống.

Quyền quản trị tài khoản công ty, nhiệm vụ nhân sự và quyền thực hiện yêu cầu của chủ thể dữ liệu phải được mô hình hóa riêng. Một tài khoản quản trị không nên có sẵn chức năng xuất hồ sơ nhạy cảm của mọi người nếu nhiệm vụ không yêu cầu.

### 5.6. Chủ thể dữ liệu đã qua đời hoặc không thể liên hệ

Quyền và thủ tục liên quan đến dữ liệu của người đã qua đời, người mất tích hoặc hoàn cảnh không thể liên hệ **khác nhau giữa các hệ thống pháp luật và loại dữ liệu**. Không nên áp dụng máy móc quyền của người còn sống hoặc mặc định rằng bất kỳ người thân nào cũng có thẩm quyền. Cần chuyển trường hợp đến quy trình xem xét cơ sở pháp lý và phạm vi phù hợp.

## 6. Thiết kế quy trình tiếp nhận yêu cầu thông qua đại diện

### 6.1. Quy trình đề xuất

~~~mermaid
flowchart TD
    A["Tiếp nhận yêu cầu đại diện / ủy quyền"] --> B["Ghi nhận loại hành động và phạm vi dữ liệu"]
    B --> C["Xác minh danh tính người gửi"]
    C --> D{"Xác minh đạt mức cần thiết?"}
    D -- "Chưa" --> V["Yêu cầu bổ sung qua kênh an toàn"]
    V --> C
    D -- "Đạt" --> E["Xác định căn cứ và chứng cứ thẩm quyền"]
    E --> F{"Căn cứ hợp lệ và còn hiệu lực?"}
    F -- "Chưa rõ" --> G["Chuyển thẩm định / yêu cầu chứng cứ phù hợp"]
    F -- "Không" --> H["Từ chối có giải thích phù hợp, không tiết lộ dữ liệu"]
    G --> F
    F -- "Có" --> I{"Hành động nằm trong phạm vi?"}
    I -- "Không" --> H
    I -- "Có" --> J["Xét điều kiện quyền và dữ liệu của người khác"]
    J --> K{"Đủ điều kiện thực hiện?"}
    K -- "Không hoặc có ngoại lệ" --> L["Xử lý giới hạn / phản hồi theo quy trình"]
    K -- "Có" --> M["Thực hiện trong phạm vi tối thiểu"]
    M --> N["Ghi nhận và chuyển kết quả an toàn"]
    N --> O["Cập nhật trạng thái, thông báo phù hợp, áp dụng lưu giữ / xóa"]
~~~

Đây là **luồng tham khảo**, không phải thuật toán quyết định pháp lý. Các bước xác minh, quyền được thực hiện, thời hạn phản hồi và ngoại lệ cần phù hợp quy định đang áp dụng và chính sách tổ chức.

### 6.2. Thu thông tin nào là đủ?

Một yêu cầu qua đại diện có thể cần:

| Thông tin | Mục đích | Cách giảm thu thập |
| --- | --- | --- |
| Định danh tham chiếu đến chủ thể dữ liệu | Tìm đúng hồ sơ, tránh xử lý nhầm người. | Dùng mã hồ sơ hoặc tài khoản; hạn chế yêu cầu lặp lại số định danh nhạy cảm. |
| Định danh và kênh liên hệ của người yêu cầu | Xác thực và trả kết quả. | Dùng kênh đã xác minh; không lưu nhiều phương thức liên hệ nếu không cần. |
| Loại căn cứ đại diện | Chọn cách xác minh thích hợp. | Chỉ thu tài liệu liên quan đến trường hợp cụ thể. |
| Chứng cứ thẩm quyền | Kiểm tra mối quan hệ/căn cứ, phạm vi và hiệu lực. | Ghi nhận kết quả xác minh, có thể che thông tin không cần hoặc không giữ bản gốc nếu không có lý do hợp lệ. |
| Hành vi và nhóm dữ liệu được yêu cầu | Giới hạn phạm vi xử lý. | Chọn rõ “xem thông tin X”, “đính chính Y” thay vì “toàn bộ mọi dữ liệu”. |
| Thời hạn và tình trạng thu hồi | Ngăn sử dụng quyền đã hết hiệu lực. | Giữ trạng thái và dấu thời gian cần thiết; tự chặn khi hết hạn. |
| Kết quả xử lý | Truy vết và giải quyết thắc mắc. | Nhật ký chỉ ghi thông tin cần chứng minh việc thực hiện; bảo vệ chính nhật ký. |

**Không nên thu quá nhiều giấy tờ chỉ vì muốn “chắc chắn hơn”.** Việc gửi bản chụp giấy tờ qua email thông thường, lưu vô hạn hoặc cho nhiều nhân viên tải về có thể tạo thêm rủi ro quyền riêng tư lớn hơn giá trị xác minh mang lại.

### 6.3. Phân loại mức rủi ro theo hành vi

Không phải yêu cầu nào cũng cần cùng một mức kiểm tra. Ví dụ:

| Loại yêu cầu | Rủi ro tiêu biểu | Điểm kiểm soát |
| --- | --- | --- |
| Hỏi về thủ tục và cách gửi yêu cầu | Thấp nếu không tiết lộ dữ liệu cá nhân. | Có thể cung cấp thông tin công khai mà không cần xác minh thẩm quyền. |
| Nhận thông báo tiến độ giới hạn | Có thể lộ kết quả học tập. | Kiểm tra quyền nhận đúng nhóm thông tin, dùng kênh an toàn. |
| Nhận bản sao dữ liệu cá nhân | Rò rỉ quy mô lớn hoặc thông tin nhạy cảm. | Xác minh thẩm quyền chặt chẽ hơn, kiểm tra phạm vi từng loại dữ liệu, giới hạn bản xuất. |
| Đính chính dữ liệu | Thay đổi hồ sơ, có thể ảnh hưởng quyền lợi. | Xác minh quyền yêu cầu, bằng chứng về dữ liệu sai, cơ chế truy vết. |
| Xóa hoặc ngừng xử lý | Có thể làm mất khả năng truy cập, ảnh hưởng nghĩa vụ lưu giữ. | Xác minh phạm vi thẩm quyền, điều kiện pháp lý, ngoại lệ và tác động trước khi xử lý. |
| Đồng ý mục đích mới, chia sẻ bên thứ ba | Tăng nơi nhận dữ liệu hoặc phạm vi xử lý. | Đánh giá cơ sở xử lý, phạm vi đại diện, lựa chọn hợp lệ và thông báo mới. |

Khi bằng chứng không đạt, **không mặc định từ chối vĩnh viễn** nếu có thể xác minh bổ sung phù hợp. Ngược lại, không gửi dữ liệu trước rồi mới kiểm tra quyền sau.

## 7. Mô hình quyền đại diện trong hệ thống

Một cách triển khai thực tế là tách **người thao tác** (actor) khỏi **chủ thể dữ liệu** (subject), và tách **mối quan hệ đại diện** khỏi **quyền truy cập từng tài nguyên**.

### 7.1. Các đối tượng nên được mô hình hóa

- **Actor:** tài khoản thực hiện yêu cầu, ví dụ B.
- **Subject:** người mà dữ liệu liên quan đến, ví dụ A.
- **Authority:** căn cứ đại diện theo pháp luật hoặc ủy quyền, kèm loại, phạm vi, hiệu lực và kết quả xác minh.
- **Action:** hành động cụ thể như `view_progress`, `request_correction` hoặc `export_certificate`.
- **Resource:** dữ liệu hoặc nhóm dữ liệu cụ thể; không dùng cờ `all_personal_data` theo mặc định.
- **Decision:** kết quả kiểm tra tại thời điểm thực hiện.
- **Audit:** dấu vết tối thiểu cần thiết về ai làm gì, cho ai, trên cơ sở nào, lúc nào.

Sơ đồ quan hệ:

~~~mermaid
flowchart LR
    B["Actor: B"] --> A["Căn cứ đại diện / ủy quyền"]
    A --> S["Subject: A"]
    A --> P["Phạm vi, thời hạn, trạng thái"]
    B --> R["Yêu cầu hành động trên tài nguyên"]
    R --> C["Bộ kiểm tra quyền và điều kiện"]
    P --> C
    S --> C
    C --> D["Cho phép trong phạm vi / yêu cầu thêm / từ chối"]
    C --> L["Nhật ký quyết định được bảo vệ"]
~~~

### 7.2. Đặc tả quyền minh họa

Ví dụ dưới đây là **cấu trúc dữ liệu minh họa**, không phải bằng chứng pháp lý, không phải mẫu hợp đồng và không thể dùng trực tiếp để kết luận quyền hợp lệ:

~~~yaml
delegation_id: del_8f2c
actor_id: person_B
subject_id: person_A
authority_type: granted_authorization
verification:
  status: verified
  evidence_ref: protected_evidence_42
  verified_at: 2026-11-15T08:00:00Z
permissions:
  - action: view
    resource: course_completion_summary
  - action: request_correction
    resource: course_completion_record
validity:
  starts_at: 2026-11-15T00:00:00Z
  ends_at: 2027-01-15T00:00:00Z
  revoked_at: null
allowed_channels:
  - authenticated_portal
status: active
~~~

Trong thiết kế thực tế, phải xác minh căn cứ bằng quy trình được phê duyệt, xử lý múi giờ/hiệu lực chính xác, ngăn sửa quyền không được phép và bảo vệ `evidence_ref`. Trường `status: active` trong ví dụ **không đủ** để cho phép yêu cầu nếu đã có thông tin hết hiệu lực hoặc điều kiện pháp lý khác.

### 7.3. Kiểm tra tại thời điểm thao tác

Đoạn mã giả giúp mô tả *những loại điều kiện cần kiểm tra*, không thay thế kiểm tra chính sách pháp lý:

~~~text
function evaluateRepresentativeRequest(actor, subject, action, resource, now):
    if not verifyActorIdentity(actor):
        return REQUIRE_VERIFICATION

    authority = findVerifiedAuthority(actor, subject)

    if authority is missing:
        return REQUIRE_AUTHORITY_EVIDENCE

    if authority.revoked or not authority.isEffectiveAt(now):
        return DENY

    if not authority.allows(action, resource):
        return DENY

    if not processingPurposeAndRightsConditionsAllow(action, resource):
        return REVIEW

    if containsOtherSubjectsData(resource):
        resource = minimizeOrRedactForOtherSubjects(resource)

    return AUTHORIZE_SCOPED_ACTION(resource)
~~~

Bước kiểm tra **mục đích, quyền và điều kiện xử lý** là độc lập với việc chứng minh đại diện. Người đại diện có quyền gửi yêu cầu không có nghĩa mọi yêu cầu đều bắt buộc được chấp thuận.

### 7.4. Kỹ thuật kiểm soát nên phối hợp

- **Kiểm soát theo vai trò** (RBAC) xác định nhóm chức năng; **kiểm soát theo thuộc tính** (ABAC) xét thời gian, hành vi, tài nguyên; **kiểm soát theo quan hệ** (ReBAC) hỗ trợ quan hệ B đại diện A trong phạm vi nhất định.
- Quyền phải được kiểm tra **phía máy chủ** cho từng thao tác và từng bản ghi; ẩn nút trên giao diện là chưa đủ.
- Mỗi phiên cần thể hiện rõ “Đang thao tác thay mặt A” để tránh nhầm chủ thể.
- Không đưa dữ liệu nhạy cảm hoặc tài liệu ủy quyền vào URL, log ứng dụng thông thường, công cụ phân tích không liên quan hoặc thông báo lỗi.
- Với hành vi rủi ro cao, có thể áp dụng xác thực lại, xác minh bổ sung, tách người phê duyệt và kênh thông báo phù hợp.
- Khi hết hạn hoặc thu hồi, phải vô hiệu hóa quyền truy cập còn tồn tại, liên kết chia sẻ, mã truy cập dài hạn và tác vụ đang chờ trong phạm vi khả thi/được yêu cầu.
- Kiểm tra định kỳ quyền còn hiệu lực và phát hiện thao tác ngoài phạm vi.

**Lưu ý kỹ thuật:** “người đang đăng nhập” và “người được dữ liệu mô tả” là hai trường khác nhau. Những lỗi chỉ kiểm tra `isLoggedIn == true` hoặc chỉ so sánh một `account_id` có thể khiến đại diện truy cập nhầm người, hoặc khiến người dùng A truy cập dữ liệu của B bằng cách thay mã tham chiếu.

## 8. Thu hồi, hết hạn và thay đổi tư cách đại diện

Quyền đại diện có thể chấm dứt theo ủy quyền, thời hạn, sự thay đổi căn cứ pháp lý hoặc sự kiện khác được luật áp dụng công nhận. Cần quản lý **trạng thái hiện tại**, không chỉ lưu bản tài liệu từng được phê duyệt.

Một vòng đời minh họa:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Gửi đề nghị
    Pending --> Active: Xác minh hợp lệ
    Pending --> Rejected: Không đủ căn cứ
    Active --> Expired: Hết thời hạn
    Active --> Revoked: Thu hồi / chấm dứt hợp lệ
    Active --> Suspended: Cần xác minh lại / có tranh chấp
    Suspended --> Active: Xác minh lại đạt
    Suspended --> Revoked: Xác nhận chấm dứt
    Rejected --> [*]
    Expired --> [*]
    Revoked --> [*]
~~~

Một số nguyên tắc vận hành:

1. **Đăng ký và phê duyệt:** ghi nhận phạm vi, hiệu lực, cách xác minh, thông tin liên hệ và kênh thực hiện.
2. **Thay đổi phạm vi:** yêu cầu quyền mới cần có căn cứ mới hoặc xác minh lại; không tự mở rộng từ việc đã được chấp nhận một lần.
3. **Thu hồi/chấm dứt:** áp dụng đến cổng người dùng, API, token, lịch xuất dữ liệu và người nhận nội bộ có liên quan.
4. **Tranh chấp:** có trạng thái chờ xác minh; hạn chế hành động có thể gây hại trong khi vẫn bảo đảm quyền hợp lệ của các bên.
5. **Lưu dấu vết:** lưu kết quả quyết định và bằng chứng cần thiết trong thời hạn phù hợp; giới hạn truy cập hồ sơ đã hết hiệu lực.
6. **Xem xét hành động quá khứ:** việc thu hồi không tự động làm các hành động trước đây trở thành trái phép; cần đánh giá theo thời điểm, căn cứ và yêu cầu cụ thể. Hành động mới phải tuân trạng thái mới.

Khi chủ thể dữ liệu trực tiếp gửi yêu cầu mâu thuẫn với yêu cầu của người đại diện, không nên giải quyết bằng quy tắc “ai gửi trước” hoặc “ai đang có mật khẩu”. Cần xác định quyền tự quyết, căn cứ đại diện, giới hạn pháp lý và rủi ro đối với cá nhân; nếu cần, chuyển người phụ trách phù hợp xử lý.

## 9. Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu đại diện

Bản thân quá trình xác minh ủy quyền tạo ra **dữ liệu cá nhân mới** của cả người đại diện và người được đại diện: danh tính, mối quan hệ, chứng cứ pháp lý, lịch sử yêu cầu và kết quả xác minh. Do đó, không thể chỉ bảo vệ dữ liệu của chủ thể mà bỏ qua hồ sơ đại diện.

| Giai đoạn | Câu hỏi quyền riêng tư | Biện pháp |
| --- | --- | --- |
| **Xác định mục đích** | Thu bằng chứng để xác minh hành vi nào? | Giới hạn mục đích xác minh và thực hiện yêu cầu; không dùng hồ sơ ủy quyền cho tiếp thị hoặc phân tích hành vi nếu không có căn cứ phù hợp. |
| **Thu thập** | Có cần toàn bộ tài liệu gốc hay chỉ cần phần chứng minh hiệu lực? | Thu tối thiểu, cho phép che trường không liên quan khi phù hợp, dùng kênh an toàn. |
| **Thông báo** | Ai cần được biết về dữ liệu được thu và cách dùng? | Cung cấp thông báo rõ ràng cho chủ thể dữ liệu và người đại diện theo phạm vi áp dụng; giải thích quy trình quyền. |
| **Xác minh** | Làm sao tránh giả mạo mà không thu quá mức? | Áp dụng mức xác minh theo rủi ro, tách thông tin chứng minh khỏi quyền thao tác thường ngày. |
| **Sử dụng** | Dữ liệu có được xử lý đúng hành vi đã được cho phép? | Kiểm tra phạm vi/tình trạng tại thời điểm sử dụng, giới hạn dữ liệu trả về. |
| **Chia sẻ** | Kết quả được gửi cho ai? | Xác định đúng người nhận và kênh, che dữ liệu của người khác, không tự chuyển quyền nhận cho bên thứ ba. |
| **Lưu giữ** | Chứng cứ và nhật ký còn cần bao lâu? | Có lịch giữ riêng cho yêu cầu, chứng cứ, bản xuất và nhật ký; phân quyền truy cập. |
| **Thu hồi/xóa** | Khi hết quyền, còn đường truy cập hoặc bản sao nào? | Vô hiệu quyền và liên kết; xử lý tài liệu/bản sao khi hết căn cứ giữ, theo ngoại lệ hợp lệ. |
| **Đánh giá** | Quy trình có tạo rủi ro cho trẻ em hoặc người yếu thế không? | Thực hiện đánh giá tác động phù hợp, kiểm tra định kỳ, sửa điểm yếu. |

Đừng dùng yêu cầu “giữ lịch sử để kiểm toán” làm lý do mặc định lưu **toàn bộ bản chụp giấy tờ không thời hạn**. Nhật ký quyết định có thể cần thiết, nhưng tài liệu gốc, dữ liệu nhạy cảm và tệp đính kèm phải có đánh giá riêng về sự cần thiết và lịch lưu.

## 10. Ví dụ xuyên suốt: phụ huynh đề nghị xem dữ liệu học tập của trẻ

Một nền tảng giáo dục có dữ liệu tiến độ, điểm kiểm tra, trao đổi với trợ giảng và phiếu phản hồi học tập. Một người liên hệ tự giới thiệu là phụ huynh của học viên M, muốn tải “toàn bộ hồ sơ” về máy.

### 10.1. Phân tích yêu cầu

Trước hết, hệ thống cần phân biệt:

- **Mục đích:** hỗ trợ việc học của M, nhận kết quả học tập hoặc giải quyết một lỗi cụ thể?
- **Danh tính người gửi:** người gửi đã được xác minh như thế nào?
- **Căn cứ đại diện:** vai trò phụ huynh/người giám hộ có được công nhận và còn hiệu lực cho hành động này theo luật áp dụng không?
- **Phạm vi dữ liệu:** chỉ tiến độ và kết quả hay cả trao đổi riêng tư, thông tin nhạy cảm, dữ liệu của bạn học?
- **Lợi ích và quyền của M:** có giới hạn theo tuổi, hoàn cảnh, sự an toàn, quyền riêng tư hoặc cơ chế M được biết/tham gia không?
- **Kênh trả kết quả:** có thể cung cấp thông tin giới hạn trong cổng đã xác thực thay vì gửi file không kiểm soát qua email không?

### 10.2. Các lựa chọn xử lý

| Yêu cầu cụ thể | Phương án xem xét |
| --- | --- |
| “Xin hướng dẫn cách nhận bảng tổng kết học tập.” | Cung cấp hướng dẫn công khai; không cần tiết lộ dữ liệu của M. |
| “Xin xem các bài đã hoàn thành của M.” | Kiểm tra tư cách và phạm vi; nếu đủ điều kiện, chỉ cung cấp trường liên quan trên kênh an toàn. |
| “Xin xem toàn bộ trao đổi riêng tư của M với trợ giảng.” | Đánh giá riêng quyền của M, tính nhạy cảm, dữ liệu của người khác và giới hạn pháp lý; không tự gộp vào quyền xem tiến độ. |
| “Xin thay M đồng ý gửi dữ liệu cho công ty quảng cáo.” | Kiểm tra thẩm quyền đối với **mục đích xử lý mới**, căn cứ xử lý, minh bạch và quyền của M; không suy quyền từ vai trò phụ huynh. |
| “Xin xóa mọi thông tin của M ngay lập tức.” | Xem xét điều kiện yêu cầu, ngoại lệ lưu giữ, quyền đại diện và hệ quả dữ liệu; không hứa xóa vô điều kiện. |

### 10.3. Dữ liệu trả về theo mức tối thiểu

Nếu chỉ có căn cứ và nhu cầu xem **tổng kết tiến độ**, một dữ liệu trả về minh họa có thể là:

~~~json
{
  "learner_display_name": "M",
  "report_period": "2026-11",
  "completed_lessons": 8,
  "total_lessons": 10,
  "certificate_status": "not_yet_eligible"
}
~~~

Không cần tự động kèm toàn bộ log truy cập, nội dung nhắn tin, định vị hoặc hồ sơ của học viên khác. Việc chọn trường trả về vẫn phải căn cứ đúng phạm vi và điều kiện pháp lý đã xác minh, thay vì mặc định bản tổng kết luôn được tiết lộ.

### 10.4. Nếu tư cách đại diện thay đổi?

Giả sử sau khi phê duyệt, tổ chức nhận được thông tin có căn cứ rằng quyền đại diện đã thay đổi hoặc có tranh chấp. Hệ thống cần có cách **tạm ngừng hành động rủi ro**, xác minh tình trạng hiện tại, cập nhật phạm vi, hủy những liên kết chia sẻ không còn phù hợp và ghi nhận kết quả.

Không nên tiếp tục cho truy cập chỉ vì người này từng nhận bảng tổng kết. Đồng thời, không tự phán đoán tính hợp lệ của tranh chấp từ một tin nhắn một chiều; cần quy trình xem xét với chứng cứ và người phụ trách thích hợp.

## 11. Ví dụ thứ hai: học viên trưởng thành ủy quyền nhận chứng chỉ

Học viên A trưởng thành muốn người B hỗ trợ thủ tục nhận bản sao chứng chỉ do A đang ở xa.

Một cách thiết kế quyền tối thiểu:

1. A xác thực với nền tảng bằng phương thức phù hợp.
2. A lập yêu cầu ủy quyền B **nhận một bản sao chứng chỉ cụ thể**, xác định thời hạn ngắn và kênh nhận.
3. Hệ thống xác minh B, ghi nhận căn cứ và phạm vi, gửi thông báo hoặc tạo cơ chế kiểm tra cho A khi an toàn và phù hợp.
4. B nhận đúng tài liệu được cho phép qua cổng an toàn; không có quyền xem kết quả chi tiết, xóa tài khoản hoặc đồng ý xử lý dữ liệu cho mục đích khác.
5. Sau khi hết hạn hoặc bị thu hồi, quyền truy cập của B bị vô hiệu; chứng cứ và nhật ký được xử lý theo lịch lưu giữ.

Điều quan trọng là **không chia sẻ mật khẩu của A cho B**. Hệ thống cần cơ chế ủy quyền riêng, phân biệt tài khoản của người thao tác với người sở hữu dữ liệu, để có thể thu hồi và truy vết.

Một thông báo xác nhận rõ ràng cho A có thể là:

> “Bạn đang cho phép B nhận bản sao chứng chỉ của khóa học X qua cổng an toàn, có hiệu lực đến ngày được ghi tại bước xác nhận. Việc ủy quyền này không bao gồm xem các hồ sơ khác, thay đổi lựa chọn riêng tư hoặc xóa tài khoản. Bạn có thể xem và thu hồi quyền tại trang quản lý ủy quyền, tùy các điều kiện áp dụng.”

Đây là **mẫu minh họa**, chỉ được sử dụng khi phản ánh chính xác chức năng thực tế và yêu cầu pháp lý liên quan.

## 12. Các rủi ro bảo mật và quyền riêng tư thường gặp

### 12.1. Giả mạo hoặc lừa đảo trong yêu cầu đại diện

Kẻ tấn công có thể giả làm người thân, gửi tài liệu bị chỉnh sửa hoặc chiếm kênh liên hệ để nhận bản sao dữ liệu.

**Kiểm soát:** xác minh theo mức rủi ro; kênh đối chiếu độc lập khi phù hợp; kiểm tra hiệu lực chứng cứ; xác thực bổ sung trước xuất dữ liệu nhạy cảm; phân tách nhiệm vụ với trường hợp phức tạp.

### 12.2. Quyền quá rộng hoặc dùng lại cho mục đích khác

Một quyền “xem tiến độ” bị tái sử dụng thành “xem mọi hồ sơ”, hoặc quyền nhận tài liệu được dùng để chấp nhận tiếp thị.

**Kiểm soát:** mô hình quyền theo **hành động + nhóm dữ liệu + mục đích + thời hạn**; chặn mặc định khi không có điều kiện phù hợp; kiểm tra quyền tại API và bộ xử lý nền.

### 12.3. Quyền đã hết hiệu lực nhưng phiên còn mở

Đường dẫn tải dữ liệu, token, kết nối đối tác hoặc tác vụ xuất file có thể tiếp tục hoạt động sau khi thu hồi.

**Kiểm soát:** kiểm tra trạng thái quyền tại thời điểm sử dụng, hạn sử dụng ngắn và khả năng thu hồi liên kết; xử lý các tác vụ đã xếp hàng và kiểm tra bản xuất còn lưu.

### 12.4. Xử lý yêu cầu liên quan đến trẻ em bằng quy tắc quá đơn giản

Ví dụ: hệ thống cấp toàn quyền xem mọi tin nhắn cho bất kỳ ai chọn vai trò “cha/mẹ” trong biểu mẫu.

**Kiểm soát:** phân loại loại dữ liệu, xác minh căn cứ theo ngữ cảnh, cân nhắc lợi ích và quyền của trẻ, cơ chế chuyển người phụ trách khi có xung đột hoặc thông tin nhạy cảm.

### 12.5. Rò rỉ từ hồ sơ chứng minh thẩm quyền

Bản chụp giấy tờ chứng minh quan hệ có thể chứa số định danh, địa chỉ và thông tin của người thứ ba.

**Kiểm soát:** cổng tải lên an toàn, giới hạn loại tài liệu, che phần không cần, phân quyền riêng, không đưa vào log/đính kèm email phổ biến, lịch xóa rõ ràng.

### 12.6. Nhầm lẫn người thực hiện và chủ thể dữ liệu trong nhật ký

Nếu log chỉ ghi “A tải dữ liệu” trong khi thực tế B thực hiện thay A, hệ thống không thể chứng minh ai đã nhận dữ liệu hoặc xử lý tranh chấp.

**Kiểm soát:** nhật ký lưu **actor, subject, action, resource scope, authority reference, time, decision** ở mức cần thiết; giữ bí mật nhật ký và xác định thời hạn lưu.

## 13. Khi nào cần đánh giá tác động quyền riêng tư?

Một chức năng ủy quyền đơn giản, phạm vi nhỏ vẫn cần quản lý rủi ro. Đặc biệt nên xem xét **đánh giá tác động quyền riêng tư** (PIA/DPIA theo khung áp dụng) khi hệ thống:

- Cho người đại diện xem hoặc xuất dữ liệu nhạy cảm, hồ sơ trẻ em hoặc nhiều dữ liệu liên kết.
- Cho phép nhiều cấp ủy quyền, ủy quyền lại hoặc kết nối đối tác.
- Cho phép đại diện thực hiện hành vi có tác động lớn như xóa tài khoản, thay đổi lựa chọn riêng tư hoặc đưa ra quyết định liên quan đến quyền lợi.
- Xác minh qua giấy tờ nhận dạng, sinh trắc học hoặc thông tin quan hệ cá nhân.
- Xử lý yêu cầu tại nhiều hệ thống/địa bàn, khó đồng bộ trạng thái thu hồi hoặc xóa.
- Có xung đột giữa nhiều người cùng khẳng định quyền đại diện hoặc rủi ro đối với cá nhân cần bảo vệ đặc biệt.

Một bản đánh giá hữu ích nên trả lời: mục đích và tính cần thiết; dữ liệu và người có liên quan; rủi ro giả mạo, tiết lộ, cưỡng ép và sử dụng vượt phạm vi; tác động có thể xảy ra; biện pháp giảm thiểu; chủ sở hữu rủi ro; cách theo dõi và điều kiện phát hành. Ngưỡng bắt buộc, thời hạn và thủ tục chính thức phụ thuộc quy định áp dụng.

**Đánh giá tác động không thay thế kiểm tra từng yêu cầu.** Một chức năng đã được chấp thuận ở cấp sản phẩm vẫn phải kiểm tra thẩm quyền cụ thể khi B yêu cầu dữ liệu của A.

## 14. Tình huống luyện tập

### Tình huống 1 — Người thân yêu cầu bản sao dữ liệu

Chị của học viên A liên hệ bộ phận hỗ trợ, nói A đang bận nên chị cần tải toàn bộ lịch sử học. Chị biết ngày sinh và email của A nhưng không cung cấp được căn cứ đại diện hay ủy quyền phù hợp.

**Câu hỏi:** Có nên gửi bản sao dữ liệu không?

**Gợi ý trả lời:** Chưa đủ căn cứ. Biết thông tin cá nhân của A và có quan hệ gia đình không chứng minh quyền nhận dữ liệu. Có thể hướng dẫn A trực tiếp thực hiện hoặc cấp ủy quyền hợp lệ, chọn cách xác minh cân xứng. Không tiết lộ dữ liệu trước khi kiểm tra.

### Tình huống 2 — Ủy quyền nhận chứng chỉ bị mở rộng

A ủy quyền B nhận chứng chỉ khóa X. B sau đó đề nghị xóa mọi lịch sử học của A và tắt thông báo riêng tư của A.

**Câu hỏi:** Ủy quyền ban đầu có đủ không?

**Gợi ý trả lời:** Không. Phạm vi “nhận chứng chỉ khóa X” không tự bao gồm quyền yêu cầu xóa dữ liệu hoặc thay đổi lựa chọn. Cần xem xét căn cứ và thẩm quyền riêng cho hành vi mới, cùng điều kiện áp dụng của từng quyền.

### Tình huống 3 — Quyền đại diện từng hợp lệ nhưng đã thay đổi

Một người giám hộ từng có quyền xem hồ sơ học tập. Sau thay đổi tình trạng pháp lý, người này vẫn đăng nhập vào cổng cũ và xuất dữ liệu của chủ thể.

**Câu hỏi:** Thiếu kiểm soát nào?

**Gợi ý trả lời:** Hệ thống chỉ kiểm tra tư cách tại thời điểm cấp quyền, chưa quản lý hiệu lực và trạng thái thay đổi. Cần cơ chế cập nhật, xác minh lại, chặn truy cập đã hết căn cứ, xử lý token/liên kết và ghi nhận sự cố nếu có.

### Tình huống 4 — Hỗ trợ thao tác khác với đại diện

Học viên C cần người D giúp điền biểu mẫu vì không quen công nghệ. D muốn nhận luôn bản sao mọi hồ sơ qua email cá nhân.

**Câu hỏi:** Từ vai trò hỗ trợ có thể suy ra quyền nhận dữ liệu không?

**Gợi ý trả lời:** Không. Có thể hỗ trợ C thao tác trong phạm vi được phép, nhưng việc gửi bản sao cho D là hoạt động tiết lộ dữ liệu riêng, cần căn cứ và phạm vi hợp lệ. Có thể ưu tiên gửi kết quả trực tiếp cho C qua kênh an toàn.

### Tình huống 5 — Đại diện trẻ em và dữ liệu của người thứ ba

Một phụ huynh có căn cứ phù hợp để nhận bản tổng kết học tập của trẻ, nhưng yêu cầu xuất cả nhóm trò chuyện có thông tin của nhiều học sinh khác.

**Câu hỏi:** Có thể trả toàn bộ tệp không?

**Gợi ý trả lời:** Không mặc định. Cần xác định phạm vi quyền đối với dữ liệu của trẻ và các giới hạn liên quan; thông tin của người khác phải được đánh giá và che/tách khi phù hợp. Bản tổng kết đáp ứng mục đích có thể là lựa chọn ít xâm lấn hơn.

## 15. Danh sách kiểm tra trước khi triển khai

Đối với một quy trình hoặc tính năng cho phép người khác hành động thay chủ thể dữ liệu, nhóm phát triển có thể dùng danh sách sau:

- [ ] Đã xác định rõ **actor** và **subject**, không nhập nhằng với chủ tài khoản hoặc người thanh toán.
- [ ] Đã phân biệt đại diện theo pháp luật, đại diện theo ủy quyền và người chỉ hỗ trợ thao tác.
- [ ] Có cách kiểm tra danh tính và căn cứ thẩm quyền theo mức rủi ro, không thu giấy tờ quá mức cần thiết.
- [ ] Quyền được mô tả theo **hành động, loại dữ liệu, mục đích, thời hạn và điều kiện**.
- [ ] Việc tiếp nhận quyền đại diện không tự động trở thành đồng ý cho mục đích xử lý khác.
- [ ] Có quy trình riêng cho trẻ em, trường hợp cần bảo vệ đặc biệt, tranh chấp thẩm quyền và hồ sơ nhiều chủ thể.
- [ ] Có kiểm tra phía máy chủ tại thời điểm hành động, có khả năng hết hạn, thu hồi và xác minh lại.
- [ ] Có cơ chế cung cấp kết quả an toàn, giới hạn bản xuất và che thông tin của người khác.
- [ ] Thông báo quyền riêng tư nêu rõ việc thu và sử dụng bằng chứng đại diện, quyền áp dụng và kênh liên hệ.
- [ ] Có lịch lưu giữ và xóa riêng cho chứng cứ, kết quả xử lý, nhật ký, bản xuất và bản sao lưu.
- [ ] Nhật ký đủ truy vết người thao tác, người được đại diện và căn cứ xử lý mà không chứa dữ liệu nhạy cảm không cần thiết.
- [ ] Đã đánh giá tác động quyền riêng tư ở mức phù hợp và xác định người chịu trách nhiệm xử lý ngoại lệ.

## 16. Ghi nhớ

**Người đại diện theo pháp luật** thực hiện hành vi trong phạm vi thẩm quyền được pháp luật công nhận; **người đại diện theo ủy quyền/người được ủy quyền** thực hiện những hành vi nằm trong ủy quyền hợp lệ. Người thân, nhân viên có quyền nghiệp vụ và người hỗ trợ thao tác không tự động có quyền đại diện cho chủ thể dữ liệu.

Muốn giải quyết đúng một yêu cầu, tổ chức phải kiểm tra **danh tính — căn cứ — phạm vi — hiệu lực**, rồi xét thêm **điều kiện pháp lý và quyền riêng tư** của hành động cụ thể. Cách tiếp cận **Privacy by Design** đòi hỏi giới hạn dữ liệu được cung cấp, minh bạch về quá trình xác minh, quản lý chia sẻ, xử lý thu hồi, lưu giữ và xóa cả hồ sơ ủy quyền.

**Bảo vệ quyền riêng tư vừa là cho phép chủ thể dữ liệu thực hiện quyền qua cơ chế đại diện phù hợp, vừa là ngăn người không có thẩm quyền sử dụng cơ chế đó để tiếp cận hoặc thay đổi dữ liệu của người khác.**
