# Chính sách kiểm soát trong Resource Directory

## 1. Mục tiêu và bối cảnh

Khi tổ chức vận hành nhiều tài khoản trên **Alibaba Cloud**, từng nhóm phát triển có thể quản lý riêng VPC, ECS, OSS, ApsaraDB RDS, ACK, Function Compute và các dịch vụ khác. Nếu chỉ dựa vào chính sách quyền bên trong từng tài khoản, một quản trị viên dự án có thể vô tình được cấp quyền xóa cấu hình ghi log, thay đổi những quyền nhạy cảm hoặc tạo tài nguyên vượt ngoài quy định của doanh nghiệp.

**Resource Directory** cung cấp cây tổ chức tài khoản (management account, Root folder, folder và member account). Trong cây đó, **Control Policy** là cơ chế áp dụng những giới hạn quyền tập trung cho RAM user/role thuộc các member account. Đây là phần quan trọng của quản trị tài nguyên trong module **CLOUD_PROVIDERS_ALIBABA**: xây dựng và vận hành ứng dụng Alibaba Cloud với hạ tầng an toàn, có khả năng mở rộng, giám sát được và kiểm soát chi phí.

Sau bài này, bạn sẽ có thể:

- Phân biệt **Control Policy** với chính sách cấp quyền **RAM** và các cơ chế kiểm tra cấu hình.
- Hiểu cách policy kế thừa từ Root/folder xuống member và cách một yêu cầu được đánh giá.
- Đọc và xây dựng policy JSON dùng **Allow**, **Deny**, **Action**, **Resource** và **Condition**.
- Thiết kế guardrail cho production, development và đơn vị nghiệp vụ mà không khóa nhầm workload.
- Thực hành tạo, gắn, xác minh và khôi phục một Control Policy ở phạm vi thử nghiệm.
- Nhận biết giới hạn bảo vệ, sự khác biệt giữa principal thường, owner/root account và service-linked role.

**Phạm vi bài:** tập trung vào Control Policy trong Resource Directory. Quản trị tổ chức, quyền RAM, audit và quản lý chi phí được giải thích ở mức cần thiết để dùng Control Policy đúng cách. Các ví dụ JSON dành cho học tập và phải được kiểm tra bằng tài liệu/console hiện hành trước khi dùng trên production.

## 2. Tại sao doanh nghiệp cần Control Policy?

Giả sử doanh nghiệp có ba nhóm triển khai: ứng dụng thương mại điện tử, phân tích dữ liệu và nền tảng dùng chung. Mỗi nhóm có member account riêng, và nhóm dự án cần quyền rộng để tạo máy chủ, bucket, database. Trong khi đó, nhóm bảo mật muốn giữ nguyên ActionTrail, hạn chế cấp quyền RAM và chặn một số dịch vụ ở môi trường thử nghiệm.

Nếu áp đặt bằng RAM policy đơn lẻ, người quản trị từng tài khoản phải duy trì nhiều bản policy giống nhau; khi tài khoản hoặc RAM role mới xuất hiện, chính sách có thể bị thiếu. Nếu người dùng được cấp một RAM policy quá rộng, nguyên tắc kiểm soát tập trung cũng khó bảo đảm. Control Policy cho phép quản trị viên đặt **ranh giới tối đa** tại cấp folder hoặc member: bất kể RAM policy của dự án cấp thêm quyền gì, lời gọi thuộc phạm vi **Deny** của Control Policy vẫn bị từ chối.

Ví dụ cây tài khoản:

~~~mermaid
flowchart TD
    M["Management account: quản trị Resource Directory"]
    M --> ROOT["Root folder"]
    ROOT --> SEC["Folder: Security"]
    ROOT --> PROD["Folder: Production"]
    ROOT --> DEV["Folder: Sandbox"]
    SEC --> LOG["Member: audit-account"]
    PROD --> SHOP["Member: shop-prod"]
    PROD --> DATA["Member: analytics-prod"]
    DEV --> TEST["Member: shop-dev"]
    ROOT -. "Guardrail chung được kế thừa" .-> SHOP
    DEV -. "Guardrail Sandbox bổ sung" .-> TEST
~~~

Sơ đồ biểu thị ý tưởng tổ chức: management account quản lý cây nhưng **không phải member trong Root folder**. Ví dụ có thể đặt policy ngăn dừng ghi ActionTrail tại Root folder, và policy hạn chế tạo một số loại kết nối Internet tại folder Sandbox. Account **shop-dev** chịu cả hai lớp; account **shop-prod** chỉ chịu lớp chung và các policy riêng khác nếu có.

Control Policy hữu ích cho:

| Nhu cầu quản trị | Guardrail có thể xem xét | Cơ chế bổ sung |
| --- | --- | --- |
| Giữ khả năng điều tra sự cố | Hạn chế cập nhật, xóa, dừng ActionTrail | ActionTrail, lưu log tập trung, bảo vệ nơi lưu log |
| Phân tách môi trường | Hạn chế một số API tạo tài nguyên công khai ở Sandbox | Thiết kế VPC, network policy, RAM |
| Giữ quyền quản trị danh tính | Chặn thay đổi RAM role hoặc policy nhạy cảm | RAM least privilege, phê duyệt quyền, CloudSSO |
| Giới hạn sản phẩm sử dụng | Thiết kế allowlist dịch vụ phù hợp | Quy trình kiến trúc, catalogue dịch vụ, budget |
| Kiểm soát chia sẻ tài nguyên | Hạn chế tạo chia sẻ ngoài tổ chức khi API hỗ trợ | Resource Sharing, kiểm toán chia sẻ |
| Giám sát và chi phí | Chặn một số thao tác làm vô hiệu hóa giám sát hoặc mua loại tài nguyên không cho phép | CloudMonitor, ngân sách, cảnh báo chi phí |

Control Policy **không tự cấu hình** tài nguyên bảo mật, **không phát hiện** mọi thay đổi sai chuẩn và **không đặt hạn mức tiền** như một hệ thống billing. Kết hợp nó với RAM, ActionTrail, Cloud Config hoặc công cụ kiểm tra cấu hình, cơ chế giám sát và quy trình vận hành.

## 3. Resource Directory và phạm vi áp dụng chính sách

Các thành phần cần phân biệt:

| Thành phần | Ý nghĩa | Mối quan hệ với Control Policy |
| --- | --- | --- |
| **Management account** | Tài khoản quản lý Resource Directory, folder và member | Điều phối policy; principal trong account này không bị ràng buộc bởi Control Policy của directory |
| **Root folder** | Điểm gốc của cây thư mục tổ chức | Policy gắn ở đây ảnh hưởng đến member trong các folder con |
| **Folder** | Đơn vị tổ chức theo môi trường, dự án hoặc bộ phận | Policy gắn vào folder được kế thừa bởi folder/member phía dưới |
| **Member account** | Tài khoản chứa tài nguyên và principal thực thi workload | Policy gắn trực tiếp vào member và kế thừa từ tổ tiên cùng có hiệu lực |
| **RAM user / RAM role** | Principal thực hiện API trong member account | Phải qua kiểm tra Control Policy, sau đó mới xét quyền RAM liên quan |
| **Chủ sở hữu/root user của member** | Danh tính chủ của tài khoản thành viên | Không thuộc phạm vi Control Policy; cần biện pháp quản trị tài khoản riêng |
| **Service-linked role** | Vai trò được quản lý cho tích hợp của dịch vụ Alibaba Cloud | Không chịu Control Policy; khác với những service role thông thường có thể bị tác động |

Alibaba Cloud phân biệt **resource account** (member tạo bên trong Resource Directory, tài khoản root user bị vô hiệu hóa) và **cloud account** (tài khoản có sẵn được mời tham gia). Việc chọn loại member phù hợp giúp giảm nguy cơ truy cập bỏ qua guardrail qua root user, nhưng vẫn phải thiết kế quyền và kiểm soát khôi phục tài khoản.

**Điểm hay bị hiểu sai:** Control Policy không ràng buộc tất cả danh tính trong toàn bộ Alibaba Cloud. Với các ngoại lệ ở bảng trên, không được tuyên bố rằng nó đủ để ngăn mọi hành động rủi ro.

## 4. Control Policy khác RAM policy ở đâu?

**RAM policy** dùng để cấp hoặc từ chối quyền của một principal trong tài khoản, có thể kèm điều kiện theo tài nguyên. **Control Policy** định ra quyền tối đa mà các RAM principal thuộc member có thể sử dụng theo đơn vị tổ chức.

| Tiêu chí | Control Policy (Resource Directory) | RAM permission policy |
| --- | --- | --- |
| Nơi quản lý | Tập trung theo cây tổ chức | Trong ngữ cảnh quản trị danh tính, tài nguyên và tài khoản |
| Đối tượng áp dụng | Folder/member và các RAM principal trong member | RAM user/role/group hoặc cơ chế quyền liên quan |
| Mục đích | Đặt guardrail, giới hạn quyền tối đa | Cấp quyền cần thiết cho công việc, đồng thời có thể từ chối quyền |
| Policy có thể tự cấp quyền API? | **Không** | **Có**, khi có Allow hợp lệ và các kiểm tra khác thông qua |
| Tính kế thừa | Từ folder cha xuống folder/member con | Theo binding RAM, không kế thừa theo cây Resource Directory |
| Ai điều hành | Quản trị tập trung của Resource Directory | Quản trị RAM và quyền ứng dụng |
| Ví dụ | Không cho RAM role dừng ActionTrail ở folder Production | Cho role vận hành xem instance và restart một nhóm ECS cụ thể |

Có thể diễn giải khái niệm quyền hiệu lực theo cách dễ nhớ:

~~~text
Yêu cầu được phép
  = vượt qua mọi kiểm tra Control Policy có áp dụng
  AND vượt qua các chính sách RAM / session / resource liên quan
  AND đáp ứng những điều kiện và kiểm soát bổ sung của dịch vụ
~~~

Không dùng công thức trên như đặc tả đầy đủ của mọi dịch vụ; đó là cách đặt câu hỏi khi xử lý một yêu cầu API bị từ chối.

Ví dụ: RAM policy của role **Developer** cho phép tạo EIP. Folder **Sandbox** có Control Policy Deny hành động **vpc:AllocateEipAddress**. Role vẫn **không thể** thực hiện hành động đó. Ngược lại, nếu Control Policy cho phép nhưng RAM policy không cấp quyền, role vẫn không tạo được EIP.

## 5. Các loại policy và nguyên tắc kế thừa

Resource Directory có hai loại Control Policy:

1. **System Control Policy:** policy tích hợp sẵn **FullAliyunAccess**. Khi bật tính năng, hệ thống tự gắn nó vào những folder và member để giữ nguyên hành vi truy cập trước lúc doanh nghiệp áp dụng guardrail riêng. Policy này không phải lời cấp quyền RAM cho mọi principal.
2. **Custom Control Policy:** policy do người quản trị tạo từ trình biên tập trực quan hoặc JSON; chỉ có hiệu lực sau khi **attach** vào folder/member.

Giả sử:

- Root folder gắn policy **Guard-ActionTrail**, từ chối **actiontrail:StopLogging**.
- Folder Sandbox gắn policy **Guard-Internet**, từ chối **vpc:AllocateEipAddress**.
- Account shop-dev nằm trong Sandbox; account shop-prod nằm trong Production.

Khi role của **shop-dev** gọi **vpc:AllocateEipAddress**, policy ở Sandbox chặn yêu cầu dù RAM cấp quyền. Khi role của **shop-prod** gọi hành động đó, guardrail chỉ đặt tại Sandbox không ảnh hưởng trực tiếp đến nó. Cả hai account đều bị policy ở Root chặn khi role cố gọi **actiontrail:StopLogging**.

Một **Deny** khớp tại member hoặc bất kỳ folder tổ tiên nào có quyền ưu tiên cao hơn những **Allow** khác. Một folder con không thể "mở lại" quyền đã bị folder cha từ chối bằng cách gắn thêm Allow.

**Việc di chuyển member từ folder A sang folder B làm thay đổi các policy được kế thừa.** Trước khi di chuyển một account đang chạy ứng dụng, đánh giá lại quyền API của deployment pipeline, mạng, database, sao lưu và các dịch vụ tích hợp.

## 6. Quy trình đánh giá một yêu cầu

Với lời gọi API do RAM user hoặc role trong member thực hiện:

1. Hệ thống xét Control Policy tại member sở hữu tài nguyên đích, sau đó lần lượt ở những folder cha tới Root.
2. Tại một cấp, nếu gặp **Deny** khớp, yêu cầu bị từ chối ngay.
3. Nếu không có Deny nhưng không có Allow nào khớp tại một cấp, yêu cầu cũng bị từ chối theo mặc định.
4. Khi vượt qua các cấp tới Root, hệ thống tiếp tục kiểm tra quyền RAM và các chính sách liên quan.
5. Chỉ khi toàn bộ bước bắt buộc đều cho phép thì API mới có thể thực thi; bản thân API vẫn có thể báo lỗi vì quota, cấu hình, trạng thái tài nguyên hoặc điều kiện của dịch vụ.

~~~mermaid
flowchart TD
    A["RAM principal trong member gọi API"] --> B["Control Policy tại member"]
    B --> C{"Có Deny khớp?"}
    C -->|Có| X["AccessDenied"]
    C -->|Không| D{"Có Allow khớp ở cấp này?"}
    D -->|Không| X
    D -->|Có| E{"Còn folder cha tới Root?"}
    E -->|Có| F["Kiểm tra policy cấp cha"]
    F --> C
    E -->|Không| G["Kiểm tra RAM / session / resource policy"]
    G --> H{"Đủ quyền và điều kiện?"}
    H -->|Không| X
    H -->|Có| OK["Qua kiểm tra phân quyền; dịch vụ xử lý request"]
~~~

Ví dụ ma trận suy luận:

| Control Policy hiệu lực | RAM permission | Kết quả phân quyền |
| --- | --- | --- |
| FullAliyunAccess được giữ, không có Deny liên quan | Có Allow cho API | Có thể được cho phép nếu các kiểm tra khác đạt |
| Có Deny khớp ở folder cha | Có Allow cho API | **Từ chối** |
| Có Allow phù hợp ở mỗi cấp | Không có RAM Allow | **Từ chối** |
| Tại một cấp không có Allow khớp | Có RAM Allow | **Từ chối** |
| Không có Deny, mọi cấp cho phép | Có RAM Allow nhưng thiếu điều kiện session policy | **Từ chối** |

**Allowlist và policy mặc định:** Việc thêm một custom policy chỉ có **Allow** thường không thu hẹp quyền nếu tại cùng cấp vẫn tồn tại **FullAliyunAccess** cho phép mọi hành động. Hướng dẫn thiết kế allowlist của Alibaba Cloud yêu cầu điều chỉnh policy mặc định ở folder tương ứng. Vì thay đổi này có thể gây mất quyền trên diện rộng, cần kiểm tra khả năng detach, điều kiện hệ thống và các quyền nền tảng bằng console/tài liệu hiện hành, rồi thử tại một nhánh không quan trọng trước khi triển khai. Hãy giữ hành động quản lý/khôi phục và những API cần cho đăng nhập, automation trong danh sách được kiểm tra.

**Denylist** thường dễ triển khai hơn khi chỉ cần chặn một vài thao tác nhạy cảm: giữ allow mặc định và thêm Deny có phạm vi rõ ràng. **Allowlist** phù hợp khi doanh nghiệp cần hạn chế chặt danh sách dịch vụ, nhưng phải tính đến API phụ thuộc và quyền đăng nhập chéo tài khoản.

## 7. Ngôn ngữ JSON của Control Policy

Tài liệu chính thức mô tả các phần tử cơ bản:

| Phần tử | Chức năng | Ghi chú |
| --- | --- | --- |
| **Version** | Phiên bản ngôn ngữ policy | Các ví dụ chính thức dùng chuỗi **"1"** |
| **Statement** | Danh sách quy tắc | Có thể chứa nhiều câu lệnh độc lập |
| **Effect** | **Allow** hoặc **Deny** | Explicit Deny có ưu tiên cao nhất |
| **Action** | Những thao tác API cần khớp | Thường ở dạng mã dịch vụ:danh sách API, ví dụ **ecs:DescribeInstances** |
| **NotAction** | Các thao tác không thuộc nhóm được chỉ định | Dùng thay Action, cần hiểu rõ ranh giới |
| **Resource** | ARN hoặc **"*"** | Một số API không hỗ trợ ràng buộc từng tài nguyên |
| **Condition** | Điều kiện theo principal/request/tài nguyên | Tùy API hỗ trợ; chú ý phân biệt hoa thường ở condition key |

Hãy kiểm tra tài liệu RAM authorization của từng dịch vụ để chọn đúng **Action**, **Resource ARN** và **Condition**; một tên API gần giống không đảm bảo là tên action hợp lệ.

### Ví dụ 1 — Không cho dừng hoặc xóa ActionTrail

Policy học tập dưới đây chặn hai thao tác thường liên quan đến việc tắt hoặc xóa dấu vết audit:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "actiontrail:StopLogging",
        "actiontrail:DeleteTrail"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Nếu gắn vào Root folder, RAM user/role trong các member nằm dưới Root bị ngăn gọi hai thao tác đó, kể cả khi RAM cấp quyền. Policy này **chưa bao phủ toàn bộ** cách vô hiệu hóa giám sát: ví dụ **actiontrail:UpdateTrail** và cấu hình điểm lưu log cũng cần được phân tích theo mục tiêu bảo vệ. Tài liệu chính thức có mẫu rộng hơn cho các thao tác chỉnh sửa ActionTrail. Tạo một policy production phải dựa trên danh sách hoạt động cần chặn, phụ thuộc dịch vụ và kế hoạch vận hành.

### Ví dụ 2 — Giới hạn một số API tạo kết nối Internet ở Sandbox

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": [
        "vpc:AllocateEipAddress",
        "vpc:CreateNatGateway"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Chỉ nên gắn thử vào một member/folder Sandbox. Đây là ví dụ **chặn hai Action được nêu**, không phải cơ chế đầy đủ để cấm mọi hình thức truy cập Internet: các biến thể EIP, cấu hình ECS, load balancer và dịch vụ khác còn có API riêng. Nếu mục tiêu là kiểm soát hoàn toàn tài nguyên internet-facing, phải rà soát các hành động liên quan và kết hợp topology mạng, kiểm tra cấu hình và chính sách dịch vụ.

### Ví dụ 3 — Yêu cầu MFA khi xóa ECS

Alibaba Cloud cung cấp mẫu dùng condition key **acs:MFAPresent** để từ chối xóa instance khi yêu cầu không có MFA:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ecs:DeleteInstance",
      "Resource": "*",
      "Condition": {
        "Bool": {
          "acs:MFAPresent": "false"
        }
      }
    }
  ]
}
~~~

Điểm cần kiểm tra là MFA được biểu diễn thế nào trong **ngữ cảnh xác thực thực tế** (RAM user, AssumeRole, SSO, automation). Nếu các pipeline dùng role không có ngữ cảnh MFA như người dùng tương tác, policy có thể chặn luồng tự động; nên thiết kế role vận hành và quy trình xóa qua phê duyệt thay vì áp dụng mẫu này trực tiếp cho mọi account.

### Ví dụ 4 — Ngoại lệ cho một RAM role đã được xác minh

Khi một dịch vụ dùng RAM service role thông thường để thực hiện thao tác mà policy cấm, có thể cần ngoại lệ theo principal. Ví dụ minh họa:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ram:UpdateUser",
      "Resource": "*",
      "Condition": {
        "StringNotLike": {
          "acs:PrincipalARN": "acs:ram:*:*:role/approved-automation-role"
        }
      }
    }
  ]
}
~~~

Với principal có ARN khớp mẫu role, câu lệnh Deny này không kích hoạt; **đây không phải lời cấp quyền** và role vẫn cần quyền RAM phù hợp. Không dùng mẫu tên role chung trong môi trường thật khi chưa xác minh role ARN, trust policy, người được phép assume role và phạm vi account. Tài liệu ngôn ngữ policy nêu **acs:PrincipalARN** dành cho RAM role ARN và yêu cầu chữ thường. Ngoại lệ không áp dụng để biện minh cho việc bỏ qua cơ chế bảo vệ owner/root account.

## 8. Thiết kế cấu trúc guardrail theo môi trường

Một doanh nghiệp đang vận hành nhiều ứng dụng có thể chia theo **phân cấp thực sự cần kiểm soát**:

| Vị trí trong cây | Mục tiêu | Ví dụ kiểm soát | Người chịu trách nhiệm |
| --- | --- | --- | --- |
| Root folder | Bảo vệ quy định chung toàn tổ chức | Không dừng ActionTrail, không xóa những cấu hình kiểm toán được bảo vệ | Nhóm bảo mật nền tảng |
| Production | Giảm thay đổi nguy hiểm đối với tài nguyên vận hành | Kiểm soát thay đổi RAM và xóa tài nguyên nhạy cảm | Security + SRE + chủ ứng dụng |
| Sandbox | Giảm chi phí và hạn chế mở bề mặt mạng | Chặn API tạo một số tài nguyên công khai, hạn chế purchase nếu phù hợp | Platform + FinOps |
| Account chứa dữ liệu nhạy cảm | Giới hạn đặc thù của workload | Chỉ một số role được thực hiện API được phê duyệt | Data owner + Security |

Không cần tạo policy riêng cho mỗi developer; nên đặt rule chung ở folder, quy tắc đặc thù ở member và quyền công việc hàng ngày trong RAM. Việc dùng nhiều custom policy có giới hạn quota và kích thước tài liệu; hãy ưu tiên policy ngắn, có chủ đích và tên dễ tìm.

### Phân quyền quản trị

- **Management account:** ít sử dụng cho workload; bảo vệ đăng nhập, MFA, hoạt động quyền cao và dấu vết audit. Dùng RAM principal được ủy quyền phù hợp cho các tác vụ hàng ngày.
- **Platform/Security administrator:** quản lý chính sách tổ chức, được giám sát thay đổi và có quy trình xử lý sự cố/rollback.
- **Member administrator:** vận hành tài nguyên trong member account với RAM tối thiểu, vẫn phải tuân theo guardrail.
- **Automation role:** chỉ cấp Action cần thiết cho CI/CD hoặc provisioning; kiểm tra tác động của policy với role và các role phụ thuộc.
- **Application runtime role:** chỉ gọi các API phục vụ ứng dụng, ví dụ đọc OSS object hoặc ghi log; không cấp quyền tổ chức hoặc quyền quản trị rộng.

Một guardrail không thay thế phân tách trách nhiệm. Nếu toàn bộ người dùng có thể thay đổi chính sách tổ chức thì guardrail mất tính độc lập; nếu đội ứng dụng không có đường xin cấp ngoại lệ được phê duyệt, họ có thể tìm cách vận hành ngoài quy trình.

## 9. Triển khai bằng console: từ thử nghiệm đến production

Điều kiện chuẩn bị: Resource Directory đã tồn tại; bạn dùng **management account** hoặc principal được ủy quyền hợp lệ để quản trị Control Policy; đã chọn một member/folder thử nghiệm và có danh sách API cần kiểm chứng.

**Bước 1 — Bật tính năng**

1. Đăng nhập **Resource Management console**.
2. Vào **Resource Directory > Control Policy**.
3. Chọn **Enable Control Policy**, xác nhận và kiểm tra trạng thái.
4. Xác minh **FullAliyunAccess** hiện diện theo cơ chế mặc định để tránh giả định sai rằng custom policy đã tự hạn chế tất cả quyền.

**Bước 2 — Tạo custom policy**

1. Trong **Resource Directory > Control Policy**, chọn **Create Policy**.
2. Chọn **Visual editor** hoặc **JSON**. Với ví dụ bài học, dùng JSON để thấy rõ Action và Effect.
3. Nhập policy ở mục 7; đặt tên rõ phạm vi, ví dụ **guard-sandbox-no-selected-public-network-actions**.
4. Kiểm tra tên Action, tài nguyên và condition theo tài liệu; chọn **OK**, điền tên/mô tả.
5. Ghi lại người sở hữu, lý do, kết quả mong đợi và đường dẫn tài liệu phê duyệt.

**Bước 3 — Gắn policy vào phạm vi nhỏ**

1. Vào **Resource Directory > Management**.
2. Chọn **Resource Organization View**, mở folder/member thử nghiệm.
3. Tại tab **Policy**, chọn **Attach Policy** và chọn custom policy vừa tạo.
4. Ghi lại thời điểm attach và account chịu tác động; việc gắn policy có thể phát huy hiệu lực ngay trên member/folder con.

**Bước 4 — Xác minh bằng RAM principal trong member**

1. Dùng RAM role trong member thử nghiệm đã có quyền RAM phù hợp cho API kiểm tra.
2. Thử API đúng với Action bị Deny **trên tài nguyên thử nghiệm không quan trọng** hoặc dùng công cụ xác minh quyền phù hợp nếu được hỗ trợ; xác nhận kết quả từ chối.
3. Thực hiện API **không bị guardrail chặn** để chắc rằng hoạt động bình thường không bị ảnh hưởng.
4. Kiểm tra ít nhất một member con khác nếu policy gắn vào folder.
5. Kiểm tra kết quả ActionTrail và thông báo lỗi/API request ID khi cần xử lý sự cố.

**Bước 5 — Triển khai theo từng lớp**

Sau khi có bằng chứng, mở rộng từ member thử nghiệm sang folder phù hợp, theo dõi lỗi truy cập và quy trình công việc bị ảnh hưởng. Với policy đã gắn, **sửa nội dung policy có hiệu lực ngay trên các mục tiêu gắn**; thay đổi ở Root cần quy trình review chặt hơn. Lưu chính sách trong version control hoặc kho ADR đã duyệt để truy nguyên thay đổi.

Không bật/tắt toàn bộ Control Policy như phương án rollback thường xuyên: việc tắt tính năng sẽ tháo các policy đang gắn trên folder/member và thay đổi ranh giới quyền rộng khắp tổ chức. Hãy chuẩn bị phương án gỡ **custom policy cụ thể** hoặc phục hồi bản JSON trước đó theo phạm vi được phê duyệt.

## 10. Bảng kiểm thử trước khi phát hành

Một bảng test tối thiểu nên bao gồm cả điều **phải bị chặn** và điều **phải còn hoạt động**:

| Tình huống | Account / principal | Kỳ vọng | Bằng chứng nên lưu |
| --- | --- | --- | --- |
| Gọi Action bị Deny | RAM role có RAM Allow tương ứng trong Sandbox | AccessDenied do Control Policy | Action, principal, thời điểm, request ID |
| Gọi API đọc dữ liệu hợp lệ | Cùng role, không bị Deny | Hoạt động bình thường nếu đủ RAM Allow | Kết quả API và quyền RAM đã dùng |
| Gọi Action bị Deny tại folder cha | Member thuộc folder con | Bị từ chối theo kế thừa | Đường dẫn folder/member và policy hiệu lực |
| Gọi API không bị policy giới hạn nhưng thiếu RAM Allow | RAM user hạn chế | AccessDenied | RAM policy đã kiểm tra |
| Triển khai CI/CD và autoscaling | Automation role | Không bị chặn ngoài dự kiến | Log pipeline, tạo và cập nhật tài nguyên thử |
| Sao lưu, giám sát, event integration | Role dịch vụ đang dùng | Các luồng thiết yếu vẫn chạy | Trạng thái job, metrics, sự kiện |
| Di chuyển account sang folder thử nghiệm khác | Member được kiểm soát | Policy kế thừa thay đổi theo đường dẫn mới | Bảng trước/sau và kết quả kiểm tra |

**Chú ý an toàn trong kiểm thử:** không cố thực hiện lệnh xóa hoặc dừng log thật chỉ để xem policy có chặn hay không. Dùng tài nguyên giả lập/thử nghiệm, cơ chế đánh giá quyền của nền tảng khi có, hoặc phép thử được phê duyệt với thao tác có thể phục hồi.

## 11. Troubleshooting: vì sao vẫn được phép hoặc bị từ chối?

### Tình huống A — Đã gắn custom policy nhưng API vẫn chạy

Kiểm tra theo thứ tự:

1. Policy có chứa **Deny khớp** đúng Action, Resource, Condition hay chỉ chứa Allow?
2. Policy đã **attach** vào đúng member hoặc folder tổ tiên chưa?
3. Member có còn ở đúng nhánh hay vừa được **move** sang folder khác?
4. Request có thực sự đến từ **RAM user/role trong member**, hay là management account, member owner/root hoặc service-linked role?
5. Action hoặc engine/phiên bản dịch vụ đó có hỗ trợ Control Policy không? Một số dịch vụ có giới hạn hỗ trợ theo sản phẩm hoặc phiên bản.
6. Có hành động khác với tên gần giống đang được gọi? Đối chiếu API thật trong log/tracing.

Không kết luận policy vô hiệu chỉ từ một lần test bằng tài khoản có quyền đặc biệt.

### Tình huống B — RAM role có Allow nhưng vẫn AccessDenied

Kiểm tra policy tại **member, folder cha và Root**. Một Deny ở bất kỳ cấp nào đủ để chặn. Với mô hình allowlist, có thể thiếu Allow cho Action hoặc quyền phụ thuộc ở một cấp. Sau đó mới kiểm tra RAM permission, session policy và quyền theo tài nguyên.

Ví dụ console đôi khi cần quyền đọc/list tài nguyên để hiển thị danh sách trước khi thực hiện hành động chính. Nếu allowlist chỉ cho API tạo/sửa nhưng thiếu API Describe/List, trang console có thể báo lỗi dù API nghiệp vụ tương ứng được phép.

### Tình huống C — Sau khi siết policy, workload tự động bị lỗi

Một số dịch vụ Alibaba Cloud gọi API qua **service role** hoặc RAM role do ứng dụng assume. Nếu role đó không phải service-linked role được loại trừ, guardrail có thể ngăn thao tác thiết yếu. Cách xử lý là:

1. Xác định API, role ARN, account và điều kiện thực sự của request.
2. Phân biệt **service-linked role** với RAM service role thường.
3. Thu hẹp rule Deny hoặc tạo ngoại lệ role được duyệt bằng condition hỗ trợ, chỉ khi cần và có đủ bằng chứng.
4. Kiểm thử lại toàn bộ chuỗi phụ thuộc và cập nhật tài liệu ngoại lệ.

**Không mặc định bỏ toàn bộ Deny** khi pipeline gặp lỗi. Một ngoại lệ rộng có thể khiến hệ thống tự động có nhiều quyền vượt mức cần thiết.

### Tình huống D — Có bản ghi log nhưng không rõ policy nào đã gây Deny

Ghi lại **account ID, RAM principal ARN, Action, Resource ARN, thời gian, request ID**, đường dẫn member trong Resource Directory, nội dung policy tại từng cấp và RAM policies liên quan. Đối chiếu bản JSON đã deploy với bản được phê duyệt; ActionTrail và thông tin API hỗ trợ truy vết nhưng không nên giả định mọi dịch vụ đều ghi đủ nguyên nhân từ chối.

## 12. Giới hạn cần biết khi thiết kế quản trị

1. **Không cấp quyền:** **FullAliyunAccess** ở Control Policy không đồng nghĩa RAM user có toàn quyền. Muốn gọi API, vẫn cần quyền RAM và các điều kiện khác.
2. **Không áp dụng cho management account, member owner/root và service-linked role:** phải có kiểm soát tài khoản, quyền và vận hành riêng. Một số **service role thông thường** vẫn chịu ảnh hưởng, cần phân biệt bằng ARN và mô tả dịch vụ.
3. **Không phải tất cả dịch vụ đều tích hợp giống nhau:** tài liệu Resource Directory công bố các giới hạn theo dịch vụ/phiên bản; không coi một Deny là bảo vệ tổng thể nếu API cụ thể chưa được xác nhận.
4. **Policy không có khả năng phát hiện/sửa cấu hình sai chuẩn:** nó chặn các lời gọi được kiểm soát. Dùng cơ chế kiểm tra tài nguyên và giám sát liên tục để phát hiện cấu hình đã tồn tại.
5. **Guardrail không đồng nghĩa với quota hoặc budget:** cần ngân sách, cảnh báo chi phí, quản lý quota và đánh giá sử dụng riêng.
6. **Mọi thay đổi kế thừa đều có tác động:** attach, detach, sửa nội dung hoặc di chuyển member có thể thay đổi quyền trong toàn nhánh.
7. **Có giới hạn số lượng policy, kích thước policy và số policy gắn:** tra quota đang áp dụng thay vì tạo vô hạn policy nhỏ.
8. **Deny bằng wildcard dễ khóa nhầm:** dùng tên API cụ thể khi có thể; với điều kiện/ARN, kiểm tra từng sản phẩm, loại tài nguyên và principal.

## 13. Case study: quản trị một nền tảng bán hàng

**Bối cảnh:** doanh nghiệp bán hàng đang xây dựng frontend tại OSS/CDN, backend ECS/ACK, database RDS, xử lý sự kiện bằng Function Compute/EventBridge và thu thập metric/log. Tài khoản **shop-prod** thuộc folder Production; **shop-dev** thuộc folder Sandbox; **audit-account** thuộc folder Security.

**Yêu cầu doanh nghiệp:**

- Không cho developer hoặc automation thông thường dừng một số cơ chế ghi ActionTrail.
- Hạn chế một số thao tác cấp hạ tầng mạng công khai ở Sandbox để giảm rủi ro và chi phí.
- Đội production vẫn cần tạo ECS, cập nhật image, kết nối RDS và sử dụng OSS theo quyền RAM được duyệt.
- Role thu thập audit và những tích hợp bắt buộc phải tiếp tục hoạt động.

**Phương án:**

1. Đặt **Guard-ActionTrail** tại Root folder để chặn các Action cần bảo vệ; kiểm thử các service role bị ảnh hưởng trước khi đưa vào tổ chức.
2. Đặt **Guard-Sandbox-PublicNetwork** tại folder Sandbox để chặn tập API tạo kết nối mạng công khai đã được liệt kê và xác minh.
3. Giữ RAM policy của từng đội theo least privilege cho ECS, RDS, OSS, VPC, ACK và dịch vụ khác; không dùng Control Policy để cấp các quyền đó.
4. Dùng quy trình thay đổi được phê duyệt cho ngoại lệ cấp cao, ghi rõ role, phạm vi và thời hạn.
5. Dùng ActionTrail/CloudMonitor và theo dõi hóa đơn để phát hiện hoạt động không mong muốn ngoài khả năng của guardrail.

Ma trận kết quả dự kiến:

| Yêu cầu API | shop-dev | shop-prod | Giải thích |
| --- | --- | --- | --- |
| Dừng ActionTrail bằng RAM role thường | Chặn | Chặn | Deny kế thừa từ Root |
| Tạo EIP bằng API bị chặn trong Sandbox | Chặn | Tùy RAM và kiểm soát khác | Chỉ nhánh Sandbox nhận Deny này |
| Đọc thông tin ECS | Tùy RAM | Tùy RAM | Không có Control Policy nào tự cấp quyền |
| Gọi API RDS của ứng dụng | Tùy RAM, điều kiện dịch vụ | Tùy RAM, điều kiện dịch vụ | Phải xét đầy đủ permissions của workload |
| Quản trị từ management account | Ngoài phạm vi Control Policy của member | Ngoài phạm vi Control Policy của member | Bảo vệ bằng kiểm soát riêng đối với management account |

**Đánh giá thành công** không chỉ là số API bị từ chối. Cần đo thêm tỷ lệ pipeline thành công sau rollout, số yêu cầu ngoại lệ, thời gian xử lý sự cố phân quyền, độ phủ policy trên member dự kiến, các lần thay đổi không qua phê duyệt và chi phí vận hành.

## 14. Bài thực hành

Thiết kế chính sách theo tình huống sau:

> Một tổ chức có Root folder, folder Production gồm hai member, folder Sandbox gồm ba member. Tất cả workload cần ActionTrail. Dự án Sandbox chỉ được tạo các thành phần mạng công khai qua quy trình review. Một role CI/CD cần quyền tạo ECS, OSS và cập nhật ứng dụng; một role vận hành được ủy quyền có nhiệm vụ bảo trì hệ thống giám sát.

**Yêu cầu đầu ra:**

1. Vẽ cây Resource Directory và ghi tại mỗi folder/member các guardrail sẽ có hiệu lực.
2. Chọn một hành động bảo vệ audit và một hành động hạn chế mạng trong Sandbox. Giải thích vì sao chọn **Deny** hoặc **Allow**.
3. Viết hai policy JSON độc lập và chỉ rõ Action, Resource, Condition nếu cần. Kiểm tra tên Action theo tài liệu chính thức.
4. Lập ma trận kết quả cho **RAM role có Allow**, **RAM role thiếu Allow**, **role CI/CD**, **member owner/root**.
5. Viết quy trình thử trên một member Sandbox; nêu hai phép kiểm tra không bị chặn và đường khôi phục policy nếu phát sinh lỗi.
6. Phân biệt cách phát hiện tài nguyên đã tồn tại vi phạm chuẩn với cách chặn API tạo/chỉnh sửa tài nguyên.

**Gợi ý đánh giá:** một bài đạt yêu cầu phải có bảng kế thừa rõ ràng; chính sách JSON hợp lệ; giải thích đúng **Control Policy không tự cấp quyền**; đề cập ngoại lệ phạm vi, service role, thử nghiệm ở nhánh nhỏ và kiểm soát rollback.

## 15. Câu hỏi tự kiểm tra

1. Nếu một RAM role có policy FullAccess nhưng folder cha gắn Deny cho một Action, role có gọi được Action đó không? **Không**, Deny ở folder cha được ưu tiên.
2. Nếu custom Control Policy chỉ có Allow cho ECS, role chưa được RAM cấp quyền ECS có tạo instance được không? **Không**, Control Policy không cấp quyền.
3. Policy gắn ở Production có tự ảnh hưởng đến Sandbox là nhánh anh em không? **Không**, trừ khi còn có policy ở cấp tổ tiên hoặc member.
4. Vì sao service-linked role không bị đánh giá giống RAM role thông thường? Vì Alibaba Cloud liệt kê nó là **ngoại lệ phạm vi Control Policy**; vẫn phải kiểm soát tích hợp và quyền liên quan bằng cơ chế khác.
5. Vì sao không nên thử guardrail bằng cách tắt ActionTrail production? Vì nếu cấu hình policy sai, thao tác thực có thể làm mất khả năng ghi audit; cần dùng môi trường thử và cách kiểm chứng an toàn.
6. Khi di chuyển member từ Sandbox sang Production, cần kiểm tra gì? Chính sách kế thừa mới, RAM/automation, kết nối và các luồng vận hành chịu ảnh hưởng.

## 16. Tài liệu chính thức

Các đường dẫn sau dùng để đối chiếu khi triển khai; ưu tiên tài liệu mới nhất và khả năng dịch vụ trong Region/tài khoản thực tế:

- [Resource Directory – Overview of Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview): mục đích, cách đánh giá, phạm vi và ngoại lệ.
- [Enable Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/enable-the-control-policy-feature): bật tính năng, FullAliyunAccess mặc định.
- [Create a custom Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/create-a-custom-access-control-policy): tạo bằng Visual editor hoặc JSON.
- [Access Control Policy language](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/languages-of-access-control-policies): Effect, Action/NotAction, Resource, Condition.
- [Examples of custom Control Policies](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/examples-of-custom-access-control-policies): mẫu về RAM, ActionTrail, ECS, VPC và resource sharing.
- [Attach a custom Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/attach-a-custom-access-control-policy): gắn policy vào folder/member.
- [Use an Allow-type Control Policy to define accessible cloud services](https://www.alibabacloud.com/help/en/resource-management/resource-directory/use-cases/use-access-control-policies-to-define-services-that-can-be-accessed-by-an-enterprise): allowlist dịch vụ và policy mặc định.
- [Move a member](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/move-a-member): ảnh hưởng của việc chuyển folder.
- [RAM policy evaluation process](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process): các lớp đánh giá quyền.
- [Best practices for management account](https://www.alibabacloud.com/help/en/resource-management/resource-directory/use-cases/resource-directory-management-account-best-practices): bảo vệ account quyền cao.
- [Resource Management limits](https://www.alibabacloud.com/help/en/resource-management/product-overview/limits): quota folder, member và số lượng/kích thước custom policy.

**Kết luận thực hành:** xác định guardrail từ rủi ro, đặt đúng cấp trong Resource Directory, kiểm tra đầy đủ principal và API, gắn thử ở phạm vi nhỏ, theo dõi ứng dụng rồi mới nhân rộng. Hãy lưu chính sách cùng lý do và bằng chứng kiểm thử để đội vận hành có thể đánh giá tác động khi thay đổi tổ chức hoặc dịch vụ.
