# Triển khai ứng dụng Java theo lô với kiểm tra sức khỏe và quay lui

## 1. Bài thực hành giải quyết vấn đề gì?

Bạn đang vận hành một ứng dụng Java trên nhiều máy Linux. Phiên bản `1.1.0` hoạt động ổn định; đội phát triển đã phát hành `1.2.0`. Nếu thay JAR và khởi động lại đồng thời mọi máy, một lỗi khởi động hoặc thay đổi cấu hình không tương thích có thể làm toàn bộ dịch vụ ngừng hoạt động. **Rolling deployment** (triển khai theo lô) giảm phạm vi ảnh hưởng bằng cách cập nhật một nhóm máy, kiểm tra sức khỏe, rồi mới chuyển sang nhóm tiếp theo.

Bài thực hành trong chương **Thực hành** của lộ trình tự động hóa cấu hình hạ tầng bằng Ansible kết hợp inventory, kết nối SSH, playbook, module, biến Jinja2, roles/collections, quản lý bí mật với Vault và kiểm tra thay đổi trước khi chạy. Bạn sẽ xây một quy trình đủ rõ để phân biệt ba kết quả: **triển khai thành công**, **triển khai thất bại nhưng đã quay lui trên máy lỗi**, và **triển khai thất bại cần xử lý toàn bộ đội máy**.

### Mục tiêu đầu ra

1. Chuẩn bị ba máy Linux có Java 17, systemd và tài khoản ứng dụng không phải root.
2. Dùng một JAR **được gắn version và kiểm tra SHA-256**; không tự lấy bản `latest` không kiểm soát.
3. Lưu mỗi bản phát hành ở thư mục riêng, kích hoạt thông qua symlink `current`.
4. Triển khai theo **`serial: [1, 2]`**: một máy canary trước, sau đó tối đa hai máy mỗi lô.
5. Kiểm tra tiến trình và endpoint HTTP `/actuator/health` với điều kiện **trả đúng version mới**.
6. Khi một host lỗi, khôi phục symlink phiên bản trước, restart dịch vụ và kiểm tra sức khỏe sau quay lui.
7. **Báo thất bại cho pipeline** dù quay lui thành công, để các lô sau không tiếp tục triển khai một bản lỗi.
8. Biết khi nào phải dùng playbook quay lui **toàn đội máy**, kiểm tra health từ ngoài host và phối hợp với load balancer.

**Lưu ý về phạm vi:** Các ví dụ dùng Ubuntu Server 22.04/24.04, `apt`, systemd, Python trên managed node, OpenJDK 17 và một HTTP endpoint trả JSON. URL, IP, checksum, host và người dùng đều là **mẫu**, không phải tài nguyên có sẵn. Chỉ chạy trên hệ thống lab/staging đã được cấp phép. Không coi bài thực hành là giải pháp zero-downtime production hoàn chỉnh khi chưa có cân bằng tải, kiểm tra traffic thật và phương án cơ sở dữ liệu.

## 2. Kiến trúc và điều kiện thành công

```mermaid
flowchart TD
    A[CI/Control node: Ansible + release manifest] --> B[Kiểm tra version, checksum và inventory]
    B --> C[Canary: app01]
    C --> D{Health UP và đúng version?}
    D -- Không --> E[Quay về previous trên app01, báo FAIL]
    D -- Có --> F[Lô kế: app02 + app03]
    F --> G{Health từng máy đạt?}
    G -- Không --> H[Quay lui máy lỗi, chặn lô sau]
    G -- Có --> I[Xác minh toàn đội máy và ghi release]
    E --> J[Điều tra/Quay lui toàn đợt nếu cần]
    H --> J
```

Sơ đồ trên nói tới **quay lui trên từng host** bằng `block/rescue`. Nếu `app01` đã chuyển thành công nhưng `app02` thất bại, Ansible không tự đưa `app01` về bản cũ. Muốn toàn đội máy về một version, cần **một bước quay lui toàn cục riêng**; bài sẽ có playbook cho trường hợp đó.

### Các thành phần

| Thành phần | Vai trò | Giới hạn |
|---|---|---|
| Control node hoặc Execution Environment | Chạy playbook và quyết định lô | Cần SSH tới managed hosts; không nhất thiết tải JAR thay cho host |
| Artifact repository HTTPS | Lưu JAR theo version và checksum được duyệt | Phải bảo đảm artifact không bị ghi đè theo cùng version |
| `app01`, `app02`, `app03` | Ba managed nodes Ubuntu | Cần Python, systemd, Java và quyền `become` phù hợp |
| `/opt/demo-java/releases/<version>/app.jar` | Lưu từng release riêng | Phiên bản cũ phải được giữ lại để quay lui |
| `/opt/demo-java/current` | Symlink trỏ tới release đang dùng | Không dùng đường dẫn này làm thư mục dữ liệu ghi liên tục |
| `demo-java.service` | Systemd service chạy JAR qua `current` | Unit ổn định giữa các lần phát hành |
| `GET /actuator/health` | Kiểm tra `status=UP` và `version` | Chỉ chứng minh những phụ thuộc endpoint thực sự kiểm tra |

### Trạng thái mong muốn

```text
/opt/demo-java/
├── releases/
│   ├── 1.1.0/
│   │   └── app.jar
│   └── 1.2.0/
│       └── app.jar
└── current -> /opt/demo-java/releases/1.2.0
```

Mỗi bản phát hành là một thư mục riêng. Service luôn trỏ đến `/opt/demo-java/current/app.jar`; do đó việc chuyển phiên bản là thao tác đổi symlink rồi restart service. Quay lui là đổi symlink về release cũ rồi restart, **không tải lại JAR cũ từ mạng nếu nó đã được lưu an toàn**.

## 3. Chuẩn bị môi trường lab

### 3.1. Yêu cầu tối thiểu

- Một control node Linux có `ansible-core` và kết nối SSH tới ba VM Ubuntu; trong CI/Controller, runtime được cấp collections và credential tương ứng.
- Ba VM có Python tương thích với bản Ansible, systemd và `sudo`. Người kết nối `ansible_deploy` có quyền quản trị **trong lab** để cài JRE và tạo unit; không chia sẻ credential production.
- Các VM có thể tải artifact qua HTTPS và tin cậy CA của repository; nếu mạng production tách biệt, dùng mirror nội bộ hoặc bước phân phối qua control node.
- Có một **JAR thực sự chạy được** bằng `java -jar app.jar`, đọc biến môi trường `PORT` và cung cấp `GET /actuator/health` trả JSON, ví dụ `{"status":"UP","version":"1.2.0"}`.
- Các VM không có tiến trình khác giữ cổng `8080` và tài khoản ứng dụng có quyền đọc JAR; dung lượng đĩa đủ giữ ít nhất hai release.

Để tập trung vào Ansible, bạn có thể dùng Spring Boot JAR đã được đội phát triển đóng gói, bật health endpoint phù hợp và thêm trường version vào response theo hợp đồng của ứng dụng. **Spring Boot Actuator không mặc định trả trường `version` trong mọi ứng dụng**; cần tự bổ sung hoặc thay điều kiện kiểm tra version theo endpoint/header thực tế. Mục 4 cung cấp một ứng dụng Java nhỏ không phụ thuộc Spring Boot để thực hành được từ đầu.

### 3.2. Cấu trúc file dự án

```text
java-rolling-lab/
├── inventory/
│   └── staging.yml
├── release.yml
├── rollback.yml
├── playbooks/
│   ├── bootstrap.yml
│   ├── rolling-deploy.yml
│   └── rollback-all.yml
└── java-src/
    └── DemoApp.java
```

Đây là cấu trúc người học **tự tạo trong dự án lab**. Bài hiện tại chỉ ghi nội dung kiến thức Markdown, không tự tạo các tệp đó trong workspace.

### 3.3. Inventory và thông tin kết nối

```yaml
# inventory/staging.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.11
        app02.example.test:
          ansible_host: 192.0.2.12
        app03.example.test:
          ansible_host: 192.0.2.13
      vars:
        ansible_connection: ssh
        ansible_user: ansible_deploy
```

Các địa chỉ `192.0.2.x` thuộc dải tài liệu, không kết nối được nếu chưa thay bằng VM lab thật. Cấp SSH private key qua SSH agent, Machine Credential hoặc secret store của runner; **không lưu private key trong inventory**. Kiểm tra SSH host key bằng `known_hosts` hoặc host CA đã xác thực. Tài khoản `ansible_deploy` phải có quyền `sudo` được tổ chức cho phép, chỉ trên những VM cần quản lý.

```bash
# Chi kiem tra inventory/playbook, khong thay doi may dich.
ansible-inventory -i inventory/staging.yml --graph

# Kiem tra ket noi SSH va Python tren cac VM lab.
ansible -i inventory/staging.yml appservers -m ansible.builtin.ping
```

`ansible.builtin.ping` ở đây không phải ICMP; nó kiểm tra kết nối và khả năng thực thi module Python trên Linux. Nếu gặp `UNREACHABLE`, xử lý SSH, mạng, host key và tài khoản trước khi triển khai; không tắt host-key checking chỉ để vượt lỗi.

## 4. Tạo một JAR nhỏ có endpoint health để thử nghiệm

Nếu chưa có artifact Java sẵn, có thể tạo một ứng dụng Java SE tối giản bằng `jdk.httpserver` của JDK 17. Ứng dụng chỉ trả kết quả health và phiên bản, **không đại diện cho health check production** có database, queue hoặc phụ thuộc bên ngoài.

```java
// java-src/DemoApp.java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.io.IOException;
import java.io.OutputStream;

public final class DemoApp {
    private static final String VERSION = "1.1.0";

    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(System.getenv().getOrDefault("PORT", "8080"));
        HttpServer server = HttpServer.create(
            new InetSocketAddress("0.0.0.0", port), 0);

        server.createContext("/actuator/health", exchange -> {
            sendJson(exchange, 200,
                "{\"status\":\"UP\",\"version\":\"" + VERSION + "\"}");
        });
        server.createContext("/", exchange -> {
            sendJson(exchange, 200, "{\"version\":\"" + VERSION + "\"}");
        });
        server.start();
    }

    private static void sendJson(HttpExchange exchange, int status, String json)
            throws IOException {
        byte[] data = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json");
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(data);
        }
    }
}
```

**Mục đích mã nguồn:** Cho phép bạn tạo hai JAR với giá trị `VERSION` khác nhau và một endpoint health có cấu trúc JSON rõ ràng. Trên hệ thống thật, không công khai endpoint quản trị không xác thực ra Internet; dùng mạng nội bộ, firewall, authentication phù hợp hoặc bind interface theo chính sách. Mã ví dụ chỉ hỗ trợ GET về mặt hành vi đơn giản, chưa xử lý method, signal shutdown, dependency readiness, TLS hoặc logging production.

Trên máy build có JDK 17:

```bash
cd java-src

# JDK co javac va jar; may dich chi can JRE.
javac --add-modules jdk.httpserver DemoApp.java
jar --create --file app.jar --main-class DemoApp DemoApp.class

# Thu ngay tren may build, PORT mac dinh 8080.
java --add-modules jdk.httpserver -jar app.jar
```

Trong một terminal khác trên máy build:

```bash
curl --fail --silent http://127.0.0.1:8080/actuator/health
# Du kien: {"status":"UP","version":"1.1.0"}
```

Sau đó dừng ứng dụng thử và đưa JAR version `1.1.0` lên artifact repository được phép. Để tạo bản `1.2.0`, sửa **chỉ giá trị** `VERSION = "1.2.0"`, build JAR mới và lưu ở một **đường dẫn phiên bản khác**. Mỗi JAR có checksum SHA-256 riêng. Không sửa JAR `1.1.0` sau khi phát hành; không để cùng một version trỏ đến hai nội dung khác nhau.

```bash
# Tren may build tin cay, kiem tra checksum cua tung artifact truoc khi publish.
sha256sum app.jar
```

Lưu checksum do hệ thống phát hành đáng tin cậy cung cấp vào manifest; không sao chép một hash mẫu rồi tin đó là hash của JAR thực. Repo trong ví dụ dùng HTTPS tại `https://artifacts.example.test/demo-java/<version>/app.jar`: đây là endpoint **giả định**, cần thay bằng repository/mirror thật và cơ chế xác thực được duyệt.

## 5. Khóa thông tin bản phát hành

Thay vì truyền một tên file mơ hồ như `app-latest.jar`, tạo manifest có **version**, **checksum** và **nguồn artifact**. Giá trị checksum phải khớp nội dung JAR thực sự được duyệt:

```yaml
# release.yml — gia tri se duoc thay tren lab khi publish artifact.
---
java_release_version: '1.1.0'
java_release_sha256: 'THAY_BANG_64_KY_TU_HEX_SHA256_CUA_JAR_THAT'
java_artifact_base_url: 'https://artifacts.example.test/demo-java'
java_root: /opt/demo-java
java_service: demo-java
java_app_port: 8080
```

Chuỗi `THAY_BANG_...` cố ý **không phải checksum hợp lệ**. Phải thay trước khi chạy thật; bước `assert` trong playbook sẽ từ chối checksum không có đúng 64 ký tự hex. Sau khi `1.1.0` chạy ổn định, đổi `java_release_version` và `java_release_sha256` thành thông tin đã duyệt của `1.2.0`. Giữ bản manifest tương ứng từng release trong Git hoặc hệ thống phát hành có lịch sử thay đổi, được review và phê duyệt.

**Tại sao phải kiểm tra checksum?** HTTPS bảo vệ kết nối tới repository nhưng không đủ để bảo đảm một JAR chưa bị thay đổi do lỗi xuất bản, cache hoặc quyền ghi quá rộng. `get_url` với `checksum: 'sha256:<hash>'` kiểm tra artifact nhận được đúng nội dung đã ghim. Tuy nhiên, nếu kẻ tấn công đồng thời kiểm soát JAR và manifest checksum, SHA-256 không tự chứng minh nguồn xuất bản: cần kiểm soát quyền tạo manifest, nguồn repository, và chữ ký/provenance nếu chính sách yêu cầu.

### Giữ các release bất biến

Quy ước `/opt/demo-java/releases/<version>/app.jar` là **immutable release**: không sửa nội dung JAR bên dưới một version đã phát hành. Để hỗ trợ nguyên tắc này, playbook triển khai sẽ:

1. Kiểm tra nếu JAR của version đích đã tồn tại thì checksum **phải** trùng manifest.
2. Chỉ tải JAR nếu chưa tồn tại; không thay thế một JAR đang nằm dưới version cũ.
3. Kiểm tra checksum sau khi tải.
4. Chỉ cập nhật symlink `current` sau khi artifact đích được xác nhận hợp lệ.

Điều này còn giúp lần triển khai lặp lại không vô tình thay nội dung của phiên bản đang hoạt động.

## 6. Bootstrap một lần: Java, tài khoản ứng dụng và systemd

Tách chuẩn bị hệ thống ra khỏi bước chuyển release. Khi triển khai một JAR mới và cần quay lui, **không nên đồng thời thay phiên bản Java, cấu hình systemd, schema database hoặc account permissions** trong cùng thao tác không thể hoàn tác. Những thay đổi nền tảng nên có kiểm thử và kế hoạch riêng.

Tạo `playbooks/bootstrap.yml`:

```yaml
# playbooks/bootstrap.yml
---
- name: Prepare Ubuntu hosts for the Java application
  hosts: appservers
  gather_facts: false
  become: true
  serial: 1
  vars_files:
    - ../release.yml

  tasks:
    - name: Install OpenJDK 17 runtime
      ansible.builtin.apt:
        name: openjdk-17-jre-headless
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Create application group
      ansible.builtin.group:
        name: demoapp
        system: true
        state: present

    - name: Create unprivileged application account
      ansible.builtin.user:
        name: demoapp
        group: demoapp
        system: true
        create_home: false
        shell: /usr/sbin/nologin
        state: present

    - name: Create release storage root
      ansible.builtin.file:
        path: '{{ java_root }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Create immutable release storage
      ansible.builtin.file:
        path: '{{ java_root }}/releases'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Install stable systemd service unit
      ansible.builtin.copy:
        dest: /etc/systemd/system/demo-java.service
        owner: root
        group: root
        mode: '0644'
        content: |
          [Unit]
          Description=Demo Java Application
          Wants=network-online.target
          After=network-online.target

          [Service]
          Type=simple
          User=demoapp
          Group=demoapp
          Environment=PORT={{ java_app_port }}
          WorkingDirectory={{ java_root }}/current
          ExecStart=/usr/bin/java --add-modules jdk.httpserver -jar {{ java_root }}/current/app.jar
          Restart=on-failure
          RestartSec=3
          NoNewPrivileges=true
          PrivateTmp=true

          [Install]
          WantedBy=multi-user.target

    - name: Reload systemd and enable service for future starts
      ansible.builtin.systemd_service:
        name: demo-java
        daemon_reload: true
        enabled: true
```

Ở bước bootstrap này, **service được enable nhưng chưa `started`**: JAR chưa được phân phối và symlink `current` chưa tồn tại. Unit là nội dung giả định cho Java SE lab ở mục 4. Với Spring Boot, tùy môi trường, bỏ `--add-modules jdk.httpserver`, cấu hình `--server.port`/biến môi trường phù hợp và bổ sung systemd hardening, log, resource limits, secret delivery nếu cần.

Tài khoản `demoapp` không có shell đăng nhập tương tác, không cần quyền root và chỉ đọc thư mục release do root sở hữu. File cấu hình hoặc dữ liệu ứng dụng cần ghi phải nằm ở thư mục **riêng có ACL/owner thích hợp**, không ghi vào thư mục release bất biến. Các tùy chọn `NoNewPrivileges` và `PrivateTmp` chỉ là những biện pháp hardening cơ bản; hệ thống thật cần threat model và kiểm thử tương thích.

Chạy trên VM lab sau khi được cấp quyền:

```bash
ansible-playbook -i inventory/staging.yml playbooks/bootstrap.yml --syntax-check
ansible-playbook -i inventory/staging.yml playbooks/bootstrap.yml
```

Nếu `apt` không cài được OpenJDK, kiểm tra Ubuntu repository/proxy/CA/architecture và phiên bản distro. Nếu service unit thay đổi ở lần bootstrap tiếp theo, cần đánh giá **liệu service đang chạy phải restart để áp dụng unit mới hay không**; bài này cố ý coi unit là baseline ổn định và chỉ dùng playbook rolling cho các lần nâng phiên bản JAR.

## 7. Trước khi chuyển release: kiểm tra tính an toàn

Rolling deployment phải biết **phiên bản đang chạy trước khi thay đổi**. Trên mỗi host, `/opt/demo-java/current` hoặc chưa tồn tại (lần triển khai đầu) hoặc phải là **symlink** trỏ về một thư mục release đã quản lý. Nếu `current` là một thư mục bình thường hoặc symlink trỏ ra ngoài vùng được phép, không được ghi đè một cách mù quáng.

Chúng ta sẽ dùng:

- `ansible.builtin.stat` với `follow: false` để đọc thông tin symlink mà không tự đi theo link.
- `stat.lnk_source` để lưu đường dẫn đích đã được xác định của symlink nếu có.
- `ansible.builtin.assert` để từ chối `current` không hợp lệ, checksum sai hoặc version ngoài format cho phép.
- `ansible.builtin.uri` để kiểm tra **bản đang hoạt động khỏe** trước khi cố gắng chuyển; nếu baseline đã hỏng, không nên coi rollback về nó là phương án chắc chắn.
- `ansible.builtin.get_url` để chuẩn bị và kiểm tra JAR đích **trước khi cập nhật symlink**.

### Vì sao không xóa JAR cũ ngay sau khi cập nhật?

Quay lui nhanh dựa trên **release trước còn nằm trên đĩa**. Nếu playbook xóa mọi thư mục ngoại trừ release mới sau khi health check đạt, rollback sẽ phải tải artifact cũ, chịu phụ thuộc mạng/quyền và có thể thất bại khi sự cố đang diễn ra. Nên giữ một số bản đã duyệt theo chính sách retention và dọn cẩn thận **sau cửa sổ quan sát**, không tự động xóa ngay trong `rescue`.

### Không coi `--check` là một deploy thử hoàn chỉnh

Một số module khi chạy `--check` không tạo file/symlink, khiến health check hoặc `stat` sau đó không phản ánh trạng thái giả định. Playbook rolling trong bài sẽ **từ chối chạy toàn bộ ở check mode** để tránh người học hiểu nhầm một phiên chạy không ghi dữ liệu thành đã kiểm thử đủ rollback. Trước khi chạm tới máy thật, dùng `--syntax-check`, `--list-hosts`, kiểm tra manifest/artifact và thử trên lab; nếu cần dry-run có ý nghĩa, thiết kế playbook preflight riêng chỉ đọc.

## 8. Playbook rolling deployment: canary, health và quay lui từng host

Tạo `playbooks/rolling-deploy.yml` theo cấu trúc dưới đây. Đây là **toàn bộ playbook**, không phải các task rời cần tự đoán vị trí ghép. Các bước được chia làm hai giai đoạn quan trọng:

1. **Preflight và chuẩn bị artifact**: kiểm tra biến, ghi nhớ phiên bản cũ, kiểm tra sức khỏe hiện tại, tải JAR đích và xác minh checksum. Nếu lỗi ở đây, symlink `current` chưa được chuyển nên không cần chạy rollback.
2. **Kích hoạt release trong `block`**: cập nhật symlink, restart nếu cần, kiểm tra HTTP health và version. Nếu có lỗi, `rescue` cố gắng trả host về bản cũ hoặc dừng lần deploy đầu; sau đó **`fail`** để Ansible chặn việc tiếp tục các batch sau.

```yaml
# playbooks/rolling-deploy.yml
---
- name: Roll out a validated Java release in controlled batches
  hosts: appservers
  gather_facts: false
  become: true
  serial: [1, 2]
  any_errors_fatal: true
  vars_files:
    - ../release.yml
  vars:
    java_release_dir: '{{ java_root }}/releases/{{ java_release_version }}'
    java_release_jar: '{{ java_release_dir }}/app.jar'
    java_current: '{{ java_root }}/current'

  pre_tasks:
    - name: Require real deploy instead of simulating rollback with check mode
      ansible.builtin.assert:
        that:
          - not ansible_check_mode
        fail_msg: Use syntax and read-only preflight for preview, not --check.

    - name: Validate release inputs and fixed lab target
      ansible.builtin.assert:
        that:
          - java_root == '/opt/demo-java'
          - java_service == 'demo-java'
          - java_release_version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - java_release_sha256 is match('^[0-9A-Fa-f]{64}$')
          - (java_app_port | int) >= 1024
          - (java_app_port | int) <= 65535
          - java_artifact_base_url is match('^https://')
        fail_msg: Release manifest is incomplete, malformed or not approved.

    - name: Inspect current release symlink without following it
      ansible.builtin.stat:
        path: '{{ java_current }}'
        follow: false
      register: java_current_stat

    - name: Refuse unexpected current path type
      ansible.builtin.assert:
        that:
          - >-
            (not java_current_stat.stat.exists)
            or (java_current_stat.stat.islnk | default(false))
        fail_msg: Current path must be absent or a managed symlink.

    - name: Remember prior active release for this host
      ansible.builtin.set_fact:
        java_had_previous: '{{ java_current_stat.stat.islnk | default(false) }}'
        java_previous_target: '{{ java_current_stat.stat.lnk_source | default("") }}'
        java_previous_version: >-
          {{ (java_current_stat.stat.lnk_source | default("")) | basename }}

    - name: Refuse prior symlink outside managed release storage
      ansible.builtin.assert:
        that:
          - >-
            java_previous_target is
            match('^/opt/demo-java/releases/[A-Za-z0-9][A-Za-z0-9._-]*$')
        fail_msg: Prior release target is outside the approved directory.
      when: java_had_previous | bool

    - name: Inspect previous JAR before relying on rollback
      ansible.builtin.stat:
        path: '{{ java_previous_target }}/app.jar'
        follow: false
      register: java_previous_jar
      when: java_had_previous | bool

    - name: Require a real previous release if current is present
      ansible.builtin.assert:
        that:
          - java_previous_jar.stat.exists
          - java_previous_jar.stat.isreg
        fail_msg: Current link has no regular previous JAR to roll back to.
      when: java_had_previous | bool

    - name: Check current health before modifying a running service
      ansible.builtin.uri:
        url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
        method: GET
        status_code: [200, 503]
        return_content: true
        timeout: 5
      register: java_before_health
      retries: 3
      delay: 3
      until: >-
        (java_before_health.status | default(0) | int == 200)
        and ((java_before_health.json | default({})).get('status', '') == 'UP')
        and ((java_before_health.json | default({})).get('version', '')
             == java_previous_version)
      changed_when: false
      when: java_had_previous | bool

    - name: Ensure destination directory for the new version exists
      ansible.builtin.file:
        path: '{{ java_release_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Inspect existing JAR for this exact release version
      ansible.builtin.stat:
        path: '{{ java_release_jar }}'
        follow: false
        get_checksum: true
        checksum_algorithm: sha256
      register: java_existing_jar

    - name: Reject attempt to overwrite a released version with different bytes
      ansible.builtin.assert:
        that:
          - java_existing_jar.stat.isreg
          - >-
            (java_existing_jar.stat.checksum | lower)
            == (java_release_sha256 | lower)
        fail_msg: Existing JAR checksum differs; release versions are immutable.
      when: java_existing_jar.stat.exists

    - name: Download JAR only when the version has not been staged
      ansible.builtin.get_url:
        url: '{{ java_artifact_base_url }}/{{ java_release_version }}/app.jar'
        dest: '{{ java_release_jar }}'
        checksum: 'sha256:{{ java_release_sha256 }}'
        owner: root
        group: root
        mode: '0644'
        validate_certs: true
      when: not java_existing_jar.stat.exists

    - name: Calculate checksum after staging JAR
      ansible.builtin.stat:
        path: '{{ java_release_jar }}'
        get_checksum: true
        checksum_algorithm: sha256
        follow: false
      register: java_staged_jar

    - name: Verify staged artifact before switching service
      ansible.builtin.assert:
        that:
          - java_staged_jar.stat.exists
          - java_staged_jar.stat.isreg
          - >-
            (java_staged_jar.stat.checksum | lower)
            == (java_release_sha256 | lower)
        fail_msg: Artifact was not staged with its approved SHA-256.

  tasks:
    - name: Activate and validate one host or restore its previous release
      block:
        - name: Point current symlink to the validated release
          ansible.builtin.file:
            src: '{{ java_release_dir }}'
            dest: '{{ java_current }}'
            state: link
            force: true
          register: java_activation

        - name: Restart service after release symlink changes
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: restarted
          when: java_activation.changed

        - name: Ensure service is started when release is already active
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: started

        - name: Wait until new release is UP and reports the expected version
          ansible.builtin.uri:
            url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
            method: GET
            status_code: [200, 503]
            return_content: true
            timeout: 5
          register: java_new_health
          retries: 12
          delay: 5
          until: >-
            (java_new_health.status | default(0) | int == 200)
            and ((java_new_health.json | default({})).get('status', '') == 'UP')
            and ((java_new_health.json | default({})).get('version', '')
                 == java_release_version)
          changed_when: false

      rescue:
        - name: Repoint symlink to previous release if one existed
          ansible.builtin.file:
            src: '{{ java_previous_target }}'
            dest: '{{ java_current }}'
            state: link
            force: true
          when:
            - java_had_previous | bool
            - java_previous_target != java_release_dir

        - name: Restart original service after restoring the symlink
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: restarted
          when:
            - java_had_previous | bool
            - java_previous_target != java_release_dir

        - name: Require former release to be healthy after rollback
          ansible.builtin.uri:
            url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
            method: GET
            status_code: [200, 503]
            return_content: true
            timeout: 5
          register: java_rollback_health
          retries: 12
          delay: 5
          until: >-
            (java_rollback_health.status | default(0) | int == 200)
            and ((java_rollback_health.json | default({})).get('status', '') == 'UP')
            and ((java_rollback_health.json | default({})).get('version', '')
                 == java_previous_version)
          changed_when: false
          when:
            - java_had_previous | bool
            - java_previous_target != java_release_dir

        - name: Stop unverified service on a first-ever install
          ansible.builtin.systemd_service:
            name: '{{ java_service }}'
            state: stopped
          when: not (java_had_previous | bool)

        - name: Remove current link when no previous release existed
          ansible.builtin.file:
            path: '{{ java_current }}'
            state: absent
          when: not (java_had_previous | bool)

        - name: Mark deployment failed even if host rollback succeeded
          ansible.builtin.fail:
            msg: >-
              Deployment of {{ java_release_version }} failed on
              {{ inventory_hostname }}. Previous release was restored
              when available; investigate before resuming other batches.
```

### Tại sao code được sắp xếp như vậy?

**Thứ nhất, chuẩn bị JAR trước khi dừng dịch vụ.** Lỗi mạng, checksum hoặc thiếu artifact thường xảy ra khi tải; những lỗi đó phải được phát hiện trước khi chuyển symlink để không tạo downtime không cần thiết.

**Thứ hai, không sửa JAR của version đã có.** Nếu `1.2.0/app.jar` tồn tại nhưng checksum khác bản được phê duyệt, playbook dừng; nó không ghi đè JAR rồi khởi động lại mà không có lịch sử thay đổi.

**Thứ ba, lưu previous target theo từng host.** Các host có thể đang ở release khác nhau nếu một đợt trước dở dang. Biến `java_previous_target` thuộc host hiện tại, nên rescue trả đúng về trạng thái **của chính host ấy**, không tùy tiện giả định toàn hệ thống đều đang ở `1.1.0`.

**Thứ tư, health phải kiểm tra cả trạng thái và version.** Nếu service cũ vẫn chạy hoặc startup thất bại mà endpoint của một tiến trình khác vẫn trả `200`, chỉ nhìn mã HTTP có thể báo thành công giả. Phiên bản trong response giúp phát hiện không đúng binary; với ứng dụng thật nên thêm readiness của database/queue và kiểm tra qua đường lưu lượng cần phục vụ.

**Thứ năm, rollback là một bước khôi phục, không phải biến thất bại thành thành công.** `rescue` cố gắng đưa máy lỗi về release trước, nhưng task `ansible.builtin.fail` cuối block vẫn đánh dấu job thất bại. Với `any_errors_fatal: true`, Ansible không tiếp tục sang batch sau khi batch hiện tại có lỗi chưa được khôi phục thành kết quả thành công.

**Thứ sáu, có giới hạn trong lần triển khai đầu.** Khi chưa có previous symlink, không có version cũ để quay về. Rescue sẽ dừng service và bỏ current link, đồng thời đánh dấu lỗi. Đây là lý do cần bootstrap và thử bản ổn định đầu tiên trên lab trước khi dùng rolling upgrade ở production.

### Các giả định triển khai

- Service `demo-java` đã được bootstrap; thư mục `releases` và user `demoapp` tồn tại.
- `current` là symlink do workflow quản lý. Nếu path là thư mục thật, playbook từ chối để tránh xóa/ghi đè dữ liệu không thuộc quản lý.
- Artifact repository có JAR theo version và checksum thực; host có quyền tải. Nếu cần token registry, phải bổ sung phương thức cấp secret an toàn theo tài liệu module, không đưa credential vào URL hoặc log.
- `/actuator/health` chỉ mở trên mạng được phép; ứng dụng demo trả `status` và `version` như mục 4. Playbook thực hiện kiểm tra từ **chính managed host** tới `127.0.0.1`.
- Nếu hệ thống có nhiều ứng dụng dùng chung port, session state hoặc database, cần thêm kiểm soát cạnh tranh, readiness và migration trước khi áp dụng mô hình này.

**Quan trọng về phạm vi lỗi:** Nếu một host lỗi **trước** task kích hoạt (ví dụ tải JAR thất bại), playbook sẽ thất bại mà không chạy `rescue`, vì active release chưa bị chuyển. Nếu lỗi xảy ra **sau** khi kích hoạt, `rescue` được gọi. Nếu chính thao tác rollback thất bại, job vẫn thất bại và cần can thiệp; không tuyên bố host đã an toàn khi health check rollback chưa đạt.

## 9. Thực hiện kịch bản triển khai trên lab

### 9.1. Bước 1 — Đưa version ổn định lên ba máy

Trước hết xây và phát hành JAR `1.1.0` với endpoint health trả `{"status":"UP","version":"1.1.0"}`; thay checksum trong `release.yml` bằng SHA-256 thực do quy trình build/phát hành kiểm tra. Chạy bootstrap, rồi deploy:

```bash
# Luon xem truoc pham vi host va phan tich playbook.
ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml --syntax-check

ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml --list-hosts

# Chi chay tren VM lab da co JAR va quyen truy cap artifact.
ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml
```

Ở lần đầu, chưa có `current` trên các máy. Playbook chuẩn bị `1.1.0`, tạo symlink và khởi động dịch vụ. Khi health của canary đạt, Ansible mới chạy batch tiếp. Nếu version `1.1.0` lỗi trên canary và không có bản cũ, rescue **dừng dịch vụ và xóa symlink**, rồi đánh dấu job thất bại để bạn sửa artifact/môi trường lab.

Kiểm tra trực tiếp một VM đã được cấp phép:

```bash
# Cac lenh minh hoa chay tren managed host Linux.
readlink -f /opt/demo-java/current
sudo systemctl status demo-java
curl --fail --silent http://127.0.0.1:8080/actuator/health
```

Kỳ vọng `current` trỏ tới thư mục `1.1.0`, service `active (running)` và endpoint trả `UP` cùng version `1.1.0`. Nếu chỉ nhìn `systemctl is-active`, bạn chưa biết ứng dụng có thực sự trả response mong muốn không.

### 9.2. Bước 2 — Triển khai version mới theo lô

Tạo và phát hành JAR `1.2.0`, cập nhật **cả** `java_release_version` và `java_release_sha256` trong `release.yml`. Sau đó chạy lại playbook rolling. Kết quả mong đợi:

- Trên `app01`, JAR `1.2.0` được xác minh, `current` chuyển sang `1.2.0`, systemd restart và endpoint phải trả `UP` + `1.2.0`.
- Chỉ khi `app01` thành công, batch tiếp theo mới cập nhật `app02` và `app03`.
- Mỗi host vẫn giữ `releases/1.1.0/app.jar` để quay lui.
- Job chỉ được đánh dấu thành công khi cả ba host đều qua các bước kiểm chứng.

**Lưu ý:** `serial: [1, 2]` không hứa hẹn triển khai cùng lúc chính xác hai máy bất kể `forks` hoặc tốc độ kết nối. Nó giới hạn số host được đưa vào batch theo chiến lược Ansible; trong cùng batch, host có thể có tiến độ khác nhau. Nếu một host trong batch hai máy lỗi, host kia có thể đã chuyển release trước khi lỗi được phát hiện.

### 9.3. Bước 3 — Thử lại để kiểm tra idempotency

```bash
ansible-playbook -i inventory/staging.yml \
  playbooks/rolling-deploy.yml
```

Nếu không có ai thay đổi release, symlink hoặc trạng thái dịch vụ, lượt chạy thứ hai dự kiến:

- Không tải lại JAR nếu file đã tồn tại với checksum đúng.
- Không đổi `current` vì symlink đã trỏ tới version đích.
- Không restart service chỉ để “làm lại” deployment.
- Vẫn chạy HTTP GET kiểm tra health và version.

Một số task đọc trạng thái hoặc bảo đảm quyền có thể trả `ok`; một task `changed` bất thường là dấu hiệu cần điều tra. Không ép `changed_when: false` lên thao tác sửa thật chỉ để làm báo cáo trông đẹp.

### 9.4. Bước 4 — Giả lập lỗi để quan sát rollback

Trong **lab**, tạo một JAR `1.2.1` cố tình trả `{"status":"DOWN","version":"1.2.1"}` hoặc một health endpoint không trả JSON đúng schema, rồi phát hành với checksum thực. Chỉ đổi version và checksum để chạy lại rolling. Kỳ vọng:

1. Ansible tải và xác minh `1.2.1`.
2. Canary đổi `current`, restart dịch vụ; health không đạt sau số lần retry đã giới hạn.
3. `rescue` trỏ `current` về `1.2.0`, restart và kiểm tra health `1.2.0`.
4. Task `fail` kết thúc job thất bại; batch sau **không tiếp tục** triển khai `1.2.1`.
5. Bản `1.2.1` có thể vẫn nằm trong thư mục `releases` để điều tra; không bao giờ coi nó là active sau rollback thành công.

Bạn cũng có thể thử sai checksum. Trường hợp này phải thất bại **trước khi symlink đổi**, không có downtime do rollout và không cần rescue. Đừng giả lập lỗi bằng cách xóa file hệ thống quan trọng, sửa sudoers production hay ngắt mạng quản trị của máy thật.

## 10. Quay lui toàn đợt: đưa cả đội máy về version được duyệt

Rollback trên từng host trong mục 8 **không tự hoàn tác các host đã thành công ở batch trước**. Nếu `app01` đã lên `1.2.0` thành công nhưng `app02` thất bại, sau khi job dừng hệ thống có thể ở trạng thái pha trộn: một máy `1.2.0`, hai máy `1.1.0`. Đó là hệ quả có chủ ý của rolling deployment, không phải lỗi của `block/rescue`.

Khi quyết định phải quay **toàn bộ đội máy** về `1.1.0`, dùng một rollback manifest riêng:

```yaml
# rollback.yml
---
java_rollback_version: '1.1.0'
java_rollback_sha256: 'THAY_BANG_64_KY_TU_HEX_SHA256_CUA_JAR_CU'
```

Không đoán version cũ dựa trên `latest` của registry. Version rollback phải được **phê duyệt**, còn JAR cũ phải có sẵn và đúng checksum trên mọi host thuộc phạm vi quay lui. Nếu một host không có JAR cũ, dừng và chuẩn bị lại artifact an toàn trước khi đảo symlink.

Tạo `playbooks/rollback-all.yml`:

```yaml
# playbooks/rollback-all.yml
---
- name: Restore a previously approved release across appservers
  hosts: appservers
  gather_facts: false
  become: true
  serial: [1, 2]
  any_errors_fatal: true
  vars_files:
    - ../release.yml
    - ../rollback.yml
  vars:
    java_rollback_dir: '{{ java_root }}/releases/{{ java_rollback_version }}'
    java_rollback_jar: '{{ java_rollback_dir }}/app.jar'
    java_current: '{{ java_root }}/current'

  pre_tasks:
    - name: Reject check mode for a real rollback transaction
      ansible.builtin.assert:
        that:
          - not ansible_check_mode

    - name: Verify target rollback version and hash are approved
      ansible.builtin.assert:
        that:
          - java_root == '/opt/demo-java'
          - java_service == 'demo-java'
          - java_rollback_version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - java_rollback_sha256 is match('^[0-9A-Fa-f]{64}$')

    - name: Inspect target rollback artifact on this host
      ansible.builtin.stat:
        path: '{{ java_rollback_jar }}'
        follow: false
        get_checksum: true
        checksum_algorithm: sha256
      register: java_rollback_file

    - name: Refuse missing or modified rollback artifact
      ansible.builtin.assert:
        that:
          - java_rollback_file.stat.exists
          - java_rollback_file.stat.isreg
          - >-
            (java_rollback_file.stat.checksum | lower)
            == (java_rollback_sha256 | lower)
        fail_msg: The requested rollback JAR is missing or has a wrong hash.

    - name: Inspect current active path
      ansible.builtin.stat:
        path: '{{ java_current }}'
        follow: false
      register: java_before_rollback

    - name: Refuse replacing an unmanaged regular path
      ansible.builtin.assert:
        that:
          - >-
            (not java_before_rollback.stat.exists)
            or (java_before_rollback.stat.islnk | default(false))

  tasks:
    - name: Activate approved rollback release
      ansible.builtin.file:
        src: '{{ java_rollback_dir }}'
        dest: '{{ java_current }}'
        state: link
        force: true
      register: java_rollback_link

    - name: Restart when the active symlink changed
      ansible.builtin.systemd_service:
        name: '{{ java_service }}'
        state: restarted
      when: java_rollback_link.changed

    - name: Ensure target service is started
      ansible.builtin.systemd_service:
        name: '{{ java_service }}'
        state: started

    - name: Require old release to be healthy and report its exact version
      ansible.builtin.uri:
        url: 'http://127.0.0.1:{{ java_app_port }}/actuator/health'
        method: GET
        status_code: [200, 503]
        return_content: true
        timeout: 5
      register: java_rollback_result
      retries: 12
      delay: 5
      until: >-
        (java_rollback_result.status | default(0) | int == 200)
        and ((java_rollback_result.json | default({})).get('status', '') == 'UP')
        and ((java_rollback_result.json | default({})).get('version', '')
             == java_rollback_version)
      changed_when: false
```

Kiểm tra trước rồi quay lui **trên đúng inventory và phạm vi đã duyệt**:

```bash
ansible-playbook -i inventory/staging.yml \
  playbooks/rollback-all.yml --syntax-check

ansible-playbook -i inventory/staging.yml \
  playbooks/rollback-all.yml --list-hosts

# Chay rollback that tren lab/staging sau approval.
ansible-playbook -i inventory/staging.yml \
  playbooks/rollback-all.yml
```

Playbook rollback toàn cục cũng dùng `serial` và kiểm tra health. Nếu một host thiếu artifact hoặc không khởi động được bản cũ, job **thất bại và dừng các batch tiếp theo**; đây là tình huống cần xử lý sự cố, không phải lý do để tự động đổi sang một version không có trong manifest.

**Phân biệt hai kiểu rollback:** `rescue` ở mục 8 là cơ chế khôi phục host vừa triển khai lỗi, dựa trên symlink đã chụp **trước thao tác của host đó**. `rollback-all.yml` là quyết định vận hành có phạm vi toàn đội máy, dùng **version và checksum đã duyệt**. Nếu deployment đang sử dụng hai bản tương thích không đồng nhất, rollback toàn cục vẫn cần xem xét hợp đồng API và schema DB; đảo JAR không tự đảo migration dữ liệu.

## 11. Kiểm tra sức khỏe đúng lớp: localhost, từ ngoài và qua load balancer

Health check `http://127.0.0.1:8080/actuator/health` chạy trên managed host và chứng minh tiến trình ở máy đó trả phản hồi. Nó **không tự chứng minh** rằng người dùng cuối đi qua load balancer có thể truy cập ứng dụng.

| Kiểu kiểm tra | Nơi thực thi | Điều phát hiện | Chưa chứng minh được |
|---|---|---|---|
| Systemd `state: started` | Trên managed node | Process/service được systemd quản lý đã chạy | HTTP readiness, DB kết nối, app version |
| HTTP `127.0.0.1` | Trên managed node | Endpoint cục bộ hoạt động và trả dữ liệu mong đợi | Firewall, LB, DNS hoặc TLS ngoài host |
| HTTP đến IP host từ control node | `delegate_to: localhost` | Controller có đường mạng đến app | Đường lưu lượng thật của người dùng qua LB |
| Synthetic transaction qua LB | Điểm quan sát như khách hàng/monitoring | Routing/TLS và một luồng ứng dụng thực | Từng dependency không nằm trong transaction |
| Readiness có kiểm tra DB/queue | Trong ứng dụng | Phụ thuộc quan trọng đáp ứng hợp đồng health | Khả năng chịu tải và độ trễ dưới áp lực thật |

### 11.1. Kiểm tra từ control node tới từng VM

Nếu mạng lab cho phép control node kết nối tới cổng ứng dụng của các VM, có thể bổ sung playbook sau **sau** lượt triển khai:

```yaml
# playbooks/external-verify.yml — playbook tuy chon
---
- name: Verify each selected appserver from the Ansible control node
  hosts: appservers
  gather_facts: false
  become: false
  serial: 1
  vars_files:
    - ../release.yml
  tasks:
    - name: Check HTTP availability and exact version from outside the VM
      ansible.builtin.uri:
        url: 'http://{{ hostvars[inventory_hostname].ansible_host | default(inventory_hostname) }}:{{ java_app_port }}/actuator/health'
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      delegate_to: localhost
      register: java_external_health
      retries: 5
      delay: 3
      until: >-
        (java_external_health.status | default(0) | int == 200)
        and ((java_external_health.json | default({})).get('status', '') == 'UP')
        and ((java_external_health.json | default({})).get('version', '')
             == java_release_version)
      changed_when: false
```

Đoạn external verify cần network route/firewall cho phép controller đến cổng 8080 và tuân theo chính sách TLS/auth của ứng dụng. Nếu traffic ứng dụng dùng HTTPS, thay bằng HTTPS với CA được tin cậy. URL được đặt trên một dòng để không vô tình đưa dấu cách vào hostname hoặc port khi YAML gấp dòng. **Lưu ý ngữ cảnh delegation:** `ansible_host` của task có thể được đánh giá theo host được ủy quyền; dùng `hostvars[inventory_hostname].ansible_host` để lấy địa chỉ của **managed host gốc** cần kiểm tra.

### 11.2. Rolling deployment sau load balancer

Trên production có load balancer, trình tự an toàn hơn cho **từng host** thường là:

1. Đánh dấu host không nhận **kết nối mới** từ load balancer.
2. Chờ các request/connection hiện tại hoàn thành theo timeout phù hợp (drain).
3. Kiểm tra host cũ có đủ điều kiện rollback, tải artifact mới và xác minh.
4. Đổi symlink/restart; xác minh health cục bộ và, nếu cần, từ một điểm quan sát bên ngoài.
5. Đưa host trở lại LB **chỉ sau khi readiness đạt**.
6. Khi lỗi, rollback và kiểm tra sức khỏe bản cũ; chỉ gắn lại LB nếu bản cũ thật sự khỏe.
7. Ghi lại job ID, batch, version, kết quả health và mức lỗi người dùng.

Trong Ansible, thao tác drain/add lại LB có thể dùng collection/API chính thức hoặc `ansible.builtin.uri` **trên control node/gateway** với token theo quyền tối thiểu. Đây là các bước **phụ thuộc nhà cung cấp LB**, không thể viết một đoạn API chung đúng cho Nginx, HAProxy, AWS ALB và các loại load balancer khác. Không tự giả định `serial: 1` đủ để không làm gián đoạn kết nối đang phục vụ.

### 11.3. Nhiều lô và ngưỡng sức khỏe

Ở batch hai host, `any_errors_fatal: true` ngăn việc tiếp tục sau batch có lỗi nhưng **không đảo tự động một host khác trong cùng batch nếu host đó đã thành công**. Muốn đảm bảo toàn đội về cùng một version, dùng quyết định global rollback sau khi xác nhận trạng thái của toàn hệ thống.

Với hệ thống cần SLO chặt, kiểm tra thêm tỷ lệ lỗi, độ trễ, saturation và synthetic transactions qua LB. Một response `{"status":"UP"}` có thể sai lệch so với trải nghiệm người dùng nếu endpoint không kiểm tra DB, cache, permission hoặc query thường dùng.

## 12. Đưa lab vào quy trình CI/CD

Khi dùng pipeline, nên chia trách nhiệm và quyền truy cập rõ ràng. **Job kiểm tra mã** không cần SSH key production; **job rollout** mới cần inventory và credential được duyệt. Không cấp secrets nhạy cảm cho pull request chưa được tin cậy.

```mermaid
flowchart TD
    A[Commit + artifact build] --> B[Unit test Java, kiểm tra artifact SHA-256]
    B --> C[ansible-lint + syntax check]
    C --> D[Integration trên môi trường lab]
    D --> E[Phê duyệt version và release manifest]
    E --> F[Bootstrap nếu hạ tầng mới]
    F --> G[Canary app01]
    G --> H{Health + version + quan sát đạt?}
    H -- Có --> I[Batch app02, app03]
    H -- Không --> J[Rescue host + pipeline FAIL]
    I --> K[External health / synthetic transaction]
    K --> L{Đạt SLO?}
    L -- Có --> M[Đánh dấu release thành công]
    L -- Không --> N[Quyết định rollback-all]
```

### 12.1. Chạy những kiểm tra nào trước production?

| Cổng kiểm tra | Nội dung | Cần quyền production? |
|---|---|---|
| Java unit test | JAR build được, logic ứng dụng đúng | Không |
| Artifact verification | Checksum, version manifest, nguồn phát hành, image/SBOM nếu có | Không, nếu dùng artifact thử nghiệm hoặc metadata công khai |
| Ansible lint | FQCN, YAML, task naming và quy tắc dự án | Không |
| Syntax | `--syntax-check` của ba playbook | Không |
| Lab integration | Bootstrap, deploy, health, cố ý lỗi, rollback | Chỉ credential lab |
| Staging canary | Quyền SSH/registry staging và kiểm tra lưu lượng | Chỉ credential staging |
| Production rollout | Inventory production và Machine/Vault/API credentials đã duyệt | Có, qua job được kiểm soát |

**Sự khác biệt quan trọng:** lint và syntax không chạy ứng dụng, không bảo đảm repository HTTPS hoạt động hoặc service đủ quyền. Ngược lại, chạy integration trên một VM lab không chứng minh hệ thống production có cùng database, firewall, TLS hoặc resource limits. Mỗi lớp kiểm tra giải quyết một tập rủi ro riêng.

### 12.2. Truyền release manifest, không truyền bí mật

Một workflow đáng tin cậy nên truyền **version, checksum, revision mã và approval** từ giai đoạn build/release sang giai đoạn deploy. Nếu artifact repository yêu cầu token, cấp token cho **nơi tải JAR** (ở ví dụ là managed host), qua credential hoặc cơ chế truy cập được phê duyệt. Không mặc định biến môi trường trong control node có sẵn trên managed host chỉ vì Ansible chạy từ đó.

Các lựa chọn an toàn hơn khi VM không nên giữ token registry:

- Dùng repository/mirror nội bộ mà host được cấp quyền truy cập theo danh tính máy.
- Tải artifact tại control node bằng token ngắn hạn, kiểm tra checksum, sau đó `ansible.builtin.copy` lên host; cần giới hạn file cache và dọn sau job.
- Dùng pre-signed URL có thời hạn ngắn nếu hệ thống artifact hỗ trợ, kiểm soát phạm vi và nguy cơ URL xuất hiện trong log.

Với dữ liệu bí mật thực sự cần triển khai cùng ứng dụng, dùng Ansible Vault hoặc secret manager; **không đặt secret vào `release.yml` của lab**. Bản thân JAR cũng không nên chứa mật khẩu cố định hoặc khóa riêng.

### 12.3. Controller/AWX và Execution Environment

Trên Automation Controller/AWX, cấu hình:

1. Project trỏ đến Git commit đã được kiểm tra.
2. Inventory chứa đúng nhóm `appservers` và phân tách staging/production.
3. Execution Environment chứa đúng Ansible core, collections và các dependency.
4. Machine Credential giới hạn quyền SSH/sudo của job rollout; các secret phụ được cấp qua Vault/Credential tương ứng.
5. Job Template cho bootstrap, rolling deploy, external verify và rollback tách biệt để có approval và audit riêng.
6. Workflow/approval xác định **khi nào được triển khai tiếp**, đặc biệt sau khi canary thành công nhưng trước khi mở rộng nhiều host production.

`serial` chỉ giới hạn host trong **một lần chạy**. Nếu hai Job Templates cùng chạy trên cùng nhóm `appservers`, chúng có thể tranh chấp symlink và service dù từng job đều dùng `serial: 1`. Hãy thiết lập **concurrency control/lock ở cấp hệ điều phối**, và ghi rõ ai được kích hoạt rollback.

### 12.4. Vì sao không tự động rollback toàn cục ở mọi lỗi?

Khi health canary thất bại, quay lui ngay trên canary và dừng rollout là hợp lý. Nhưng khi một batch sau lỗi, có thể đang có một thay đổi database không tương thích hoặc lưu lượng đã đi vào version mới. Quay lui toàn cục tự động lúc đó **không chắc an toàn**. Quy trình production thường yêu cầu:

- Xác minh loại lỗi, phạm vi host đã lên phiên bản mới và phụ thuộc data schema.
- Đánh giá old/new có tương thích đồng thời với DB, message format, session và API không.
- Có thể phải **roll forward** bằng bản vá thay vì quay về JAR cũ nếu migration không thể đảo.
- Khi rollback được phê duyệt, dùng manifest cũ có checksum kiểm chứng và theo dõi sức khỏe từng host.

Đây là lý do bài có playbook rollback riêng và không tự xóa các release cũ sau khi rollout.

## 13. Tối ưu độ an toàn của rolling deployment

### 13.1. Canary có nghĩa là một điểm quan sát nhỏ

`serial: [1, 2]` với ba host cho phép xử lý `app01` trước, nhưng không biến nó thành canary đầy đủ nếu `app01` không nhận lưu lượng giống các máy khác. Trong production, nên chọn canary có:

- Cấu hình và dữ liệu đại diện.
- Monitoring rõ về lỗi HTTP, thời gian phản hồi, CPU/memory và JVM GC.
- Khả năng drain và đưa lại vào load balancer riêng.
- Một khoảng thời gian quan sát sau khi health đạt, không chỉ một request đầu tiên.

Với các host trong cùng một nhóm, `serial` điều khiển batch theo thứ tự inventory/strategy của Ansible. Để kiểm soát canary chính xác, có thể tách inventory group `canary` hoặc dùng một play riêng cho host được chọn, rồi play tiếp theo cho phần còn lại. Đừng chỉ giả định máy đầu tiên trong inventory luôn là host ít rủi ro nhất.

### 13.2. Readiness khác liveness

- **Liveness**: tiến trình đang chạy và không rơi vào trạng thái treo kéo dài; thất bại có thể khiến supervisor restart.
- **Readiness**: phiên bản này sẵn sàng nhận request thật, đã tải config, kết nối dependency và hoàn thành warm-up cần thiết.
- **Version verification**: response đến từ đúng release được triển khai, tránh đọc nhầm tiến trình hoặc instance cũ.
- **Synthetic transaction**: một nghiệp vụ đơn giản qua đường vào thực tế hoạt động với kết quả mong đợi.

Endpoint `/actuator/health` của JAR nhỏ chỉ thể hiện liveness/readiness rất sơ khai. Đối với Spring Boot production, thiết kế health groups và readiness probes theo điều kiện hệ thống; không bắt đầu nhận lưu lượng chỉ vì Java process vừa bind port.

### 13.3. Khởi động lâu và các giới hạn chờ

Ở ví dụ rolling, `retries: 12` và `delay: 5` cùng `timeout: 5` **không phải đúng 60 giây cố định**. Mỗi lần thử còn có chi phí module, DNS/HTTP, timeout, scheduling. Với ứng dụng khởi động chậm, điều chỉnh theo số liệu đo, khả năng autoscaling và thời gian chấp nhận downtime, tránh tăng vô hạn khiến job bị treo.

Nếu health trả `503` trong vài giây warm-up thì có thể hoàn toàn bình thường; `until` sẽ kiểm tra tiếp. Nếu health liên tục trả `UP` nhưng version không đúng, **không coi là thành công**. Nếu endpoint dùng authentication, task health phải có credential phù hợp và `no_log` khi response/header nhạy cảm.

### 13.4. Tính idempotent và khả năng tái chạy

Playbook có thể bị dừng vì mạng, CI timeout hoặc người vận hành hủy job. Khi tái chạy:

- Host đã ở release đích, artifact hợp lệ và service khỏe → không đổi symlink/restart không cần thiết.
- Host còn ở release cũ, artifact đích đã được tải → xác minh checksum rồi tiếp tục chuyển.
- Host có JAR version đích nhưng checksum khác → **dừng**, không ghi đè cùng version.
- Host `current` trỏ ra ngoài releases → **dừng**, không giả định đây là đường dẫn an toàn để thay.
- Host không khỏe ở baseline → **dừng trước thao tác**, yêu cầu kiểm tra nguyên nhân.

Đây là đặc điểm quan trọng của một workflow có thể tái chạy có kiểm soát. Không đảm bảo mọi tác vụ khởi động/restart hay API đều có tính idempotent nếu được viết bằng shell hoặc `state: restarted` vô điều kiện.

## 14. Các lỗi thường gặp và cách xử lý

| Dấu hiệu | Nguyên nhân hay gặp | Kiểm tra/khắc phục |
|---|---|---|
| `UNREACHABLE` trước khi deploy | Sai SSH key, host key, DNS, firewall | Kiểm tra network, identity, `known_hosts` và inventory |
| Bootstrap lỗi `apt` | Proxy, repo OS, thiếu `sudo` hoặc gói không hỗ trợ | Xác minh Ubuntu version, quyền `become`, apt sources |
| Service `demo-java` không tìm thấy | Chưa chạy bootstrap hoặc systemd chưa reload | Kiểm tra unit và `systemctl daemon-reload` theo quyền được cấp |
| `ExecStart` chạy rồi thoát | JAR hỏng, Java version sai hoặc main class lỗi | Xem `journalctl -u demo-java`, Java runtime và JAR |
| Port `8080` bị chiếm | Tiến trình cũ hoặc app khác bind port | Kiểm tra socket/service, không dùng kill-all bừa bãi |
| `get_url` thất bại TLS | CA/hostname/cert registry không hợp lệ | Cài CA tin cậy đúng nơi tải; không tắt `validate_certs` |
| HTTP 401/403 khi tải JAR | Chưa cấp quyền repository hoặc token hết hạn | Kiểm tra credential registry và chính sách secret delivery |
| SHA-256 trong manifest không đúng | Nhầm file/bản phát hành, repo bị ghi đè hoặc manifest chưa duyệt | Kiểm tra checksum từ pipeline tin cậy, không sửa hash cho qua lỗi |
| JAR có version đích nhưng checksum khác | Vi phạm immutability, file bị đổi | Dừng và điều tra; xuất bản version mới thay vì overwrite |
| Symlink `current` không an toàn | Người khác tạo thư mục thường hoặc link ngoài releases | Dừng, xem quyền và ownership, không ép xóa đường dẫn chưa hiểu |
| Health trả `503` lâu | Ứng dụng chưa ready, thiếu DB/queue hoặc config sai | Xem log, dependency health, thời gian khởi động |
| Health trả `200` nhưng version cũ | Service chưa restart, vẫn có tiến trình cũ hoặc app build sai | Kiểm tra symlink, PID, process arguments và version trong JAR |
| Rescue không khởi động được bản cũ | Release cũ đã bị xóa/sửa hoặc dependency không tương thích | Cách ly host, kiểm tra checksum/log và xử lý sự cố có kiểm soát |
| Canary thành công nhưng batch sau lỗi | Host/config/data khác nhau hoặc sự cố transient | Kiểm tra host cụ thể; quyết định global rollback hay roll forward |
| Control node health thất bại nhưng localhost health đạt | Firewall/LB/routing/TLS khác đường nội bộ | Kiểm tra đường mạng ngoài host, đừng bỏ qua lớp kiểm tra |
| `--check` bị từ chối | Workflow cố ý yêu cầu transaction thật cho rollback | Dùng syntax/list/preflight chỉ đọc, test lab rồi chạy thật có approval |
| Chạy lại vẫn luôn restart | Link bị đổi liên tục hoặc task `restarted` đặt ngoài điều kiện | Kiểm tra `java_activation.changed` và đường dẫn target |
| Rollback-all lỗi một host | Artifact cũ thiếu hoặc checksum mismatch | Dừng batch; chuẩn bị/khôi phục artifact đã duyệt trước khi thử lại |

### Chẩn đoán service một cách an toàn

Trên VM lab được cấp quyền:

```bash
# Chi doc trang thai va log; khong in application secrets.
sudo systemctl status demo-java --no-pager
sudo journalctl -u demo-java -n 100 --no-pager
readlink -f /opt/demo-java/current
ls -l /opt/demo-java/releases
curl --silent --show-error http://127.0.0.1:8080/actuator/health
```

Nhật ký ứng dụng có thể chứa stack trace, đường dẫn nội bộ hoặc bí mật nếu code ghi không đúng; giới hạn quyền xem và tránh đưa nguyên log vào artifact công khai. Khi thấy lỗi health, kiểm tra **bản đang chạy**, trạng thái service, đường mạng và dependency, không vội tăng `retries` mà không hiểu nguyên nhân.

## 15. Kịch bản bài tập và hướng giải

### Bài tập A — Tại sao không dùng `serial: 100%`?

**Đề:** Ba host đang phục vụ cùng một ứng dụng. Bạn thay `serial: [1, 2]` bằng `serial: 100%` để chạy nhanh hơn. Một JAR lỗi startup trên cả ba máy. Tác động khác gì?

**Gợi ý:** Cả ba có thể bị tác động cùng lúc trước khi một health check phát hiện lỗi. Với `[1, 2]`, canary được cập nhật trước; nếu nó lỗi, rescue và fail-fast giúp tránh cập nhật hai máy còn lại. Tốc độ không nên được tối ưu bằng cách loại bỏ khả năng giới hạn tác động.

### Bài tập B — Chỉ nhìn service `active`

**Đề:** `systemd_service` trả `state: started`, nhưng JAR mới bind được port rồi endpoint trả `{"status":"DOWN"}`. Pipeline có nên báo thành công không?

**Gợi ý:** Không. Systemd started chỉ xác nhận trạng thái process, không chứng minh readiness. `uri` cần xác minh HTTP status, `status=UP` và version đúng; sau khi hết số lần retry phải kích hoạt rescue.

### Bài tập C — Health trả `UP` nhưng phiên bản sai

**Đề:** Sau khi đổi symlink sang `1.2.0`, endpoint vẫn báo `{"status":"UP","version":"1.1.0"}`. Tại sao đây là lỗi?

**Gợi ý:** Có thể service chưa restart, một tiến trình cũ vẫn giữ port, hoặc JAR mới chưa được build/publish đúng. Nếu chỉ kiểm tra `UP`, deployment có thể kết luận sai. Đối chiếu symlink, PID, command line và SHA-256, rồi rollback nếu không xác nhận được bản mới.

### Bài tập D — SHA-256 khác nhưng tên version giống

**Đề:** `releases/1.2.0/app.jar` đã tồn tại trên host, nhưng checksum khác `release.yml`. Đồng nghiệp đề xuất dùng `force` để ghi đè và tiếp tục. Có nên không?

**Gợi ý:** Không. Version bất biến là cơ sở để rollback và kiểm toán. Dừng, kiểm tra nguồn artifact và manifest, điều tra vì sao byte thay đổi; nếu cần bản sửa hãy phát hành một version mới.

### Bài tập E — Batch sau thất bại, canary đã chạy bản mới

**Đề:** `app01` lên `1.2.0` thành công; `app02` bị lỗi, rescue trả về `1.1.0`; `app03` chưa thay đổi. Có thể nói cả đội máy đã rollback không?

**Gợi ý:** Không. Host `app01` vẫn có thể đang ở `1.2.0`. Nếu quyết định quay lui toàn đợt, dùng `rollback-all.yml` với version/checksum cũ đã duyệt để đưa **tất cả hosts trong phạm vi** về trạng thái thống nhất.

### Bài tập F — Rollback khi chưa có previous release

**Đề:** Lần cài đầu `1.1.0` thất bại health check. `current` trước đó chưa tồn tại. Playbook làm gì?

**Gợi ý:** Không có previous để khôi phục. Rescue dừng service, bỏ current link, báo FAIL. Đầu tiên sửa startup/health/artifact trên lab rồi triển khai lại; không tự chọn một version ngẫu nhiên khác.

### Bài tập G — Tài khoản Java không đọc được JAR

**Đề:** Service chạy bằng `demoapp`, còn file JAR bị đặt `root:root 0600`. Khi start, Java báo không mở được file. Bạn sửa quyền thế nào?

**Gợi ý:** JAR chỉ cần được đọc bởi user `demoapp`; với artifact **không chứa secret**, `root:root 0644` trong thư mục `0755` là một lựa chọn lab. Nếu chính sách yêu cầu hạn chế hơn, dùng group thích hợp, ví dụ root:demoapp `0640`. Không cho service chạy root chỉ để đọc JAR.

### Bài tập H — Dữ liệu thay đổi giữa rollout

**Đề:** Pipeline dùng endpoint `latest` riêng cho từng host, còn repository publish version mới giữa hai batch. Một nửa host chạy `1.2.0`, nửa còn lại chạy `1.3.0`. Cách tránh?

**Gợi ý:** Cố định manifest trước rollout, gồm version và SHA-256, được phê duyệt tại một Git revision/build ID. Mỗi host tải theo đường dẫn version cố định và kiểm tra checksum; không giải quyết `latest` lại ở từng host.

### Bài tập I — Lỗi chỉ xuất hiện sau khi vào load balancer

**Đề:** Health tại `127.0.0.1` đạt nhưng người dùng qua HTTPS LB bị `502`. Kiểm tra tiếp ở đâu?

**Gợi ý:** Xem đường LB → host, security groups/firewall, port, backend health checks, TLS, upstream routing và log reverse proxy; nếu ứng dụng thực tế dùng HTTPS mà kiểm tra trong Ansible chỉ qua HTTP local, cần thêm probe từ bên ngoài và synthetic transaction.

### Bài tập J — Database migration không thể quay lui

**Đề:** Bản `1.2.0` đã sửa schema DB, còn `1.1.0` không đọc được dữ liệu mới. Rescue đảo symlink về `1.1.0` nhưng service vẫn lỗi. Sai ở đâu?

**Gợi ý:** Rollback binary không tự rollback data/schema. Cần chiến lược **expand–migrate–contract**, tương thích phiên bản cũ/mới hoặc kế hoạch roll forward/migration riêng. Kiểm tra khả năng rollback của DB trước khi bắt đầu deploy; nếu không tương thích, có thể phải chặn rollback tự động và áp dụng quy trình khác.

### Bài tập K — Lần chạy thứ hai vẫn restart service

**Đề:** `1.2.0` đã hoạt động, nhưng mỗi lần chạy playbook lại restart service và có vài giây mất kết nối. Nguyên nhân thường gặp?

**Gợi ý:** `state: restarted` đang được dùng vô điều kiện, symlink bị thay đổi/ghi lại mỗi lần, hoặc task template luôn `changed`. Chỉ restart khi release link hoặc cấu hình thật sự đổi; xem `java_activation.changed` và hành vi `ansible.builtin.file`.

### Bài tập L — Quá nhiều job song song

**Đề:** Hai pipelines đều có `serial: 1` nhưng cùng deploy hai versions khác nhau lên `app01` trong cùng thời gian. `serial` có ngăn được không?

**Gợi ý:** Không. Nó chỉ điều phối host **trong từng job**. Cần khóa triển khai ở CI/Controller và policy không để hai release cùng thay đổi một dịch vụ/inventory đồng thời. Ghi lại job ID và release manifest.

## 16. Tiêu chí nghiệm thu bài thực hành

| Kiểm tra | Bằng chứng chấp nhận | Mức độ |
|---|---|---|
| Inventory và SSH đúng phạm vi | `--list-hosts` hiển thị đúng ba VM lab và `ping` thành công | Bắt buộc |
| Bootstrap JRE và service | `java -version` trên VM, unit systemd và account `demoapp` tồn tại | Bắt buộc |
| Version được khóa | Manifest có version, URL nguồn, checksum 64 hex được duyệt | Bắt buộc |
| Triển khai ban đầu | `1.1.0` trên cả ba máy, HTTP health `UP`/version đúng | Bắt buộc |
| Canary trước batch | Log cho thấy `app01` hoàn tất health trước khi batch tiếp bắt đầu | Bắt buộc |
| Chuyển bản phát hành | `current` trỏ `1.2.0`, `1.1.0` vẫn còn trên host | Bắt buộc |
| Idempotency | Chạy lại `1.2.0` không thay symlink hoặc restart vô ích | Bắt buộc |
| Rollback khi health lỗi | App lỗi được đưa về `previous`, bản cũ healthy, job FAIL | Bắt buộc |
| Fail-fast | Host/batch sau không tự tiếp tục khi batch trước thất bại | Bắt buộc |
| Global rollback | `rollback-all.yml` đưa tất cả hosts về version/hash được duyệt | Bắt buộc |
| External traffic | Kiểm tra được đường điều khiển → host/LB/synthetic transaction | Khuyến khích |
| Bảo mật | Không có SSH key/API token trong Git/log; TLS/host key được xác thực | Bắt buộc |

**Cách đánh giá:** Chỉ ghi `PASS` khi có bằng chứng quan sát được trên lab. Nếu chưa có artifact repository hoặc VM được cấp phép, hãy hoàn thành phần thiết kế/cú pháp và ghi rõ các bước thực thi chưa được kiểm chứng; không khẳng định playbook đã chạy thành công chỉ vì mã YAML nhìn hợp lệ.

## 17. Checklist trước khi mở rộng sang môi trường thật

- [ ] Inventory đúng nhóm máy, đường kết nối SSH/WinRM hợp lệ, tài khoản có quyền tối thiểu.
- [ ] JRE và `demo-java.service` được chuẩn bị/kiểm thử riêng trước lần deploy mới.
- [ ] JAR, version, SHA-256 và nguồn artifact là bản đã được phê duyệt, không dùng `latest` mutable.
- [ ] `/opt/demo-java/releases/<version>` bất biến; có đủ đĩa giữ ít nhất một release để quay lui.
- [ ] Symlink `current` thuộc quản lý của workflow, không tự ghi đè đường dẫn lạ hoặc xóa dữ liệu ngoài phạm vi.
- [ ] `serial` có canary đại diện và giới hạn số host mỗi lô theo khả năng chịu lỗi.
- [ ] Health kiểm tra status, version và readiness phù hợp, không chỉ `systemctl started`.
- [ ] Có thử nghiệm về lỗi startup, thiếu artifact, sai checksum, API health lỗi và rollback.
- [ ] `rescue` không che lỗi: pipeline vẫn FAIL sau một deployment không đạt.
- [ ] Phân biệt rollback từng host với rollback toàn cục; có manifest rollback được kiểm chứng.
- [ ] Đã đánh giá tương thích DB/schema/queue/session giữa bản cũ và mới.
- [ ] Nếu có LB, đã có quy trình drain, kiểm tra readiness và gắn lại backend.
- [ ] Có bảo vệ kết nối TLS, credential repository, SSH keys, Ansible Vault và job logs.
- [ ] Có CI gates, approval, concurrency lock và quyền riêng cho staging/production.
- [ ] Đã đo thời gian khởi động, thời gian health retries và cửa sổ bảo trì phù hợp.
- [ ] Có monitoring/SLO, rollback/roll-forward decision, người trực xử lý và bằng chứng triển khai.
- [ ] Sau rollout đã kiểm tra trạng thái thực trên **mọi máy** và một luồng người dùng đại diện.

## 18. Tài liệu chính thức để tham khảo

- [Ansible — Playbook strategies và serial](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, `forks`, `run_once`, `throttle` và cách chia batch.
- [Ansible — Blocks và error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always` và xử lý host thất bại.
- [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `any_errors_fatal`, `max_fail_percentage`, `failed_when`.
- [Ansible — `ansible.builtin.get_url`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): tải artifact và kiểm tra checksum.
- [Ansible — `ansible.builtin.file`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): thư mục, file và symlink.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): đọc metadata, symlink, SHA-256.
- [Ansible — `ansible.builtin.systemd_service`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/systemd_service_module.html): quản lý systemd, trạng thái dịch vụ và `daemon_reload`.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): kiểm tra endpoint HTTP(S), status, JSON và retries ở task.
- [Ansible — `ansible.builtin.assert`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): kiểm chứng input, điều kiện và trạng thái kỳ vọng.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): quản lý bí mật cho playbook/inventory.
- [Spring Boot — Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): thiết kế, bảo mật và phân biệt endpoint health với điều kiện readiness của ứng dụng thực.

Tài liệu liên kết sử dụng đường dẫn chính thức; khi làm việc trên Execution Environment đã khóa phiên bản, tra thông số **đúng bản `ansible-core`, collection, Java và Spring Boot đang chạy** thay vì suy ra rằng mọi tham số mới đều áp dụng cho bản cũ.

## 19. Tổng kết và bài học vận hành

Một rolling deployment đáng tin cậy không chỉ là vòng lặp `copy JAR → restart`. Quy trình phải có **release manifest bất biến**, **artifact được kiểm tra SHA-256**, **quyền truy cập phù hợp**, **các lô nhỏ có canary**, **health/readiness phản ánh đúng phiên bản**, **quay lui trên host gặp lỗi** và **quyết định rollback toàn cục khi các batch đã có version khác nhau**.

Trong lab, `serial: [1, 2]` giới hạn phạm vi tác động; `block/rescue` đưa host lỗi về bản trước khi có thể; `ansible.builtin.fail` ngăn hệ thống báo thành công giả sau một deployment lỗi; còn playbook `rollback-all.yml` giúp thống nhất toàn bộ đội máy về một bản đã duyệt. Khi đưa vào thực tế, bổ sung load-balancer draining, kiểm tra SLO, database compatibility, orchestration lock và audit.

**Kết luận:** Mục tiêu cuối cùng không phải triển khai nhanh nhất bằng mọi giá, mà là **triển khai có kiểm soát, phát hiện lỗi trước khi mở rộng, giữ bản đang phục vụ khỏe mạnh và có đường quay lui được kiểm chứng**. Đó là cách kết hợp Ansible với thực hành DevOps để vận hành nhiều máy nhất quán, an toàn và có thể tái lập.
