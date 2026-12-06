# Provisioning Network and Server Together and Verifying Real Connectivity

A server provisioned successfully in the cloud is not automatically reachable from the outside. For an application to work, Terraform must provision the proper network, subnet, routes, Internet gateway, IP addresses, and security rules; the operating system must also boot and run the service on the right port. This lab combines those components into a small web environment, then tests connectivity from an operator machine and diagnoses errors layer by layer.

This lesson belongs to the hands-on module for managing infrastructure with Terraform and HCL. You will apply providers, resources, input variables, outputs, and the dependency graph in a configuration that can be inspected via plan before deployment. The objective is to prove the connectivity flow works with a real HTTP request while also being able to explain the root cause when connectivity fails.

## 1. Objectives and Lab Architecture

After completing this lab, you will be able to:

- Create a VPC, public subnet, Internet gateway, and route table using Terraform.
- Attach a security group to a server with source-restricted access rules.
- Bootstrap a web server using user data and verify the service is listening on port 80.
- Use outputs to retrieve the IP and URL for testing from the operator machine.
- Distinguish control-plane provisioning errors from data-plane transport errors and application errors.
- Read a plan, verify live state, and clean up resources after the lab.

The lab uses AWS as a concrete example. The concepts transfer to Azure or Google Cloud, though resource names, networking models, and verification commands differ by provider. The configuration below creates an IPv4 VPC, a public subnet in one Availability Zone, an EC2 instance, and a simple HTTP server.

~~~mermaid
flowchart TB
  Client[Operator Machine / Browser]
  Internet[Internet]
  IGW[Internet Gateway]
  RT[Public Route Table<br/>0.0.0.0/0 -> IGW]
  subgraph VPC[VPC 10.20.0.0/16]
    subgraph Public[Public Subnet 10.20.1.0/24]
      SG[Security Group<br/>TCP 80 from client<br/>TCP 22 from admin CIDR]
      EC2[EC2 instance<br/>Public IPv4<br/>HTTP server :80]
    end
  end
  Client --> Internet --> IGW --> RT --> Public
  Public --> SG --> EC2
~~~

The HTTP request flows from the client machine through the Internet gateway and the public subnet's route to the EC2 instance's public IP. The security group filters inbound traffic, after which the operating system and web server process the request. Return traffic is permitted by the stateful nature of security groups. If any layer is misconfigured, the client may experience a timeout, connection refused, or HTTP error.

## 2. Prerequisites

You need the Terraform CLI, an AWS account with permissions to create and read the lab resources, and authentication credentials configured using standard AWS CLI mechanisms or Terraform runtime environment variables. Do not hard-code access keys, secret keys, or passwords in HCL files, `terraform.tfvars`, Git, or command lines.

Choose an AWS Region appropriate for your environment. AMI IDs are Region-scoped, so look up a currently supported Linux AMI in your chosen Region and pass its ID to the `ami_id` variable. Do not reuse a fixed AMI ID across different Regions. This lab uses Amazon Linux 2023 with `dnf` to install the Apache HTTP Server.

If administrative SSH access is needed, identify the public IPv4 CIDR of your management network and set `admin_cidr` to a `/32` address or an approved narrow range. The configuration enables SSH only when both `admin_cidr` and `key_name` are provided. If SSH is not needed, leave both as `null`. HTTP is opened from `http_client_cidr`; in an open lab `0.0.0.0/0` may be used, whereas internal environments should restrict it to approved client ranges or load balancers.

## 3. Directory Organization

Create a new working directory with the following files:

~~~text
network-server-lab/
├── versions.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
└── .gitignore
~~~

`versions.tf` declares the Terraform and provider versions; `variables.tf` describes inputs; `main.tf` defines networking, security, and the server; `outputs.tf` exposes verification info. Separating files by responsibility helps readers locate the configuration to edit without altering logic in other parts.

Contents of `.gitignore`:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
terraform.tfvars
crash.log
~~~

State and plans can contain sensitive information or internal data. Do not commit them to source control. If a team uses a remote backend, apply appropriate storage, encryption, locking, and access controls for state.

## 4. Locking Terraform and AWS Provider Versions

In `versions.tf`:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Version constraints ensure the lab environment uses an expected provider range. `terraform init` resolves a compatible version and records the exact selection in `.terraform.lock.hcl`; commit this lock file to Git so subsequent runs use the same provider set. When upgrading versions, review schema and resource behavior changes before updating.

## 5. Declaring Input Variables

In `variables.tf`:

~~~hcl
variable "aws_region" {
  description = "AWS Region for deploying the lab"
  type        = string
  default     = "ap-southeast-1"
}

variable "project_name" {
  description = "Name and tag prefix for lab resources"
  type        = string
  default     = "terraform-network-server-lab"
}

variable "ami_id" {
  description = "Valid Amazon Linux 2023 AMI in aws_region"
  type        = string

  validation {
    condition     = can(regex("^ami-[0-9a-f]+$", var.ami_id))
    error_message = "ami_id must follow the AWS AMI ID format."
  }
}

variable "instance_type" {
  description = "EC2 instance type used for the lab"
  type        = string
  default     = "t3.micro"
}

variable "http_client_cidr" {
  description = "Source CIDR allowed to access HTTP"
  type        = string
  default     = "0.0.0.0/0"

  validation {
    condition     = can(cidrnetmask(var.http_client_cidr))
    error_message = "http_client_cidr must be a valid IPv4 CIDR."
  }
}

variable "admin_cidr" {
  description = "Source CIDR allowed for SSH; set to null if SSH is not needed"
  type        = string
  default     = null

  validation {
    condition     = var.admin_cidr == null || can(cidrnetmask(var.admin_cidr))
    error_message = "admin_cidr must be a valid IPv4 CIDR or null."
  }
}

variable "key_name" {
  description = "EC2 key pair name; set to null if SSH is not needed"
  type        = string
  default     = null
}

variable "vpc_cidr" {
  description = "CIDR block for the VPC"
  type        = string
  default     = "10.20.0.0/16"
}

variable "public_subnet_cidr" {
  description = "CIDR block for the public subnet"
  type        = string
  default     = "10.20.1.0/24"
}
~~~

These validations perform basic format checks on the AMI ID and CIDRs. They do not verify that the AMI exists in the Region, that the CIDR does not overlap with connected networks, or that the account has quota to launch instances. Those conditions must be checked via `plan` and AWS APIs.

In `terraform.tfvars.example`:

~~~hcl
aws_region        = "ap-southeast-1"
ami_id            = "ami-0123456789abcdef0"
http_client_cidr  = "0.0.0.0/0"
project_name      = "terraform-network-server-lab"

# If SSH is needed, set both values:
# admin_cidr = "198.51.100.25/32"
# key_name   = "lab-admin-key"
~~~

The AMI ID above is just an illustrative placeholder; replace it with a real AMI in your chosen Region. The `198.51.100.0/24` range is reserved for documentation and is not a real management address. Replace `admin_cidr` with an actual permitted CIDR. Copy the example file to `terraform.tfvars` in the lab environment and keep the real file out of Git. If enabling SSH, supply both an admin CIDR and an existing key pair in the same Region; leave both `null` if SSH is not required.

## 6. Declaring Networking, Security, and Server Resources

In `main.tf`, configure the provider using the Region variable:

~~~hcl
provider "aws" {
  region = var.aws_region
}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  common_tags = {
    Project     = var.project_name
    Environment = "lab"
    ManagedBy   = "Terraform"
  }

  enable_ssh = var.admin_cidr != null && var.key_name != null
}
~~~

The `aws_availability_zones` data source retrieves available Availability Zones in the Region. This configuration selects the first element for a simple lab; multi-subnet environments should select AZs explicitly or distribute them according to an established design.

Create the VPC and public subnet:

~~~hcl
resource "aws_vpc" "lab" {
  cidr_block           = var.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = merge(local.common_tags, {
    Name = format("%s-vpc", var.project_name)
  })
}

resource "aws_subnet" "public" {
  vpc_id                  = aws_vpc.lab.id
  cidr_block              = var.public_subnet_cidr
  availability_zone       = data.aws_availability_zones.available.names[0]
  map_public_ip_on_launch = true

  tags = merge(local.common_tags, {
    Name = format("%s-public-subnet", var.project_name)
    Tier = "public"
  })
}
~~~

The VPC provides a private address space. A public subnet is a subnet that has a route to an Internet gateway; `map_public_ip_on_launch` requests automatic public IPv4 assignment for instances launched in the subnet, though that attribute alone does not create an Internet route.

Create the Internet gateway and route table:

~~~hcl
resource "aws_internet_gateway" "lab" {
  vpc_id = aws_vpc.lab.id

  tags = merge(local.common_tags, {
    Name = format("%s-igw", var.project_name)
  })
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.lab.id

  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.lab.id
  }

  tags = merge(local.common_tags, {
    Name = format("%s-public-rt", var.project_name)
  })
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}
~~~

The `0.0.0.0/0` route directs IPv4 traffic not matching a more specific route to the Internet gateway. The association binds the route table to the subnet. Being a public subnet depends on this route and gateway routing capability, not merely on the resource name or enabling public IPs.

Create the security group:

~~~hcl
resource "aws_security_group" "web" {
  name        = format("%s-web-sg", var.project_name)
  description = "Allow HTTP clients and optional restricted SSH administration"
  vpc_id      = aws_vpc.lab.id

  ingress {
    description = "HTTP from approved clients"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = [var.http_client_cidr]
  }

  dynamic "ingress" {
    for_each = local.enable_ssh ? [var.admin_cidr] : []
    content {
      description = "SSH from administrator network"
      from_port   = 22
      to_port     = 22
      protocol    = "tcp"
      cidr_blocks = [ingress.value]
    }
  }

  egress {
    description = "Outbound IPv4 for package installation and responses"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = merge(local.common_tags, {
    Name = format("%s-web-sg", var.project_name)
  })
}
~~~

A security group is a stateful firewall attached to a network interface. Ingress allows TCP 80 only from the client CIDR; TCP 22 appears only when both an admin CIDR and a key pair are supplied. Egress permits outbound IPv4 so the instance can download packages and communicate externally during bootstrap. If your environment policy requires narrower outbound rules, replace this rule with the specific destinations and ports needed. Never open SSH to the entire Internet.

Create the EC2 instance and install the web server via user data:

~~~hcl
resource "aws_instance" "web" {
  ami                         = var.ami_id
  instance_type               = var.instance_type
  subnet_id                   = aws_subnet.public.id
  vpc_security_group_ids      = [aws_security_group.web.id]
  associate_public_ip_address = true
  key_name                    = var.key_name
  user_data_replace_on_change = true

  user_data = <<-EOF
    #!/bin/bash
    set -euxo pipefail
    dnf install -y httpd
    cat > /var/www/html/index.html <<'HTML'
    <!doctype html>
    <html lang="en">
      <head><meta charset="utf-8"><title>Terraform network lab</title></head>
      <body>
        <h1>Terraform network lab is reachable</h1>
        <p>HTTP service is running on this EC2 instance.</p>
      </body>
    </html>
    HTML
    systemctl enable --now httpd
  EOF

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    encrypted = true
  }

  depends_on = [aws_route_table_association.public]

  tags = merge(local.common_tags, {
    Name = format("%s-web", var.project_name)
  })
}
~~~

`user_data` runs when the instance initializes for the first time. The script installs Apache, writes an HTML page, and starts the service. `user_data_replace_on_change = true` instructs Terraform to replace the instance when `user_data` changes; this changes the IP address and can cause an outage. The metadata service requires IMDSv2 tokens. The root volume is encrypted; in real environments, verify the KMS key and encryption policy meet organizational requirements.

`depends_on` ensures Terraform processes the route table association before creating the instance. This establishes ordering in the dependency graph; it does not guarantee Internet connectivity is active or that `user_data` has completed. Those conditions must be verified through live post-apply checks.

## 7. Publishing Connection Information

In `outputs.tf`:

~~~hcl
output "vpc_id" {
  description = "ID of the lab VPC"
  value       = aws_vpc.lab.id
}

output "public_subnet_id" {
  description = "ID of the public subnet"
  value       = aws_subnet.public.id
}

output "instance_id" {
  description = "ID of the EC2 instance"
  value       = aws_instance.web.id
}

output "public_ip" {
  description = "Public IPv4 of the web instance"
  value       = aws_instance.web.public_ip
}

output "web_url" {
  description = "HTTP verification URL for the web instance"
  value       = format("http://%s", aws_instance.web.public_ip)
}
~~~

Outputs let you read values from state without searching manually in the console. Public IPs can change when an instance is replaced; if a stable address is needed, consider an Elastic IP or placing workloads behind a load balancer and updating the network design accordingly.

## 8. Initializing, Reviewing the Plan, and Deploying

From the lab directory, copy the example variables file and fill in the AMI ID. Then run the following steps in an AWS environment with configured credentials:

~~~bash
terraform fmt -recursive
terraform init
terraform validate
terraform plan -out=network-server.tfplan
terraform show network-server.tfplan
~~~

Before applying, review the following points:

- Is the provider pointing to the right account and Region?
- Do VPC/subnet CIDRs conflict with any currently connected networks?
- Is SSH ingress restricted to the right admin range?
- Is HTTP opened to the intended client group?
- Does the plan create exactly one VPC, subnet, gateway, route table, association, security group, and instance?
- Are there any unexpected resource replacements or deletions?

Once the plan is confirmed, deploy:

~~~bash
terraform apply network-server.tfplan
terraform output
terraform output -raw public_ip
terraform output -raw web_url
~~~

Handle plan and state files according to your team's security policy. Do not commit them to Git or share them broadly. For shared environments, use a remote backend with locking and proper access control instead of sharing local state files.

## 9. Verifying Connectivity from Outside

After applying, wait for the EC2 instance to reach the `running` state and pass both AWS status checks. Then retrieve the address:

~~~bash
terraform output -raw public_ip
~~~

From a machine allowed by `http_client_cidr`, send an HTTP request:

~~~bash
curl -i --connect-timeout 5 --max-time 15 "$(terraform output -raw web_url)"
~~~

The expected response is `HTTP 200 OK` with content containing `Terraform network lab is reachable`. On PowerShell, you can test the TCP port:

~~~powershell
$serverIp = terraform output -raw public_ip
Test-NetConnection -ComputerName $serverIp -Port 80
~~~

`TcpTestSucceeded` should be `True`. You can use `curl.exe` on Windows to inspect the HTTP response:

~~~powershell
$webUrl = terraform output -raw web_url
curl.exe -i --connect-timeout 5 --max-time 15 $webUrl
~~~

If SSH verification is required, use the private key provisioned per your organization's process and ensure the corresponding key pair is configured on the instance. The sample configuration supports optional `key_name` and `admin_cidr` inputs; when both are set, the security group allows SSH from that management range. SSH is only an optional diagnostic channel; the HTTP response is the primary end-to-end check for this lab.

Do not rely on `ping` as the sole criterion. ICMP may be blocked by a security group or network ACL even when TCP 80 works. Conversely, a successful ping does not prove a web server is listening on the right port or returning valid content.

## 10. Diagnosing Layer by Layer

When a request fails, inspect from the outside in, step by step. Record timestamps, target addresses, ports, error messages, and results at each stage to avoid changing multiple configurations at once.

| Symptom | Layer to Inspect | Verification and Remediation |
| --- | --- | --- |
| No public IP | Addressing and subnet | Check `associate_public_ip_address`, `map_public_ip_on_launch`, and the `public_ip` output; confirm the instance is in the right subnet |
| TCP timeout | Routing and traffic filtering | Verify subnet association, `0.0.0.0/0` route, and attached Internet gateway; check security group ingress and network ACLs |
| TCP connection refused | OS and process | Connect administratively via an allowed channel; check `systemctl status httpd`, `ss -lntp`, and cloud-init logs |
| HTTP 403 or 404 | Application and content | Check document root, file permissions, virtual hosts, and Apache logs |
| HTTP 5xx | Application or dependencies | Inspect error logs, configuration, and downstream services |
| Only some clients can connect | Source and network policy | Compare actual client source IP with `http_client_cidr`, proxies, VPNs, and client-side firewalls |
| Bootstrap incomplete | Instance initialization | Check status checks, `/var/log/cloud-init-output.log`, package repositories, DNS, and outbound routes |

Diagnostic commands inside Amazon Linux 2023, if administrative access is available:

~~~bash
sudo cloud-init status --long
sudo systemctl status httpd
sudo ss -lntp
sudo tail -n 100 /var/log/cloud-init-output.log
sudo tail -n 100 /var/log/httpd/access_log
sudo tail -n 100 /var/log/httpd/error_log
~~~

If HTTP times out, inspect in order: public IP, route table, Internet gateway, security group, and network ACL. Security groups are stateful, so return traffic for an allowed connection is tracked automatically. Network ACLs are stateless; if a subnet uses a custom NACL, both inbound and outbound traffic must be permitted, including the appropriate ephemeral port range. Only after network paths are verified should you inspect the host firewall, service, and application.

If `curl` receives `connection refused`, the network path reached the host, but no process is accepting connections on that address/port or the host actively rejected it. Check whether Apache is installed and running, whether the service binds to `0.0.0.0:80`, and whether a host firewall permits it. For timeouts, prioritize checking routing and packet-filtering rules first.

## 11. Testing Changes and Observing the Plan

Once HTTP works, make a small change to see how Terraform updates the system. For example, narrow `http_client_cidr` in `terraform.tfvars`, then run `plan`. The plan should show an update to the security group ingress rule. After applying, clients outside the new range can no longer connect, while clients inside the allowed range still receive HTTP 200.

Another experiment is changing the HTML content in `user_data`. Because `user_data_replace_on_change` is enabled, the plan proposes replacing the EC2 instance. Carefully examine the replace action and its impact on the public IP before applying. After the new instance boots, retrieve the new output IP and re-test HTTP. This demonstrates how bootstrap changes can impact lifecycle and availability.

Do not edit security groups or routes directly in the console to make the lab work without tracking the change. If you want to test drift intentionally in the lab environment, record the out-of-band action, then run `plan` to observe the diff. When finished, return the configuration to the desired state and verify the plan before proceeding.

## 12. Cleaning Up Resources

After completing your tests, inspect the destroy plan and confirm the scope of resources:

~~~bash
terraform plan -destroy -out=destroy.tfplan
terraform show destroy.tfplan
~~~

If the plan deletes only lab resources without affecting shared resources, run:

~~~bash
terraform apply destroy.tfplan
~~~

Verify in the console or via API that the instance, security group, subnet, route table, Internet gateway, and VPC have been deleted. If any resource is intentionally kept, document ownership and update configuration/state according to your team's workflow. Do not delete the state file before verifying remote resources have been properly handled.

## 13. Completion Criteria and Self-Assessment Questions

The lab is complete when:

- The plan creates the expected set of networking and server resources.
- The EC2 instance has a public IP in the intended subnet and passes status checks.
- The security group opens only the required ports to the chosen CIDRs.
- User data installs and starts the HTTP server successfully.
- `curl` from a client machine receives `HTTP 200 OK` and the lab page content.
- You can explain the request path and distinguish timeouts, refused connections, and HTTP errors.
- The destroy plan was reviewed and all lab resources have been cleaned up.

Answer these questions for yourself:

1. Why can a subnet named "public" still fail to receive IPv4 connections from the Internet if it lacks a route to an Internet gateway?
2. What are the distinct roles of a public IP, route table, and security group in the connectivity path?
3. Why can `curl` still receive `connection refused` even when the security group allows TCP 80?
4. When should you inspect network ACLs in addition to security groups?
5. What does `depends_on` in the EC2 resource guarantee, and what does it not guarantee?
6. Why can changing `user_data` lead to instance replacement and a changed public IP?
7. If HTTP works from a host inside the VPC but times out from the Internet, which layers do you inspect first?

Extend the lab by creating a private subnet and a NAT gateway, placing an EC2 instance without a public IP in the private subnet, and testing outbound connectivity. Another extension is placing an Application Load Balancer in front of private instances and allowing only the load balancer's security group to reach the application port. When extending, preserve the same principles: clearly describe each network hop, restrict access permissions, verify with real tests, and read the plan before changing infrastructure.
