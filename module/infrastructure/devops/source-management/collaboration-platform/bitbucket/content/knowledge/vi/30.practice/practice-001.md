# Dựng workspace và project cho nhóm phát triển Java mẫu

Một nhóm Java cần một nơi thống nhất để lưu mã nguồn, quản lý thành viên, chia quyền theo vai trò và review thay đổi trước khi đưa code vào nhánh chính. Trong Bitbucket Cloud, cấu trúc tổ chức thường bắt đầu từ **workspace**, bên trong workspace là **project**, và trong project là các **Git repositories**. Project giúp gom các repository cùng sản phẩm và áp dụng quyền/branch policy ở phạm vi chung.

Bài thực hành này dựng môi trường mẫu cho nhóm **Payments**: tạo hoặc chọn workspace của tổ chức, tạo project `PAY`, thêm các nhóm người dùng, tạo repository Java Maven `payments-service`, đẩy code đầu tiên lên Bitbucket, tạo pull request, review và cấu hình bảo vệ nhánh `main`. Phần cuối bật Bitbucket Pipelines để tự động chạy build/test cho Java project.

> **Phạm vi sản phẩm:** Các bước giao diện và cấu hình Pipelines trong bài dành cho **Bitbucket Cloud**. Hiện nay workspace Cloud mới được tạo trong **Atlassian Administration**; người dùng không còn tạo workspace trực tiếp từ giao diện Bitbucket Cloud. Nếu tổ chức đã có workspace, hãy xin quyền và tạo project trong workspace hiện có. **Bitbucket Data Center** dùng cấu trúc instance → project → repository, không có workspace object giống Cloud. Data Center cũng không tích hợp Bitbucket Pipelines; tổ chức thường nối với công cụ CI/CD như Bamboo hoặc Jenkins. Kiểm tra quyền admin và gói dịch vụ của tổ chức trước khi thực hành.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Giải thích vai trò của workspace, project và repository trong Bitbucket Cloud.
2. Tạo hoặc truy cập workspace do tổ chức quản lý.
3. Tạo project riêng cho một sản phẩm Java và chọn project key dễ nhận biết.
4. Tạo các nhóm thành viên theo vai trò và cấp quyền phù hợp.
5. Tạo repository Git riêng tư trong project.
6. Tạo bộ khung Java Maven chạy được với unit test.
7. Clone repository, tạo feature branch, commit và push code.
8. Mở pull request, review và xử lý feedback.
9. Cấu hình branch restrictions cho `main` và hiểu giới hạn của merge checks theo gói Cloud.
10. Cấu hình Bitbucket Pipelines để chạy `mvn verify`.
11. Kiểm tra kết quả bằng ma trận nghiệm thu và lưu lại thông tin bàn giao.

## 2. Bối cảnh thực hành

Công ty mẫu **Acme** xây dựng dịch vụ xử lý thanh toán. Nhóm có các vai trò:

| Nhóm | Trách nhiệm | Quyền dự kiến |
| --- | --- | --- |
| Workspace administrators | Quản trị workspace, thành viên và cài đặt cấp workspace | Workspace admin; số lượng giới hạn |
| Payments project admins | Quản lý project, repository và quyền của project | Project Admin |
| Payments developers | Phát triển Java, tạo branch và push thay đổi | Project Write |
| Payments reviewers | Đọc code, review và góp ý pull request | Project Read; nâng quyền nếu quy trình cần |
| Release managers | Điều phối merge/release và quản lý chính sách nhánh | Project Write; được cấp quyền merge theo branch policy |
| CI automation | Chạy build/test và báo trạng thái build | Dùng identity/tokens theo cơ chế Pipelines; chỉ cấp quyền bổ sung khi job thực sự cần |

Môi trường được dựng như sau:

| Thành phần | Giá trị mẫu |
| --- | --- |
| Workspace name | Acme Engineering |
| Workspace ID | `acme-engineering` |
| Project name | Payments Platform |
| Project key | `PAY` |
| Repository | `payments-service` |
| Repository visibility | Private |
| Default branch | `main` |
| Java | 21 |
| Build tool | Maven |
| CI | Bitbucket Pipelines |
| Feature branch mẫu | `feature/PAY-101-java-skeleton` |

Workspace ID và project key xuất hiện trong URL và các liên kết repository. Chọn tên ổn định, nhất quán với quy ước của tổ chức; tránh đổi ID sau khi đã chia sẻ clone URL và cấu hình tích hợp.

## 3. Hiểu cấu trúc workspace → project → repository

~~~mermaid
flowchart TD
    O["Acme organization"]
    W["Bitbucket Cloud workspace: acme-engineering"]
    G["Workspace groups"]
    P["Project: PAY / Payments Platform"]
    R1["Repository: payments-service"]
    R2["Repository: payments-web (mở rộng)"]
    R3["Repository: payments-contracts (mở rộng)"]
    O --> W
    W --> G
    W --> P
    P --> R1
    P --> R2
    P --> R3
~~~

### 3.1. Workspace

Workspace là vùng cộng tác cấp cao nhất trong Bitbucket Cloud. Workspace gom thành viên, nhóm, projects và repositories. Workspace ID là một phần của URL và clone URL.

Workspace administrator có thể quản lý cài đặt workspace và quyền thành viên. Không nên cấp workspace admin cho toàn bộ developer; chỉ định một nhóm nhỏ chịu trách nhiệm quản trị.

### 3.2. Project

Project gom các repository thuộc cùng một sản phẩm hoặc nhóm công việc. Project key là mã định danh ngắn, duy nhất trong workspace và được dùng trong URL. Project permissions giúp cấp quyền nhất quán cho nhiều repository trong project.

Trong bài này:
- Project name: `Payments Platform`.
- Project key: `PAY`.
- Description: `Java services and shared components for the Payments platform.`

### 3.3. Repository

Repository chứa Git history, branches, tags, source code, README và cấu hình build. Mỗi repository có thể có settings và permissions riêng, đồng thời nhận permissions từ project.

Trong bài này, repository `payments-service` chứa một Maven Java service tối giản. Khi sản phẩm lớn hơn, có thể bổ sung `payments-web` hoặc `payments-contracts` trong cùng project.

### 3.4. Phân biệt với Bitbucket Data Center

Bitbucket Data Center quản lý project và repository trong một instance. Khi thiết kế Data Center, hãy nghĩ theo cấu trúc:

~~~text
Bitbucket Data Center instance
  └── Project
        └── Git repositories
~~~

Không tìm workspace settings trong Data Center. Các khái niệm workspace groups, workspace ID và Cloud workspace administration thuộc Bitbucket Cloud. Project/repository permissions và branch restrictions vẫn là những ý tưởng có thể gặp ở cả hai edition, nhưng giao diện và mô hình quản trị khác nhau.

## 4. Tạo hoặc chọn workspace

### 4.1. Trường hợp tổ chức đã có workspace

Đây là trường hợp nên ưu tiên khi nhóm thuộc một tổ chức đã quản lý Bitbucket Cloud:

1. Đăng nhập Bitbucket Cloud bằng Atlassian account của công ty.
2. Mở avatar/profile ở thanh điều hướng.
3. Chọn **All workspaces**.
4. Tìm workspace của tổ chức, ví dụ `acme-engineering`.
5. Nếu chưa thấy workspace, liên hệ workspace administrator hoặc organization administrator để được cấp quyền.
6. Xác minh workspace ID và các chính sách thành viên trước khi tạo project.

Không tạo workspace cá nhân mới chỉ để tránh quy trình quản trị của tổ chức. Repository công ty cần nằm trong workspace do tổ chức kiểm soát.

### 4.2. Tạo workspace mới qua Atlassian Administration

Theo quy trình hiện hành của Bitbucket Cloud:

1. Mở `https://admin.atlassian.com`.
2. Đăng nhập bằng tài khoản có quyền quản trị tổ chức.
3. Chọn **Atlassian apps** ở thanh điều hướng.
4. Chọn **Add app**.
5. Chọn **Bitbucket**.
6. Nhập tên workspace, ví dụ `Acme Engineering`.
7. Kiểm tra Workspace ID được tạo từ tên workspace.
8. Chọn **Agree and add** để tạo workspace trong organization.

Một số tổ chức hạn chế việc tạo workspace. Khi đó, người yêu cầu phải gửi yêu cầu và chờ organization administrator phê duyệt hoặc tạo workspace giúp. Người tạo workspace được cấp quyền quản trị workspace; hãy bổ sung administrator thứ hai theo quy trình nội bộ để tránh phụ thuộc một tài khoản.

### 4.3. Kiểm tra thông tin workspace

Sau khi có quyền truy cập, xác nhận:

- Workspace name đúng với tổ chức.
- Workspace ID đúng và không chứa thông tin nhạy cảm.
- Workspace privacy phù hợp với chính sách.
- Workspace admin được giới hạn ở người có trách nhiệm.
- Cấu hình domain/invitation phù hợp với quy định công ty.
- Có nhóm mặc định để tiếp nhận thành viên mới.
- Chính sách public/private repository được hiểu rõ.

Workspace ở trạng thái Private không tự động có nghĩa mọi project và repository bên trong đều private. Kiểm tra quyền truy cập và visibility của từng project/repository. Nếu tổ chức có gói hỗ trợ privacy enforcement, administrator có thể dùng chính sách để ngăn nội dung public theo yêu cầu.

## 5. Tạo nhóm và phân quyền thành viên

### 5.1. Tạo các nhóm theo vai trò

Trong workspace Cloud, mở **Workspace settings → User groups** hoặc phần quản trị users/groups được tổ chức bật trong Atlassian Administration. Tên menu có thể khác tùy mô hình organization-managed workspace.

Tạo hoặc xác nhận các nhóm:

| Group | Thành viên ví dụ | Quyền repository mặc định |
| --- | --- | --- |
| `payments-project-admins` | Product/platform owners | Admin |
| `payments-developers` | Java developers | Write |
| `payments-reviewers` | QA và senior reviewers | Read |
| `payments-release-managers` | Release engineers | Read mặc định; cấp Write/merge theo quy trình |
| `payments-observers` | Stakeholders cần xem code | Read |

Không thêm người dùng vào nhóm dựa trên chức danh hiển thị. Xác nhận owner của nhóm và danh sách thành viên từ nguồn danh tính của tổ chức.

### 5.2. Hiểu workspace permission và repository access

Workspace group có thể có hai loại quyền khác nhau:

- **Workspace/team permissions:** quyền quản lý workspace hoặc tạo repositories.
- **Default repository access:** quyền mặc định đối với repositories mới.

Không cấp quyền **Administer team** hoặc **Create repositories** cho developer chỉ vì họ cần push code. Project permission `Write` phù hợp hơn cho nhóm phát triển thông thường.

### 5.3. Cấp quyền ở project

Project permission trong Bitbucket Cloud có bốn mức phân cấp:

| Permission | Ý nghĩa |
| --- | --- |
| Read | Xem nội dung các repository trong project |
| Write | Đọc, chỉnh sửa và tạo nội dung trên repositories trong project |
| Create | Bao gồm Write và quyền tạo repository trong project |
| Admin | Toàn quyền quản trị project và repositories thuộc project |

Các quyền ở cấp cao bao gồm quyền cấp thấp hơn. Chẳng hạn Admin bao gồm Create, Write và Read. Vì vậy hãy cấp mức thấp nhất đủ để hoàn thành công việc.

Khi project đã được tạo:
1. Mở project `PAY`.
2. Chọn **More actions (…) → Settings**.
3. Chọn **Project permissions**.
4. Chọn **Add users or groups**.
5. Thêm `payments-project-admins` với quyền Admin.
6. Thêm `payments-developers` với quyền Write.
7. Thêm `payments-reviewers` với quyền Read.
8. Thêm `payments-release-managers` với quyền phù hợp quy trình, ví dụ Write nếu họ cần quản lý branch/release.
9. Xác nhận và chụp lại permission list để làm evidence.

Project permissions áp dụng cho các repository hiện có và repository mới trong project. Nếu một repository có permission riêng, hãy kiểm tra cả quyền kế thừa và quyền trực tiếp.

### 5.4. Vì sao dùng group thay vì cấp từng người?

Group giúp:
- Onboard/offboard nhân sự theo một nơi quản lý.
- Tránh permission drift giữa nhiều repositories.
- Dễ audit người có quyền Write/Admin.
- Dễ thay đổi vai trò khi nhóm luân chuyển.
- Dùng cùng một mô hình cho các repository mới.

Không tạo quá nhiều group chỉ khác nhau một người nếu không có nhu cầu phân tách rõ ràng. Ghi owner và mục đích của mỗi group.

## 6. Tạo project Payments Platform

Chỉ workspace administrator mới có thể tạo project trong workspace Cloud.

1. Chuyển vào workspace `acme-engineering`.
2. Chọn **Create → Project**.
3. Nhập **Name**: `Payments Platform`.
4. Kiểm tra hoặc sửa **Key**: `PAY`.
5. Nhập description: `Java services and shared components for the Payments platform.`.
6. Chọn **This is a private project** nếu chỉ thành viên có quyền mới được xem project.
7. Chọn avatar nếu tổ chức có quy ước nhận diện.
8. Chọn **Create project**.

Project key phải duy nhất trong workspace. Không dùng key quá dài hoặc thay đổi thường xuyên vì key có thể xuất hiện trong URL, liên kết tài liệu và quy trình tích hợp.

Sau khi tạo:
- Kiểm tra project hiển thị trong danh sách workspace.
- Kiểm tra private/public visibility.
- Mở project settings.
- Cấp project permissions như mục 5.
- Xác nhận branch restrictions sẽ được áp dụng ở project hay repository.

## 7. Tạo repository Java

### 7.1. Tạo repository trong project

1. Chọn **Create → Repository**.
2. Chọn workspace `acme-engineering`.
3. Chọn project `PAY / Payments Platform`.
4. Nhập repository name: `payments-service`.
5. Đặt repository access là **Private**.
6. Nếu bắt đầu từ repository trống, chọn tạo README mặc định. Nếu đã có local Git repository với history riêng, chọn **No** cho README để tránh tạo hai lịch sử ban đầu không liên quan.
7. Chọn version control system **Git**.
8. Chọn **Create**.

Sau khi tạo, Bitbucket cung cấp clone URL. Dùng HTTPS hoặc SSH theo chuẩn công ty. Với SSH, mỗi developer cần đăng ký public key trong account; private key phải nằm trên máy người dùng và không được commit vào repository.

### 7.2. Đặt tên và cấu trúc repository

Tên repository nên phản ánh trách nhiệm của code:

| Tên | Trách nhiệm |
| --- | --- |
| `payments-service` | Java service xử lý nghiệp vụ thanh toán |
| `payments-web` | Ứng dụng web/API gateway nếu tách riêng |
| `payments-contracts` | DTO, schema hoặc API contracts dùng chung |

Trong bài lab, chỉ cần tạo `payments-service`.

Cấu trúc Maven sau khi hoàn thành:

~~~text
payments-service/
├── .gitignore
├── README.md
├── pom.xml
├── bitbucket-pipelines.yml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── acme/
    │               └── payments/
    │                   └── GreetingService.java
    └── test/
        └── java/
            └── com/
                └── acme/
                    └── payments/
                        └── GreetingServiceTest.java
~~~

### 7.3. Chọn default branch

Dùng `main` làm nhánh tích hợp chính trong bài thực hành. Xác nhận repository đã có commit đầu tiên và `main` được đặt làm default branch. Tên branch cần thống nhất với project branching model và quy ước CI.

Nếu repository chưa có commit, default branch có thể chưa xuất hiện. Tạo initial commit trước, sau đó kiểm tra default branch trong repository settings.

## 8. Chuẩn bị môi trường Java ở máy developer

Trên máy thực hành, cài:
- Git.
- JDK 21.
- Apache Maven 3.9 trở lên hoặc Maven Wrapper theo chuẩn dự án.
- IDE Java như IntelliJ IDEA, Eclipse hoặc VS Code với Java extensions.

Kiểm tra môi trường:

~~~bash
git --version
java -version
mvn -version
~~~

Cấu hình danh tính commit nếu máy chưa được thiết lập:

~~~bash
git config --global user.name "Nguyen Van An"
git config --global user.email "an@example.com"
~~~

Dùng tên và email công việc được tổ chức chấp thuận để lịch sử commit có thể gắn với đúng contributor. Không đưa token hoặc password vào lệnh Git, remote URL hay file cấu hình được commit.

## 9. Tạo bộ khung Java Maven

Clone repository vừa tạo:

~~~bash
git clone https://bitbucket.org/acme-engineering/payments-service.git
cd payments-service
~~~

Thay URL mẫu bằng clone URL thật do Bitbucket cung cấp. Nếu dùng SSH, chọn URL SSH trên trang repository.

### 9.1. Tạo pom.xml

Tạo file `pom.xml` ở root:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.acme.payments</groupId>
    <artifactId>payments-service</artifactId>
    <version>0.1.0-SNAPSHOT</version>
    <name>Payments Service</name>
    <description>Sample Java service for the Payments platform</description>

    <properties>
        <maven.compiler.release>21</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>21</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Các version trên tạo một baseline có thể tái lập cho bài lab. Trong dự án thật, dùng phiên bản JDK, Maven, JUnit và plugin đã được platform team phê duyệt; nâng version theo dependency management của tổ chức.

### 9.2. Tạo Java class

Tạo `src/main/java/com/acme/payments/GreetingService.java`:

~~~java
package com.acme.payments;

public class GreetingService {

    public String greeting(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        return "Hello, " + name;
    }
}
~~~

Class này minh họa một quy tắc nghiệp vụ nhỏ: tên người nhận không được rỗng.

### 9.3. Tạo unit test

Tạo `src/test/java/com/acme/payments/GreetingServiceTest.java`:

~~~java
package com.acme.payments;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {

    private final GreetingService service = new GreetingService();

    @Test
    void returnsGreetingForValidName() {
        assertEquals("Hello, An", service.greeting("An"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class, () -> service.greeting(" "));
    }
}
~~~

Test bao phủ trường hợp hợp lệ và trường hợp đầu vào không hợp lệ. Trong dự án thật, mở rộng test cho null, Unicode, dữ liệu biên và các quy tắc nghiệp vụ của Payments.

### 9.4. Tạo .gitignore

Tạo `.gitignore`:

~~~gitignore
# Maven
target/

# IDE
.idea/
*.iml
.classpath
.project
.settings/

# Operating system
.DS_Store
Thumbs.db

# Local environment
.env
.env.*
!.env.example
~~~

Không ignore file cấu hình mẫu cần cho build. Không commit file `.env` thật, credential, private key, keystore hoặc secret của môi trường.

### 9.5. Viết README

Tạo hoặc cập nhật `README.md` với thông tin:
- Tên và mục đích service.
- Yêu cầu JDK/Maven.
- Lệnh build/test.
- Cấu trúc source.
- Cách chạy ứng dụng khi có entry point.
- Quy trình branch/PR.
- Owner hoặc kênh hỗ trợ của nhóm.

Ví dụ phần build trong README:

~~~markdown
# Payments Service

Sample Java service for the Acme Payments platform.

## Requirements

- JDK 21
- Maven 3.9+

## Verify

Run `mvn -B clean verify` from the repository root.

## Source layout

- `src/main/java`: application code
- `src/test/java`: unit tests
~~~

Bảo đảm README thật phản ánh đúng cấu trúc repository và lệnh build mà nhóm đang dùng.

## 10. Chạy build và commit đầu tiên

Chạy ở thư mục repository:

~~~bash
mvn -B clean verify
git status
~~~

Kết quả mong đợi:
- Maven kết thúc với `BUILD SUCCESS`.
- Hai unit tests pass.
- Thư mục `target/` được tạo nhưng không được commit.
- Git status hiển thị các file source/config cần đưa vào version control.

Nếu build lỗi:
1. Kiểm tra `java -version` và `mvn -version`.
2. Xác nhận Maven đang dùng JDK 21.
3. Kiểm tra package path khớp với khai báo package.
4. Kiểm tra dependency download và network.
5. Đọc lỗi compiler/test đầu tiên thay vì chỉ xem dòng BUILD FAILURE cuối.

Commit bộ khung:

~~~bash
git add README.md .gitignore pom.xml src
git commit -m "PAY-101 add Java service skeleton"
~~~

Nếu repository đã có README commit từ giao diện, commit mới sẽ dựa trên history đã clone. Không chạy `git init` và tạo lịch sử mới bên cạnh remote đã có.

## 11. Tạo feature branch và push lên Bitbucket

Không phát triển trực tiếp trên `main`. Tạo branch gắn với công việc:

~~~bash
git switch -c feature/PAY-101-java-skeleton
git add .
git commit -m "PAY-101 add Java service skeleton"
git push -u origin feature/PAY-101-java-skeleton
~~~

Nếu commit đầu tiên đã được tạo trên branch feature, không cần tạo thêm một commit rỗng. Có thể kiểm tra:

~~~bash
git branch --show-current
git log --oneline -5
git remote -v
~~~

Quy ước branch gợi ý:

| Loại | Prefix | Ví dụ |
| --- | --- | --- |
| Feature | `feature/` | `feature/PAY-101-java-skeleton` |
| Bug fix | `bugfix/` | `bugfix/PAY-112-null-name` |
| Release | `release/` | `release/1.0.0` |
| Hotfix | `hotfix/` | `hotfix/PAY-140-payment-timeout` |

Branch name giúp người review hiểu mục đích và liên kết với ticket. Không dùng tên chứa thông tin nhạy cảm hoặc nội dung khó tìm kiếm.

## 12. Tạo pull request để review

Sau khi push feature branch:

1. Mở repository `payments-service` trên Bitbucket.
2. Chọn **Create pull request** hoặc mở thông báo tạo PR xuất hiện sau khi push.
3. Chọn source branch `feature/PAY-101-java-skeleton`.
4. Chọn destination branch `main`.
5. Đặt title: `PAY-101 Add Java service skeleton`.
6. Mô tả mục tiêu, thay đổi chính và cách kiểm thử.
7. Thêm reviewer từ `payments-reviewers` hoặc người được project owner chỉ định.
8. Chọn **Create pull request**.

Mẫu PR description:

~~~markdown
## Summary
- Add the initial Maven project structure.
- Add GreetingService with input validation.
- Add JUnit tests for valid and blank names.

## Validation
- [x] mvn -B clean verify
- [ ] Reviewer checked the source and tests

## Risk
Low. This change adds a small sample service skeleton.
~~~

### 12.1. Review code

Reviewer nên kiểm tra:
- Tên package/class có đúng convention không.
- Input validation có phù hợp không.
- Test có kiểm tra hành vi quan trọng không.
- Có secret, file build output hoặc IDE files bị commit nhầm không.
- README có đủ thông tin cho người tiếp theo không.
- Build status có pass trên commit mới nhất không.

Reviewer có thể:
- Comment vào dòng code cụ thể.
- Tạo task để yêu cầu sửa.
- Approve nếu thay đổi đạt yêu cầu.
- Request changes nếu cần chỉnh sửa.

Tác giả xử lý feedback trên cùng feature branch:

~~~bash
git add .
git commit -m "PAY-101 address review feedback"
git push
~~~

Bitbucket cập nhật pull request khi branch source có commit mới. Reviewer kiểm tra lại phần thay đổi và trạng thái build trước khi merge.

### 12.2. Merge PR

Khi review hoàn tất và checks đạt:
1. Xác nhận source/destination branch đúng.
2. Xác nhận build status thuộc commit mới nhất.
3. Xác nhận không còn review task cần xử lý.
4. Chọn merge strategy theo quy ước project.
5. Merge PR.
6. Xóa source branch nếu chính sách cho phép.
7. Kiểm tra `main` đã nhận commit mong đợi.

Squash merge thường giúp lịch sử `main` gọn cho feature nhỏ; merge commit giữ lại cấu trúc nhánh; fast-forward chỉ phù hợp khi lịch sử và policy cho phép. Nhóm cần chọn một chiến lược thống nhất thay vì để mỗi PR tùy ý.

## 13. Bảo vệ main bằng branch restrictions và merge checks

### 13.1. Project branching model

Workspace/project admin có thể cấu hình branching model ở cấp project để thống nhất branch types và prefixes cho các repositories.

Gợi ý cho Payments:

| Branch type | Tên/prefix | Mục đích |
| --- | --- | --- |
| Development | `main` | Nhánh tích hợp |
| Production | Theo release policy | Nhánh chuẩn bị phát hành |
| Feature | `feature/` | Phát triển tính năng |
| Release | `release/` | Chuẩn bị phát hành |
| Bugfix | `bugfix/` | Sửa lỗi |
| Hotfix | `hotfix/` | Sửa lỗi khẩn cấp |

Vào **Project → More actions (…) → Settings → Branching model**, chọn branch types và prefix theo workflow. Chỉ workspace/project admin mới có thể thay đổi cấu hình này ở cấp project.

### 13.2. Thêm branch restriction cho main

Vào **Project → Settings → Branch restrictions**. Tạo restriction cho branch `main`:

- Branch or pattern: `main`.
- Hạn chế direct write vào `main` theo policy.
- Cho phép merge qua pull request đối với nhóm được duyệt.
- Chỉ release managers hoặc người chịu trách nhiệm được quyền push trực tiếp nếu có ngoại lệ được phê duyệt.
- Không tạo wildcard `*` rộng hơn nếu chưa hiểu cách rule chồng lấn.

Project-level branch restrictions được áp dụng cho các repository trong project, giúp giữ một workflow thống nhất. Nếu chỉ một repository cần ngoại lệ, ghi rõ lý do và quản lý ở cấp repository theo quy trình.

### 13.3. Cấu hình merge checks

Các điều kiện gợi ý cho PR vào `main`:

| Check | Giá trị mẫu | Mục tiêu |
| --- | --- | --- |
| Minimum approvals | 1 | Có ít nhất một reviewer approve |
| No unresolved tasks | Required/recommended | Không bỏ sót feedback |
| Successful builds for latest commit | 1 | Code đã qua CI |
| No failed builds | Enabled | Không merge commit có build thất bại |
| Requested changes | Không còn | Tác giả xử lý review feedback |

Merge checks làm việc cùng branch permissions để kiểm soát merge workflow. Build check có thể dùng Bitbucket Pipelines, công cụ CI tích hợp hoặc commit status REST API.

### 13.4. Lưu ý theo gói Bitbucket Cloud

Một số merge checks cơ bản có thể hiển thị cảnh báo cho người dùng. Tính năng **ngăn merge khi còn merge checks chưa đạt** là tính năng Bitbucket Cloud Premium. Vì vậy:
- Kiểm tra gói hiện tại của workspace.
- Không tuyên bố rằng một cảnh báo đã chặn merge nếu workspace không có enforcement tương ứng.
- Dùng branch restrictions để chặn direct push vào `main`.
- Nếu cần enforcement bắt buộc, xác nhận Premium hoặc giải pháp kiểm soát tương thích đã được bật.

## 14. Bật Bitbucket Pipelines cho Java Maven

Bitbucket Pipelines chạy build trong Docker container. Repository cần có file `bitbucket-pipelines.yml` ở root và Pipelines phải được bật trong repository settings.

### 14.1. Tạo pipeline

Tạo `bitbucket-pipelines.yml`:

~~~yaml
image: maven:3.10-eclipse-temurin-21-noble

pipelines:
  default:
    - step:
        name: Build and test
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify

  pull-requests:
    '**':
      - step:
          name: Validate pull request
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
~~~

Image ở ví dụ ghim Maven 3.10 và Eclipse Temurin JDK 21 trên Ubuntu Noble. Khi dùng trong production, kiểm tra image tag, cập nhật bản vá theo lịch và có thể pin digest để kiểm soát chính xác image. Không dùng `latest` nếu cần build tái lập.

Pipeline chạy:
- Build/test mặc định khi có push theo trigger được cấu hình.
- Build/test cho pull request khi PR được tạo hoặc cập nhật.

Nếu tổ chức không muốn chạy hai pipeline trùng nhau cho cùng một commit, hãy điều chỉnh `default`, `branches` và `pull-requests` theo trigger policy của nhóm.

### 14.2. Bật và kiểm tra Pipelines

1. Mở repository `payments-service`.
2. Vào **Repository settings → Pipelines → Settings**.
3. Bật Pipelines nếu chưa được bật.
4. Commit file `bitbucket-pipelines.yml` vào branch feature.
5. Push branch lên Bitbucket.
6. Mở tab **Pipelines** để xem run.
7. Xác nhận step `Build and test` kết thúc thành công.
8. Mở PR và xác nhận pipeline chạy cho PR.
9. Xác nhận build status hiển thị trên PR.

Nếu build thất bại, xem log step để tìm lỗi Maven/JDK/dependency. Không thêm password vào YAML. Với private Maven repository, lưu credential trong secured repository/deployment variables và tham chiếu biến môi trường theo hướng dẫn Pipelines.

### 14.3. Kết nối build status với merge checks

Sau khi pipeline chạy:
- Bật merge check yêu cầu ít nhất một successful build cho commit mới nhất.
- Kiểm tra PR có hiển thị build status.
- Tạo một commit lỗi test trong branch thử nghiệm để xác minh build đỏ.
- Xác nhận merge policy phản ứng đúng theo gói dịch vụ và cấu hình enforcement.
- Khôi phục test pass trước khi merge.

Không coi pipeline chạy thành công trên một commit cũ là bằng chứng commit mới nhất đã được kiểm tra.

## 15. Kiểm tra quyền bằng các thao tác thực tế

Không chỉ xem tên group trên màn hình Settings. Hãy kiểm tra quyền bằng tài khoản đại diện:

| Actor | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Workspace admin | Tạo project | Thành công |
| Project admin | Thay project permission | Thành công |
| Developer | Clone private repository | Thành công |
| Developer | Push feature branch | Thành công |
| Developer | Push trực tiếp vào protected `main` | Bị chặn theo branch restriction |
| Reviewer Read | Clone/đọc code và review PR | Thành công theo quyền được cấp |
| Observer Read | Push code | Bị từ chối |
| Người ngoài workspace | Mở private repository | Không có quyền truy cập |
| Release manager | Merge PR đạt policy | Thành công |
| CI pipeline | Chạy Maven verify | Build status được ghi nhận |

Nếu một người có nhiều quyền từ nhiều nhóm, effective access có thể cao hơn mức nhìn thấy trong một dòng permission. Kiểm tra cả quyền inherited từ project và quyền trực tiếp ở repository.

## 16. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy workspace | Chưa được mời hoặc organization chưa cấp app access | Yêu cầu workspace/org admin cấp quyền |
| Không tạo được workspace | Organization giới hạn tạo workspace | Dùng workspace hiện có hoặc xin org admin phê duyệt |
| Không tạo được project | Tài khoản không phải workspace admin | Nhờ workspace admin tạo project hoặc cấp quyền phù hợp |
| Không tạo được repository | Chưa có Create/Admin permission ở project/workspace | Kiểm tra project permission và group membership |
| Repository public ngoài ý muốn | Chọn sai visibility khi tạo | Đổi repository sang Private và kiểm tra lại access |
| Không clone được qua SSH | Public key chưa đăng ký hoặc dùng sai private key | Kiểm tra SSH key và clone URL |
| Push bị từ chối | Chỉ có Read hoặc branch restriction chặn | Kiểm tra project/repository permission và branch rule |
| PR không chạy pipeline | Pipelines chưa bật hoặc YAML sai vị trí/cú pháp | Bật Pipelines, kiểm tra file ở root và YAML indentation |
| Maven build lỗi | JDK/Maven không khớp hoặc test fail | Kiểm tra image, Java release, dependency và log |
| PR báo build thiếu | Pipeline chưa chạy trên commit mới nhất hoặc status chưa tích hợp | Chạy lại pipeline và xác minh commit SHA |
| Merge checks chỉ cảnh báo | Workspace không có Premium enforcement | Xác nhận gói và cấu hình, không coi warning là hard block |
| Direct push vẫn vào main | Branch restriction thiếu hoặc rule không khớp | Kiểm tra branch name, quyền ghi và rule overlap |
| Reviewer không thấy PR | Thiếu Read access hoặc reviewer chưa được thêm | Cấp project/repo Read và chọn reviewer đúng |
| Repository mới không nhận group access | Default repository access hoặc project permissions chưa được cấu hình | Kiểm tra group defaults và project permissions |

## 17. Bài tập mở rộng

Sau khi hoàn thành repository `payments-service`, thực hiện các bài tập sau trên môi trường lab:

### Bài tập A — Thêm thành viên

- Thêm một developer test vào `payments-developers`.
- Xác minh người đó clone và push được feature branch.
- Thêm một observer vào `payments-observers`.
- Xác minh observer đọc được repository nhưng không push được.
- Gỡ user khỏi group và xác nhận quyền thay đổi theo policy.

### Bài tập B — Tạo repository thứ hai

- Tạo `payments-contracts` trong project `PAY`.
- Kiểm tra project permissions tự áp dụng cho repository mới.
- Tạo README mô tả API contract.
- Xác minh project branch restrictions áp dụng cho repository thứ hai.

### Bài tập C — Review và sửa code

- Tạo branch `feature/PAY-102-validate-currency`.
- Thêm một method kiểm tra currency code hợp lệ.
- Viết unit tests cho currency hợp lệ và không hợp lệ.
- Mở PR tới `main`.
- Reviewer tạo task yêu cầu bổ sung test.
- Developer sửa code, push commit mới.
- Reviewer xác nhận build pass và approve.
- Merge theo policy.

### Bài tập D — Kiểm tra pipeline fail

- Tạo một test cố ý thất bại trên branch thử nghiệm.
- Push code và mở PR.
- Xác minh Pipelines hiển thị failed build.
- Sửa test hoặc code.
- Push commit mới và xác nhận pipeline xanh.
- Kiểm tra merge check đang xét build status của commit mới nhất.

Không đưa test cố ý lỗi vào `main`.

## 18. Ma trận nghiệm thu

| ID | Kiểm tra | Kết quả mong đợi | Evidence |
| --- | --- | --- | --- |
| **T01** | Workspace access | Thành viên đúng workspace | Workspace/member view |
| **T02** | Workspace privacy | Visibility theo policy | Workspace settings |
| **T03** | Project creation | Project `PAY` được tạo | Project details |
| **T04** | Project key | Key `PAY` duy nhất và đúng | Project URL/details |
| **T05** | Group creation | Các nhóm Payments tồn tại | User groups view |
| **T06** | Project permissions | Group nhận đúng Admin/Write/Read | Project permissions |
| **T07** | Repository creation | `payments-service` nằm trong project PAY | Repository overview |
| **T08** | Repository privacy | Repository Private | Repository settings |
| **T09** | Git clone | Developer clone thành công | Terminal output |
| **T10** | Maven build | `mvn clean verify` thành công | Maven output |
| **T11** | Git push | Feature branch xuất hiện trên remote | Branch list |
| **T12** | Pull request | PR source/target đúng | PR overview |
| **T13** | Code review | Reviewer comment/approve được | Activity timeline |
| **T14** | Branch restriction | Direct push vào main bị chặn | Push rejection |
| **T15** | Merge checks | Approval/build condition hiển thị | PR checks |
| **T16** | Pipeline | Build/test pipeline pass | Pipelines run |
| **T17** | Failed build | Test fail tạo trạng thái đỏ | Failed run log |
| **T18** | Fixed build | Commit sửa tạo trạng thái xanh | Successful run |
| **T19** | Read-only user | Đọc được, không push được | Clone/push test |
| **T20** | Repository 2 | Project permissions/rules được áp dụng | Repository settings |
| **T21** | Main branch | Nhận thay đổi qua PR đã duyệt | Commit history |
| **T22** | Documentation | README và project owner rõ ràng | README |

## 19. Checklist bàn giao cho nhóm Java

**Workspace và project**
- [ ] Workspace thuộc organization của công ty.
- [ ] Workspace ID được xác nhận.
- [ ] Workspace privacy phù hợp policy.
- [ ] Project `PAY` có key và description rõ ràng.
- [ ] Project owner và administrator được chỉ định.

**Thành viên và quyền**
- [ ] Workspace admins được giới hạn.
- [ ] Developer, reviewer và release groups có owner.
- [ ] Project permissions được cấp theo least privilege.
- [ ] Read-only user không thể push.
- [ ] Direct push vào `main` được kiểm soát.

**Repository và Git**
- [ ] Repository `payments-service` là Private.
- [ ] `main` là default branch.
- [ ] README và `.gitignore` đầy đủ.
- [ ] Maven build chạy được trên máy developer.
- [ ] Feature branch/PR workflow được thống nhất.

**Review và CI**
- [ ] Reviewer được chỉ định.
- [ ] Branch restrictions khớp workflow.
- [ ] Merge checks phù hợp gói dịch vụ.
- [ ] Pipelines chạy `mvn verify`.
- [ ] Build status được hiển thị trong PR.
- [ ] Secrets được lưu trong secured variables/secret manager.

**Bàn giao**
- [ ] README hướng dẫn build/test.
- [ ] Owner của project/repository được ghi.
- [ ] Nhóm biết cách tạo branch và pull request.
- [ ] Có người chịu trách nhiệm duy trì quyền và CI.
- [ ] Không còn file build output, IDE cache hoặc secrets trong Git.

## 20. Tài liệu tham khảo

1. [Join or create a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-your-workspace/) — quy trình tạo workspace trong Atlassian Administration và quản lý workspace settings.
2. [Grant access to a workspace — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/grant-access-to-a-workspace/) — thêm thành viên, groups và quyền repository.
3. [Create a project — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-project/) — tạo project, project key và private/public project.
4. [Create a repository in Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/create-a-repository-in-bitbucket-cloud/) — tạo repository trong workspace/project và chọn privacy.
5. [Configure project permissions for users and groups](https://support.atlassian.com/bitbucket-cloud/docs/configure-project-permissions-for-users-and-groups/) — phân cấp Admin/Create/Write/Read và quyền project.
6. [Configure a project's branching model](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branching-model/) — branch types, prefixes và project branching model.
7. [Configure a project's branch restrictions](https://support.atlassian.com/bitbucket-cloud/docs/configure-a-projects-branch-restrictions/) — branch permissions và merge checks ở cấp project.
8. [Java with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/java-with-bitbucket-pipelines/) — chạy Maven/Gradle build và test trong Pipelines.
9. [Review code in a pull request](https://support.atlassian.com/bitbucket-cloud/docs/review-code-in-a-pull-request/) — quyền Read có thể comment và approve pull request.
10. [Maven official Docker image tags](https://hub.docker.com/_/maven/tags) — kiểm tra tag Maven/JDK được dùng trong pipeline.

## 21. Ghi nhớ

**Một project Bitbucket dễ quản trị bắt đầu từ workspace đúng, project key rõ ràng, repository riêng tư và group permissions có chủ đích.** Với nhóm Java Payments, workspace `acme-engineering` chứa project `PAY`, repository `payments-service`, các nhóm admin/developer/reviewer và một workflow feature branch → pull request → review → build → merge. Maven giúp tái lập build/test trên máy developer; Bitbucket Pipelines đưa cùng lệnh `mvn verify` vào CI. Bảo vệ `main` bằng branch restrictions và cấu hình merge checks phù hợp gói Cloud. Trước khi bàn giao, xác minh quyền bằng thao tác clone/push thực tế, kiểm tra pipeline xanh/đỏ và bảo đảm không có secret trong repository. **Kết quả đạt yêu cầu khi một developer mới có thể được thêm vào đúng group, clone repository, chạy test, mở PR và đóng góp code qua quy trình review đã thống nhất.**

