# Đọc ma trận tính năng theo gói Cloud và phiên bản Data Center

Trong một nhóm phát triển phần mềm, quyết định dùng Bitbucket không dừng ở việc có thể tạo repository Git hoặc mở pull request (PR). Nhóm còn cần biết **tính năng nào được cung cấp, tính năng nào có thể bắt buộc thực thi, giới hạn sử dụng là bao nhiêu và những điều kiện kỹ thuật nào phải đáp ứng**. Đây là lý do cần đọc ma trận tính năng trước khi chọn gói, thiết kế quy trình review hoặc lên kế hoạch nâng cấp.

Bài học thuộc chương **Tổng quan** của `COLLABORATION_BITBUCKET`. Phạm vi là tổ chức cộng tác phát triển trên Bitbucket: workspace, repository Git, phân quyền, nhánh, PR, code review, merge checks, Bitbucket Pipelines, webhook, runner và bảo mật. Mục tiêu là biết **cách đọc và kiểm chứng ma trận**, không chỉ ghi nhớ tên các gói.

> **Mốc thông tin:** Các số liệu và ví dụ phiên bản trong bài được đối chiếu với tài liệu Atlassian tại **15/12/2026**. Gói dịch vụ Cloud, hạn mức, tính năng mới và vòng đời bản phát hành có thể thay đổi. Khi áp dụng thực tế, luôn kiểm tra lại tài liệu chính thức và tình trạng thuê bao/phiên bản của hệ thống.

## 1. Sau bài học, người học có thể làm gì?

- Phân biệt **Bitbucket Cloud Free / Standard / Premium** với **Bitbucket Data Center tự quản lý** và số phiên bản của Data Center.
- Giải thích đúng các ký hiệu `có`, `giới hạn`, `có điều kiện`, `chỉ khả dụng qua tích hợp` và `không hỗ trợ` trong một ma trận.
- Đọc hạn mức theo **workspace** thay vì mặc định hiểu là hạn mức mỗi repository hoặc mỗi người dùng.
- Phân biệt **cấu hình merge check để cảnh báo** với **cưỡng chế ngăn merge**, đồng thời nhận ra quyền quản trị và tích hợp còn cần thiết.
- So khớp yêu cầu vận hành, CI/CD và bảo mật với gói Cloud hoặc phiên bản Data Center thích hợp; dẫn được bằng chứng nguồn cho kết luận.

## 2. Hiểu ba trục của ma trận

### 2.1. Cloud: so sánh theo gói thuê bao

Bitbucket Cloud do Atlassian vận hành. Ba gói trong bảng giá Bitbucket là **Free**, **Standard** và **Premium**. Các gói cùng cung cấp Git, repository, PR và nhiều khả năng cộng tác; sự khác nhau nằm ở hạn mức, quyền quản trị, tính năng kiểm soát nâng cao và mức hỗ trợ. Các giới hạn ở thời điểm đối chiếu được ghi tại [bảng giá Bitbucket][pricing].

Khi đọc một dòng trong bảng giá, hỏi lần lượt:

1. **Đối tượng nào** được tính: người dùng, workspace, repository, build, PR hay môi trường triển khai?
2. Dòng đó nói **có chức năng**, **được dùng bao nhiêu**, hay **có thể cưỡng chế chính sách**?
3. Có ghi chú như `Premium`, `requires Atlassian Guard`, hoặc điều kiện cấu hình khác không?
4. Chức năng được cấp trong gói đã **được bật và cấu hình** trong workspace/repository chưa?

### 2.2. Data Center: so sánh theo giấy phép, phiên bản và hạ tầng

Bitbucket Data Center là sản phẩm Git tự quản lý (self-managed). Tổ chức vận hành máy chủ, cơ sở dữ liệu, lưu trữ, cập nhật bảo mật, sao lưu và các tích hợp CI/CD. Việc đánh giá một chức năng Data Center phải gắn với **phiên bản đang chạy**, **giấy phép**, **cấu hình** và đôi khi cả **phiên bản ứng dụng tích hợp**. Chẳng hạn, tính năng xuất hiện ở bản 11.0 không có nghĩa hệ thống 9.x đang chạy đã hỗ trợ nó.

Đặc biệt, **Free / Standard / Premium không phải tên các phiên bản Data Center**, và **11.0 không phải tên gói Cloud**. Không ghép hai trục này vào một cột `Bitbucket` chung rồi kết luận một tính năng có trên mọi cách triển khai.

### 2.3. Năm trạng thái nên dùng khi tự lập ma trận

| Trạng thái | Ý nghĩa | Cần kiểm chứng tiếp |
|---|---|---|
| **Có** | Nhà cung cấp liệt kê chức năng trong phạm vi đang xem | Quyền truy cập, cấu hình và giới hạn |
| **Có, giới hạn** | Có chức năng nhưng bị ràng buộc bởi quota hoặc số lượng | Đơn vị tính, chu kỳ tính, mức sử dụng hiện tại |
| **Có điều kiện** | Phải có gói, quyền, ứng dụng bổ sung hoặc bản tương thích | Tên điều kiện và nơi kiểm tra |
| **Qua tích hợp** | Cần một sản phẩm hoặc hệ thống ngoài để hoàn thành luồng | Tương thích, chi phí và vận hành tích hợp |
| **Không có trong phạm vi này** | Không được cung cấp như chức năng của đúng gói/phiên bản đang xét | Có giải pháp khác hay nâng cấp phù hợp không |

Đối với thông tin chưa được xác nhận, ghi **`Chưa xác minh`**, không tự chuyển thành `Không có`.

## 3. Đọc ma trận tính năng của Bitbucket Cloud

Ma trận dưới đây là **ảnh chụp thông tin công bố tại 15/12/2026**, không thay thế bảng giá trực tuyến. Các cột mô tả gói của **một workspace**, không phải các phiên bản phần mềm cài trên máy chủ.

| Tính năng / hạn mức | Free | Standard | Premium |
|---|---|---|---|
| Số người dùng | Tối đa **5** | Không giới hạn theo dòng user limit | Không giới hạn theo dòng user limit |
| Repository riêng tư | Không giới hạn số lượng | Không giới hạn số lượng | Không giới hạn số lượng |
| PR và người review PR | Có; không giới hạn số reviewer | Có; không giới hạn số reviewer | Có; không giới hạn số reviewer |
| Tích hợp Jira | Có | Có | Có |
| Bitbucket Pipelines | Có | Có | Có |
| Build minutes đi kèm mỗi tháng | **50 phút** | **2.500 phút** | **3.500 phút** |
| Dung lượng Git LFS đi kèm | **1 GB** | **5 GB** | **10 GB** |
| Số môi trường deployment được liệt kê | **10** | **100** | **100** |
| Code Insights integrations | **3** | **3** | **Không giới hạn** |
| Merge checks để khuyến nghị/cảnh báo | Có | Có | Có |
| **Enforced merge checks** ngăn merge khi chưa đạt | Không | Không | **Có** |
| IP allowlisting cho nội dung riêng tư | Không | Không | **Có** |
| Bắt buộc xác minh hai bước cho truy cập riêng tư | Không | Không | **Có** |
| Deployment permissions nâng cao | Không | Không | **Có** |
| Token truy cập cấp repository | Có | Có | Có |
| Token cấp project / workspace | Không | Không | **Có** |
| Dynamic CI/CD pipelines (theo bảng giá) | Không | Không | **Có** |
| SSO và audit logs qua Atlassian Guard | **Cần thuê bao Guard phù hợp** | **Cần thuê bao Guard phù hợp** | **Cần thuê bao Guard phù hợp** |

Nguồn: [Atlassian – Compare plans][pricing], [Atlassian – Merge checks][cloud-merge], [Atlassian – Access tokens][tokens]. Hạn mức Pipelines và LFS cần xem thêm [Pipelines limitations][pipelines-limits].

**Cách diễn giải đúng bốn dòng thường bị hiểu sai:**

- **Không giới hạn repository** không có nghĩa số build minutes hoặc dung lượng Git LFS vô hạn. Các mức 50 / 2.500 / 3.500 phút và 1 / 5 / 10 GB là hạn mức được chia sẻ trong **workspace**; cần xem quy tắc cộng thêm/chi phí vượt mức nếu nhu cầu lớn.
- **Không giới hạn reviewer** có nghĩa có thể mời nhiều người review. Dòng này **không tự tạo quy tắc bắt buộc ít nhất hai approval**; yêu cầu review phải được cấu hình riêng và mức cưỡng chế phụ thuộc gói.
- **Merge checks có sẵn** không đồng nghĩa **merge luôn bị chặn**. Trên Cloud Free/Standard, các check chưa đạt có thể hiện cảnh báo nhưng người có quyền vẫn có thể merge; Cloud Premium cho phép bật tùy chọn ngăn merge khi check chưa hoàn tất [theo tài liệu][cloud-merge].
- **Có xác minh hai bước (2SV)** khác với **quản trị viên bắt buộc tất cả người truy cập nội dung riêng tư phải dùng 2SV**. Quyền cưỡng chế này nằm trong nhóm Premium; không kết luận mọi khả năng quản lý danh tính đều tự động đi kèm Premium.

### Ví dụ: đọc kết quả merge check trên cùng một PR

Giả sử PR `feature/payment` → `main` cần ít nhất hai approval, không còn task mở và một build thành công:

| Kết quả của PR | Cloud Standard | Cloud Premium đã bật cưỡng chế |
|---|---|---|
| Đủ approval, task đóng, build xanh | Có thể merge nếu quyền và quy tắc khác cho phép | Có thể merge nếu quyền và quy tắc khác cho phép |
| Mới một approval, còn một task | Check báo chưa đạt; người có quyền **vẫn có thể merge** | **Ngăn merge** cho tới khi điều kiện được đáp ứng |
| Build thất bại | Cảnh báo check chưa đạt | **Ngăn merge** nếu đã cấu hình check tương ứng |

Điểm cần kiểm tra thực tế là **trạng thái check** *và* **chính sách khi check không đạt**, không chỉ sự hiện diện của một công tắc tên `merge checks`. Cũng phải xem quyền merge và branch permissions áp dụng cho nhánh `main`.

### Pipelines, runner và webhook nằm ở đâu trong ma trận?

**Bitbucket Pipelines** là dịch vụ CI/CD của **Cloud**; các gói đều có khả năng tạo luồng build, test, deploy qua `bitbucket-pipelines.yml`, với hạn mức khác nhau. Ví dụ cấu hình tối giản cho một repository Cloud:

```yaml
# bitbucket-pipelines.yml - minh họa CI trên Bitbucket Cloud
image: atlassian/default-image:4

pipelines:
  pull-requests:
    '**':
      - step:
          name: Kiem tra pull request
          script:
            - echo "Thay bang lenh build va test cua du an"
```

**Self-hosted runner** cho phép bước Pipelines chạy trên hạ tầng của nhóm nhưng vẫn là **runner do Bitbucket Cloud Pipelines điều phối**; nó không biến repository Cloud thành Bitbucket Data Center. Trong file YAML, bước dùng runner có khai báo `runs-on` và nhãn runner đã đăng ký. Theo tài liệu quản lý gói, các bước chạy trên self-hosted runner không tính vào build minutes do Atlassian cung cấp, nhưng vẫn cần kiểm tra điều kiện runner, hàng đợi, khả năng song song, tài nguyên và các hạn mức khác [runner][runner-docs], [billing][billing].

**Webhook** là cơ chế phát sự kiện để hệ thống khác (chẳng hạn Jenkins, công cụ chat, dịch vụ kiểm thử) phản ứng khi có push hoặc PR. Có webhook **không đồng nghĩa** Bitbucket tự chạy được mọi loại CI. Với Cloud và Data Center, cấu hình endpoint, sự kiện và trường payload có thể khác nhau; ví dụ Cloud dùng account ID thay cho một số trường username trong payload vì lý do quyền riêng tư [so sánh quản trị][cloud-dc-diff].

## 4. Đọc ma trận theo phiên bản Bitbucket Data Center

Đối với Data Center, hãy lập hàng theo **chức năng cần sử dụng** và cột theo **phiên bản đang vận hành / phiên bản định nâng cấp**. Không suy luận rằng tính năng vừa xuất hiện trong release notes mới sẽ tồn tại trên phiên bản cũ. Một số mốc minh họa:

| Mốc phiên bản | Điểm cần chú ý khi đọc ma trận | Hành động của người đánh giá |
|---|---|---|
| **8.14 (2023)** | Bổ sung **Code owners** cho Data Center; 8.14.x cũng là nhánh phát hành tính năng cuối hỗ trợ giấy phép **Server** cũ | Không đánh đồng Server với Data Center; kiểm tra phiên bản và giấy phép cụ thể |
| **9.0 (23/07/2024)** | Cho phép dùng **reviewer groups** làm code owners, cùng các thay đổi nền tảng và bảo mật | Kiểm tra khả năng tương thích app/Java trước khi nâng cấp |
| **10.2 (03/03/2026)** | Được Atlassian ghi là **Long Term Support (LTS) release** | Đối chiếu chính sách hỗ trợ và yêu cầu ổn định dài hạn |
| **11.0 (08/12/2026)** | Platform release có **Mesh import/export**, chuyển sang nền tảng Data Center 9 và yêu cầu **Java 25** | Đọc upgrade matrix; thử nghiệm plugin và hệ thống phụ thuộc trước khi nâng cấp |

Nguồn: [release notes 8.14][dc-814], [release notes 9.0][dc-90], [danh sách bản phát hành][dc-release], [release notes 11.0][dc-110]. Đây là ví dụ về **mốc tính năng và yêu cầu nâng cấp**, không phải danh sách đầy đủ chức năng của từng nhánh.

### Ma trận Cloud và Data Center không phải đối chiếu một-một

| Nhu cầu | Trong Bitbucket Cloud | Trong Bitbucket Data Center |
|---|---|---|
| Git repository, branch, PR và review | Tính năng cốt lõi trên Free / Standard / Premium | Tính năng cốt lõi; kiểm tra phiên bản và phân quyền |
| Cưỡng chế quy tắc merge | Chú ý phân biệt check với **enforcement của Premium** | Có merge checks/required builds; cấu hình và tích hợp cụ thể phụ thuộc phiên bản/giấy phép |
| CI/CD | **Bitbucket Pipelines** với quota của workspace; có thể dùng runner tự quản lý | Thường kết nối **Bamboo, Jenkins hoặc CI bên ngoài**; không coi `bitbucket-pipelines.yml` là tính năng CI tích hợp tương đương của Data Center |
| Webhook, API và tích hợp Jira | API / webhook của Cloud, xác thực và payload theo mô hình Cloud | API / webhook và tích hợp theo bản Data Center; phải kiểm tra API/version riêng |
| Quản trị hạ tầng | Atlassian vận hành dịch vụ và nâng cấp | Tổ chức chịu trách nhiệm triển khai, cập nhật, hiệu năng, sao lưu và phục hồi |
| Mở rộng theo địa lý | Theo khả năng dịch vụ Cloud và mạng kết nối | Có khả năng **Smart Mirroring** cho Data Center; cần cấu hình, vận hành và kiểm tra phiên bản |
| Phân quyền và danh tính | Quyền cấp workspace/project/repository; Guard hoặc Premium có thể liên quan các chính sách nâng cao | Quyền project/repository/branch và cấu hình hệ thống; tích hợp thư mục người dùng theo kiến trúc tự quản lý |

Ở Data Center, **required builds** là ví dụ tiêu biểu cho chữ `có điều kiện`: Bitbucket có chức năng đặt điều kiện build cần thành công trước khi merge, nhưng phải có CI thích hợp gửi trạng thái build; tài liệu yêu cầu Bamboo 7.1+ hoặc phiên bản plugin tích hợp tương thích [merge checks Data Center][dc-merge]. Tương tự, Smart Mirroring là khả năng của Data Center, song phải triển khai mirror và cấu hình hạ tầng chứ không tự xuất hiện khi nâng giấy phép [Data Center][dc-product].

### Vòng đời Data Center: kiểm tra đúng sản phẩm

Atlassian công bố lộ trình kết thúc vòng đời năm 2029 cho **một số** sản phẩm Data Center. **Bitbucket Data Center và Bamboo Data Center là ngoại lệ**: theo thông báo của Atlassian, hai sản phẩm này **không kết thúc vòng đời vào 28/03/2029**; khách hàng hiện hữu có định hướng **Bitbucket Hybrid License** để tiếp tục môi trường tự quản lý và kết hợp Cloud [thông báo chính thức][dc-eol]. Vì vậy, không dùng một dòng tin chung `Data Center EOL 2029` để kết luận Bitbucket Data Center sẽ ngừng hoạt động vào ngày đó. Khi lập kế hoạch dài hạn vẫn phải xác minh điều kiện mua/đổi giấy phép, phiên bản được hỗ trợ và yêu cầu tổ chức với Atlassian.

## 5. Cách kiểm chứng một tính năng trước khi chọn gói hoặc nâng cấp

Một ma trận ra quyết định nên là **tài liệu có bằng chứng**, không chỉ là bảng dấu tích. Làm theo quy trình:

1. **Chuyển nhu cầu thành điều kiện kiểm thử được.** Thay `cần bảo mật tốt` bằng `nhân viên ngoài dải IP công ty không được clone repository riêng tư`; thay `cần code review` bằng `PR vào main phải có hai approval và build xanh thì mới merge`.
2. **Xác định môi trường cụ thể.** Với Cloud, ghi gói đang dùng và workspace. Với Data Center, ghi bản đang chạy (chẳng hạn `10.2.x`), loại giấy phép, cấu hình chính và CI/Marketplace apps liên quan.
3. **Tìm tài liệu cùng ngữ cảnh.** Tra đúng trang bảng giá Cloud, hướng dẫn chức năng Cloud, hoặc **tài liệu Data Center có chỉ rõ số phiên bản**. Ghi ngày kiểm tra và URL. Với thay đổi phiên bản, xem release notes và upgrade matrix.
4. **Phân biệt khả dụng, cưỡng chế và quota.** Ví dụ `merge checks có` chưa chứng minh được `chặn merge`; `Pipelines có` chưa chứng minh đủ phút chạy.
5. **Đối chiếu phạm vi quyền.** Có quyền quản trị workspace, repository, project hoặc quyền trên nhánh đích không? Chính sách áp dụng toàn workspace hay từng repository? Có add-on, Guard, token hoặc runner bắt buộc không?
6. **Thử trên repository hoặc môi trường thử nghiệm được phép dùng.** Với merge check, thử một PR chưa đủ điều kiện; với webhook, thử event và payload; với Data Center, kiểm tra app trong môi trường staging trước nâng cấp.
7. **Ghi quyết định và điều kiện còn mở.** Chọn phương án đáp ứng yêu cầu bắt buộc, dự trù chi phí/quota và viết rõ các mục `chưa xác minh` cần người quản trị xác nhận.

Có thể hình dung luồng quyết định như sau:

```mermaid
flowchart TD
    A["Yêu cầu cụ thể của nhóm"] --> B{"Cloud hay Data Center?"}
    B -->|Cloud| C["Xác định workspace và Free / Standard / Premium"]
    B -->|Data Center| D["Xác định giấy phép, phiên bản, plugin và CI"]
    C --> E["Kiểm tra tài liệu chính thức đúng phạm vi"]
    D --> E
    E --> F{"Tính năng, cưỡng chế và hạn mức đều đáp ứng?"}
    F -->|Chưa rõ| G["Thử nghiệm và xác minh điều kiện còn thiếu"]
    G --> F
    F -->|Có| H["Ghi quyết định kèm nguồn và ngày kiểm tra"]
    F -->|Không| I["Xem gói, phiên bản hoặc giải pháp tích hợp khác"]
    I --> E
```

### Mẫu ma trận dùng trong dự án

| Yêu cầu đo được | Phạm vi đánh giá | Kết quả | Bằng chứng cần lưu |
|---|---|---|---|
| PR vào `main` không thể merge khi thiếu hai approval | Cloud Standard | **Không đáp ứng phần cưỡng chế** | Tài liệu merge checks; kết quả PR thử |
| PR vào `main` phải đạt hai approval và build xanh | Cloud Premium | **Có điều kiện**: admin cấu hình check và bật ngăn merge | Gói, branch policy, ảnh/nhật ký PR thử |
| Mỗi tháng cần 1.800 phút build do Atlassian chạy | Cloud Standard | **Trong hạn mức công bố** 2.500 phút/tháng, nếu tổng workspace không vượt mức | Bảng giá, số phút sử dụng thực tế |
| Code owners trên Bitbucket Data Center 8.13 | Data Center 8.13 | **Chưa có tính năng tích hợp công bố ở 8.14**; cần xem nâng cấp | Release notes 8.14 và phiên bản instance |
| Đưa chức năng Data Center 11.0 vào sản xuất | Data Center từ bản cũ lên 11.0 | **Có điều kiện**: Java 25 và app tương thích | Release notes 11.0, upgrade matrix và kết quả staging |

Mẫu này quan trọng vì cùng một ô `Có` có thể che mất yêu cầu cấu hình hoặc vận hành; ghi bằng chứng làm cho quyết định có thể được kiểm tra lại.

## 6. Ba tình huống thực tế

### Tình huống A: nhóm khởi nghiệp bốn người

Nhóm có bốn lập trình viên, các repository đều riêng tư, cần Jira và PR, ước tính **70 phút Pipelines do Atlassian chạy/tháng**, khoảng **2 GB Git LFS**.

- Free đáp ứng số người dùng, repository, Jira và PR nhưng **không đủ** hạn mức công bố: chỉ 50 phút build và 1 GB LFS.
- Standard đáp ứng hai hạn mức ví dụ (2.500 phút, 5 GB) nếu đây là **tổng mức sử dụng của workspace**. Cần kiểm tra mức sử dụng chung, không chỉ một repository.
- Nếu sau này quy định bắt buộc **không ai được merge PR khi build đỏ**, yêu cầu đó đổi kết luận: phải xét enforcement của Premium hoặc thiết kế kiểm soát ngoài.

**Bài học:** Chọn gói theo dòng hạn mức và tiêu chí bắt buộc, không chỉ theo số thành viên.

### Tình huống B: nhóm sản phẩm 40 người, nhánh phát hành có kiểm soát

Tổ chức muốn mọi PR vào `release/*` phải được review, build thành công, **tự động chặn merge** khi thiếu điều kiện; người truy cập nội dung riêng tư phải dùng 2SV và kết nối từ dải IP được phép.

- Cloud Free không đáp ứng yêu cầu số người dùng. Standard có repository/PR/Pipelines nhưng **không có** các cơ chế cưỡng chế merge, IP allowlisting và bắt buộc 2SV theo ma trận ở trên.
- **Cloud Premium** là gói Cloud cần đưa vào phương án đánh giá vì cung cấp các chức năng kiểm soát nêu trên.
- Việc mua gói chưa hoàn thành kiểm soát: quản trị viên còn phải **bật các chính sách** cho workspace/nhánh phù hợp, kiểm thử PR không đạt yêu cầu, và xem các nhu cầu SSO/audit có cần **Atlassian Guard** hay không.

**Bài học:** Khả năng có trong gói khác với trạng thái kiểm soát đã có hiệu lực.

### Tình huống C: công ty đang chạy Data Center 8.13

Nhóm yêu cầu tự động gán reviewer theo **code owners**, đồng thời muốn đánh giá việc lên **11.0**.

- Theo release notes, code owners được giới thiệu ở **Data Center 8.14**; nhóm phải xác minh bản cài 8.13 thực tế và lập phương án nâng cấp phù hợp thay vì đánh dấu ngay `đã có`.
- Bản **9.0** bổ sung khả năng dùng reviewer groups làm code owners; **10.2** là mốc LTS; **11.0** thêm chức năng Mesh import/export nhưng có thay đổi nền tảng.
- Với 11.0, **Java 25** và **tính tương thích plugin** là điều kiện nâng cấp rõ ràng; cần đọc upgrade matrix và thử trên staging trước khi chọn thời điểm triển khai.
- Nếu công ty dùng Jenkins/Bamboo, phải tiếp tục kiểm tra tích hợp build-status/webhook tương thích với phiên bản mới. Việc Data Center có repository Git không làm cho YAML Bitbucket Pipelines của Cloud tự chạy trên server nội bộ.

**Bài học:** Ma trận Data Center phải có cột **phiên bản, phụ thuộc và công việc nâng cấp**, không chỉ một dấu tích cho toàn bộ dòng sản phẩm.

## 7. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu chính xác |
|---|---|
| `Mọi gói Cloud đều có merge checks nên đều chặn merge.` | Cloud Free/Standard có thể cảnh báo; chức năng cưỡng chế là của Premium và cần được bật. |
| `Không giới hạn repository nghĩa là dùng CI/CD bao nhiêu cũng được.` | Build minutes, Git LFS và các hạn mức khác được tính riêng; cần kiểm tra đơn vị tính và mức sử dụng workspace. |
| `Runner tự quản lý đồng nghĩa đang dùng Bitbucket Data Center.` | Self-hosted runner vẫn có thể là thành phần của **Cloud Pipelines**; vị trí chạy build không quyết định nơi lưu repository. |
| `Bật Premium là có SSO và audit không cần gì nữa.` | Phải xem yêu cầu/thuê bao **Atlassian Guard** và cấu hình danh tính cụ thể. |
| `Code owners có ở Bitbucket nên chắc chắn bản Data Center nào cũng có.` | Phải tra release notes/phiên bản; 8.14 là mốc giới thiệu code owners của Data Center. |
| `Data Center EOL năm 2029 nghĩa là Bitbucket Data Center chắc chắn EOL.` | **Bitbucket và Bamboo được Atlassian nêu là ngoại lệ**; cần đọc thông báo đúng sản phẩm và điều kiện Hybrid License. |
| `Có webhook nghĩa là có sẵn một pipeline build.` | Webhook chuyển sự kiện; bộ máy CI phải tồn tại và được tích hợp, bảo mật, vận hành riêng. |

## 8. Tự thực hành

**Bài tập 1.** Workspace Cloud có 5 thành viên, mỗi tháng cần 600 phút build do Atlassian chạy. Có thể chọn Free chỉ vì số thành viên nằm trong giới hạn không? Hãy chỉ ra hai dòng của ma trận phải đọc.

**Bài tập 2.** Trưởng nhóm yêu cầu `mọi PR vào main bị chặn nếu còn task hoặc build chưa xanh`. Bạn đang dùng Standard. Dấu tích `merge checks` trong bảng có đủ làm bằng chứng hoàn thành yêu cầu không? Bạn sẽ thử nghiệm điều gì?

**Bài tập 3.** Một nhóm đang chạy Data Center 10.2 LTS muốn lên 11.0 và có nhiều plugin tự viết. Hãy liệt kê những điều kiện phải thêm vào bảng đánh giá trước khi nâng cấp.

**Gợi ý đối chiếu:**

1. **Không.** Số thành viên đáp ứng Free nhưng **600 > 50** phút/tháng; xem dòng user limit **và** build minutes. Standard có 2.500 phút đi kèm, nhưng vẫn phải tính tổng workspace.
2. **Không.** Standard có check để cảnh báo nhưng không cung cấp cưỡng chế ngăn merge như Premium. Thử một PR vào `main` với task chưa hoàn tất/build lỗi và kiểm tra người có quyền có merge được không; xác minh nhánh và chính sách được áp dụng.
3. Kiểm tra **release notes và upgrade matrix 11.0**, Java 25, phiên bản Java đang chạy, tính tương thích Marketplace/in-house plugins, thay đổi API/nền tảng, CI/webhook, phương án staging, sao lưu và khôi phục khi có sự cố.

Trước khi chốt bất kỳ lựa chọn nào, tự trả lời: **đúng sản phẩm chưa, đúng gói/phiên bản chưa, đúng phạm vi và đơn vị hạn mức chưa, chính sách có được cưỡng chế thực sự không, và nguồn đã đủ mới chưa?**

## 9. Tài liệu chính thức để kiểm tra lại

Những liên kết dưới đây là nguồn ưu tiên khi cần cập nhật ma trận cho một dự án:

1. [Bitbucket – Pricing / Compare plans][pricing]: Free, Standard, Premium, các hạn mức và tính năng theo gói.
2. [Bitbucket Cloud – Suggest or require checks before a merge][cloud-merge]: phân biệt check khuyến nghị với chặn merge.
3. [Bitbucket Cloud – Limitations of Bitbucket Pipelines][pipelines-limits]: quota và các giới hạn CI/CD.
4. [Bitbucket Cloud – Access tokens][tokens], [Runners][runner-docs] và [Manage your plan and billing][billing]: phạm vi token, runner và tính usage.
5. [Differences administering Bitbucket Data Center and Cloud][cloud-dc-diff]: các hành vi khác nhau khi chuyển mô hình triển khai.
6. [Bitbucket Data Center – Release notes][dc-release], [8.14][dc-814], [9.0][dc-90], [11.0][dc-110]: so sánh theo mốc phiên bản và các điều kiện nâng cấp.
7. [Bitbucket Data Center – Checks for merging pull requests][dc-merge] và [Data Center product overview][dc-product]: merge checks, required builds và mở rộng hệ thống.
8. [Atlassian – Data Center End of Life][dc-eol]: xác minh ngoại lệ Bitbucket/Bamboo và lộ trình giấy phép.

[pricing]: https://bitbucket.org/product/pricing
[cloud-merge]: https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/
[pipelines-limits]: https://support.atlassian.com/bitbucket-cloud/docs/limitations-of-bitbucket-pipelines/
[tokens]: https://support.atlassian.com/bitbucket-cloud/docs/access-tokens/
[runner-docs]: https://support.atlassian.com/bitbucket-cloud/docs/runners/
[billing]: https://support.atlassian.com/bitbucket-cloud/docs/manage-your-plan-and-billing/
[cloud-dc-diff]: https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/
[dc-release]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html
[dc-814]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-and-server-8-14-release-notes-1252331880.html
[dc-90]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-9-0-release-notes-1369277827.html
[dc-110]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-11-0-release-notes-1904149891.html
[dc-merge]: https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-overview-776640039.html
[dc-product]: https://www.atlassian.com/software/bitbucket/enterprise/data-center
[dc-eol]: https://www.atlassian.com/licensing/data-center-end-of-life
